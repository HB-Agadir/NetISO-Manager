import gzip
import hashlib
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_capture as cap
import netiso_xbdm
from test_xbdm import FakeXbdm

W, H = 64, 64
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def colour(x, y):
    return (x * 4, y * 4, (x + y) * 2)   # smooth, 8-bit each


def to_memory(value, endian):
    """The 4 memory bytes that the given endian swap mode turns back into `value` (inverse of netiso_capture._words)."""
    v3, v2, v1, v0 = value.to_bytes(4, "big")
    return {0: bytes((v3, v2, v1, v0)), 2: bytes((v0, v1, v2, v3)), 1: bytes((v2, v3, v0, v1)), 3: bytes((v1, v0, v3, v2))}[endian]


def frame_words(fmt, tiled, endian):
    words = [0] * (_aligned() * _aligned_h())
    for y in range(H):
        for x in range(W):
            r, g, b = colour(x, y)
            if fmt == "8888":
                word = 0xFF000000 | r << 16 | g << 8 | b
            else:   # A2 R10 G10 B10, alpha 3
                n = (x * 7 + y * 3) & 3   # real 10-bit data has noise in its low bits
                word = 3 << 30 | (r << 2 | n) << 20 | (g << 2 | n) << 10 | (b << 2 | n)
            words[cap.tiled_offset32(x, y, _aligned()) if tiled else y * W + x] = word
    return b"".join(to_memory(w, endian) for w in words)


def frame(fmt, tiled, big=True):
    """Compatibility helper of the clip tests: big-endian words (mode 0) or the GPU's swap (mode 2)."""
    return frame_words(fmt, tiled, 0 if big else 2)


def _aligned():
    return cap._align(W)


def _aligned_h():
    return cap._align(H)


def expected():
    return b"".join(bytes(colour(x, y)) for y in range(H) for x in range(W))


def fetch_constant(texture_format, endian, tiled=True, base=0x18280, width=1280, height=720):
    """A texture fetch constant as xenos.h lays it out: dword_0 pitch (32-texel units) and bit 31 tiled; dword_1 format,
    endianness, base address >> 12; dword_2 width - 1 and height - 1."""
    d0 = (1 << 31 if tiled else 0) | (width // 32) << 22
    return [d0, texture_format | endian << 6 | 1 << 8 | base << 12, (width - 1) | (height - 1) << 13, 0, 0, 0]


def header_for(endian=2, base=0x18280, width=1280, height=720):
    return {"pitch": width * 4, "width": width, "height": height, "format": 6 | endian << 6 | 1 << 8 | base << 12,
            "framebuffersize": width * 768 * 4}


def info_for(texture_format, endian=2, tiled=True, base=0x18280, width=1280, height=720):
    return {"fetch": fetch_constant(texture_format, endian, tiled, base, width, height)}


def strip(name):
    with open(os.path.join(FIXTURES, name + ".strip.bin"), "rb") as f:
        return gzip.decompress(f.read())


class DecoderTests(unittest.TestCase):
    def test_every_decoder_layout_and_endian_mode_gives_the_same_picture(self):
        for fmt in ("8888", "2101010"):
            for tiled in (True, False):
                for endian in (0, 1, 2, 3):
                    with self.subTest(fmt=fmt, tiled=tiled, endian=endian):
                        rgb, used, layout, e = cap.decode(frame_words(fmt, tiled, endian), W, H, W * 4, fmt,
                                                          "tiled" if tiled else "linear", endian, gamma=1.0)
                        self.assertEqual((used, layout, e), (fmt, "tiled" if tiled else "linear", endian))
                        self.assertEqual(rgb, expected())

    def test_nothing_is_detected_inside_decode(self):
        with self.assertRaises(cap.CaptureError):
            cap.decode(frame("8888", True), W, H, W * 4, "auto", "tiled", 0)
        with self.assertRaises(cap.CaptureError):
            cap.decode(frame("8888", True), W, H, W * 4, "8888", "tiled", 7)

    def test_swap_rb_swaps_channels(self):
        rgb, *_ = cap.decode(frame("8888", True), W, H, W * 4, "8888", "tiled", 0, swap_rb=True)
        self.assertEqual(rgb[:3], bytes(reversed(bytes(colour(0, 0)))))

    def test_manual_choice_is_taken_as_given(self):
        rgb, used, _, _ = cap.decode(frame("2101010", True), W, H, W * 4, "8888", "tiled", 0)
        self.assertEqual(used, "8888")
        self.assertNotEqual(rgb, expected())

    def test_four_neighbouring_pixels_are_one_aligned_16_byte_group(self):
        """The console's 128-bit load takes the group at x & ~3 and picks the lane x & 3: same pixel as a 32-bit load."""
        for y in range(0, 720):
            for x in range(0, 1280):
                group = cap.tiled_offset32(x & ~3, y, 1280)
                self.assertEqual(group % 4, 0)
                self.assertEqual(group + (x & 3), cap.tiled_offset32(x, y, 1280))
                self.assertLessEqual(group + 4, 1280 * 736)

    def test_wide_read_gives_the_same_pixels_as_point_reads(self):
        """Python port of the console's ReadWide (steps 2 and 3) against direct tiled reads, on a frame of distinct dwords."""
        width, height = 1280, 720
        words = list(range(1280 * 736))
        for step in (2, 3):
            ow, oh = width // step, height // step
            wide, direct = [], []
            for oy in range(oh):
                y, last, group = oy * step, None, None
                for ox in range(ow):
                    x = ox * step
                    if x >> 2 != last:
                        index = cap.tiled_offset32(x & ~3, y, 1280)
                        group = words[index:index + 4]
                        last = x >> 2
                    wide.append(group[x & 3])
                    direct.append(words[cap.tiled_offset32(x, y, 1280)])
            self.assertEqual(wide, direct)

    def test_png_is_valid(self):
        png = cap.png_bytes(expected(), W, H)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        idat = png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8]
        self.assertEqual(len(zlib.decompress(idat)), H * (W * 3 + 1))


