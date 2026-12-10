import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_capture
import netiso_clip as clip
from test_capture import H, W, expected, frame

try:
    import PySide6.QtGui   # noqa: F401
except ImportError:
    PySide6 = None


def riff_chunks(data, start=12):
    """Top-level chunks of a RIFF file as {tag: payload}, lists keyed by their form type."""
    found, pos = {}, start
    while pos < len(data):
        tag, size = struct.unpack("<4sI", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + size]
        if tag == b"LIST":
            found[body[:4]] = body[4:]
        else:
            found[tag] = body
        pos += 8 + size + size % 2
    return found


class ClipTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "a.n360")

    def test_records_stop_at_the_zero_record_and_at_a_cut_frame(self):
        data = frame("2101010", True)
        clip.write_clip(self.path, W, H, W * 4, [(0, data), (100, data), (200, data)])
        os.truncate(self.path, os.path.getsize(self.path) - 5)   # recording stopped inside a frame
        with open(self.path, "rb") as f:
            header = clip.read_header(f)
            self.assertEqual((header["width"], header["fmt"], header["big_endian"]), (W, "2101010", True))
            self.assertEqual([s for s, _ in clip.records(f, header)], [0, 100])
        clip.write_clip(self.path, W, H, W * 4, [(0, data)], spare=64)
        with open(self.path, "rb") as f:
            self.assertEqual(len(list(clip.records(f, clip.read_header(f)))), 1)

    def test_frame_padded_to_32_rows_is_accepted(self):
        clip.write_clip(self.path, W, 50, W * 4, [(0, frame("8888", True))])   # 50 rows shown, 64 stored
        with open(self.path, "rb") as f:
            self.assertEqual(len(list(clip.records(f, clip.read_header(f)))), 1)

    def test_linear_clip_keeps_its_layout(self):
        data = frame("2101010", False, big=False)   # W x H linear, as the console writes a downsampled frame
        clip.write_clip(self.path, W, H, W * 4, [(0, data)], big_endian=False, linear=True)
        with open(self.path, "rb") as f:
            header = clip.read_header(f)
        self.assertEqual((header["layout"], header["big_endian"]), ("linear", False))
        rgb, fmt, layout, _ = netiso_capture.decode(data, W, H, W * 4, "2101010", header["layout"], 2, gamma=1.0)
        self.assertEqual((layout, rgb), ("linear", expected()))

    def test_bad_file_is_refused(self):
        with open(self.path, "wb") as f:
            f.write(b"x" * 40)
        with open(self.path, "rb") as f, self.assertRaises(clip.ClipError):
            clip.read_header(f)

    @unittest.skipIf(PySide6 is None, "PySide6 not installed")
    def test_convert_writes_a_valid_avi(self):
        data = frame("2101010", True)
        clip.write_clip(self.path, W, H, W * 4, [(i * 100, data) for i in range(4)], spare=100)
        avi, seen = os.path.join(self.dir.name, "a.avi"), []
        self.assertEqual(clip.convert(self.path, avi, step=2, progress=lambda d, t: seen.append((d, t))), 4)
        self.assertEqual(seen[-1], (4, 4))
        data = open(avi, "rb").read()
        self.assertEqual(data[:4] + data[8:12], b"RIFFAVI ")
        self.assertEqual(struct.unpack("<I", data[4:8])[0], len(data) - 8)
        top = riff_chunks(data)
        avih = struct.unpack("<14I", top[b"hdrl"][8:64])
        self.assertEqual((avih[0], avih[4], avih[8], avih[9]), (100000, 4, W // 2, H // 2))   # 10 fps, 4 frames
        movi, idx1 = top[b"movi"], top[b"idx1"]
        self.assertEqual(len(idx1), 4 * 16)
        first = idx1[8:16]
        offset, size = struct.unpack("<II", first)
        self.assertEqual(movi[offset + 4:offset + 6], b"\xff\xd8")   # JPEG start of image
        self.assertEqual(movi[offset + 4 + size - 2:offset + 4 + size], b"\xff\xd9")

    @unittest.skipIf(PySide6 is None, "PySide6 not installed")
    def test_a_rgb565_clip_from_the_console_keeps_its_colours(self):
        from PySide6.QtGui import QImage
        row = struct.pack(">H", 0xF800) * (W // 2) + struct.pack(">H", 0x001F) * (W // 2)   # left half red, right half blue
        clip.write_clip(self.path, W, H, W * 2, [(0, row * H), (100, row * H)], fmt="565", linear=True)
        avi = os.path.join(self.dir.name, "a.avi")
        self.assertEqual(clip.convert(self.path, avi, step=1, workers=1), 2)
        movi = riff_chunks(open(avi, "rb").read())[b"movi"]
        size = struct.unpack("<I", movi[4:8])[0]   # first chunk: "00dc", size, JPEG
        image = QImage.fromData(movi[8:8 + size], "JPEG")
        self.assertEqual((image.width(), image.height()), (W, H))
        red, blue = image.pixelColor(W // 4, H // 2), image.pixelColor(3 * W // 4, H // 2)
        self.assertGreater(red.red(), 200)
        self.assertLess(red.blue(), 60)
        self.assertGreater(blue.blue(), 200)
        self.assertLess(blue.red(), 60)

    @unittest.skipIf(PySide6 is None, "PySide6 not installed")
    def test_a_long_clip_is_read_in_batches_and_the_bar_ends_full(self):
        data = frame("8888", True)
        clip.write_clip(self.path, W, H, W * 4, [(i * 100, data) for i in range(7)], spare=(8 + len(data)) * 5)
        avi, seen = os.path.join(self.dir.name, "a.avi"), []
        old, clip.BATCH = clip.BATCH, 3
        try:
            self.assertEqual(clip.convert(self.path, avi, step=2, workers=1, progress=lambda d, t: seen.append((d, t))), 7)
        finally:
            clip.BATCH = old
        self.assertEqual(seen[-1], (7, 7))   # the allocated room after the last frame does not leave the bar short
        avih = struct.unpack("<14I", riff_chunks(open(avi, "rb").read())[b"hdrl"][8:64])
        self.assertEqual((avih[0], avih[4]), (100000, 7))


class FakeFtp:
    """Serves one clip, and its sound file when given: just what pull_clips calls."""

    def __init__(self, clip_bytes, sound_bytes=None):
        self.files = {"clip_001.n360": clip_bytes}
        if sound_bytes is not None:
            self.files["clip_001.n360a"] = sound_bytes

    def cwd(self, path):
        pass

    def retrlines(self, command, callback):
        for name, data in self.files.items():
            callback("-rw-r--r--   1 xbox xbox %d Nov  1 12:00 %s" % (len(data), name))
        callback("-rw-r--r--   1 xbox xbox 10 Nov  1 12:00 notes.txt")

    def retrbinary(self, command, callback, blocksize=0):
        callback(self.files[command.split(" ", 1)[1]])


def sound_file(numbers, start_ms=40, left=0.5, right=-0.25):
    """A clip sound file as the console writes it: the live stream's header (flags = start offset), then planar frames."""
    import netiso_audio as audio
    head = audio.HEADER.pack(audio.MAGIC, audio.RATE, audio.CHANNELS, start_ms, audio.FRAME_BYTES, audio.SAMPLES)
    floats = [left] * audio.SAMPLES + [right] * audio.SAMPLES + [0.0] * (audio.SAMPLES * (audio.CHANNELS - 2))
    body = audio.FLOATS.pack(*floats)
    return head + b"".join(struct.pack(">I", n) + body for n in numbers)


class SoundTests(unittest.TestCase):
    def test_sound_keeps_its_place_when_the_console_dropped_a_frame(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.n360a")
            with open(path, "wb") as f:
                f.write(sound_file([7, 8, 10]) + b"cut")   # frame 9 was dropped; the file ends inside a frame
            rate, start, pcm = clip.read_audio(path)
            self.assertEqual((rate, start, len(pcm)), (48000, 40, 4 * 256 * 4))
            samples = struct.unpack("<%dh" % (len(pcm) // 2), pcm)
            self.assertEqual(samples[:2], (16383, -8191))                      # left 0.5, right -0.25
            self.assertEqual(set(samples[2 * 2 * 256:3 * 2 * 256]), {0})       # silence where frame 9 was
            self.assertEqual(samples[3 * 2 * 256:3 * 2 * 256 + 2], (16383, -8191))
            with open(path, "wb") as f:
                f.write(b"x" * 100)
            with self.assertRaises(clip.ClipError):
                clip.read_audio(path)


@unittest.skipIf(PySide6 is None, "PySide6 not installed")
class PullTests(unittest.TestCase):
    def clip_bytes(self, folder):
        source = os.path.join(folder, "src.n360")
        data = frame("2101010", True)
        clip.write_clip(source, W, H, W * 4, [(i * 100, data) for i in range(4)], spare=32)
        with open(source, "rb") as f:
            return f.read()

    def test_pull_converts_new_clips_once(self):
        with tempfile.TemporaryDirectory() as folder:
            ftp = FakeFtp(self.clip_bytes(folder))
            out = os.path.join(folder, "out")
            made = clip.pull_clips(ftp, "/Hdd1/NetISO/Clips", out, step=2, log=lambda _t: None, ffmpeg="")
            self.assertEqual([os.path.basename(m) for m in made], ["clip_001.avi"])
            self.assertEqual(sorted(os.listdir(out)), ["clip_001.avi", clip.LEDGER])   # the downloaded copy is gone
            self.assertEqual(clip.pull_clips(ftp, "/Hdd1/NetISO/Clips", out, log=lambda _t: None, ffmpeg=""), [])

    def test_without_ffmpeg_the_sound_stays_as_a_wav(self):
        import wave
        with tempfile.TemporaryDirectory() as folder:
            ftp = FakeFtp(self.clip_bytes(folder), sound_file(range(20)))
            out = os.path.join(folder, "out")
            made = clip.pull_clips(ftp, "/Hdd1/NetISO/Clips", out, step=2, log=lambda _t: None, ffmpeg="")
            self.assertEqual(sorted(os.listdir(out)), ["clip_001.avi", "clip_001.wav", clip.LEDGER])
            self.assertEqual(made, [os.path.join(out, "clip_001.avi")])
            with wave.open(os.path.join(out, "clip_001.wav"), "rb") as w:
                self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (2, 48000, 20 * 256))

    def test_a_bad_sound_file_never_costs_the_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            ftp = FakeFtp(self.clip_bytes(folder), b"not a sound file")
            out, lines = os.path.join(folder, "out"), []
            clip.pull_clips(ftp, "/Hdd1/NetISO/Clips", out, step=2, log=lines.append, ffmpeg="")
            self.assertEqual(sorted(os.listdir(out)), ["clip_001.avi", clip.LEDGER])
            self.assertTrue(any("sound not used" in line for line in lines))

    @unittest.skipIf(clip.find_ffmpeg() is None, "ffmpeg not installed")
    def test_with_ffmpeg_the_clip_becomes_an_mp4_with_sound(self):
        with tempfile.TemporaryDirectory() as folder:
            ftp = FakeFtp(self.clip_bytes(folder), sound_file(range(80)))
            out = os.path.join(folder, "out")
            made = clip.pull_clips(ftp, "/Hdd1/NetISO/Clips", out, step=2, log=lambda _t: None)
            self.assertEqual(sorted(os.listdir(out)), ["clip_001.mp4", clip.LEDGER])   # the AVI, the WAV and the downloads are gone
            self.assertEqual(clip.converted(out), {"clip_001.n360": len(ftp.files["clip_001.n360"])})
            self.assertEqual(made, [os.path.join(out, "clip_001.mp4")])
            with open(made[0], "rb") as f:
                data = f.read()
            self.assertIn(b"avc1", data)   # H.264 picture
            self.assertIn(b"mp4a", data)   # AAC sound
            self.assertEqual(clip.pull_clips(ftp, "/Hdd1/NetISO/Clips", out, log=lambda _t: None), [])

    def test_settings_text_names_the_quality_and_the_limit(self):
        text = clip.settings_text("high", False)
        self.assertIn("quality=high", text)
        self.assertIn("audio=0", text)
        self.assertIn("max_seconds=60", text)
        self.assertIn("audio=1", clip.settings_text("high", True))
        self.assertIn("drive=hdd", text)

    def test_long_clips_to_usb_and_out_of_range_values(self):
        text = clip.settings_text("light", False, 1800, "usb")
        self.assertIn("max_seconds=1800", text)
        self.assertIn("drive=usb", text)
        self.assertIn("max_seconds=3600", clip.settings_text("light", False, 99999))   # the module's own ceiling
        self.assertIn("drive=hdd", clip.settings_text("light", False, 60, "Usb0:"))     # never a path from the settings file


if __name__ == "__main__":
    unittest.main()
