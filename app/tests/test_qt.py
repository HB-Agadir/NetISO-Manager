"""The 2.0 window (Qt). Skipped where PySide6 is not installed (run with qt_env)."""

import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

from test_core import make_iso, make_xex

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "NetISOManagerQt.pyw")


@unittest.skipIf(QApplication is None, "PySide6 not installed")
class QtWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        loader = importlib.machinery.SourceFileLoader("netiso_qt_app", APP)
        cls.m = importlib.util.module_from_spec(importlib.util.spec_from_loader("netiso_qt_app", loader))
        loader.exec_module(cls.m)
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        games = os.path.join(self.dir.name, "games")
        os.makedirs(games)
        for name, title in (("Halo Wars.iso", 0x4D5307F4), ("Blur.iso", 0x41560845)):
            make_iso(os.path.join(games, name), 0, make_xex(title, 0x1234, 1, 1))
        self.m.SETTINGS_PATH = os.path.join(self.dir.name, "settings.json")
        self.m.netiso_iso.CHECKED_PATH = os.path.join(self.dir.name, "checked.json")
        self.m.save_settings(dict(self.m.DEFAULTS, folders=[games], autostart_server=False,
                                  welcome_shown=True, auto_detect=False, update_dismissed="v99"))
        search = mock.patch.object(self.m.App, "_find_console")   # no network scan from the tests
        search.start()
        self.addCleanup(search.stop)
        self.window = self.m.App()
        self.addCleanup(self.window.close)

    def pump(self, until, seconds=10):
        end = time.time() + seconds
        while time.time() < end and not until():
            self.qt.processEvents()
            time.sleep(0.02)
        self.assertTrue(until())

    def test_lists_games_and_keeps_list_and_tiles_on_the_same_one(self):
        self.pump(lambda: len(self.window.tiles) == 2)
        self.assertEqual(self.window.table.rowCount(), 2)
        self.assertEqual(self.window.grid.count(), 2)
        self.window.table.selectRow(1)
        self.qt.processEvents()
        self.assertEqual(self.window.grid.currentRow(), 1)
        self.window.search.setText("halo")
        hidden = [self.window.table.isRowHidden(r) for r in range(2)]
        self.assertEqual(sorted(hidden), [False, True])

    def test_chosen_cover_keeps_the_front_of_a_full_box_and_can_be_reset(self):
        from PySide6.QtGui import QImage
        self.pump(lambda: len(self.window.tiles) == 2)
        wide = os.path.join(self.dir.name, "full.jpg")
        QImage(1000, 600, QImage.Format_RGB32).save(wide)          # back, spine and front side by side
        with mock.patch.object(self.m.QFileDialog, "getOpenFileName", return_value=(wide, "")):
            self.window._choose_cover(0x4D5307F4)
        saved = os.path.join(self.window._covers_folder(), "4D5307F4.png")
        self.assertEqual(QImage(saved).size().toTuple(), (440, 600))
        with mock.patch.object(self.window, "_fetch_covers"):
            self.window._reset_cover(0x4D5307F4, "Halo Wars")
        self.assertFalse(os.path.exists(saved))

    def test_logins_and_folders_open_separate_settings(self):
        logins = self.m.LoginsDialog(self.window, "logins", self.m.LOGIN_KEYS).values()
        folders = self.m.LoginsDialog(self.window, "folders", self.m.FOLDER_KEYS).values()
        self.assertEqual(set(logins), {"ftp_user", "ftp_password", "http_user", "http_password"})
        self.assertEqual(set(folders), {"remote_root", "console_game_folders"})

    def test_launch_without_console_address_looks_for_it(self):
        self.pump(lambda: self.m.App._find_console.called, seconds=5)

    def test_view_mode_and_switches_are_saved(self):
        self.pump(lambda: len(self.window.tiles) == 2)   # the scan must let go of the ISOs before cleanup
        self.window._set_view(1, "tiles")
        self.window.fast_read.setChecked(False)
        self.window.close()
        saved = self.m.load_settings()
        self.assertEqual(saved["games_view"], "tiles")
        self.assertFalse(saved["fast_read"])


if __name__ == "__main__":
    unittest.main()
