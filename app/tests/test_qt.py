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
        for name in ("_find_console", "_fetch_covers"):           # no network from the tests
            patcher = mock.patch.object(self.m.App, name)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.window = self.m.App()
        self.addCleanup(self.window.close)
        self.pump(lambda: len(self.window.tiles) == 2)   # the scan writes in the folder removed after each test

    def pump(self, until, seconds=10):
        end = time.time() + seconds
        while time.time() < end and not until():
            self.qt.processEvents()
            time.sleep(0.02)
        self.assertTrue(until())

    def test_record_button_follows_the_console_state(self):
        w = self.window
        start = self.m.tr("record_start")
        self.assertEqual(w.record_button.text(), start)
        w._on_recstate(("REC", "normal clip_1 3 s"))          # started with Ctrl + 2 on the console
        self.assertTrue(w.recording)
        self.assertEqual(w.record_button.text(), self.m.tr("record_stop"))
        w._on_recstate(None)                                    # console unreachable: no change
        self.assertTrue(w.recording)
        w._on_recstate(("IDLE", "saved clip_1 45 samples 3 s (toggle)"))
        self.assertFalse(w.recording)
        self.assertTrue(w.clips_pending)                        # the watcher fetches the clip when Aurora answers
        self.assertEqual(w.record_button.text(), start)
        # the end of a clip is said under the button, with a way to fetch it at once
        self.assertEqual(w.clip_status.text(), self.m.tr("clip_saved_notice"))
        self.assertFalse(w.clip_status.isHidden() or w.clip_fetch.isHidden())
        self.assertTrue(w.clip_open.isHidden())
        w._on_clipsdone(None)
        self.assertFalse(w.clips_pending)
        self.assertTrue(w.clip_fetch.isHidden())

    def test_a_converted_clip_is_announced_with_its_folder_button(self):
        w = self.window
        w._on_clipsdone([])                                    # the usual check that found nothing new: no notice
        self.assertTrue(w.clip_status.isHidden() and w.clip_open.isHidden())
        w._on_clipsdone([r"C:\Videos\clip_1.mp4"])
        self.assertEqual(w.clip_status.text(), self.m.tr("clip_ready", name="clip_1.mp4"))
        self.assertFalse(w.clip_open.isHidden())
        w._on_clipsdone([r"C:\Videos\clip_2.avi"])          # no ffmpeg on that PC: the notice says why it is an AVI
        self.assertIn(self.m.tr("clip_no_ffmpeg"), w.clip_status.text())

    def test_a_fetch_asked_while_a_game_runs_says_why_nothing_comes(self):
        w = self.window
        w._on_clipswait(None)                                  # the watcher's own try: silent
        self.assertTrue(w.clip_status.isHidden())
        w.fetch_asked = True
        w._on_clipswait(None)
        self.assertEqual(w.clip_status.text(), self.m.tr("clip_wait_aurora"))

    def test_live_sound_switch_needs_a_console_address(self):
        w = self.window
        w.console_ip.setText("")
        with mock.patch.object(self.m, "inform") as inform:
            w.audio_toggle.setChecked(True)
            w._toggle_audio()
        self.assertFalse(w.audio_toggle.isChecked())
        self.assertIsNone(w.audio_session)
        inform.assert_called_once()

    def test_emptying_the_clips_is_refused_while_recording(self):
        w = self.window
        w.console_ip.setText("192.168.1.101")
        w._set_recording(True)
        with mock.patch.object(self.m, "inform") as inform, mock.patch.object(self.m.threading, "Thread") as thread:
            w._purge_clips()
        inform.assert_called_once()
        thread.assert_not_called()
        self.assertFalse(w.purge_busy)

    def _answer_dialog(self, press):
        """A QMessageBox stand-in: records the text, 'presses' the delete or the cancel button, optionally ticks the box."""
        outer = self

        class Box:
            instances = []

            def __init__(self, *args):
                self.buttons = {}
                self.checkbox = None
                Box.instances.append(self)

            def setWindowTitle(self, *a): pass
            def setIcon(self, *a): pass
            def setText(self, text): self.text = text
            def setCheckBox(self, box): self.checkbox = box
            def addButton(self, text, role):
                self.buttons[text] = object()
                return self.buttons[text]
            def setDefaultButton(self, *a): pass
            def exec(self):
                if press == "tick":
                    self.checkbox.setChecked(True)
            def clickedButton(self):
                key = outer.m.tr("purge_delete") if press in ("delete", "tick") else outer.m.tr("cancel")
                return self.buttons[key]
            Warning = outer.m.QMessageBox.Warning
            DestructiveRole = outer.m.QMessageBox.DestructiveRole
            RejectRole = outer.m.QMessageBox.RejectRole
        return Box

    def test_nothing_is_deleted_without_the_delete_click(self):
        import netiso_purge
        w = self.window
        w.console_ip.setText("192.168.1.101")
        w.purge_busy = True
        plan = [netiso_purge.Clip("a.n360", 10_000_000, True), netiso_purge.Clip("b.n360", 20_000_000, False)]
        Box = self._answer_dialog("cancel")
        with mock.patch.object(self.m, "QMessageBox", Box), mock.patch.object(self.m.threading, "Thread") as thread:
            w._on_purgeplan((plan, "FTP"))
        thread.assert_not_called()
        self.assertFalse(w.purge_busy)
        text = Box.instances[0].text                           # the dialog states the count, the size and how many are not on the PC
        self.assertIn("2 clip(s)", text)
        self.assertIn("30 M", text)
        self.assertIn("1 not fetched yet", text)

    def test_the_delete_click_starts_the_purge_only_for_clips_already_on_the_pc_unless_ticked(self):
        import netiso_purge
        w = self.window
        w.console_ip.setText("192.168.1.101")
        plan = [netiso_purge.Clip("a.n360", 10, True), netiso_purge.Clip("b.n360", 20, False)]
        started = []

        def fake_thread(target, daemon):
            started.append(target)
            return mock.Mock()
        for press, expected in (("delete", ["a.n360"]), ("tick", ["a.n360", "b.n360"])):
            with self.subTest(press=press):
                started.clear()
                Box = self._answer_dialog(press)
                chosen = []
                real = netiso_purge.selection
                with mock.patch.object(self.m, "QMessageBox", Box), mock.patch.object(self.m.threading, "Thread", fake_thread),                         mock.patch.object(netiso_purge, "selection", lambda c, inc=False: (chosen.append([x.name for x in real(c, inc)[0]]) or real(c, inc))):
                    w._on_purgeplan((plan, "FTP"))
                self.assertEqual(chosen, [expected])
                self.assertEqual(len(started), 1)

    def test_mute_only_zeroes_the_volume_and_the_choices_are_saved(self):
        w = self.window
        w.audio_volume.setValue(60)
        self.assertAlmostEqual(w._audio_volume(), 0.6)
        w.audio_mute.setChecked(True)
        self.assertEqual(w._audio_volume(), 0.0)
        w.audio_mute.setChecked(False)
        w.audio_latency.setCurrentIndex(w.audio_latency.findData("normal"))
        w.audio_autostart.setChecked(True)
        settings = w._collect_settings()
        self.assertEqual((settings["audio_latency"], settings["audio_autostart"], settings["audio_volume"]), ("normal", True, 60))
        self.assertEqual(settings["audio_device"], "")     # the Windows default is stored as no name

    def test_the_session_starts_by_itself_when_the_option_is_on(self):
        w = self.window
        w.console_ip.setText("192.168.1.101")
        with mock.patch.object(self.m.netiso_audio, "Session") as session, mock.patch.object(self.m, "local_ip", return_value="192.168.1.100"):
            w._autostart_audio()
        session.assert_called_once()
        self.assertTrue(w.audio_toggle.isChecked())
        self.assertIsNotNone(w.audio_session)
        w.audio_session = None   # the mock has nothing to stop

    def test_the_remembered_output_is_selected_and_an_unplugged_one_means_the_default(self):
        w = self.window
        with mock.patch.object(self.m.netiso_player, "list_outputs", return_value=([("", 1), ("Casque USB", 2)], "Haut-parleurs")):
            w.audio_prefs = ("Casque USB", "low")
            w._fill_outputs()
            self.assertEqual(w.audio_device.currentData(), "Casque USB")
            w.audio_prefs = ("Casque débranché", "low")
            w._fill_outputs()
            self.assertEqual(w.audio_device.currentData(), "")

    def test_the_console_view_has_a_screenshot_button_that_runs_the_full_quality_path(self):
        w = self.window
        with mock.patch.object(self.m.threading, "Thread"), mock.patch.object(self.m.netiso_nova, "NovaClient"):
            view = self.m.ConsoleView(w, dict(self.m.DEFAULTS, console_ip="192.168.1.101"))
        self.addCleanup(view.close)
        w.view = view
        w.console_ip.setText("192.168.1.101")
        with mock.patch.object(self.m.threading, "Thread") as thread, mock.patch.object(self.m.netiso_capture, "capture"):
            view.shot.click()                     # the same _capture as the main window's button
        thread.assert_called_once()
        self.assertFalse(view.shot.isEnabled())
        w._on_captured(["Screenshot saved (8888, tiled): C:/x/Xbox360_1.png"])
        self.assertTrue(view.shot.isEnabled())
        self.assertIn("Xbox360_1.png", view.status.text())      # the file name is shown in the view
        w.view = None

    def test_a_screenshot_is_shown_on_screen_and_the_next_one_reuses_the_window(self):
        w = self.window
        windows = []
        for name in ("a.png", "b.png"):
            path = os.path.join(self.dir.name, name)
            image = self.m.QImage(1280, 720, self.m.QImage.Format_RGB32)
            image.fill(0)
            self.assertTrue(image.save(path))
            w._on_picture(path)
            windows.append(w.shot_window)
            self.assertTrue(w.shot_window.isVisible())
            self.assertEqual(w.shot_path.text(), path)
            self.assertEqual(w.shot_picture.pixmap().width(), 960)
        self.assertIs(windows[0], windows[1])
        w._on_picture(os.path.join(self.dir.name, "missing.png"))   # nothing to show: the window keeps the last one
        self.assertEqual(w.shot_window.windowTitle(), "b.png")
        w.shot_window.close()

    def test_copying_packages_from_the_pc_takes_arcade_games_and_refuses_other_files(self):
        w = self.window
        stfs = bytearray(0x600)
        stfs[:4] = b"LIVE"
        stfs[0x344:0x348] = (0x000D0000).to_bytes(4, "big")
        arcade, other = os.path.join(self.dir.name, "arcade"), os.path.join(self.dir.name, "readme")
        for path, data in ((arcade, bytes(stfs)), (other, b"x" * 0x600)):
            with open(path, "wb") as f:
                f.write(data)
        with mock.patch.object(w, "_console_settings", return_value=dict(self.m.DEFAULTS, console_ip="1.2.3.4")), \
                mock.patch.object(self.m.QFileDialog, "getOpenFileNames", return_value=([arcade, other], "")), \
                mock.patch.object(self.m, "inform") as inform, \
                mock.patch.object(self.m.netiso_console, "connect") as connect, \
                mock.patch.object(self.m.netiso_content, "install_package") as install:
            w._copy_packages_from_pc()
            self.pump(lambda: not w.busy)
        inform.assert_called_once()                       # the file that is not a package
        install.assert_called_once_with(connect.return_value, arcade)

    def test_data_to_install_can_wait_behind_its_tools_button(self):
        w = self.window
        package = {"game": "Battlefield 4", "name": "HD content", "size": 2 ** 30}
        w.settings["packages_prompt"] = False
        with mock.patch.object(w, "_offer_packages") as offer:
            w._on_packages(({}, [package]))
            offer.assert_not_called()                     # not shown after the sending
            w._show_packages()                            # the Tools button shows it
            offer.assert_called_once_with({}, [package])
        w.pending_packages = None
        with mock.patch.object(self.m, "inform") as inform:
            w._show_packages()
        inform.assert_called_once()

    def test_explanation_bubbles_only_on_the_first_launches(self):
        self.assertEqual(self.window.settings["launches"], 1)
        self.assertTrue(self.window.game_buttons[0].toolTip())
        self.assertTrue(all(row.toolTip() for row in self.window.tool_rows))
        self.window.close()
        self.m.save_settings(dict(self.window.settings, launches=self.m.TIP_LAUNCHES))
        later = self.m.App()
        self.addCleanup(later.close)
        self.pump(lambda: len(later.tiles) == 2)   # its scan writes in the folder removed after the test
        self.assertEqual(later.game_buttons[0].toolTip(), "")
        self.assertEqual(later.push_button.toolTip(), "")

    def _view(self):
        w = self.window
        with mock.patch.object(self.m.threading, "Thread"), mock.patch.object(self.m.netiso_nova, "NovaClient"):
            view = self.m.ConsoleView(w, dict(self.m.DEFAULTS, console_ip="192.168.1.101"))
        self.addCleanup(view.close)
        w.view = view
        self.addCleanup(setattr, w, "view", None)
        return view

    def test_the_live_view_defaults_to_the_proven_preset_and_shows_what_each_costs(self):
        view = self._view()
        self.assertEqual(view.live_preset.currentData(), "small15")
        keys = [view.live_preset.itemData(i) for i in range(view.live_preset.count())]
        self.assertEqual(keys, ["small15", "small30", "normal", "high"])
        self.assertIn("300", view.live_preset.itemData(0, self.m.Qt.ToolTipRole))        # 20 ms x 15
        self.assertIn("600", view.live_preset.itemData(1, self.m.Qt.ToolTipRole))        # 20 ms x 30
        self.assertIn("to be tested", view.live_preset.itemText(1))

    def test_live_frames_are_painted_and_make_aurora_view_wait(self):
        import struct
        view = self._view()
        view.live_button.setChecked(False)
        pixels = struct.pack(">%dH" % (32 * 18), *([31 << 11] * (32 * 18)))
        view.live_sink.write(self.m.netiso_view.Frame(32, 18, 7, 0, pixels))
        view._paint_live()
        self.assertFalse(view.picture.pixmap().isNull())
        self.assertGreater(view.live_seen, 0)
        view.show_capture(None, "Aurora says something", 1.0)           # ignored while live frames are fresh
        self.assertNotIn("Aurora says something", view.status.text())
        view.live_seen = 0.0                                              # frames stopped: the web view is shown again
        view.show_capture(None, "Aurora says something", 1.0)
        self.assertIn("Aurora says something", view.status.text())

    def test_the_live_switch_starts_and_stops_a_session_and_down_is_reported(self):
        view = self._view()
        w = self.window
        started = []

        class FakeSession:
            def stop(self):
                started.append("stopped")
        with mock.patch.object(self.m.netiso_view, "make_session", lambda *a, **k: started.append("started") or FakeSession()),                 mock.patch.object(self.m, "local_ip", return_value="192.168.1.100"),                 mock.patch.object(self.m.threading, "Thread", lambda target, daemon: mock.Mock(start=target)):
            view.live_button.setChecked(True)
            self.assertEqual(started, ["started"])
            w._on_viewlive((view, "down", "no answer"))
            self.assertIn("8 s", w.log.toPlainText())
            view.live_button.setChecked(False)
            self.assertEqual(started, ["started", "stopped"])

    def test_the_preset_is_remembered(self):
        view = self._view()
        view.live_preset.setCurrentIndex(view.live_preset.findData("normal"))
        self.assertEqual(self.window.settings["view_preset"], "normal")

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

    def test_cover_zoom_is_kept_and_full_screen_shows_only_the_games(self):
        self.window._set_view(1, "tiles")
        self.window.zoom.setValue(180)
        self.assertEqual(self.window.grid.iconSize().width(), 180)
        self.window._toggle_focus()
        self.assertTrue(all(w.isHidden() for w in self.window.around_games))
        self.window._toggle_focus()
        self.assertFalse(any(w.isHidden() for w in self.window.around_games))
        self.window.close()
        self.assertEqual(self.m.load_settings()["cover_width"], 180)

    def test_deleting_from_the_pc_goes_to_the_recycle_bin_after_asking(self):
        tile = self.window.tiles[0]
        path = tile.game().path
        with mock.patch.object(self.m, "ask", return_value=False), \
                mock.patch.object(self.m.QFile, "moveToTrash") as trash:
            self.window._delete_from_pc(tile)
        trash.assert_not_called()
        self.assertTrue(os.path.exists(path))
        with mock.patch.object(self.m, "ask", return_value=True), \
                mock.patch.object(self.m.QFile, "moveToTrash", return_value=(True, "")) as trash, \
                mock.patch.object(self.window, "_scan"):
            self.window._delete_from_pc(tile)
        trash.assert_called_once_with(path)

    def test_a_game_being_played_is_not_deleted(self):
        tile = self.window.tiles[0]
        with mock.patch.object(self.window.server, "status", return_value=((tile.name, 1), 0)), \
                mock.patch.object(self.m, "inform"), mock.patch.object(self.m, "ask") as question:
            self.window._delete_from_pc(tile)
        question.assert_not_called()

    def test_console_deletion_stops_when_nothing_is_there_or_the_answer_is_no(self):
        tile = self.window.tiles[0]
        settings = {}
        with mock.patch.object(self.m, "inform"), mock.patch.object(self.m.netiso_console, "delete_from_console") as gone:
            self.window._set_busy(True)
            self.window._on_copies((tile, settings, None, []))
            self.assertFalse(self.window.busy)
            self.window._set_busy(True)
            with mock.patch.object(self.m, "ask", return_value=False):
                self.window._on_copies((tile, settings, "x", ["/Hdd1/Games/X"]))
            self.assertFalse(self.window.busy)
        gone.assert_not_called()

    def test_carousel_follows_the_grid_and_the_filter(self):
        carousel = self.window.carousel
        self.window._set_view(2, "carousel")
        carousel.resize(900, 420)
        self.window._select(0)
        carousel.step(1)
        self.assertEqual(self.window.grid.currentRow(), 1)
        self.assertEqual(self.window.table.currentRow(), 1)     # the list follows the carousel's pick
        self.window.search.setText(self.window.tiles[0].name)
        self.assertEqual(len(carousel._visible()), 1)
        carousel.grab()                                          # paints without error with one cover left

    def test_send_tile_sends_one_game_only(self):
        tile = self.window.tiles[0]
        self.window.console_ip.setText("192.168.1.50")
        with mock.patch.object(self.m.netiso_console, "send_one") as send, \
                mock.patch.object(self.m.netiso_console, "sync") as sync:
            self.window._send_tile(tile)
            self.pump(lambda: not self.window.busy)
        send.assert_called_once()
        self.assertIs(send.call_args[0][1], tile)
        sync.assert_not_called()
        self.assertEqual(self.window.states.get(tile.name), "netiso")

    def test_god_install_sends_each_disc_and_checks_space(self):
        tile = self.window.tiles[0]
        self.window.console_ip.setText("192.168.1.50")
        with mock.patch.object(self.m.netiso_xbdm, "drive_free", return_value=10), \
                mock.patch.object(self.m, "inform") as inform, \
                mock.patch.object(self.m.netiso_godwrite, "install_over_ftp") as install:
            self.window._install_god(tile)
        inform.assert_called_once()                       # 10 bytes free: refused before anything is sent
        install.assert_not_called()
        with mock.patch.object(self.m.netiso_xbdm, "drive_free", return_value=None), \
                mock.patch.object(self.m, "ask", return_value=True), \
                mock.patch.object(self.m.netiso_console, "connect"), \
                mock.patch.object(self.m.netiso_godwrite, "install_over_ftp") as install:
            self.window._install_god(tile)
            self.pump(lambda: not self.window.busy)
        self.assertEqual(install.call_count, len(tile.games))
        self.assertEqual(install.call_args[0][1], tile.games[-1].path)

    def test_apps_window_lists_plugins_and_apps(self):
        self.window.console_ip.setText("192.168.1.50")
        plugins = [{"slot": "plugin1", "path": "Usb:\\X360Remap.xex", "name": "X360Remap.xex", "present": True,
                    "loaded": True},
                   {"slot": "plugin4", "path": "Hdd:\\Apps\\NetISO360.xex", "name": "NetISO360.xex",
                    "present": False, "loaded": False}]
        apps = [{"title": "X360Remap Studio", "title_id": 0, "folder": "\\Apps\\Studio",
                 "executable": "default.xex", "drive": "Hdd1"}]
        with mock.patch.object(self.m.netiso_content, "loaded_modules", return_value={"x360remap.xex"}), \
                mock.patch.object(self.m.netiso_console, "connect"), \
                mock.patch.object(self.m.netiso_content, "console_apps",
                                  return_value=("/Usb0/launch.ini", plugins, apps)):
            self.window._show_apps()
            self.pump(lambda: self.window.findChild(self.m.AppsWindow) is not None)
        tree = self.window.findChild(self.m.AppsWindow).findChild(self.m.QTreeWidget)
        texts = [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]
        self.assertIn("X360Remap Studio", texts)
        self.assertEqual(tree.topLevelItem(2).text(2), self.m.tr("apps_missing"))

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
