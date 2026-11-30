import os
import socket
import struct
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_audio
import netiso_capture as cap
import netiso_view as view
import netiso_xbdm
from test_capture import H, W, frame_words
from test_xbdm import FakeXbdm


def swap_endian(d, mode):
    """Port of SwapEndian in console_capture/view.cpp."""
    if mode == 1:
        return ((d & 0x00FF00FF) << 8 | (d >> 8) & 0x00FF00FF) & 0xFFFFFFFF
    if mode == 2:
        return (d << 24 | (d & 0xFF00) << 8 | (d >> 8) & 0xFF00 | d >> 24) & 0xFFFFFFFF
    if mode == 3:
        return (d << 16 | d >> 16) & 0xFFFFFFFF
    return d


def console_convert(natives, decoder, endian):
    """Port of ConvertToRgb565 in view.cpp: native big-endian dwords of the front buffer -> RGB565 values."""
    lut5 = [round(255 * (v / 1023) ** (1 / 1.2)) >> 3 for v in range(1024)]
    lut6 = [round(255 * (v / 1023) ** (1 / 1.2)) >> 2 for v in range(1024)]
    out = []
    for native in natives:
        d = swap_endian(native, endian)
        if decoder == "8888":
            out.append((((d >> 16) & 255) >> 3) << 11 | (((d >> 8) & 255) >> 2) << 5 | ((d & 255) >> 3))
        else:
            out.append(lut5[(d >> 20) & 1023] << 11 | lut6[(d >> 10) & 1023] << 5 | lut5[d & 1023])
    return out


class ConsoleConversionTests(unittest.TestCase):
    def test_the_endian_swap_is_the_one_the_pc_decoder_uses(self):
        raw = bytes(range(256)) * 4
        natives = cap._words(raw, 0)
        for mode in (0, 1, 2, 3):
            self.assertEqual([swap_endian(n, mode) for n in natives], list(cap._words(raw, mode)))

    def test_the_console_conversion_matches_the_screenshot_decoder_for_every_format_and_endian(self):
        for decoder in ("8888", "2101010"):
            for endian in (0, 1, 2, 3):
                with self.subTest(decoder=decoder, endian=endian):
                    raw = frame_words(decoder, False, endian)          # linear 64x64 frame as the GPU would have written it
                    natives = cap._words(raw, 0)[:W * H]
                    rgb, *_ = cap.decode(raw, W, H, W * 4, decoder, "linear", endian)
                    expected = [((rgb[3 * i] >> 3) << 11 | (rgb[3 * i + 1] >> 2) << 5 | (rgb[3 * i + 2] >> 3)) for i in range(W * H)]
                    self.assertEqual(console_convert(natives, decoder, endian), expected)

    def test_the_decoder_table_is_the_screenshots(self):
        self.assertEqual({6: "8888", 50: "8888", 7: "2101010", 54: "2101010"}, cap.TEXTURE_DECODERS)


def stream_bytes(width, height, fps, frames, first_seq=0):
    head = struct.pack(">8sHHHHI", b"N360VID1", width, height, fps, 0, width * height * 2)
    body = b""
    for n in range(frames):
        values = [((x * 7 + n) % 32) << 11 | (y % 64) << 5 | (n % 32) for y in range(height) for x in range(width)]
        body += struct.pack(">II", first_seq + n, n * 66) + struct.pack(">%dH" % len(values), *values)
    return head + body