class ReportTests(unittest.TestCase):
    def test_the_table_is_the_one_of_xenos_h(self):
        self.assertEqual(cap.TEXTURE_DECODERS, {6: "8888", 50: "8888", 7: "2101010", 54: "2101010"})

    def test_frame_info_is_parsed(self):
        text = "fetch=80000000 00000186 00000000 00000000 00000000 00000000 format=00000036 width=1280 height=720 front=ff7a7000\r\n"
        info = cap.parse_frame_info(text)
        self.assertEqual(info["fetch"], [0x80000000, 0x186, 0, 0, 0, 0])
        self.assertEqual((info["format"], info["width"], info["height"], info["front"]), (0x36, 1280, 720, 0xFF7A7000))
        with self.assertRaises(cap.NoReport):
            cap.parse_frame_info("garbage")

    def test_surface_bits_follow_xenos_h(self):
        surface = cap.surface_from_fetch(fetch_constant(54, 2, True, 0x18280))
        self.assertEqual(surface, {"format": 54, "endian": 2, "tiled": True, "base": 0x18280, "pitch": 1280,
                                   "width": 1280, "height": 720})

    def test_the_real_aurora_report_of_5_nov_is_read_as_xenos_h_says(self):
        """frame_info.txt read from HB's console on Aurora (title 0): the base is the game's, not xbdm's, the endian says none."""
        info = cap.parse_frame_info("fetch=8a000002 fe6a0006 0059e4ff 00001414 00000000 00000200 format=00000006 width=1280 height=720 front=fe6a0000")
        surface = cap.surface_from_fetch(info["fetch"])
        self.assertEqual((surface["format"], surface["endian"], surface["tiled"], surface["base"]), (6, 0, True, 0xFE6A0))
        self.assertEqual((surface["width"], surface["height"], surface["pitch"]), (1280, 720, 1280))
        plan = cap.resolve(header_for(), info)   # xbdm's header: base 0x18280, endian 8in32: not the same surface, still accepted
        self.assertEqual((plan.decoder, plan.layout, plan.endian), ("8888", "tiled", 2))

    def test_aurora_and_metro_get_their_own_decoder_from_the_same_header(self):
        header = header_for()
        self.assertEqual(header["format"], 0x18280186)   # what xbdm said for both games
        aurora = cap.resolve(header, info_for(6))
        metro = cap.resolve(header, info_for(54))
        self.assertEqual((aurora.decoder, aurora.layout, aurora.endian), ("8888", "tiled", 2))
        self.assertEqual((metro.decoder, metro.layout, metro.endian), ("2101010", "tiled", 2))
        self.assertEqual(cap.resolve(header, info_for(7)).decoder, "2101010")
        self.assertEqual(cap.resolve(header, info_for(50)).decoder, "8888")

    def test_no_report_means_no_picture(self):
        with self.assertRaises(cap.NoReport) as raised:
            cap.resolve(header_for(), None)
        self.assertIn("capture module", str(raised.exception))

    def test_unknown_format_is_named_and_refused(self):
        with self.assertRaises(cap.UnsupportedFormat) as raised:
            cap.resolve(header_for(), info_for(18))
        self.assertIn("k_DXT1", str(raised.exception))
        with self.assertRaises(cap.UnsupportedFormat):
            cap.resolve(header_for(), info_for(33))

    def test_the_address_is_not_compared_but_the_resolution_is(self):
        self.assertEqual(cap.resolve(header_for(), info_for(54, base=0x19000)).decoder, "2101010")
        with self.assertRaises(cap.CaptureError) as raised:
            cap.resolve(header_for(), info_for(54, width=1920, height=1080))
        self.assertIn("1920x1080", str(raised.exception))

    def test_under_aurora_its_known_format_wins_over_a_stale_report(self):
        self.assertTrue(cap.is_aurora(r"\Device\Harddisk0\Partition1\App\Aurora 0.7b.2\Aurora.xex"))
        self.assertFalse(cap.is_aurora(r"\Device\Cdrom0\default.xex"))
        stale = "fetch=85000002 00000006 003be27f 00001248 00000000 00000200 format=00000006 width=640 height=480 front=e1c18000"
        with self.assertRaises(cap.CaptureError) as raised:   # the real 28 Nov report, read while Aurora ran
            cap.resolve(header_for(), cap.parse_frame_info(stale))
        self.assertIn("earlier game", str(raised.exception))
        plan = cap.resolve(header_for(), cap.parse_frame_info(cap.AURORA_REPORT))
        self.assertEqual((plan.decoder, plan.layout), ("8888", "tiled"))

    def test_ten_bit_channels_keep_their_bits_in_a_16_bit_png(self):
        raw = struct.pack(">I", (1023 << 20) | (512 << 10) | 1)   # one linear pixel, endian none
        deep, *_ = cap.decode(raw, 1, 1, 4, "2101010", "linear", 0, gamma=1.0, depth=16)
        self.assertEqual(deep, struct.pack(">HHH", 65535, round(65535 * 512 / 1023), round(65535 / 1023)))
        flat, *_ = cap.decode(struct.pack(">I", 0x00FF8001), 1, 1, 4, "8888", "linear", 0, depth=16)
        self.assertEqual(flat, struct.pack(">HHH", 65535, 0x8080, 0x0101))
        png = cap.png_bytes(deep, 1, 1, 16)
        self.assertEqual(png[24], 16)                              # IHDR bit depth

    def test_manual_choice_needs_no_report_and_says_so(self):
        plan = cap.resolve(header_for(), None, "2101010")
        self.assertEqual((plan.decoder, plan.layout, plan.endian), ("2101010", "tiled", 2))
        self.assertTrue(plan.notes)

    def test_endian_comes_from_xbdm_and_layout_from_the_report(self):
        plan = cap.resolve(header_for(endian=2), info_for(6, endian=0, tiled=False))
        self.assertEqual((plan.layout, plan.endian), ("linear", 2))


