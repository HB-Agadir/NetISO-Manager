import math
import os
import socket
import struct
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_audio as audio
import netiso_xbdm
from test_xbdm import FakeXbdm


def tone_frames(count, layout="planar", hz=440.0, level=0.5, first_seq=0):
    """What the console module sends: header, then (sequence, 6144 bytes) per frame; 256 samples, 6 float channels."""
    frames = []
    for n in range(count):
        samples = [level * math.sin(2 * math.pi * hz * (n * audio.SAMPLES + i) / audio.RATE) for i in range(audio.SAMPLES)]
        silent = [0.0] * audio.SAMPLES
        if layout == "planar":
            channels = [samples, samples, silent, silent, silent, silent]
            flat = [v for channel in channels for v in channel]
        else:
            flat = []
            for i in range(audio.SAMPLES):
                flat += [samples[i], samples[i], 0.0, 0.0, 0.0, 0.0]
        frames.append(struct.pack(">I", first_seq + n) + struct.pack(">%df" % len(flat), *flat))
    return frames


HEADER = struct.pack(">8sIHHII", b"N360AUD1", 48000, 6, 0, audio.FRAME_BYTES, audio.SAMPLES)


def zero_crossings_per_second(pcm):
    left = struct.unpack("<%dh" % (len(pcm) // 2), pcm)[0::2]
    crossings = sum(1 for a, b in zip(left, left[1:]) if (a < 0) != (b < 0))
    return crossings * audio.RATE / len(left) / 2


class ConversionTests(unittest.TestCase):
    def test_layout_is_detected_for_both_readings(self):
        for layout in ("planar", "interleaved"):
            with self.subTest(layout=layout):
                frames = [f[4:] for f in tone_frames(20, layout)]
                self.assertEqual(audio.detect_layout(frames), layout)

    def test_pcm_is_clamped_scaled_and_little_endian(self):
        pcm = audio.pcm16([1.0, -1.0, 2.0, 0.0], [0.5, 0.0, -2.0, 0.0])
        self.assertEqual(struct.unpack("<8h", pcm), (32767, 16383, -32767, 0, 32767, -32768, 0, 0))
        half = audio.pcm16([1.0], [1.0], volume=0.5)
        self.assertEqual(struct.unpack("<2h", half), (16383, 16383))
        scaled = audio.pcm16([16384.0], [0.0], scale=1 / 32768)
        self.assertEqual(struct.unpack("<2h", scaled)[0], 16383)

    def test_input_scale_guess(self):
        small = [f[4:] for f in tone_frames(2, level=0.5)]
        big = [f[4:] for f in tone_frames(2, level=20000.0)]
        self.assertEqual(audio.input_scale(small), 1.0)
        self.assertEqual(audio.input_scale(big), 1 / 32768.0)


class StreamTests(unittest.TestCase):
    def run_stream(self, payload, sink=None):
        a, b = socket.socketpair()
        sink = sink or audio.ListSink()
        stream = audio.Stream(b, sink)
        done = []

        def reader():
            try:
                stream.run()
            except audio.AudioError as error:
                done.append(str(error))
        thread = threading.Thread(target=reader)
        thread.start()
        a.sendall(payload)
        a.close()
        thread.join(5)
        b.close()
        return stream, sink, done

    def test_a_tone_comes_out_at_the_same_pitch(self):
        frames = tone_frames(60)
        stream, sink, done = self.run_stream(HEADER + b"".join(frames))
        pcm = b"".join(sink.chunks)
        self.assertEqual(len(pcm), 60 * audio.SAMPLES * 4)
        self.assertEqual((stream.frames, stream.missed, stream.layout), (60, 0, "planar"))
        self.assertAlmostEqual(zero_crossings_per_second(pcm), 440, delta=15)
        self.assertEqual(done, ["console closed the connection"])

    def test_a_quiet_start_does_not_decide_the_layout_or_the_scale(self):
        silent = tone_frames(40, "interleaved", level=0.0)
        loud = tone_frames(60, "interleaved", level=8000.0, first_seq=40)   # floats holding 16-bit sample values
        stream, sink, _ = self.run_stream(HEADER + b"".join(silent + loud))
        self.assertEqual(stream.layout, "interleaved")
        pcm = b"".join(sink.chunks)[40 * audio.SAMPLES * 4:]
        peak = max(map(abs, struct.unpack("<%dh" % (len(pcm) // 2), pcm)))
        self.assertLess(peak, 32767)   # scaled, not clipped into noise
        self.assertAlmostEqual(zero_crossings_per_second(pcm), 440, delta=15)

    def test_missing_frames_are_counted(self):
        frames = tone_frames(30)
        del frames[10:13]
        stream, _, _ = self.run_stream(HEADER + b"".join(frames))
        self.assertEqual(stream.missed, 3)

    def test_bad_header_is_refused(self):
        _, _, done = self.run_stream(b"GET / HTTP/1.1\r\n" + b"x" * 40)
        self.assertTrue(done and "not a live audio stream" in done[0])

    def test_a_full_player_counts_drops(self):
        class Full:
            def write(self, pcm):
                return False

            def close(self):
                pass
        stream, _, _ = self.run_stream(HEADER + b"".join(tone_frames(25)), Full())
        self.assertEqual(stream.dropped, 25)


class ListenerTests(unittest.TestCase):
    def test_console_connects_streams_and_leaves(self):
        events, sinks = [], []

        def factory():
            sinks.append(audio.ListSink())
            return sinks[-1]
        listener = audio.Listener(factory, on_event=lambda kind, text: events.append(kind), port=0)
        self.addCleanup(listener.close)
        with socket.create_connection(("127.0.0.1", listener.port)) as console:
            console.sendall(HEADER + b"".join(tone_frames(30)))
        deadline = time.time() + 5
        while "ended" not in events and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(events, ["connected", "ended"])
        self.assertEqual(len(b"".join(sinks[0].chunks)), 30 * audio.SAMPLES * 4)


    def test_a_new_output_takes_over_the_stream_playing_now(self):
        events, sinks = [], []

        class Sink(audio.ListSink):
            closed = 0

            def close(self):
                self.closed += 1

        def factory():
            sinks.append(Sink())
            return sinks[-1]
        listener = audio.Listener(factory, on_event=lambda kind, text: events.append(kind), port=0)
        self.addCleanup(listener.close)
        self.assertFalse(listener.replace_sink())   # nothing playing yet
        frames = tone_frames(60)
        with socket.create_connection(("127.0.0.1", listener.port)) as console:
            console.sendall(HEADER + b"".join(frames[:30]))
            deadline = time.time() + 5
            while not (listener.stream and listener.stream.frames >= 30) and time.time() < deadline:
                time.sleep(0.02)
            self.assertTrue(listener.replace_sink())
            console.sendall(b"".join(frames[30:]))
        deadline = time.time() + 5
        while "ended" not in events and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(len(sinks), 2)
        self.assertEqual([s.closed for s in sinks], [1, 1])   # each closed once, the replaced one at once
        self.assertEqual(len(b"".join(sinks[1].chunks)), 30 * audio.SAMPLES * 4)

class ConsoleControlTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeXbdm()
        self.addCleanup(self.fake.close)
        netiso_xbdm.XBDM_PORT = self.fake.port
        self.addCleanup(setattr, netiso_xbdm, "XBDM_PORT", 730)

    def test_start_writes_the_pc_address_then_the_flag(self):
        audio.send_audio("127.0.0.1", "start", "192.168.1.100")
        self.assertEqual(self.fake.files[audio.INI_PATH], b"host=192.168.1.100\r\nport=4324\r\n")
        self.assertEqual(self.fake.files[audio.TOGGLE_PATH], b"start")

    def test_stop_writes_only_the_flag_and_state_is_read(self):
        audio.send_audio("127.0.0.1", "stop")
        self.assertEqual(list(self.fake.files), [audio.TOGGLE_PATH])
        self.fake.files[audio.STATE_PATH] = b"AUDIO streaming 120 frames, 0 dropped, 0 capture errors\r\n"
        self.assertTrue(audio.read_state("127.0.0.1").startswith("AUDIO streaming"))
        with self.assertRaises(ValueError):
            audio.send_audio("127.0.0.1", "explode")


class WinmmTests(unittest.TestCase):
    def test_default_output_opens_plays_and_closes(self):
        try:
            sink = audio.WinmmSink()
        except (audio.AudioError, OSError, AttributeError):
            self.skipTest("no audio output on this machine")
        pcm = audio.pcm16(*audio.stereo(tone_frames(1, level=0.0)[0][4:], "planar"))   # silence: the test must not make noise
        for _ in range(12):
            sink.write(pcm * 4)
        sink.close()


if __name__ == "__main__":
    unittest.main()


class SessionTests(unittest.TestCase):
    """The Manager keeps the stream alive by itself: a fake console connects when asked, leaves, stalls."""

    def setUp(self):
        self.events, self.sent, self.sinks = [], [], []
        self.session = None
        self.addCleanup(self.close)
        self.consoles = []

    def close(self):
        for c in self.consoles:
            try:
                c.close()
            except OSError:
                pass
        if self.session:
            self.session.stop()

    def make(self, answer=None, state=lambda host: "AUDIO off", **timing):
        audio.Session.RETRY_S = timing.get("retry", 0.1)
        audio.Session.DOWN_REPORT_S = timing.get("down", 0.6)
        audio.Session.STALL_S = timing.get("stall", 0.5)
        self.addCleanup(lambda: (setattr(audio.Session, "RETRY_S", 3.0), setattr(audio.Session, "DOWN_REPORT_S", 10.0),
                                 setattr(audio.Session, "STALL_S", 3.0)))

        def send(host, action, pc_ip=None, port=audio.PORT):
            self.sent.append(action)
            if answer:
                answer(action, port)

        def sink():
            self.sinks.append(audio.ListSink())
            return self.sinks[-1]
        self.session = audio.Session("console", "192.168.1.100", sink, on_event=lambda k, t: self.events.append(k), port=0,
                                     send=send, state=state, off=lambda host: False)
        self.port = self.session.listener.port
        return self.session

    def console_streams(self, frames=40, hold=0.0):
        sock = socket.create_connection(("127.0.0.1", self.port))
        self.consoles.append(sock)
        sock.sendall(HEADER + b"".join(tone_frames(frames)))
        if hold:
            time.sleep(hold)
        return sock

    def wait(self, condition, seconds=5):
        end = time.time() + seconds
        while not condition() and time.time() < end:
            time.sleep(0.02)
        self.assertTrue(condition())

    def test_it_asks_the_console_again_and_again_until_it_connects_and_stays_quiet(self):
        state = {"n": 0}

        def answer(action, port):
            state["n"] += 1
            if state["n"] == 3:   # the module answers on the third ask
                threading.Thread(target=self.console_streams, args=(30, 5)).start()
        self.make(answer, down=3.0)
        self.wait(lambda: self.events == ["connected"])
        self.assertGreaterEqual(self.sent.count("start"), 3)
        time.sleep(0.8)
        self.assertEqual(self.events, ["connected"])     # no "down", nothing else said

    def test_a_console_that_leaves_and_returns_reconnects_silently(self):
        def answer(action, port):
            session = self.session
            if action == "start" and session is not None and not session.connected:
                threading.Thread(target=self.console_streams, args=(20, 0.2)).start()
        self.make(answer, down=5.0)
        self.wait(lambda: len(self.sinks) >= 1)
        for c in list(self.consoles):
            c.close()
        self.wait(lambda: len(self.sinks) >= 2)          # a second connection, made by the session's own "start"
        self.assertEqual([e for e in self.events if e != "connected"], [])

    def test_a_failure_longer_than_ten_seconds_is_reported_once_and_the_recovery_too(self):
        def failing(action, port):
            raise netiso_xbdm.XbdmError("connection refused")
        self.make(failing, state=lambda host: "AUDIO error: register returned 8000ffff", down=0.5)
        self.wait(lambda: "down" in self.events)
        time.sleep(0.5)
        self.assertEqual(self.events.count("down"), 1)
        self.console_streams(20, 0.2)
        self.wait(lambda: "recovered" in self.events)
        self.assertEqual(self.events, ["down", "recovered"])

    def test_the_down_message_carries_the_modules_own_error(self):
        messages = []
        audio.Session.DOWN_REPORT_S = 0.3
        self.addCleanup(setattr, audio.Session, "DOWN_REPORT_S", 10.0)
        session = audio.Session("console", "1.2.3.4", audio.ListSink, on_event=lambda k, t: messages.append((k, t)), port=0,
                                send=lambda *a, **k: None, state=lambda host: "AUDIO error: register returned 8007000e",
                                off=lambda host: False)
        self.addCleanup(session.stop)
        end = time.time() + 5
        while not messages and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(messages, [("down", "AUDIO error: register returned 8007000e")])

    def test_the_down_message_names_rec_off_when_the_module_is_switched_off(self):
        # 2026-11-21: rec_off.txt kept the module from loading; every start was ignored and the message said "no answer".
        messages = []
        audio.Session.DOWN_REPORT_S = 0.3
        self.addCleanup(setattr, audio.Session, "DOWN_REPORT_S", 10.0)
        session = audio.Session("console", "1.2.3.4", audio.ListSink, on_event=lambda k, t: messages.append((k, t)), port=0,
                                send=lambda *a, **k: None, state=lambda host: "AUDIO stopped (game left) after 10 frames, 0 dropped",
                                off=lambda host: True)
        self.addCleanup(session.stop)
        end = time.time() + 5
        while not messages and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0][0], "down")
        self.assertIn("rec_off.txt", messages[0][1])

    def test_a_stream_that_goes_silent_is_restarted_with_stop_then_start(self):
        self.make(lambda action, port: None, stall=0.4, retry=5.0)
        sock = socket.create_connection(("127.0.0.1", self.port))     # the console connects by itself, then stops sending
        self.consoles.append(sock)
        sock.sendall(HEADER + b"".join(tone_frames(30)))
        self.wait(lambda: self.session.connected)
        self.wait(lambda: "stop" in self.sent)
        self.assertEqual(self.sent[self.sent.index("stop"):self.sent.index("stop") + 2], ["stop", "start"])

    def test_mute_keeps_the_stream_open_and_sends_silence(self):
        muted = {"on": False}
        pcm = []
        a, b = socket.socketpair()
        stream = audio.Stream(b, type("Sink", (), {"write": lambda self, p: pcm.append(p) or True, "close": lambda self: None})(),
                              lambda: 0.0 if muted["on"] else 1.0)
        thread = threading.Thread(target=lambda: self._swallow(stream))
        thread.start()
        a.sendall(HEADER + b"".join(tone_frames(25)))
        end = time.time() + 5
        while len(pcm) < 25 and time.time() < end:    # the sound has really been played before the mute
            time.sleep(0.01)
        muted["on"] = True
        a.sendall(b"".join(tone_frames(10, first_seq=25)))
        a.close()
        thread.join(5)
        b.close()
        self.assertEqual(stream.frames, 35)
        self.assertTrue(any(p != bytes(len(p)) for p in pcm[:25]))        # sound before the mute
        self.assertTrue(all(p == bytes(len(p)) for p in pcm[-5:]))        # silence after it, same number of frames

    @staticmethod
    def _swallow(stream):
        try:
            stream.run()
        except audio.AudioError:
            pass

    def test_stop_asks_the_console_to_stop_and_frees_the_port(self):
        self.make(lambda action, port: None, retry=5.0)
        port = self.port
        self.session.stop()
        self.session = None
        self.assertEqual(self.sent[-1], "stop")
        with socket.socket() as probe:
            probe.bind(("0.0.0.0", port))       # the port is free again
