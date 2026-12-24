"""The 2.0 window (Qt). Skipped where PySide6 is not installed (run with qt_env)."""

import importlib.machinery
import importlib.util
import json
import math
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest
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

    def test_plugin_editor_moves_empties_and_places_plugins(self):
        raw = b"[Plugins]\r\nplugin1 = Hdd:\\xbdm.xex\r\nplugin2 = Hdd:\\Apps\\NetISO360.xex\r\n"
        editor = self.m.PluginEditor(self.window, "/Hdd1/launch.ini", raw, {"Hdd:\\xbdm.xex": True})
        self.addCleanup(editor.close)
        self.assertEqual(editor.values()[:2], ["Hdd:\\xbdm.xex", "Hdd:\\Apps\\NetISO360.xex"])
        editor.table.selectRow(1)
        editor.move(-1)
        self.assertEqual(editor.values()[:2], ["Hdd:\\Apps\\NetISO360.xex", "Hdd:\\xbdm.xex"])
        editor.placed(0, "Usb:\\Plugins\\NetUsb360.xex")      # slot taken: first empty one
        self.assertEqual(editor.values()[2], "Usb:\\Plugins\\NetUsb360.xex")
        self.assertIn("NetUsb360", editor.problems.text())
        editor.table.selectRow(2)
        editor.clear()
        self.assertEqual(editor.values()[2], "")
        self.assertEqual(editor.problems.text(), self.m.tr("plugins_no_problem"))

    def test_plugin_editor_shows_the_hub_list_only_with_the_hub(self):
        raw = b"[Plugins]\r\nplugin1 = Hdd:\\xbdm.xex\r\nplugin5 = Hdd:\\Plugins\\NetISOHub.xex\r\n"
        editor = self.m.PluginEditor(self.window, "/Hdd1/launch.ini", raw, {}, b"; c\r\nHdd:\\JRPC2.xex\r\n")
        self.addCleanup(editor.close)
        self.assertEqual(editor.hub_values(), ["Hdd:\\JRPC2.xex"])
        self.assertTrue(editor.hub.isEnabled())
        self.assertTrue(editor.hub_buttons[2].isHidden())            # no "install the hub" once it is there
        editor.placed(None, "Usb:\\Plugins\\xbdm.xex")
        self.assertEqual(editor.hub_values()[-1], "Usb:\\Plugins\\xbdm.xex")
        self.assertIn("xbdm.xex", editor.problems.text())             # in a slot and in the hub
        editor.table.selectRow(4)
        editor.clear()
        self.assertFalse(editor.hub.isEnabled())

    def test_updates_text_names_what_to_do(self):
        tr = self.m.tr
        fetched = self.m.updates_text("BO3", {"active": None, "tu_files": [], "fetched": 8, "latest": 8, "dlc": []})
        self.assertIn(tr("tu_fetched", version=8), fetched)
        self.assertIn(tr("tu_no_dlc"), fetched)
        current = self.m.updates_text("BO3", {"active": {"name": "TU 8", "version": 8}, "tu_files": ["tu5"],
                                              "fetched": 8, "latest": 8, "dlc": ["Map Pack"]})
        self.assertIn(tr("tu_up_to_date"), current)
        self.assertNotIn(tr("tu_fetched", version=8), current)
        self.assertIn("Map Pack", current)
        self.assertIn(tr("tu_offline"), self.m.updates_text("X", {"active": None, "tu_files": ["tu1"], "fetched": 0,
                                                                   "latest": None, "dlc": []}))

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)     # a worker thread may still be writing
        self.addCleanup(self.dir.cleanup)
        games = os.path.join(self.dir.name, "games")
        os.makedirs(games)
        for name, title in (("Halo Wars.iso", 0x4D5307F4), ("Blur.iso", 0x41560845)):
            make_iso(os.path.join(games, name), 0, make_xex(title, 0x1234, 1, 1))
        self.m.SETTINGS_PATH = os.path.join(self.dir.name, "settings.json")
        self.m.TRACE_PATH = os.devnull
        self.m.netiso_iso.CHECKED_PATH = os.path.join(self.dir.name, "checked.json")
        self.m.save_settings(dict(self.m.DEFAULTS, folders=[games], autostart_server=False,
                                  welcome_shown=True, auto_detect=False, update_dismissed="v99"))
        for name in ("_find_console", "_fetch_covers", "_look_for_update"):           # no network from the tests
            patcher = mock.patch.object(self.m.App, name)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.window = self.m.App()
        self.addCleanup(self.window.close)
        self.pump(lambda: self.window.scanned is not None)   # the scan writes in the folder removed after each test

    def pump(self, until, seconds=10):
        end = time.time() + seconds
        while time.time() < end and not until():
            self.qt.processEvents()
            time.sleep(0.02)
        self.assertTrue(until())

    def test_first_installation_ticks_only_what_works(self):
        w = self.window
        with mock.patch.object(self.m.App, "_check_links"), mock.patch.object(self.m.netiso_tools, "run_checks",
                                                                              return_value=[("ok", "fine")]):
            w.show()
            w.console_ip.setText("192.0.2.9")
            w._show_page(5)
            page = w.start_page
            self.assertEqual(page.done, {"folders": True, "console": False, "plugin": False, "restart": False, "play": False})
            self.assertEqual(page.stack.currentIndex(), 1)          # the first step still to do
            self.assertEqual(page.next.text(), self.m.tr("start_skip"))
            w.links["ftp"] = True
            page.refresh()
            self.assertEqual(page.next.text(), self.m.tr("start_next"))
            page.next.click()
            self.pump(lambda: w.start_results is not None)
            page.refresh()
            self.assertTrue(page.done["plugin"])
            w._setup_finished(("failed", "no USB drive"))
            self.assertIn("no USB drive", w.start_note("plugin"))
            w._server_event("client", "Console connected: 192.0.2.9")
            w._server_event("played", "Blur")
            self.pump(lambda: w.played == "Blur")
            page.go(4)
            self.assertTrue(all(page.done.values()))
            self.assertIn("Blur", page.notes[4].text())
            page.next.click()
            self.assertEqual(w.pages.currentIndex(), 0)

    def test_feedback_is_asked_once(self):
        w = self.window
        w._ask_feedback()
        self.assertFalse(w.feedback_holder.isHidden())
        with mock.patch.object(self.m.App, "_report_issue") as report:
            w.feedback_no.click()
        report.assert_called_once()
        self.assertTrue(w.feedback_holder.isHidden())
        w._ask_feedback()
        self.assertTrue(w.feedback_holder.isHidden())
        self.assertTrue(self.m.load_settings()["feedback_asked"])

    def test_install_helper_says_where_things_go(self):
        w = self.window
        apps = [{"id": "emu", "name": "Emu", "kind": "emulators", "version": "2", "package": {"url": "u"}, "page": "p",
                 "targets": [["roms", [".z64"], None]], "needs": "ROMs"},
                {"id": "plug", "name": "Plug", "kind": "plugins", "version": "1", "package": {"url": "u"}, "manual": True}]
        data = {"apps": apps, "problems": [], "installed": {"Hdd1": {}, "Usb0": {"emu": "1"}}, "console": "",
                "drives": [("Hdd1", 5e9, 9e9), ("Usb0", 2e9, 9e9)],
                "news": [{"name": "x/new", "page": "p", "sentence": "s", "license": "MIT", "date": "2026-12-01", "stars": 0}]}
        with mock.patch.object(self.m.App, "_read_homebrew"):
            w._show_homebrew()
        dialog = w.docked[1]
        texts = lambda: [b.text() for b in dialog.findChildren(self.m.QPushButton)]
        w._on_homebrew((dialog, {}, data))
        self.assertEqual(texts().count(self.m.tr("hb_install")), 1)     # the plugin is only linked
        dialog.drive.setCurrentIndex(1)
        self.qt.processEvents()
        self.qt.sendPostedEvents(None, 52)                              # DeferredDelete of the first list
        self.assertIn(self.m.tr("hb_update", version="2"), texts())
        self.assertTrue(any("roms" in text for text in texts()))
        w._on_homebrew((dialog, {}, dict(data, console="off")))
        self.qt.sendPostedEvents(None, 52)
        self.assertNotIn(self.m.tr("hb_update", version="2"), texts())  # nothing to click without a console
        self.assertEqual(w.settings["guide_seen"], {"emu": "2", "plug": "1"})
        with mock.patch.object(self.m.netiso_homebrew, "discard") as discard:
            w._undock(1)
            w._on_inspected((dialog, {}, {"kind": "app"}))              # the page was closed meanwhile
        discard.assert_called_once()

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

    def test_background_follows_the_game_and_the_chosen_scene(self):
        body = self.window.body
        self.window._select(0)
        self.assertIsNotNone(body.mood)                          # the chosen cover tints the room
        body.resize(800, 500)
        with mock.patch.object(self.m.sys.modules["netiso_scene"], "windows_animations", return_value=True):
            for name, button in self.window.scene_buttons.items():
                button.click()
                body.grab()                                      # each draws without error, behind the glass
                self.assertEqual(self.window._collect_settings()["background"], name)
                self.assertEqual(body.timer.isActive(), name != "still")
        with mock.patch.object(self.m.sys.modules["netiso_scene"], "windows_animations", return_value=False):
            body.set_scene("rings")
            self.assertFalse(body.timer.isActive())              # Windows asks for no animation

    def test_the_opening_plays_once_and_any_key_only_skips_it(self):
        w, m = self.window, self.m
        with mock.patch.object(m, "windows_animations", return_value=False):
            w.play_intro()
            self.assertIsNone(w.findChild(m.Intro))
        w.show()
        with mock.patch.object(m, "windows_animations", return_value=True), mock.patch.object(m.App, "_play_on_console") as play:
            w.play_intro()
            w.play_intro()
            self.assertEqual(len(w.findChildren(m.Intro)), 1)
            intro = w.findChild(m.Intro)
            w.grab()                                        # the first picture starts its clock
            QTest.keyClick(intro, m.Qt.Key_A)
            self.assertGreater(intro.seconds(), 2)
            end = time.time() + 5
            while w.findChild(m.Intro) is not None and time.time() < end:
                QTest.qWait(20)
        self.assertIsNone(w.findChild(m.Intro))
        play.assert_not_called()

    def test_last_times_games_show_before_the_disks_are_read(self):
        m = self.m
        names = [tile.name for tile in self.window.tiles]
        self.assertTrue(names)
        w = self.window              # both written again here: a window left by another test may have replaced them
        m.save_settings(w._collect_settings())
        m.netiso_iso.remember(w._library_path(), w._library_made_with(w.settings), w.tiles)
        with mock.patch.object(m.App, "_scan"):
            again = m.App()
            self.addCleanup(again.close)
            self.assertEqual([tile.name for tile in again.tiles], names)
            self.assertEqual(again.grid.count(), len(names))

    def test_the_library_is_remembered_before_the_long_check_ends(self):
        w, m, seen = self.window, self.m, []
        os.remove(w._library_path())
        m.netiso_iso._checked.clear()
        w.scanned = None
        with mock.patch.object(m.netiso_iso, "check_iso", lambda _path: seen.append(os.path.exists(w._library_path()))):
            w._scan()
            self.pump(lambda: w.scanned is not None)
        self.assertEqual(seen, [True, True])

    def test_every_shelf_style_paints_picks_and_is_remembered(self):
        w, m = self.window, self.m
        w._set_view(2, "carousel")
        shelf = w.carousel
        shelf.resize(1200, 500)
        for name in m.SHELF_STYLES:
            w._set_shelf_style(name)
            self.assertEqual(m.load_settings()["shelf_style"], name)
            self.assertEqual(w.style_button.text(), m.tr("qt_shelf_" + name))
            shelf.source.setCurrentRow(0)
            shelf.sync(animate=False)
            for d in (0.0, 0.5, 1.0):                # at rest, on the way, one place further
                shelf.pos = d
                shelf._redraw()
                shelf.grab()
            shelf.pos = 0.0
            x, y, scale, turn, tilt, opacity, dark, _order = shelf._layout(0)
            self.assertEqual((x, scale, turn, tilt, opacity, dark), (shelf.width() / 2, 1, 0, 0, 1, 0), name)
            self.assertEqual(shelf._row_at(QPointF(x, y)), 0)                                  # the chosen one, in front
            x, y = shelf._layout(1)[:2]
            peek = shelf._cover_height() * 0.29          # what shows of the next card from under the chosen one
            self.assertEqual(shelf._row_at(QPointF(x + (peek if name == "cards" else 0), y)), 1, name)    # the next one
            for d in range(-5, 6):
                self.assertEqual(shelf._layout(d)[3], shelf._layout(math.copysign(1, d))[3] if d else 0)
        shelf.set_style("unknown")
        self.assertEqual(shelf.style_name, "arc")

    def test_the_old_waves_switch_becomes_a_background(self):
        for old, expected in (({"waves": False}, "still"), ({"waves": True}, "waves"), ({}, "waves"),
                              ({"waves": False, "background": "dust"}, "dust")):
            with open(self.m.SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(old, f)
            self.assertEqual(self.m.load_settings()["background"], expected)

    def test_support_page_opens_from_the_heart_and_shows_the_library(self):
        w = self.window
        self.pump(lambda: len(w.tiles) == 2)
        w.heart.click()
        self.assertEqual(w.pages.currentIndex(), 4)
        self.assertFalse(any(pivot.isChecked() for pivot in w.pivots))
        self.assertEqual(w.support_facts[0].text(), "2")
        w.pages.widget(4).grab()
        with mock.patch.object(self.m.webbrowser, "open") as opened:
            w._open_donation_page()
        opened.assert_called_once_with(self.m.DONATION_URL)
        w._hint_back()
        self.assertEqual(w.pages.currentIndex(), 0)
        self.assertTrue(w.pivots[0].isChecked())

    def test_the_heart_sends_its_bubbles_only_when_the_window_is_in_view(self):
        w, rise = self.window, self.m.BubbleRise
        with mock.patch.object(self.m, "windows_animations", return_value=True):
            w._send_bubbles()
            self.assertIsNone(w.body.findChild(rise))            # hidden window: later
            w.show()
            w._send_bubbles()
            bubbles = w.body.findChild(rise)
            self.assertIsNotNone(bubbles)
            self.assertTrue(bubbles.testAttribute(self.m.Qt.WA_TransparentForMouseEvents))
            bubbles.grab()
            bubbles.deleteLater()
        w.hide()

    def test_changing_language_stops_the_sound_of_the_old_window(self):
        session = self.window.audio_session = mock.Mock()
        with mock.patch.object(self.m.App, "_toggle_audio") as again:
            self.window._change_language("en" if self.m.netiso_i18n.language() != "en" else "fr")
        self.pump(lambda: session.stop.called)
        session.stop.assert_called_once()
        again.assert_called_once()

    def test_an_empty_games_page_says_what_to_do(self):
        w = self.window
        self.pump(lambda: len(w.tiles) == 2)
        self.assertTrue(w.empty.isHidden())
        w.search.setText("zzzz")
        self.assertFalse(w.empty.isHidden())
        self.assertTrue(w.views.isHidden())
        self.assertEqual(w.empty_text.text(), self.m.tr("qt_empty_filter"))
        w.search.setText("")
        self.assertTrue(w.empty.isHidden())

    def test_console_page_shows_the_overview(self):
        tile = self.window.tiles[0]
        data = {"drives": [("Hdd1", 5.1e9, 233.7e9), ("Usb0", None, None)], "loaded": {"xbdm.xex", "netisohub.xex"},
                "slots": ["Hdd:\\xbdm.xex", "", "Hdd:\\Plugins\\NetISOHub.xex", "", ""],
                "present": {"Hdd:\\xbdm.xex": True}, "hub": ["Hdd:\\JRPC2.xex"], "restart": True,
                "dlc": [{"source": "/x", "title_id": "%08X" % tile.title_id, "file": "f", "size": 2e9}],
                "apps": [{"title": "DashLaunch", "title_id": 0, "folder": "\\App", "executable": "x.xex", "drive": "Hdd1"}],
                "updates": [(tile.name, tile.title_id, 8, 0)]}
        self.window._show_overview(data)
        self.window._show_overview(data)                         # a second reading keeps the tool rows alive
        self.assertTrue(self.window.tool_rows[0].isVisibleTo(self.window.pages.widget(1)))
        texts = " ".join(label.text() for label in self.window.pages.widget(1).findChildren(self.m.QLabel))
        for expected in ("5.1", "NetISOHub", "JRPC2", "DashLaunch", "8", self.m.tr("qt_restart_pending")):
            self.assertIn(expected, texts)
        self.assertIn("5.1", self.window.deck_space.text())          # the free space under the games too
        self.window._show_overview("timed out")
        self.assertEqual(self.window.deck_space.text(), "")

    def test_plugin_editor_opens_inside_the_console_page(self):
        raw = b"[Plugins]\r\nplugin1 = Hdd:\\xbdm.xex\r\n"
        with mock.patch.object(self.m.App, "_refresh_console"):
            self.window._on_plugineditor(("/Hdd1/launch.ini", raw, {"Hdd:\\xbdm.xex": True}, None))
            editor = self.window.plugin_editor
            self.assertTrue(editor.isVisibleTo(self.window.pages.widget(1)))   # in the page, not a window
            self.assertFalse(editor.isWindow())
            self.window._close_plugin_editor()
        self.assertIsNone(self.window.plugin_editor)
        self.assertTrue(self.window.console_scrolls[2].isVisibleTo(self.window.pages.widget(1)))

    def test_settings_tools_open_in_the_page_and_the_log_is_a_window(self):
        w = self.window
        w._edit_logins("logins", self.m.LOGIN_KEYS)
        dialog = w.docked[3]
        self.assertFalse(dialog.isWindow())
        self.assertTrue(dialog.isVisibleTo(w.pages.widget(3)))
        w._show_page(3)
        w._hint_back()                                   # B closes the tool before leaving the page
        self.assertNotIn(3, w.docked)
        self.assertEqual(w.pages.currentIndex(), 3)
        self.assertTrue(w.pages.widget(3).layout().itemAt(1).widget().isVisibleTo(w.pages.widget(3)))
        self.assertTrue(w.log_window.isWindow())
        w.log_toggle.setChecked(True)
        self.assertFalse(w.log_window.isHidden())
        w.log_window.close()
        self.assertFalse(w.log_toggle.isChecked())       # closing the window unticks its switch
        w._log("hello")
        self.assertIn("hello", w.log.toPlainText())

    def test_shelf_draws_the_sharp_cover_when_there_is_one(self):
        carousel, item = self.window.carousel, self.window.grid.item(0)
        big = self.m.QPixmap(self.m.COVER_BIG)
        carousel.big = lambda *_key: big
        carousel.sharp.clear()
        self.assertEqual(carousel._pixmap(item).size(), self.m.COVER_BIG)
        carousel.big = lambda *_key: None                     # no file: the grid's cover
        carousel.sharp.clear()
        self.assertEqual(carousel._pixmap(item).size(), self.m.COVER)

    def test_letter_keys_follow_the_page(self):
        with mock.patch.object(self.m.App, "_capture") as capture:
            self.window._show_page(0)
            self.window._letter("X")
            capture.assert_called_once()

    def test_pages_and_the_last_log_line(self):
        self.window.pivots[2].click()
        self.assertEqual(self.window.pages.currentIndex(), 2)
        self.assertTrue(self.window.capture_button.isVisibleTo(self.window.pages.currentWidget()))
        self.window._show_page(0)
        self.assertTrue(self.window.pivots[0].isChecked())
        self.window._show_log_line("12:00:00  hello <b>")
        self.assertIn("hello &lt;b>", self.window.last_line.text())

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
        box, buttons = self.window._god_box(tile, 1 << 30, [("Hdd1", 10, 99), ("Usb0", 2 << 30, 99), ("Usb1", None, None)])
        self.assertEqual({drive: button.isEnabled() for button, drive in buttons.items()},
                         {"Hdd1": False, "Usb0": True, "Usb1": True})     # too small, fits, unknown
        self.assertIn("2.0", box.text())
        free = {"HDD:\\": 10, "USB0:\\": 2 << 30}
        root = [("Hdd1", True), ("Usb0", True), ("System", True)]
        for picked, folder in ((None, None), ("Usb0", "/Usb0/Games"), ("Hdd1", "/Hdd1/Games")):
            with mock.patch.object(self.m.netiso_xbdm, "drive_space", side_effect=lambda host, drive: (free[drive], 99)), \
                    mock.patch.object(self.m.netiso_console, "list_dir", return_value=root), \
                    mock.patch.object(self.window, "_choose_drive", return_value=picked) as choose, \
                    mock.patch.object(self.m.netiso_console, "connect"), \
                    mock.patch.object(self.m.netiso_godwrite, "install_over_ftp") as install:
                self.window._install_god(tile)
                self.pump(lambda: choose.called and not self.window.busy)
            self.assertEqual(choose.call_args[0][2], [("Hdd1", 10, 99), ("Usb0", 2 << 30, 99)])
            self.assertEqual(install.call_count, len(tile.games) if picked else 0)
            if picked:
                self.assertEqual(install.call_args[0][1:3], (tile.games[-1].path, folder))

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