class CaptureEndToEndTests(unittest.TestCase):
    """capture() against a fake xbdm that answers `screenshot` and `getfile` (64x64 frame instead of 1280x720)."""

    def setUp(self):
        self.fake = FakeXbdm()
        self.addCleanup(self.fake.close)
        netiso_xbdm.XBDM_PORT = self.fake.port
        cap.XBDM_PORT = self.fake.port
        self.addCleanup(setattr, netiso_xbdm, "XBDM_PORT", 730)
        self.addCleanup(setattr, cap, "XBDM_PORT", 730)
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.png = os.path.join(self.dir.name, "shot.png")

    def serve(self, fmt, endian, info_text=None):
        raw = frame_words(fmt, True, endian)
        header = dict(header_for(endian=endian, width=W, height=H), framebuffersize=len(raw))
        header_line = " ".join("%s=%d" % (k, v) for k, v in header.items())
        self.fake.screenshot = (header_line, raw)
        if info_text is not None:
            self.fake.files[cap.FRAME_INFO_PATH] = info_text.encode("ascii")

    def info(self, texture_format, endian=2):
        words = " ".join("%08x" % w for w in fetch_constant(texture_format, endian, width=W, height=H))
        return "fetch=%s format=%08x width=%d height=%d front=ff7a7000\r\n" % (words, texture_format, W, H)

    def test_each_reported_format_gives_the_right_picture(self):
        for texture_format, fmt in ((6, "8888"), (7, "2101010"), (50, "8888"), (54, "2101010")):
            with self.subTest(texture_format=texture_format):
                self.serve(fmt, 2, self.info(texture_format))
                result = cap.capture("127.0.0.1", self.png)
                self.assertEqual((result.decoder, result.layout, result.endian), (fmt, "tiled", 2))
                with open(self.png, "rb") as f:
                    png = f.read()
                self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                self.assertTrue(os.path.exists(self.png[:-4] + ".raw"))

    def test_no_report_keeps_the_raw_and_makes_no_picture(self):
        self.serve("2101010", 2)   # no frame_info.txt on the console
        with self.assertRaises(cap.NoReport):
            cap.capture("127.0.0.1", self.png)
        self.assertTrue(os.path.exists(self.png[:-4] + ".raw"))
        self.assertFalse(os.path.exists(self.png))

    def test_unknown_format_keeps_the_raw_and_makes_no_picture(self):
        self.serve("2101010", 2, self.info(18))
        with self.assertRaises(cap.UnsupportedFormat):
            cap.capture("127.0.0.1", self.png)
        self.assertTrue(os.path.exists(self.png[:-4] + ".raw"))
        self.assertFalse(os.path.exists(self.png))

    def test_manual_choice_works_without_a_report(self):
        self.serve("8888", 2)
        result = cap.capture("127.0.0.1", self.png, "8888")
        self.assertEqual(result.decoder, "8888")
        self.assertTrue(any("by hand" in w for w in result.warnings))
        self.assertTrue(os.path.exists(self.png))