class StreamTests(unittest.TestCase):
    def run_stream(self, payload):
        a, b = socket.socketpair()
        sink = view.LatestFrame()
        stream = view.ViewStream(b, sink)
        errors = []

        def reader():
            try:
                stream.run()
            except (netiso_audio.AudioError, view.ViewError) as error:
                errors.append(str(error))
        thread = threading.Thread(target=reader)
        thread.start()
        a.sendall(payload)
        a.close()
        thread.join(5)
        b.close()
        return stream, sink, errors

    def test_frames_arrive_and_the_newest_is_kept(self):
        stream, sink, errors = self.run_stream(stream_bytes(32, 18, 15, 12))
        self.assertEqual((stream.frames, stream.missed, sink.count), (12, 0, 12))
        frame = sink.take()
        self.assertEqual((frame.width, frame.height, frame.seq), (32, 18, 11))
        self.assertEqual(errors, ["console closed the connection"])

    def test_lost_frames_are_counted(self):
        data = stream_bytes(16, 9, 15, 10)
        head, size = data[:20], 8 + 16 * 9 * 2
        frames = [data[20 + i * size:20 + (i + 1) * size] for i in range(10)]
        stream, _, _ = self.run_stream(head + b"".join(frames[:4] + frames[7:]))
        self.assertEqual(stream.missed, 3)

    def test_a_bad_header_is_refused(self):
        _, _, errors = self.run_stream(b"HTTP/1.1 200 OK\r\n" + b"x" * 40)
        self.assertTrue(errors and "not a live view stream" in errors[0])
        _, _, errors = self.run_stream(struct.pack(">8sHHHHI", b"N360VID1", 320, 180, 15, 0, 5))   # frame size does not match
        self.assertTrue(errors and "not a live view stream" in errors[0])

    def test_rgb565_becomes_rgb888_and_native_16_bit(self):
        pixel = 31 << 11        # pure red
        frame = view.Frame(2, 1, 0, 0, struct.pack(">HH", pixel, 0x07E0))
        self.assertEqual(frame.rgb888(), bytes([255, 0, 0, 0, 255, 0]))
        self.assertEqual(struct.unpack("<HH", frame.rgb565_native()), (pixel, 0x07E0))


class CostTests(unittest.TestCase):
    def test_what_each_preset_costs_the_game_and_the_network(self):
        self.assertEqual(view.cost("small15")[0], 300)       # busy ms per second: 20 ms x 15
        self.assertEqual(view.cost("small30")[0], 600)
        self.assertEqual(view.cost("normal")[0], 555)
        self.assertEqual(view.cost("high")[0], 520)
        self.assertAlmostEqual(view.cost("small15")[1], 1.728, places=2)      # MB/s
        self.assertAlmostEqual(view.cost("small30")[1], 3.456, places=2)
        self.assertEqual(view.DEFAULT_PRESET, "small15")


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeXbdm()
        self.addCleanup(self.fake.close)
        netiso_xbdm.XBDM_PORT = self.fake.port
        self.addCleanup(setattr, netiso_xbdm, "XBDM_PORT", 730)

    def test_start_writes_address_and_preset_then_the_flag_and_stop_only_the_flag(self):
        view.send_view("127.0.0.1", "start", "192.168.1.100", 4325, "small30")
        self.assertEqual(self.fake.files[view.INI_PATH], b"host=192.168.1.100\r\nport=4325\r\npreset=small30\r\n")
        self.assertEqual(self.fake.files[view.TOGGLE_PATH], b"start")
        self.fake.files.clear()
        view.send_view("127.0.0.1", "stop")
        self.assertEqual(list(self.fake.files), [view.TOGGLE_PATH])
        view.send_view("127.0.0.1", "start", "1.2.3.4", 4325, "no such preset")
        self.assertIn(b"preset=small15", self.fake.files[view.INI_PATH])
        with self.assertRaises(ValueError):
            view.send_view("127.0.0.1", "explode")

    def test_the_state_line_is_read(self):
        self.fake.files[view.STATE_PATH] = b"VIEW streaming 30 frames, 15 fps, small15\r\n"
        self.assertTrue(view.read_state("127.0.0.1").startswith("VIEW streaming"))


class SessionTests(unittest.TestCase):
    def test_frames_reach_the_sink_and_nothing_is_said_about_a_fault(self):
        events = []
        sink = view.LatestFrame()
        session = view.make_session("console", "192.168.1.100", sink, lambda k, t: events.append(k), lambda: "normal", port=0)
        self.addCleanup(session.stop)
        sock = socket.create_connection(("127.0.0.1", session.listener.port))   # the module connects, as it would after the ask
        self.addCleanup(sock.close)
        sock.sendall(stream_bytes(32, 18, 15, 20))
        end = time.time() + 5
        while sink.count < 20 and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(sink.count, 20)
        self.assertEqual(events, ["connected"])
        self.assertEqual(view.ViewSession.DOWN_REPORT_S, 8.0)


if __name__ == "__main__":
    unittest.main()
