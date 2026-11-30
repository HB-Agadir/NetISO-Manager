import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_clip as clip
import netiso_purge as purge
import netiso_xbdm
from test_xbdm import FakeXbdm

CLIPS = purge.CLIPS_XBDM


class FakeFtp:
    """A console FTP with a clip folder: LIST in the Unix format, DELE, and a record of every call."""

    def __init__(self, files):
        self.files = dict(files)       # name -> size
        self.dirs = ["sub"]
        self.cwd_path = None
        self.deleted = []

    def cwd(self, path):
        self.cwd_path = path

    def retrlines(self, command, callback):
        for name, size in self.files.items():
            callback("-rw-r--r--   1 xbox xbox %12d Nov  5 06:15 %s" % (size, name))
        for name in self.dirs:
            callback("drwxr-xr-x   1 xbox xbox            0 Nov  5 06:15 %s" % name)

    def delete(self, name):
        self.deleted.append((self.cwd_path, name))
        del self.files[name]


class Setup(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.pc = self.dir.name

    def on_pc(self, name, size, avi=True, local_size=None):
        with open(os.path.join(self.pc, name), "wb") as f:
            f.write(b"x" * (size if local_size is None else local_size))
        if avi:
            with open(os.path.join(self.pc, os.path.splitext(name)[0] + ".avi"), "wb") as f:
                f.write(b"avi")


class PlanTests(Setup):
    def test_a_clip_is_on_the_pc_only_with_the_same_size_and_an_avi(self):
        self.on_pc("done.n360", 100)
        self.on_pc("shorter.n360", 100, local_size=60)          # download cut short
        self.on_pc("noavi.n360", 100, avi=False)                 # downloaded, not converted
        entries = [("done.n360", 100, False), ("shorter.n360", 100, False), ("noavi.n360", 100, False), ("new.n360", 50, False)]
        plan = {c.name: c.on_pc for c in purge.make_plan(entries, self.pc)}
        self.assertEqual(plan, {"done.n360": True, "shorter.n360": False, "noavi.n360": False, "new.n360": False})

    def test_a_clip_converted_here_is_on_the_pc_without_its_download(self):
        """Since the MP4 output the download is removed once converted: the list of converted clips stands for it."""
        for name in ("done.mp4", "resized.mp4"):
            with open(os.path.join(self.pc, name), "wb") as f:
                f.write(b"mp4")
        with open(os.path.join(self.pc, clip.LEDGER), "w", encoding="utf-8") as f:
            f.write("done.n360 100\nresized.n360 100\ngone.n360 100\n")   # gone: its video was deleted since
        entries = [("DONE.n360", 100, False), ("resized.n360", 250, False), ("gone.n360", 100, False)]
        plan = {c.name: c.on_pc for c in purge.make_plan(entries, self.pc)}
        self.assertEqual(plan, {"DONE.n360": True, "resized.n360": False, "gone.n360": False})

    def test_only_n360_files_of_the_folder_are_clips(self):
        entries = [("a.n360", 1, False), ("capture.ini", 5, False), ("sub", 0, True), ("sub.n360", 0, True), (".hidden.n360", 3, False),
                   ("../escape.n360", 3, False), ("a\\b.n360", 3, False), ("x..n360", 3, False), ("A B-1_2.N360", 3, False)]
        names = [c.name for c in purge.make_plan(entries, self.pc)]
        self.assertEqual(names, ["a.n360", "A B-1_2.N360"])

    def test_default_selection_is_what_is_already_on_the_pc(self):
        clips = [purge.Clip("a.n360", 10, True), purge.Clip("b.n360", 20, False)]
        chosen, kept = purge.selection(clips)
        self.assertEqual(([c.name for c in chosen], [c.name for c in kept]), (["a.n360"], ["b.n360"]))
        chosen, kept = purge.selection(clips, include_unfetched=True)
        self.assertEqual(([c.name for c in chosen], kept), (["a.n360", "b.n360"], []))


class FtpPurgeTests(Setup):
    def test_deletes_exactly_the_chosen_clips_in_the_clip_folder_and_logs_each(self):
        ftp = FakeFtp({"a.n360": 1_000_000, "b.n360": 2_000_000, "capture.ini": 70})
        transport = purge.FtpTransport(ftp, "/Hdd1/NetISO/Clips")
        self.on_pc("a.n360", 1_000_000)
        plan = purge.make_plan(transport.list(), self.pc)
        chosen, kept = purge.selection(plan)
        lines = []
        deleted, skipped, freed = purge.purge(transport, chosen, lines.append, 3_000_000_000, lambda: 3_001_000_000)
        self.assertEqual((deleted, skipped, freed), (1, 0, 1_000_000))
        self.assertEqual(ftp.deleted, [("/Hdd1/NetISO/Clips", "a.n360")])
        self.assertEqual(sorted(ftp.files), ["b.n360", "capture.ini"])
        self.assertEqual(lines, ["free space: 3.0 GB", "deleted a.n360 (1.0 MB)", "free space: 3.0 GB"])

    def test_the_sound_file_goes_with_its_clip_and_never_alone(self):
        ftp = FakeFtp({"a.n360": 1_000_000, "a.n360a": 50_000, "b.n360a": 70_000, "a.txt": 5})
        transport = purge.FtpTransport(ftp)
        self.assertEqual([c.name for c in purge.make_plan(transport.list(), self.pc)], ["a.n360"])   # a sound file is not a clip
        deleted, skipped, freed = purge.purge(transport, [purge.Clip("a.n360", 1_000_000, True)], lambda line: None)
        self.assertEqual((deleted, skipped, freed), (1, 0, 1_050_000))
        self.assertEqual(sorted(ftp.files), ["a.txt", "b.n360a"])   # b's sound stays: its clip was not deleted

    def test_a_clip_that_changed_since_the_list_is_kept(self):
        ftp = FakeFtp({"a.n360": 100})
        transport = purge.FtpTransport(ftp)
        chosen = [purge.Clip("a.n360", 99, True)]          # the list said 99 bytes
        lines = []
        self.assertEqual(purge.purge(transport, chosen, lines.append)[:2], (0, 1))
        self.assertEqual(ftp.deleted, [])
        self.assertTrue(any("changed" in line for line in lines))

    def test_a_bad_name_is_refused_even_if_the_caller_passes_it(self):
        ftp = FakeFtp({"a.n360": 1})
        with self.assertRaises(purge.PurgeError):
            purge.purge(purge.FtpTransport(ftp), [purge.Clip("../x.n360", 1, True)], lambda line: None)
        with self.assertRaises(purge.PurgeError):
            purge.purge(purge.FtpTransport(ftp), [purge.Clip("capture.ini", 1, True)], lambda line: None)
        self.assertEqual(ftp.deleted, [])

    def test_the_old_measurement_files_are_clips_like_any_other(self):
        """test_001.n360 and the strided/wide test files are .n360 in Clips: the button covers them (not on the PC: needs the tick)."""
        old = {"test_001.n360": 621_282_576, "test_640.n360": 76_493_496, "wide_640.n360": 76_493_496, "base_320.n360": 19_123_896}
        ftp = FakeFtp(old)
        plan = purge.make_plan(purge.FtpTransport(ftp).list(), self.pc)
        self.assertEqual(sorted(c.name for c in plan), sorted(old))
        self.assertFalse(any(c.on_pc for c in plan))
        chosen, _ = purge.selection(plan, include_unfetched=True)
        self.assertEqual(purge.purge(purge.FtpTransport(ftp), chosen, lambda line: None)[0], 4)
        self.assertEqual(ftp.files, {})


class XbdmPurgeTests(Setup):
    def setUp(self):
        super().setUp()
        self.fake = FakeXbdm()
        self.addCleanup(self.fake.close)
        netiso_xbdm.XBDM_PORT = self.fake.port
        self.addCleanup(setattr, netiso_xbdm, "XBDM_PORT", 730)
        self.fake.files.update({CLIPS + "\\a.n360": b"a" * 1000, CLIPS + "\\b.n360": b"b" * 2000,
                                purge.CLIPS_XBDM.replace("\\Clips", "") + "\\capture.ini": b"q=1",
                                CLIPS + "\\sub\\deep.n360": b"d"})
        self.fake.folders = [CLIPS + "\\sub"]

    def test_list_delete_and_free_space_over_xbdm(self):
        transport = purge.XbdmTransport("127.0.0.1")
        entries = transport.list()
        self.assertEqual(sorted((n, s, d) for n, s, d in entries), [("a.n360", 1000, False), ("b.n360", 2000, False), ("sub", 0, True)])
        self.on_pc("a.n360", 1000)
        chosen, _ = purge.selection(purge.make_plan(entries, self.pc))
        lines = []
        before = purge.free_bytes("127.0.0.1")
        result = purge.purge(transport, chosen, lines.append, before, lambda: purge.free_bytes("127.0.0.1"))
        self.assertEqual(result, (1, 0, 1000))
        self.assertEqual(self.fake.deleted, [CLIPS + "\\a.n360"])                     # exactly one file, in Clips
        self.assertIn(CLIPS + "\\b.n360", self.fake.files)
        self.assertIn(CLIPS + "\\sub\\deep.n360", self.fake.files)                    # sub-folders are never touched
        self.assertEqual(before, 5_000_000_000)
        self.assertEqual(purge.free_bytes("127.0.0.1"), 5_000_001_000)

    def test_a_recording_in_progress_blocks_the_purge_and_an_unreadable_state_too(self):
        self.fake.files[clip.STATE_PATH] = b"REC normal clip_1 4 s\r\n"
        self.assertTrue(purge.recording_now("127.0.0.1"))
        self.fake.files[clip.STATE_PATH] = b"IDLE saved clip_1 45 samples 3 s (toggle)\r\n"
        self.assertFalse(purge.recording_now("127.0.0.1"))
        del self.fake.files[clip.STATE_PATH]
        with self.assertRaises(purge.PurgeError):
            purge.recording_now("127.0.0.1")


if __name__ == "__main__":
    unittest.main()