# Decoded fixtures (the strips are tile row 10 of the three raws HB kept on 5 Nov 2026: Aurora, Metro title screen, Metro level);
# the hashes are of the decode checked by eye on the full frames.
REAL = {"aurora_8888": (6, "8888"), "metro_title_2101010": (54, "2101010"), "metro_level_2101010": (54, "2101010")}


class RealCaptureTests(unittest.TestCase):
    def decode_strip(self, name):
        texture_format, decoder = REAL[name]
        raw = strip(name)
        plan = cap.resolve(header_for(), info_for(texture_format))
        self.assertEqual(plan.decoder, decoder)
        rgb, *_ = cap.decode(raw, 1280, 32, 5120, plan.decoder, plan.layout, plan.endian)
        return raw, plan, rgb

    def test_each_real_strip_decodes_without_a_warning(self):
        for name in REAL:
            with self.subTest(name=name):
                raw, plan, _ = self.decode_strip(name)
                self.assertIsNone(cap.smoothness_warning(raw, 1280, 32, 5120, plan.decoder, plan.layout, plan.endian))

    def test_a_wrong_report_is_caught_by_the_check(self):
        for name, (_, decoder) in REAL.items():
            with self.subTest(name=name):
                raw = strip(name)
                wrong = "2101010" if decoder == "8888" else "8888"
                self.assertIsNotNone(cap.smoothness_warning(raw, 1280, 32, 5120, wrong, "tiled", 2))
                if decoder == "2101010":   # Aurora read big-endian is almost as smooth (22 against 16): that is why the score is not trusted to choose
                    self.assertIsNotNone(cap.smoothness_warning(raw, 1280, 32, 5120, decoder, "tiled", 0))

    def test_the_decode_is_the_one_checked_by_eye(self):
        for name, golden in GOLDEN.items():
            with self.subTest(name=name):
                _, _, rgb = self.decode_strip(name)
                self.assertEqual(hashlib.sha256(rgb).hexdigest()[:16], golden)

    def test_aurora_is_not_the_blue_picture_of_the_endian_guess(self):
        """The 2 Nov bug: Aurora decoded big-endian came out blue. Read as the report says (8in32) green and red dominate blue."""
        _, _, rgb = self.decode_strip("aurora_8888")
        red, green, blue = (sum(rgb[i::3]) for i in range(3))
        self.assertGreater(green + red, 1.2 * blue)


GOLDEN = {"aurora_8888": "26104d5999bbca3b", "metro_title_2101010": "a763ae8fa26661bd", "metro_level_2101010": "a9af052754bff687"}


if __name__ == "__main__":
    unittest.main()
