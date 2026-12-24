"""NetISO Manager 2.0 window (Qt): pick ISO folders, show the games in Aurora, serve them to the console.

Same engine and same behaviour as NetISOManager.pyw (Tkinter), which stays the
reference until this window does everything it does. Layout: HB's three-column
design, look: HB's UI kit (netiso_qtui).
"""

import ftplib
import json
import multiprocessing
import os
import queue
import socket
import sys
import tempfile
import threading
import time
import webbrowser

import shiboken6
from PySide6.QtCore import QFile, QLocale, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                               QPushButton, QSizePolicy, QSlider, QStackedWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
                               QVBoxLayout, QWidget)

import netiso_audio
import netiso_capture
import netiso_clip
import netiso_console
import netiso_content
import netiso_godwrite
import netiso_homebrew
import netiso_i18n
import netiso_iso
import netiso_network
import netiso_nova
import netiso_player
import netiso_purge
import netiso_server
import netiso_tools
import netiso_view
import netiso_winstart
import netiso_xbdm
from netiso_i18n import tr
from netiso_qtui import (BLUE, COVER, COVER_BIG, G, GAP, GREEN, MARGIN, ORANGE, PAD, RED, SHELF_STYLES, STYLE, CoverCarousel,
                         CoverGrid, Elided, Picture, StatusRing, Toggle, card, collapsible, front_cover, glyph, icon, item_line, meter,
                         placeholder_cover, row, saved_cover, scaled_cover, scaled_covers, scrolled, seg, start, tool, with_icon)
from netiso_intro import Intro
from netiso_scene import SCENES, Background, Panel, SceneButton, windows_animations
from netiso_start import StartPage
from netiso_support import BubbleRise, HeartButton, SupportScene

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.abspath(__file__)
STUB_PATH = os.path.join(APP_DIR, "stub.xex")
SETTINGS_PATH = os.path.join(os.environ.get("APPDATA", APP_DIR), "NetISOManager", "settings.json")
TRACE_PATH = os.path.join(os.path.dirname(SETTINGS_PATH), "server_trace.log")
netiso_iso.CHECKED_PATH = os.path.join(os.path.dirname(SETTINGS_PATH), "checked_isos.json")
netiso_iso.load_checked()
DONATION_URL = "https://ko-fi.com/x360remap"
REPOSITORY = "https://github.com/HB-Agadir/NetISO-Manager"
FEEDBACK_AFTER_MS = 3 * 60 * 1000    # "does it work?" is asked once, this long after the first game starts
SUPPORT_AFTER_MS = 4 * 60 * 1000     # the heart in the bottom bar sends its bubbles once, after this long
DOCS_DIRS = (os.path.join(APP_DIR, "docs"), os.path.join(APP_DIR, "..", "docs"))
WATCH_INTERVAL_MS = 15000
STATUS_INTERVAL_MS = 1000
ADDRESS_CHECK_MS = 5 * 60 * 1000
MARKER_INTERVAL_MS = 8000           # Aurora uses the marker up at each start
REFRESH_PAUSE_S = 180
CLIP_WATCH_MS = 5000      # recording state and clip fetch
CLIP_FETCH_EVERY = 6      # ticks: look for new clips every 30 s even when none is expected
PROMPT_NAMES_MAX = 8
AWAKE_IDLE_S = 600
# shortcut: settings defaults duplicated from NetISOManager.pyw; keep in step until the Tkinter window is removed.
DEFAULTS = {
    "language": "en", "folders": [], "recursive": True, "auto_detect": True, "group_discs": True,
    "fast_read": True, "console_ip": "", "ftp_user": "xboxftp", "ftp_password": "xboxftp",
    "remote_root": "/Hdd1/NetISO", "http_user": "xboxhttp", "http_password": "xboxhttp",
    "console_game_folders": ["/Hdd1/Games"], "autostart_server": True, "welcome_shown": False,
    "active_discs": {}, "xenia_path": "", "update_dismissed": "", "refresh_aurora": True,
    "games_view": "list", "shelf_style": "arc", "cover_width": 120, "background": "waves", "intro": True, "feedback_asked": False, "guide_seen": {}, "log_window": False,
    "clip_quality": "normal", "clip_audio": False, "clip_seconds": 60, "clip_drive": "hdd","view_preset": "small15", "audio_volume": 80, "audio_layout": "", "audio_device": "", "audio_latency": "low", "audio_autostart": False, "capture_format": "console", "packages_prompt": True, "launches": 0,
}
STATE_COLOURS = {"netiso": GREEN, "console": BLUE}
LINKS_CHECK_MS = 15000   # how often the ring asks the console which links answer
CONSOLE_READY_S = 15     # 11 s measured for the plugin to come back to a server that just started
TIP_LAUNCHES = 5   # explanation bubbles on hover for the first launches only, then they would be in the way


def load_settings():
    settings = json.loads(json.dumps(DEFAULTS))
    if not os.path.exists(SETTINGS_PATH):         # first start: the language of Windows when there is one
        code = QLocale.system().name()[:2]
        settings["language"] = code if code in netiso_i18n.LANGUAGES else "en"
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        if saved.pop("waves", True) is False:     # the switch of 2.1.2, before there were several backgrounds
            saved.setdefault("background", "still")
        settings.update(saved)
    except (OSError, ValueError):
        pass
    for key in ("ftp_user", "ftp_password", "http_user", "http_password"):
        if not settings.get(key):
            settings[key] = DEFAULTS[key]  # a login left blank means Aurora's factory one
    return settings


def save_settings(settings):
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    with open(SETTINGS_PATH + ".new", "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
    os.replace(SETTINGS_PATH + ".new", SETTINGS_PATH)    # in one go: a crash while writing keeps the old settings


def gb(size):
    """A size in bytes as text, with the comma French uses."""
    text = tr("qt_tb", size=size / 1e12) if size >= 1e12 else tr("qt_gb", size=size / 1e9)
    return text.replace(".", ",", 1) if netiso_i18n.language() == "fr" else text


def keyboard_focus(root):
    """Buttons take the focus from the Tab key only, so the focus frame shows where the keyboard is and never sticks
    to what the mouse clicked. A line holding a control leaves the focus to the control."""
    for button in root.findChildren(QAbstractButton):
        button.setFocusPolicy(Qt.NoFocus if button.property("holds_control") else Qt.TabFocus)


def local_ip(toward):
    """Address of this PC on the network that reaches the console, or None."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect((toward or "192.168.1.1", 9))
        return probe.getsockname()[0]
    except OSError:
        return None
    finally:
        probe.close()


def ask(parent, text, default_yes=True):
    default = QMessageBox.Yes if default_yes else QMessageBox.No
    return QMessageBox.question(parent, "NetISO Manager", text, defaultButton=default) == QMessageBox.Yes


def video_folder():
    """Where the screenshots and the converted clips go."""
    return os.path.join(os.path.expanduser("~"), "Pictures", "NetISO Manager")


def updates_text(name, status):
    """The lines _check_updates shows for one disc."""
    active = status["active"]
    lines = [name]
    if active:
        lines.append(tr("tu_active", name=active["name"]))
    elif status["tu_files"]:
        lines.append(tr("tu_unknown", files=", ".join(status["tu_files"])))
    else:
        lines.append(tr("tu_none"))
    if status["fetched"] and not active:
        lines.append(tr("tu_fetched", version=status["fetched"]))
    latest = status["latest"]
    if latest is None:
        lines.append(tr("tu_offline"))
    elif latest == 0:
        lines.append(tr("tu_no_online"))
    elif active and active["version"] >= latest:
        lines.append(tr("tu_up_to_date"))
    else:
        lines.append(tr("tu_latest", version=latest))
    dlc = status["dlc"]
    lines.append(tr("tu_dlc", count=len(dlc), names=", ".join(dlc)) if dlc else tr("tu_no_dlc"))
    return "\n".join(lines)


def inform(parent, text, kind="info"):
    {"info": QMessageBox.information, "warning": QMessageBox.warning,
     "error": QMessageBox.critical}[kind](parent, "NetISO Manager", text)


class CoverPicker(QDialog):
    """The covers XboxUnity holds for a game, as they arrive. A double click or OK picks one."""

    MAX_COVERS = 12

    def __init__(self, app, tile):
        super().__init__(app)
        self.setWindowTitle("XboxUnity : %s" % tile.name)
        self.resize(820, 620)
        column = QVBoxLayout(self)
        self.note = QLabel(tr("cover_unity_loading"), objectName="hint")
        column.addWidget(self.note)
        self.covers = CoverGrid(150)
        self.covers.itemDoubleClicked.connect(lambda _item: self.accept())
        column.addWidget(self.covers, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Cancel).setText(tr("cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        column.addWidget(buttons)
        self.images = []

        def work():
            try:
                urls = netiso_content.online_covers(tile.title_id)[:self.MAX_COVERS]
                for front, _thumbnail in urls:
                    app.events.put(("cover_found", (self, netiso_content.fetch(front))))
            except OSError:
                urls = []
            app.events.put(("cover_found", (self, None if urls else b"")))

        threading.Thread(target=work, daemon=True).start()

    def add(self, data):
        """data: a picture, b"" when there is nothing to show, None when all have arrived."""
        if data:
            image = QImage.fromData(data)
            if not image.isNull():
                self.images.append(image)
                self.covers.addItem(QListWidgetItem(QIcon(QPixmap.fromImage(image)), ""))
                if self.covers.currentRow() < 0:
                    self.covers.setCurrentRow(0)
        elif data is None:
            self.note.clear()
        else:
            self.note.setText(tr("cover_unity_none"))

    def chosen(self):
        row = self.covers.currentRow()
        return self.images[row] if 0 <= row < len(self.images) else None


class ConsoleView(QDialog):
    """What is on the console's screen, refreshed as fast as Aurora allows (a picture
    every few seconds: enough to follow a setup from the PC, not a video)."""

    RETRY_SECONDS = 5

    def __init__(self, app, settings):
        super().__init__(app)
        self.setWindowTitle(tr("view_title"))
        self.app = app
        self.open = True
        self.client = netiso_nova.NovaClient(settings["console_ip"], settings["http_user"],
                                             settings["http_password"])
        column = QVBoxLayout(self)
        self.picture = QLabel(alignment=Qt.AlignCenter)
        self.picture.setMinimumSize(640, 360)
        column.addWidget(self.picture, 1)
        self.status = QLabel(tr("view_connecting"), wordWrap=True)
        column.addWidget(self.status)
        self.shot = QPushButton(tr("capture_button"))      # the full-quality screenshot of the main window, saved in Pictures
        self.shot.clicked.connect(app._capture)
        self.host = settings["console_ip"]
        self.live_sink = netiso_view.LatestFrame()
        self.live_session = None
        self.live_seen = 0.0          # when a live frame was last painted: Aurora's web view waits while they come
        self.live_painted = None
        self.live_shown, self.live_stamp = 0, time.time()
        self.note = ""
        self.live_button = QPushButton(tr("view_live"), checkable=True)
        self.live_preset = QComboBox()
        for key in netiso_view.PRESETS:
            busy, megabytes = netiso_view.cost(key)
            self.live_preset.addItem(tr("view_preset_" + key), key)
            self.live_preset.setItemData(self.live_preset.count() - 1, tr("view_preset_cost", busy=busy, mb="%.1f" % megabytes), Qt.ToolTipRole)
        found = self.live_preset.findData(app.settings.get("view_preset", netiso_view.DEFAULT_PRESET))
        self.live_preset.setCurrentIndex(found if found >= 0 else 0)
        self.live_button.toggled.connect(self._toggle_live)
        self.live_preset.currentIndexChanged.connect(self._preset_changed)
        live = QHBoxLayout()
        live.addWidget(self.live_button)
        live.addWidget(self.live_preset, 1)
        column.addLayout(live)
        column.addWidget(self.shot)
        self.paint_timer = QTimer(self)
        self.paint_timer.timeout.connect(self._paint_live)
        self.paint_timer.start(33)
        self.resize(680, 520)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.open:
            if time.time() - self.live_seen < 2.0:    # live frames are coming: Aurora's pictures would only fight them
                time.sleep(0.5)
                continue
            started = time.time()
            try:
                bmp = self.client.capture()
                info = self.client.title()
                width = netiso_nova.struct.unpack_from("<i", bmp, 18)[0]
                image = netiso_nova.bmp_to_ppm(bmp, 2 if width > 800 else 1)
                self.app.events.put(("view", (self, image, info, time.time() - started)))
            except netiso_nova.Unauthorized:
                self.app.events.put(("view", (self, None, tr("view_unauthorized"), 0)))
                time.sleep(self.RETRY_SECONDS)
            except (netiso_nova.NovaError, KeyError, ValueError, netiso_nova.struct.error) as error:
                self.app.events.put(("view", (self, None, tr("view_unreachable", error=error), 0)))
                time.sleep(self.RETRY_SECONDS)

    # ---- live mode: the module streams the screen over TCP; Aurora's web view stays the fallback ----

    def _toggle_live(self, on):
        if on:
            if self.live_session:
                return
            host = self.host
            if self.app.audio_session:
                self.note = tr("view_play_pc")
            if self.app.server.status()[0]:
                self.app._log(tr("view_netiso_hint"))
            try:
                self.live_session = netiso_view.make_session(
                    host, local_ip(host), self.live_sink, lambda kind, text: self.app.events.put(("viewlive", (self, kind, text))),
                    lambda: self.live_preset.currentData() or netiso_view.DEFAULT_PRESET)
            except OSError as error:
                self.app._log(tr("view_live_failed", error=error))
                self.live_button.blockSignals(True)
                self.live_button.setChecked(False)
                self.live_button.blockSignals(False)
        else:
            session, self.live_session = self.live_session, None
            if session:
                threading.Thread(target=session.stop, daemon=True).start()
            self.note = ""
            self.live_seen = 0.0

    def _preset_changed(self, _index=None):
        key = self.live_preset.currentData() or netiso_view.DEFAULT_PRESET
        self.app.settings["view_preset"] = key
        save_settings(self.app.settings)
        if self.live_session:        # the module reads the preset when it starts: stop it and ask again
            self._toggle_live(False)
            self._toggle_live(True)

    def _paint_live(self):
        frame = self.live_sink.take()
        if frame is None or frame.seq == self.live_painted or not self.open:
            return
        self.live_painted = frame.seq
        image = QImage(frame.rgb565_native(), frame.width, frame.height, frame.width * 2, QImage.Format_RGB16).copy()
        self.picture.setPixmap(QPixmap.fromImage(image).scaled(self.picture.size(), Qt.KeepAspectRatio, Qt.FastTransformation))
        now = time.time()
        self.live_seen = now
        self.live_shown += 1
        if now - self.live_stamp >= 1.0:
            fps = self.live_shown / (now - self.live_stamp)
            self.live_shown, self.live_stamp = 0, now
            text = tr("view_live_status", fps="%.0f" % fps, size="%dx%d" % (frame.width, frame.height))
            self.status.setText((self.note + "  " if self.note else "") + text)

    def live_event(self, kind, text):
        if kind == "down":
            self.app._log(tr("view_live_down", reason=text))
        elif kind == "recovered":
            self.app._log(tr("view_live_recovered"))
        elif kind == "connected":
            self.app._log(tr("view_live_connected", host=text))

    def show_capture(self, image, info, seconds):
        if not self.open or time.time() - self.live_seen < 2.0:
            return
        if image is None:
            self.status.setText(info)
            return
        pixmap = QPixmap()
        pixmap.loadFromData(image[2], "PPM")
        self.picture.setPixmap(pixmap.scaled(self.picture.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        title_id = str(info.get("titleid", ""))
        where = (tr("view_in_aurora") if title_id in ("", "0x00000000")
                 else tr("view_in_game", titleid=title_id.replace("0x", "")))
        self.status.setText(tr("view_status", title=where, seconds=seconds))

    def done(self, result):
        self.open = False
        self.paint_timer.stop()
        self._toggle_live(False)
        self.app.view = None
        super().done(result)


class ChecksWindow(QDialog):
    """Results of the setup test, one line per check, with the report buttons."""

    COLOURS = {"ok": GREEN, "warn": ORANGE, "fail": RED}
    MARKS = {"ok": "OK", "warn": "!", "fail": "X"}

    def __init__(self, app):
        super().__init__(app)
        self.setWindowTitle(tr("check_title"))
        self.app = app
        column = QVBoxLayout(self)
        self.text = QTextBrowser()
        self.text.setStyleSheet("font-family: 'Segoe UI'; font-size: 10pt;")
        self.text.setPlainText(tr("check_running"))
        column.addWidget(self.text, 1)
        buttons = QHBoxLayout()
        for key, action in (("report_button", app._copy_report), ("issue_button", app._report_issue)):
            button = QPushButton(tr(key))
            button.clicked.connect(action)
            buttons.addWidget(button)
        column.addLayout(buttons)
        self.resize(760, 420)

    def show_results(self, results):
        html = ["<p><b style='color:%s'>[%s]</b> %s</p>" % (self.COLOURS[s], self.MARKS[s], line)
                for s, line in results]
        counts = {k: sum(1 for s, _ in results if s == k) for k in self.COLOURS}
        html.append("<p>%s</p>" % tr("check_done", **counts))
        self.text.setHtml("".join(html))

    def done(self, result):
        self.app.checks_window = None
        super().done(result)


class PluginEditor(QDialog):
    """The five DashLaunch plugin slots of launch.ini: reorder, empty, add a plugin from the PC, save with a backup."""

    def __init__(self, app, ini_path, raw, present, hub_raw=None):
        super().__init__(app)
        self.app, self.ini_path, self.raw, self.present = app, ini_path, raw, dict(present)
        self.hub_raw = hub_raw          # plugins.ini as read from the console, None when there is none
        self.setWindowTitle(tr("plugins_editor_title", path=ini_path))
        column = QVBoxLayout(self)
        self.table = QTableWidget(netiso_content.PLUGIN_SLOTS, 2)
        self.table.setHorizontalHeaderLabels([tr("plugins_col_path"), tr("plugins_col_state")])
        self.table.setVerticalHeaderLabels(["plugin%d" % i for i in range(1, netiso_content.PLUGIN_SLOTS + 1)])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.verticalHeader().setMinimumWidth(70)
        self.table.setCornerButtonEnabled(False)
        self.table.setMinimumHeight(34 * netiso_content.PLUGIN_SLOTS + 52)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemChanged.connect(self.refresh)
        column.addWidget(self.table)
        self.problems = QLabel()
        self.problems.setWordWrap(True)
        column.addWidget(self.problems)
        buttons = QGridLayout()
        for i, (key, action) in enumerate((("plugins_up", lambda: self.move(-1)), ("plugins_down", lambda: self.move(1)),
                            ("plugins_clear", self.clear), ("plugins_add_pc", self.add_from_pc),
                            ("plugins_restore", lambda: app._restore_launch_ini(self)),
                            ("plugins_save", lambda: app._save_plugins(self)))):
            button = QPushButton(tr(key), objectName="play" if key == "plugins_save" else "")
            button.clicked.connect(action)
            buttons.addWidget(button, i // 3, i % 3)
        column.addLayout(buttons)
        self.hub_title = QLabel()
        column.addWidget(self.hub_title)
        self.hub = QListWidget()
        self.hub.setDragDropMode(QAbstractItemView.InternalMove)
        self.hub.model().rowsMoved.connect(self.refresh)
        self.hub.itemChanged.connect(self.refresh)
        column.addWidget(self.hub)
        hub_buttons = QHBoxLayout()
        self.hub_buttons = []
        for key, action in (("hub_add_pc", lambda: self.add_from_pc(to_hub=True)), ("hub_remove", self.hub_remove),
                            ("hub_install", lambda: self.add_from_pc(hub_file=True))):
            button = QPushButton(tr(key))
            button.clicked.connect(action)
            hub_buttons.addWidget(button)
            self.hub_buttons.append(button)
        hub_buttons.addStretch(1)
        column.addLayout(hub_buttons)
        for entry in netiso_content.hub_entries((hub_raw or b"").decode("latin-1")):
            self.hub_add(entry)
        self.set_values(netiso_content.plugin_slots(raw.decode("latin-1")))
        self.table.selectRow(0)
        self.resize(820, 560)

    def hub_values(self):
        return [self.hub.item(i).text().strip() for i in range(self.hub.count()) if self.hub.item(i).text().strip()]

    def hub_add(self, entry):
        item = QListWidgetItem(entry)
        item.setFlags(item.flags() | Qt.ItemIsEditable)
        self.hub.addItem(item)

    def hub_remove(self):
        row = self.hub.currentRow()
        if row >= 0:
            self.hub.takeItem(row)
            self.refresh()

    def values(self):
        return [(self.table.item(row, 0).text() if self.table.item(row, 0) else "").strip()
                for row in range(self.table.rowCount())]

    def set_values(self, values):
        self.table.blockSignals(True)
        for row, path in enumerate(values):
            self.table.setItem(row, 0, QTableWidgetItem(path))
            state = QTableWidgetItem()
            state.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(row, 1, state)
        self.table.blockSignals(False)
        self.refresh()

    def refresh(self, *_):
        self.table.blockSignals(True)
        for row, path in enumerate(self.values()):
            known = self.present.get(path)
            text, colour = ((tr("plugins_empty"), "#8a9599") if not path else (tr("apps_missing"), RED) if known is False
                            else (tr("apps_present"), GREEN) if known else (tr("plugins_unchecked"), ORANGE))
            self.table.item(row, 1).setText(text)
            self.table.item(row, 1).setForeground(QColor(colour))
        self.table.blockSignals(False)
        problems = netiso_content.plugin_conflicts(self.values(), self.present)
        has_hub = netiso_content.hub_slot(self.values()) is not None
        if has_hub:
            problems += netiso_content.hub_conflicts(self.values(), self.hub_values(), self.present)
        self.hub_title.setText(tr("hub_title_on" if has_hub else "hub_title_off"))
        self.hub.setEnabled(has_hub)
        self.hub_buttons[0].setEnabled(has_hub)
        self.hub_buttons[1].setEnabled(has_hub)
        self.hub_buttons[2].setVisible(not has_hub)
        self.problems.setText("\n".join(problems) if problems else tr("plugins_no_problem"))
        self.problems.setStyleSheet("color: %s;" % (RED if problems else GREEN))

    def move(self, step):
        row = self.table.currentRow()
        other = row + step
        if row < 0 or not 0 <= other < self.table.rowCount():
            return
        values = self.values()
        values[row], values[other] = values[other], values[row]
        self.set_values(values)
        self.table.selectRow(other)

    def clear(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.item(row, 0).setText("")

    def add_from_pc(self, to_hub=False, hub_file=False):
        """A .xex from the PC (or the hub shipped with the app) goes to a drive's Plugins folder, then in a slot
        or, to_hub, at the end of the hub's list."""
        if hub_file:
            path = netiso_console.bundled_plugin(netiso_content.HUB_NAME)
            if path is None:
                inform(self, tr("plugin_missing", path=netiso_content.HUB_NAME), "error")
                return
        else:
            path, _ = QFileDialog.getOpenFileName(self, tr("plugins_pick"), "", "Xbox 360 (*.xex)")
        if not path:
            return
        box = QMessageBox(QMessageBox.Question, "NetISO Manager", tr("plugins_where"), parent=self)
        hdd = box.addButton(tr("drive_hdd"), QMessageBox.AcceptRole)
        usb = box.addButton(tr("drive_usb", drive="Usb0"), QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        device = {hdd: "Hdd:", usb: "Usb:"}.get(box.clickedButton())
        if device:
            self.app._upload_plugin(self, path, device, None if to_hub else max(self.table.currentRow(), 0))

    def placed(self, row, ini_path):
        """A plugin copied from the PC goes in the chosen slot, or the first empty one when that is taken;
        row None: at the end of the hub's list."""
        self.present[ini_path] = True
        if row is None:
            self.hub_add(ini_path)
            self.refresh()
            return
        values = self.values()
        if values[row] and "" in values:
            row = values.index("")
        self.present[ini_path] = True
        values[row] = ini_path
        self.set_values(values)
        self.table.selectRow(row)


LOGIN_KEYS = (("ftp_user", False), ("ftp_password", True), ("http_user", False), ("http_password", True))
FOLDER_KEYS = (("remote_root", False), ("console_folders", False))


class LogWindow(QWidget):
    """The log as a small window of its own; closing it unticks its switch in the settings."""

    closed = Signal()

    def __init__(self, app):
        super().__init__(app, Qt.Tool)
        self.setObjectName("logwindow")

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)


class LoginsDialog(QDialog):
    """Some console settings: the FTP and web logins, or the tiles folder and the
    console's game folders."""

    def __init__(self, app, title, keys):
        super().__init__(app)
        self.setWindowTitle(title)
        s = app.settings
        form = QFormLayout(self)
        self.fields = {}
        for key, secret in keys:
            value = "; ".join(s["console_game_folders"]) if key == "console_folders" else s[key]
            field = QLineEdit(value)
            if secret:
                field.setEchoMode(QLineEdit.Password)
            form.addRow(tr(key), field)
            self.fields[key] = field
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Cancel).setText(tr("cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        values = {key: field.text() for key, field in self.fields.items()
                  if key not in ("remote_root", "console_folders")}
        if "remote_root" in self.fields:
            values["remote_root"] = self.fields["remote_root"].text().strip()
            values["console_game_folders"] = [x.strip() for x in self.fields["console_folders"].text().split(";")
                                              if x.strip()]
        return values


class App(QMainWindow):
    def __init__(self, minimized=False):
        super().__init__()
        self.setWindowTitle("NetISO Manager " + netiso_tools.APP_VERSION)
        self.setWindowIcon(icon_file())
        self.resize(1586, 992)
        self.setMinimumSize(1200, 700)
        self.settings = load_settings()
        netiso_i18n.set_language(self.settings["language"])
        self.tiles = []
        self.states = {}
        self.events = queue.Queue()
        self.server = netiso_server.NetIsoServer(self._server_event)
        self.busy = False
        self.scanned = None
        self.last_seen = None
        self.prompt_next_scan = False
        self.last_bytes = 0
        self.view = None
        self.shot_window = None
        self.pending_packages = None   # (settings, packages) found at the last sending of the tiles
        self.checks_window = None
        self.last_checks = []
        self.awake = False
        self.last_read_at = 0.0
        self.checked_ip = None
        self.public_warned = False
        self.marker_written = False
        self.marker_busy = False
        self.last_refresh = 0.0
        self.covers_busy = False
        self.log_history = []
        self.console_seen = False       # the console's plugin has reached this PC since the start
        self.played = ""                # the first game the console mounted since the start
        self.start_results = None       # what the setup test said, for the first-installation page
        self.start_busy = False
        self.start_error = ""           # why the last plugin installation stopped
        self._build()
        self.settings["launches"] = self.settings.get("launches", 0) + 1
        save_settings(self.settings)
        if self.settings["launches"] <= TIP_LAUNCHES:
            self._add_tips()
        self._timer(100, self._drain_events, repeat=True)
        self._timer(WATCH_INTERVAL_MS, self._watch, repeat=True)
        self._timer(STATUS_INTERVAL_MS, self._show_playing, repeat=True)
        self._timer(ADDRESS_CHECK_MS, self._check_address, repeat=True)
        self._timer(LINKS_CHECK_MS, self._check_links, repeat=True)
        self._timer(SUPPORT_AFTER_MS, self._send_bubbles)
        QTimer.singleShot(1500, self._check_links)
        QTimer.singleShot(3000, self._check_address)
        if not self.settings["console_ip"]:
            QTimer.singleShot(1500, lambda: self._find_console(quiet=True))
        self._timer(MARKER_INTERVAL_MS, self._keep_marker, repeat=True)
        if self.settings["folders"]:
            known = netiso_iso.recall(self._library_path(), self._library_made_with(self.settings))
            if known:
                self._show_tiles(known, [], None)     # last time's games at once; the disks are read behind
                QTimer.singleShot(3000, self._scan)       # after the opening: reading would make it stutter
            else:
                self._scan()
        if self.settings["autostart_server"]:
            self._autostart_server()
        threading.Thread(target=self._look_for_update, daemon=True).start()
        threading.Thread(target=netiso_player.preload, daemon=True).start()
        if minimized:
            self.showMinimized()
        elif not self.settings["welcome_shown"]:
            QTimer.singleShot(800, self._welcome)

    def _add_tips(self):
        targets = [(self.game_buttons[0], "tip_next_disc"),
                   (self.push_button, "tip_sync"), (self.server_toggle, "tip_server"), (self.find_button, "tip_find"),
                   (self.recursive, "tip_subfolders"), (self.auto_detect, "tip_autodetect"),
                   (self.group_discs, "tip_group_discs"), (self.fast_read, "tip_fast_read"),
                   (self.capture_button, "tip_capture"),
                   (self.record_button, "tip_record"), (self.audio_toggle, "tip_audio")]
        targets += zip(self.tool_rows, ("tip_test", "tip_setup", "tip_view", "tip_xbla", "tip_dlc_backup", "tip_packages", "tip_homebrew"))
        for widget, key in targets:
            widget.setToolTip(tr(key))

    def _timer(self, ms, action, repeat=False):
        timer = QTimer(self, interval=ms, singleShot=not repeat)
        timer.timeout.connect(action)
        timer.start()
        return timer

    # ---- layout

    def _build(self):
        body = self.body = Background(self.settings["background"])
        root = QVBoxLayout(body)
        root.setSpacing(GAP)
        root.setContentsMargins(0, 0, 0, 0)
        self.pages = QStackedWidget()
        self.docks, self.docked = {}, {}       # page -> (holder, its scroll area, what it hides); page -> tool shown
        self.pages.addWidget(self._games())
        self.pages.addWidget(self._console_page())
        self.pages.addWidget(self._capture_page())
        self.pages.addWidget(self._settings_page())
        self.pages.addWidget(self._support_page())
        header = self._header()
        self.start_page = StartPage(self)
        self.pages.addWidget(self.start_page)
        root.addWidget(header)
        root.addWidget(self.pages, 1)
        root.addWidget(self._feedback_bar())
        status = self._status_bar()
        root.addWidget(status)
        self.around_games = (header, status)   # hidden in full screen
        self.focused = False
        self.setCentralWidget(body)
        for line in self.log_history:
            self._show_log_line(line)
        self._refresh_pc_ip()
        self._show_server_state()
        self._set_busy(self.busy)
        keyboard_focus(body)
        self.views.currentWidget().setFocus()
        self._fit_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_width()

    def _fit_width(self):
        """In a small window the free space of the console leaves its place to the game's actions (it stays on the
        console page)."""
        if hasattr(self, "deck_space"):
            self.deck_space.setVisible(self.width() >= 1420)

    def _header(self):
        """Name on the left, the four pages in a glass pill in the middle, the console's state on the right."""
        box = QWidget()
        line = QHBoxLayout(box)
        line.setContentsMargins(MARGIN, 16, MARGIN, 0)
        brand = QLabel('<span style="color:%s; font-weight:600">net</span>iso manager' % GREEN, objectName="brand",
                       alignment=start())
        line.addWidget(brand, 1)
        pill = Panel(21)
        pivots = QHBoxLayout(pill)
        pivots.setContentsMargins(4, 4, 4, 4)
        pivots.setSpacing(2)
        self.pivots = []
        for index, key in enumerate(("qt_nav_games", "qt_nav_console", "qt_nav_capture", "qt_nav_settings")):
            button = QPushButton(tr(key), objectName="pivot", checkable=True, autoExclusive=True,
                                 checked=index == 0)
            button.clicked.connect(lambda _on, i=index: self._show_page(i))
            pivots.addWidget(button)
            self.pivots.append(button)
        line.addWidget(pill)
        state = QHBoxLayout()
        state.setSpacing(12)
        state.addStretch()
        self.ring_text = QLabel(alignment=Qt.AlignRight | Qt.AlignVCenter)
        state.addWidget(self.ring_text)
        self.ring = StatusRing()
        self.ring.setToolTip(tr("qt_ring_tip"))
        state.addWidget(self.ring)
        line.addLayout(state, 1)
        self.links = {"server": None, "plugin": None, "ftp": None, "xbdm": None}
        return box

    def _show_ring(self):
        links = self.links
        links["server"] = self.server.running
        self.ring.set_states([links["server"], links["plugin"], links["ftp"], links["xbdm"]])
        ready = links["ftp"]   # the console answers; the ring shows the server apart
        self.ring_text.setText("<b>%s</b><br><span style='color:#a3ada5; font-size:9.5pt'>%s</span>" % (
            tr("qt_xbox_ready") if ready else tr("qt_xbox_unknown") if links["ftp"] is None else tr("qt_xbox_missing"),
            self.console_ip.text().strip() or tr("qt_no_address")))

    def _check_links(self):
        """Every few seconds: does the console answer on FTP and xbdm, and runs the NetISO plugin? (for the ring)"""
        host = self.console_ip.text().strip()
        if not host or getattr(self, "links_busy", False):
            self._show_ring()
            return
        self.links_busy = True

        def work():
            ftp = netiso_tools.ftp_answers(host)
            modules = netiso_content.loaded_modules(host) if ftp else None
            plugin = None if modules is None else any(name.startswith("netiso") for name in modules)
            self.events.put(("links", {"ftp": ftp, "xbdm": modules is not None, "plugin": plugin}))

        threading.Thread(target=work, daemon=True).start()

    def _on_links(self, links):
        self.links_busy = False
        came_back = links["ftp"] and not self.links.get("ftp")
        self.links.update(links)
        self._show_ring()
        if came_back:
            self._refresh_console()

    def _sources(self):
        box, column = card(G["folder"], tr("qt_sources"))
        self.folder_list = QListWidget()
        self.folder_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.folder_list.setMinimumHeight(140)
        for folder in self.settings["folders"]:
            self.folder_list.addItem(QListWidgetItem(icon(G["folder"], "#f2c14e"), folder))
        column.addWidget(self.folder_list, 1)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        add = with_icon(QPushButton(tr("add_folder")), G["add_folder"], GREEN)
        add.clicked.connect(self._add_folder)
        remove = QPushButton(tr("remove"))
        remove.clicked.connect(self._remove_folder)
        remove.setEnabled(False)
        self.folder_list.itemSelectionChanged.connect(
            lambda: remove.setEnabled(bool(self.folder_list.selectedItems())))
        refresh = with_icon(QPushButton(tr("refresh")), G["refresh"])
        refresh.clicked.connect(lambda: self._scan())
        for button in (add, remove):
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(refresh)
        column.addLayout(buttons)
        self.recursive = Toggle(checked=self.settings["recursive"])
        self.recursive.toggled.connect(lambda _on: self._scan())
        self.auto_detect = Toggle(checked=self.settings["auto_detect"])
        column.addWidget(row(G["folder"], tr("qt_subfolders"), self.recursive))
        column.addWidget(row(G["refresh"], tr("qt_autodetect"), self.auto_detect))
        return box

    def _games(self):
        """The games page: filters and views on top, the games, then the chosen game's details and actions."""
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(MARGIN, 0, MARGIN, 0)
        column.setSpacing(12)
        tools = QHBoxLayout()
        tools.setSpacing(12)
        tools.addStretch()
        kinds, self.kind_buttons = seg([tr("qt_filter_all"), tr("qt_filter_arcade"), tr("qt_filter_multi")])
        self.kind = 0
        for index, button in enumerate(self.kind_buttons):
            button.clicked.connect(lambda _on, i=index: self._set_kind(i))
        tools.addWidget(kinds)
        views, view_buttons = seg([tr("qt_view_shelf"), tr("qt_view_grid"), tr("qt_view_list")],
                                  {"carousel": 0, "tiles": 1}.get(self.settings["games_view"], 2))
        for button, (index, mode) in zip(view_buttons, ((2, "carousel"), (1, "tiles"), (0, "list"))):
            button.clicked.connect(lambda _on, i=index, m=mode: self._set_view(i, m))
        tools.addWidget(views)
        self.style_button = QPushButton(objectName="small", toolTip=tr("qt_shelf_style"))
        self.style_button.setMinimumWidth(140)      # the row does not move from one name to the other
        styles = QMenu(self.style_button)
        for name in SHELF_STYLES:
            styles.addAction(tr("qt_shelf_" + name), lambda n=name: self._set_shelf_style(n))
        self.style_button.setMenu(styles)
        tools.addWidget(self.style_button)
        self.search = QLineEdit(placeholderText=tr("qt_search"), objectName="search")
        self.search.addAction(icon(G["search"], "#a3ada5"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(240)
        self.search.textChanged.connect(self._filter_games)
        tools.addWidget(self.search)
        self.zoom = QSlider(Qt.Horizontal, minimum=CoverGrid.MIN_WIDTH, maximum=CoverGrid.MAX_WIDTH,
                            value=self.settings["cover_width"], toolTip=tr("qt_cover_size"))
        self.zoom.setFixedWidth(110)
        self.zoom.valueChanged.connect(self._zoom_covers)
        self.zoom_icon = glyph(G["zoom"], "chevron")
        self.zoom_icon.setToolTip(tr("qt_cover_size"))
        tools.addWidget(self.zoom_icon)
        tools.addWidget(self.zoom)
        self.focus_button = QPushButton(objectName="view", toolTip=tr("qt_focus"))
        self.focus_button.setAccessibleName(tr("qt_focus"))
        self.focus_button.setIcon(icon(G["fullscreen"]))
        self.focus_button.clicked.connect(self._toggle_focus)
        tools.addWidget(self.focus_button)
        tools.addStretch()
        column.addLayout(tools)
        self.counts = QLabel(objectName="hint")   # the numbers now sit in the filter buttons; kept for the log
        self.counts.hide()
        if not hasattr(self, "shortcuts"):   # the window is rebuilt when the language changes
            self.shortcuts = [QShortcut(QKeySequence("F11"), self, activated=self._toggle_focus),
                              QShortcut(QKeySequence("Escape"), self, activated=self._escape)]

        keys = ("col_game", "col_disc", "col_size", "col_title", "col_folder", "col_state")
        self.table = QTableWidget(0, len(keys) + 1)
        self.table.setHorizontalHeaderLabels([""] + [tr(k) for k in keys])
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.setTextElideMode(Qt.ElideMiddle)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(lambda: self._select(self.table.currentRow()))
        self.grid = CoverGrid(self.settings["cover_width"], on_zoom=self.zoom.setValue)
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._grid_menu)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._table_menu)
        self.grid.itemSelectionChanged.connect(lambda: self._select(self.grid.currentRow()))
        self.views = QStackedWidget()
        self.views.addWidget(self.table)
        self.views.addWidget(self.grid)
        self.carousel = CoverCarousel(self.grid)
        self.carousel.big = self._sharp_cover
        self.carousel.set_style(self.settings["shelf_style"])
        self.carousel.menu_requested.connect(lambda row, where: self._game_menu(self.tiles[row], where))
        self.views.addWidget(self.carousel)
        self.views.setCurrentIndex({"tiles": 1, "carousel": 2}.get(self.settings["games_view"], 0))
        self._show_zoom()
        column.addWidget(self.views, 1)
        column.addWidget(self._no_games(), 1)

        self.deck = Panel()
        deck = QHBoxLayout(self.deck)
        deck.setContentsMargins(PAD, 12, PAD, 12)
        deck.setSpacing(8)
        self.game_meta = QLabel(objectName="sub")
        self.game_meta.setMinimumWidth(200)
        deck.addWidget(self.game_meta)
        deck.addStretch()
        on_game = lambda action: lambda: (self._selected_tile() and action(self._selected_tile()))
        self.play_button = with_icon(QPushButton(tr("qt_act_play"), objectName="play"), G["play"], "white")
        self.play_button.clicked.connect(on_game(self._play_on_console))
        deck.addWidget(self.play_button)
        self.deck_buttons = {}
        for key, name, label, action in (("capture", G["screen"], "qt_act_capture", self._capture),
                                         ("clip", G["video"], "qt_act_clip", self._toggle_record),
                                         ("tile", G["tiles"], "qt_act_tile", on_game(self._send_tile)),
                                         ("disc", G["disc"], "next_disc", self._next_disc),
                                         ("god", G["download"], "qt_act_install", on_game(self._install_god)),
                                         ("more", G["chevron"], "qt_act_more", self._more_menu)):
            button = with_icon(QPushButton(tr(label)), name)
            button.clicked.connect(action)
            deck.addWidget(button)
            self.deck_buttons[key] = button
        self.game_buttons = [self.deck_buttons["disc"], self.deck_buttons["more"]]
        deck.addStretch()
        self.deck_space = QLabel(objectName="sub", alignment=Qt.AlignRight | Qt.AlignVCenter)
        self.deck_space.setMinimumWidth(200)
        deck.addWidget(self.deck_space)
        column.addWidget(self.deck)
        self._fill_tree()
        return page

    def _no_games(self):
        """What the games page shows when there is nothing to show: what to do, instead of an empty window."""
        self.empty = QWidget()
        around = QVBoxLayout(self.empty)
        box = Panel()
        box.setFixedWidth(480)
        column = QVBoxLayout(box)
        column.setContentsMargins(32, 32, 32, 32)
        column.setSpacing(16)
        column.addWidget(glyph(G["folder"]), 0, Qt.AlignHCenter)
        self.empty_text = QLabel(alignment=Qt.AlignCenter, wordWrap=True)
        column.addWidget(self.empty_text)
        self.empty_button = with_icon(QPushButton(tr("add_folder"), objectName="play"), G["add_folder"], "white")
        self.empty_button.clicked.connect(self._add_folder)
        column.addWidget(self.empty_button, 0, Qt.AlignHCenter)
        self.empty_start = QPushButton(tr("start_title"))
        self.empty_start.clicked.connect(lambda: self._show_page(5))
        column.addWidget(self.empty_start, 0, Qt.AlignHCenter)
        around.addStretch()
        around.addWidget(box, 0, Qt.AlignHCenter)
        around.addStretch()
        return self.empty

    def _show_empty(self, shown):
        """shown: how many games the filters leave."""
        self.empty.setVisible(not shown)
        self.views.setVisible(bool(shown))
        self.deck.setVisible(bool(shown))
        no_folder = not self.settings["folders"]
        self.empty_button.setVisible(no_folder or (not self.tiles and self.scanned is not None))
        self.empty_start.setVisible(no_folder)
        self.empty_text.setText(tr("qt_empty_filter") if self.tiles else tr("qt_empty_start") if no_folder
                                else tr("qt_empty_scanning") if self.scanned is None else tr("no_games"))

    def _more_menu(self):
        tile = self._selected_tile()
        if tile:
            button = self.deck_buttons["more"]
            self._game_menu(tile, button.mapToGlobal(button.rect().bottomLeft()))

    def _set_kind(self, kind):
        self.kind = kind
        self._filter_games(self.search.text())

    def _show_game(self, tile):
        """The line under the games: where the chosen game is read from, and which actions fit it."""
        if tile is None:
            self.game_meta.setText("")
            return
        size = sum(game.size for game in tile.games)
        on_console = self.states.get(tile.name) == "console"
        xbla = any(game.is_xbla for game in tile.games)
        where = (tr("qt_meta_console") if on_console else tr("qt_meta_arcade") if xbla else tr("qt_meta_network"))
        detail = (tr("qt_meta_discs", count=len(tile.games)) + ", " if tile.multi_disc else "") + gb(size)
        self.game_meta.setText("<b style='color:#e8ede9'>%s</b><br>%s" % (where, detail))
        self.deck_buttons["disc"].setVisible(tile.multi_disc)
        self.deck_buttons["god"].setVisible(not on_console and not xbla)

    def _play_on_console(self, tile):
        """Sends the tile when the console lacks it, then asks Aurora to start it (Aurora's web server)."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        try:
            with open(STUB_PATH, "rb") as f:
                stub = f.read()
        except OSError as error:
            inform(self, tr("stub_missing", error=error), "error")
            return
        if not self.server.running:
            self._toggle_server()
        self._set_busy(True)
        self._log(tr("qt_launching", name=tile.name))

        def work():
            try:
                if self.states.get(tile.name) != "netiso":
                    netiso_console.send_one(settings, tile, stub)
                folder = "/" + settings["remote_root"].strip("/") + "/" + tile.name
                self.server.console_ready.wait(CONSOLE_READY_S)
                netiso_content.launch_on_console(settings["console_ip"], settings["http_user"],
                                                 settings["http_password"], folder)
                result = tr("qt_launched", name=tile.name)
            except (netiso_console.ConsoleError, netiso_iso.IsoError, netiso_nova.NovaError, OSError) as error:
                result = tr("qt_launch_failed", error=error)
            self.events.put(("launched", result))

        threading.Thread(target=work, daemon=True).start()

    def _on_launched(self, text):
        self._set_busy(False)
        self._log(text)

    def _page(self, *columns):
        """A page: its cards side by side, each column scrolling on its own."""
        page = QWidget()
        line = QHBoxLayout(page)
        line.setContentsMargins(MARGIN, 0, MARGIN, 0)
        line.setSpacing(GAP)
        for stretch, cards in columns:
            holder = QWidget(objectName="transparent")
            stack = QVBoxLayout(holder)
            stack.setContentsMargins(0, 0, 0, 0)
            stack.setSpacing(GAP)
            for card_ in cards:
                stack.addWidget(card_)
            stack.addStretch()
            line.addWidget(scrolled(holder), stretch)
        return page

    def _console_page(self):
        """Address, server and sync on top; then storage, plugins, updates and apps read from the console."""
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(MARGIN, 0, MARGIN, 0)
        column.setSpacing(GAP)
        bar = Panel()
        links = QVBoxLayout(bar)
        links.setContentsMargins(PAD, 16, PAD, 12)
        links.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(12)
        self.console_state = QLabel()
        self.console_ip = QLineEdit(self.settings["console_ip"], placeholderText=tr("console_ip"))
        self.console_ip.setAccessibleName(tr("console_ip"))
        self.console_ip.setFixedWidth(180)
        top.addWidget(self.console_ip)
        self.find_button = QPushButton(tr("find_button"))
        self.find_button.clicked.connect(self._find_console)
        top.addWidget(self.find_button)
        top.addWidget(self.console_state)
        top.addStretch()
        self.refresh_console_button = with_icon(QPushButton(tr("qt_refresh_console")), G["refresh"])
        self.refresh_console_button.clicked.connect(self._refresh_console)
        top.addWidget(self.refresh_console_button)
        self.push_button = with_icon(QPushButton(tr("sync_button"), objectName="sync"), G["sync"], "white")
        self.push_button.clicked.connect(self._push)
        top.addWidget(self.push_button)
        links.addLayout(top)
        info = QHBoxLayout()
        info.setSpacing(12)
        self.playing = Elided(tr("nothing_playing"), objectName="sub")
        self.pc_ip = QLabel(objectName="sub")
        info.addWidget(self.pc_ip)
        info.addSpacing(12)
        info.addWidget(self.playing, 1)
        self.fast_read = Toggle(tr("qt_fast_loading"), checked=self.settings["fast_read"])
        info.addWidget(self.fast_read)
        info.addSpacing(12)
        self.server_state = QLabel()
        info.addWidget(self.server_state)
        self.server_toggle = Toggle()
        self.server_toggle.setAccessibleName(tr("qt_server"))
        self.server_toggle.clicked.connect(self._toggle_server)
        info.addWidget(self.server_toggle)
        links.addLayout(info)
        column.addWidget(bar)

        strip = QHBoxLayout()
        strip.setSpacing(12)
        self.tool_rows = []
        # plugins, applications and storage are on this page already: no tool for them
        for name, key, action in ((G["list"], "qt_tool_test", self._test_setup),
                                  (G["bolt"], "qt_tool_setup", lambda: self._setup()),
                                  (G["screen"], "qt_tool_view", self._open_view),
                                  (G["destination"], "qt_tool_xbla", self._copy_packages_from_pc),
                                  (G["download"], "qt_tool_dlc", self._backup_dlc),
                                  (G["disc"], "qt_tool_packages", self._show_packages),
                                  (G["pad"], "qt_tool_homebrew", self._show_homebrew)):
            button = tool(name, tr(key))
            button.clicked.connect(action)
            strip.addWidget(button, 1)
            self.tool_rows.append(button)
        self.test_button, self.setup_button = self.tool_rows[:2]
        column.addLayout(strip)

        columns = QHBoxLayout()
        columns.setSpacing(GAP)
        self.console_columns, self.console_scrolls = [], []
        for name, key in ((G["drive"], "qt_storage"), (G["wrench"], "qt_plugins_ini"), (G["download"], "qt_updates_dlc")):
            box, inside = card(name, tr(key))
            holder = QWidget(objectName="transparent")
            stack = QVBoxLayout(holder)
            stack.setContentsMargins(0, 0, 0, 0)
            body = QVBoxLayout()
            body.setSpacing(8)
            stack.addLayout(body)
            stack.addStretch()
            inside.addWidget(scrolled(holder), 1)
            self.console_columns.append(body)
            self.console_scrolls.append(box)
            columns.addWidget(box, 1)
        self._add_dock(1, columns, self.console_scrolls[1:])
        column.addLayout(columns, 1)
        self._set_console_state(None)
        self._show_overview(None)
        return page

    def _clear(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().hide()          # deleteLater waits for the event loop: hidden now so nothing overlaps
                item.widget().deleteLater()
            elif item.layout():
                self._clear(item.layout())

    def _refresh_console(self):
        """Reads storage, plugins, DLC, updates and apps from the console in one pass (_on_overview shows it)."""
        settings = dict(self._collect_settings())
        if not settings["console_ip"] or getattr(self, "overview_busy", False) or getattr(self, "plugin_editor", None):
            return
        self.overview_busy = True
        discs = [(tile.name, game.title_id, game.media_id) for tile in self.tiles for game in tile.games]

        def work():
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    result = netiso_content.console_overview(ftp, settings["console_ip"], discs)
                finally:
                    try:
                        ftp.quit()
                    except (OSError, ftplib.Error):
                        pass
            except (netiso_console.ConsoleError, netiso_content.TransferError, OSError, ftplib.Error) as error:
                result = str(error)
            self.events.put(("overview", result))

        threading.Thread(target=work, daemon=True).start()

    def _on_overview(self, result):
        self.overview_busy = False
        self._show_overview(result)

    def _show_overview(self, data):
        """Fills the console page's three columns, and the free space under the games."""
        storage, plugins, updates = self.console_columns
        for layout in self.console_columns:
            self._clear(layout)
        if not isinstance(data, dict):
            text = tr("qt_console_unread") if data is None else tr("qt_console_unread_error", error=data)
            storage.addWidget(QLabel(text, objectName="hint", wordWrap=True))
            for column in (plugins, updates):
                column.addWidget(QLabel(tr("qt_waiting_console"), objectName="hint", wordWrap=True))
            self.deck_space.setText("")
            return
        names = {"hdd1": tr("qt_drive_hdd")}
        spaces = []
        for drive, free, total in data["drives"]:
            label = names.get(drive.lower(), tr("qt_drive_usb", name=drive))
            if free is None or not total:
                storage.addWidget(item_line("?", label, tr("qt_space_unknown")))
                continue
            warn = free / total < 0.1
            storage.addWidget(meter(label, gb(free), tr("qt_space_of", total=gb(total)), 1 - free / total,
                                    tr("qt_nearly_full") if warn else ""))
            spaces.append("%s <b style='color:%s'>%s</b>" % (label, RED if warn else "#e8ede9", gb(free)))
        self.deck_space.setText("<br>".join(spaces))
        dlc_size = sum(d["size"] for d in data["dlc"])
        storage.addWidget(item_line(str(len(data["dlc"])), tr("qt_dlc_count"), gb(dlc_size)))

        loaded, present = data["loaded"], data["present"]

        def state(path):
            name = path.replace("/", "\\").rsplit("\\", 1)[-1].lower()
            if loaded is not None and name in loaded:
                return QLabel(tr("qt_loaded"), objectName="ok")
            if present.get(path) is False:
                return QLabel(tr("qt_missing"), objectName="warn")
            return QLabel(tr("qt_not_loaded"), objectName="sub")

        if not data["slots"]:
            plugins.addWidget(QLabel(tr("no_launch_ini"), objectName="sub", wordWrap=True))
        if data["restart"]:
            plugins.addWidget(QLabel(tr("qt_restart_pending"), objectName="warn", wordWrap=True))
        for slot, path in enumerate(data["slots"], 1):
            if not path:
                add = QPushButton(tr("qt_add"), objectName="small")
                add.clicked.connect(self._edit_plugins)
                plugins.addWidget(item_line(str(slot), tr("qt_free_slot"), "", add, free=True))
                continue
            name = path.replace("/", "\\").rsplit("\\", 1)[-1]
            hub = name.lower() == netiso_content.HUB_NAME.lower()
            plugins.addWidget(item_line(str(slot), name.rsplit(".", 1)[0], path, state(path), hub=hub))
            if hub:
                for entry in data["hub"] or []:
                    sub = item_line("+", entry.replace("/", "\\").rsplit("\\", 1)[-1].rsplit(".", 1)[0],
                                    tr("qt_by_hub"), state(entry))
                    sub.layout().setContentsMargins(36, 8, 12, 8)
                    plugins.addWidget(sub)
        edit = QPushButton(tr("qt_edit_plugins"))
        edit.clicked.connect(self._edit_plugins)
        plugins.addWidget(edit)

        covers = {tile.title_id: self.grid.item(i).icon().pixmap(COVER) for i, tile in enumerate(self.tiles)
                  if self.grid.item(i)}
        dlc_by_title = {}
        for package in data["dlc"]:
            dlc_by_title[int(package["title_id"], 16)] = dlc_by_title.get(int(package["title_id"], 16), 0) + 1
        shown = 0
        for name, title_id, fetched, active in data["updates"]:
            if active >= fetched:
                continue
            text = tr("qt_tu_waiting", version=fetched) if not active else tr("qt_tu_older", active=active, version=fetched)
            updates.addWidget(item_line(covers.get(title_id, "?"), name, text, QLabel(tr("qt_tu_in_aurora"), objectName="todo")))
            shown += 1
        for title_id, count in sorted(dlc_by_title.items(), key=lambda kv: -kv[1])[:6]:
            tile = next((t for t in self.tiles if t.title_id == title_id), None)
            if tile:
                updates.addWidget(item_line(covers.get(title_id, "?"), tile.name, tr("qt_dlc_of_game", count=count)))
                shown += 1
        if not shown:
            updates.addWidget(QLabel(tr("qt_all_up_to_date"), objectName="sub", wordWrap=True))
        updates.addSpacing(8)
        updates.addWidget(QLabel(tr("qt_apps"), objectName="label"))
        for app in data["apps"] or []:
            updates.addWidget(item_line((app["title"] or "?")[:1].upper(), app["title"],
                                        "%s:%s" % (app["drive"], app["folder"] or "")))

    def _capture_page(self):
        """The last screenshot in big, the clips, the live view and the live sound."""
        shot, left = card(G["screen"], tr("qt_last_capture"))
        self.last_shot = Picture()
        left.addWidget(self.last_shot)
        left.addWidget(QLabel(tr("qt_shot_facts"), objectName="hint", wordWrap=True))
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.capture_button = with_icon(QPushButton(tr("qt_new_capture"), objectName="play"), G["screen"], "white")
        self.capture_button.clicked.connect(self._capture)
        buttons.addWidget(self.capture_button)
        folder = with_icon(QPushButton(tr("qt_open_folder"), toolTip=video_folder()), G["folder"])
        folder.clicked.connect(self._hint_folder)
        buttons.addWidget(folder)
        buttons.addStretch()
        left.addLayout(buttons)

        clips, middle = card(G["video"], tr("qt_clips"))
        middle.addWidget(self._record_section())
        self.clip_list = QVBoxLayout()
        self.clip_list.setSpacing(8)
        middle.addLayout(self.clip_list)
        middle.addWidget(item_line(G["remove"], tr("purge_button"), tr("qt_purge_hint"), self.clip_purge))

        live, right = card(G["wifi"], tr("qt_live_card"))
        view = QPushButton(tr("qt_live_start"), objectName="small")
        view.clicked.connect(self._open_view)
        right.addWidget(item_line(G["screen"], tr("qt_live_size"), tr("qt_live_honest"), view))
        right.addWidget(self._audio_section())
        page = self._page((13, [shot]), (10, [clips, live]))
        self._show_captures()
        return page

    def _show_captures(self):
        """The newest screenshot and the four newest clips of the capture folder."""
        folder = video_folder()
        try:
            files = sorted((os.path.join(folder, n) for n in os.listdir(folder)), key=os.path.getmtime, reverse=True)
        except OSError:
            files = []
        shot = next((f for f in files if f.lower().endswith(".png")), None)
        self.last_shot.show_picture(QPixmap(shot) if shot else QPixmap(), tr("qt_no_capture"))
        self._clear(self.clip_list)
        for path in [f for f in files if f.lower().endswith(".mp4")][:4]:
            open_ = QPushButton(tr("qt_open"), objectName="small")
            open_.setFocusPolicy(Qt.TabFocus)
            open_.clicked.connect(lambda _on, p=path: os.startfile(p))
            stamp = time.strftime("%d/%m %H:%M", time.localtime(os.path.getmtime(path)))
            self.clip_list.addWidget(item_line(G["play"], os.path.basename(path), stamp, open_))

    def _settings_page(self):
        """Folders and start-up on the left; the console, the look and the help on the right."""
        logins = row(G["user"], tr("qt_logins"))
        logins.clicked.connect(lambda: self._edit_logins(tr("qt_logins"), LOGIN_KEYS))
        destination = row(G["destination"], tr("qt_destination"))
        destination.clicked.connect(lambda: self._edit_logins(tr("qt_destination"), FOLDER_KEYS))
        self.group_discs = Toggle(checked=self.settings["group_discs"])
        self.group_discs.toggled.connect(lambda _on: self._scan())
        self.autostart = Toggle(checked=self.settings["autostart_server"])
        self.with_windows = Toggle(checked=netiso_winstart.is_enabled())
        self.with_windows.toggled.connect(self._toggle_windows_start)
        self.xenia_row = row(G["play"], self._xenia_text())
        self.xenia_row.clicked.connect(self._choose_xenia)
        language = QPushButton(netiso_i18n.LANGUAGES[netiso_i18n.language()], objectName="small")
        menu = QMenu(language)
        for code, label in netiso_i18n.LANGUAGES.items():
            menu.addAction(label, lambda c=code: self._change_language(c))
        language.setMenu(menu)
        guide = row(G["help"], tr("qt_guide"))
        guide.clicked.connect(self._open_guide)
        first = row(G["bolt"], tr("start_title"))
        first.clicked.connect(lambda: self._show_page(5))
        support = row(G["heart"], tr("qt_support"))
        support.clicked.connect(lambda: self._show_page(4))
        self.log_window = self._journal()
        self.log_toggle = Toggle(checked=self.settings["log_window"])
        self.log_toggle.toggled.connect(self._toggle_log)
        self.intro_toggle = Toggle(checked=self.settings["intro"])
        self.intro_toggle.toggled.connect(lambda on: on and self.play_intro())      # switching it on shows it
        cards = []
        for name, title, lines in (
                (G["power"], "qt_set_start", (row(G["wifi"], tr("autostart"), self.autostart),
                                              row(G["screen"], tr("start_with_windows"), self.with_windows))),
                (G["help"], "qt_set_help", (first, guide, row(G["file"], tr("qt_log_window"), self.log_toggle), support)),
                (G["pad"], "qt_set_console", (logins, destination, row(G["tiles"], tr("group_discs"), self.group_discs),
                                              self.xenia_row)),
                (G["tiles"], "qt_set_look", (self._scene_choice(), row(G["play"], tr("qt_intro"), self.intro_toggle),
                                              row(G["globe"], tr("qt_language"), language)))):
            box, column = card(name, tr(title))
            column.setSpacing(4)
            for line in lines:
                column.addWidget(line)
            cards.append(box)
        page = self._page((4, [self._sources()] + cards[:2]), (5, cards[2:]))
        self._add_dock(3, page.layout(), [page.layout().itemAt(1).widget()], 5)
        if self.settings["log_window"]:
            QTimer.singleShot(0, self.log_window.show)
        return page

    def _scene_choice(self):
        """The backgrounds as small moving pictures, three on a line."""
        box = QWidget(objectName="transparent")
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 8, 0, 8)
        grid.setSpacing(12)
        self.scene_buttons = {}
        for index, name in enumerate(SCENES):
            button = SceneButton(name, tr("qt_scene_" + name))
            button.setChecked(name == self.body.scene_name)
            button.clicked.connect(lambda _on, n=name: self._set_scene(n))
            grid.addWidget(button, index // 3, index % 3)
            self.scene_buttons[name] = button
        return box

    def play_intro(self):
        """The opening animation, unless Windows was told not to animate."""
        if windows_animations() and self.findChild(Intro) is None:
            Intro(self, self.ring)

    def _support_page(self):
        """Why and how to help: the donation, what NetISO does for this library, and the ways that cost nothing."""
        page = QWidget(objectName="transparent")
        column = QVBoxLayout(page)
        column.setContentsMargins(MARGIN, 0, MARGIN, 0)
        column.setSpacing(GAP)
        hero = Panel(24)
        line = QHBoxLayout(hero)
        line.setContentsMargins(24, 16, 32, 16)
        line.setSpacing(32)
        line.addWidget(SupportScene(), 2)
        words = QVBoxLayout()
        words.setSpacing(16)
        words.addStretch()
        words.addWidget(QLabel(tr("support_title"), objectName="hero", wordWrap=True))
        words.addWidget(QLabel(tr("support_text"), wordWrap=True))
        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        give = with_icon(QPushButton(tr("support_kofi"), objectName="play"), G["coffee"], "white")
        give.clicked.connect(self._open_donation_page)
        buttons.addWidget(give)
        buttons.addStretch()
        words.addLayout(buttons)
        words.addWidget(QLabel(tr("support_where"), objectName="hint", wordWrap=True))
        words.addStretch()
        line.addLayout(words, 3)
        column.addWidget(hero, 1)

        facts = QHBoxLayout()
        facts.setSpacing(GAP)
        self.support_facts = []
        for key in ("support_games", "support_discs", "support_space"):
            box = Panel()
            inside = QVBoxLayout(box)
            inside.setContentsMargins(PAD, 12, PAD, 16)
            inside.setSpacing(0)
            number = QLabel(objectName="big", alignment=start())
            inside.addWidget(number)
            inside.addWidget(QLabel(tr(key), objectName="hint", wordWrap=True))
            facts.addWidget(box, 1)
            self.support_facts.append(number)
        column.addLayout(facts)

        free, inside = card(G["star"], tr("support_free"))
        ways = QHBoxLayout()
        ways.setSpacing(12)
        for name, key, action in ((G["star"], "support_star", lambda: webbrowser.open(REPOSITORY)),
                                  (G["bug"], "support_issue", self._report_issue),
                                  (G["share"], "support_share", self._copy_link),
                                  (G["code"], "support_code", lambda: webbrowser.open(REPOSITORY + "#building"))):
            button = tool(name, tr(key))
            button.clicked.connect(action)
            ways.addWidget(button, 1)
        inside.addLayout(ways)
        column.addWidget(free)
        return scrolled(page)

    def _show_support_facts(self):
        on_pc = [tile for tile in self.tiles if self.states.get(tile.name) != "console"]
        values = (str(len(self.tiles)), str(sum(len(tile.games) for tile in on_pc)),
                  gb(sum(game.size for tile in on_pc for game in tile.games)))
        for label, value in zip(self.support_facts, values):
            label.setText(value)

    def _copy_link(self):
        QGuiApplication.clipboard().setText(REPOSITORY)
        self._log(tr("support_copied"))

    def _send_bubbles(self):
        """The heart of the bottom bar beats and lets bubbles rise. Waits for a moment when the window is in view."""
        if not windows_animations():
            return
        if not self.isVisible() or self.isMinimized() or not self.heart.isVisible():
            self._timer(60 * 1000, self._send_bubbles)
            return
        where = self.heart.mapTo(self.body, self.heart.rect().center())
        self.heart.beat_for(int(BubbleRise.SECONDS * 1000))
        BubbleRise(self.body, where.x(), where.y() - 12)

    def _journal(self):
        """The full log in a small window of its own, opened from the settings: the bottom bar shows the last line."""
        old = getattr(self, "log_window", None)
        if old is not None and shiboken6.isValid(old):
            old.closed.disconnect()
            old.close()
            old.deleteLater()
        window = LogWindow(self)
        window.setWindowTitle(tr("log_frame").split(". ", 1)[-1])
        column = QVBoxLayout(window)
        self.log = QTextBrowser(objectName="journal")
        column.addWidget(self.log)
        window.resize(820, 300)
        window.closed.connect(lambda: self.log_toggle.setChecked(False))
        return window

    def _toggle_log(self, on):
        self.log_window.setVisible(on)
        if on:
            self.log_window.raise_()
        save_settings(self._collect_settings())

    def _add_dock(self, page, row_layout, hides, stretch=2):
        """Room on the right of a page where its tools open, in place of the columns they hide."""
        outer = Panel()
        around = QVBoxLayout(outer)
        around.setContentsMargins(PAD, PAD, PAD, PAD)
        around.setSpacing(12)
        head = QHBoxLayout()
        title = QLabel(objectName="card_title")
        head.addWidget(title, 1)
        close = QPushButton(tr("qt_back"))
        head.addWidget(close)
        around.addLayout(head)
        holder = QWidget(objectName="dock")
        stack = QVBoxLayout(holder)
        stack.setContentsMargins(0, 0, 0, 0)
        around.addWidget(scrolled(holder), 1)
        close.clicked.connect(lambda: self._undock(page))
        outer.title, outer.close_button = title, close
        outer.hide()
        row_layout.addWidget(outer, stretch)
        self.docks[page] = (holder, outer, hides)

    def _dock(self, page, dialog, done=None, back=True):
        """Shows a tool inside its page instead of a window over the window. done(accepted) runs when it closes,
        by its own buttons or by Back (left out when the tool has its own Cancel)."""
        self._undock(page)
        holder, outer, hides = self.docks[page]
        dialog.setWindowFlags(Qt.Widget)
        outer.title.setText(dialog.windowTitle())
        outer.close_button.setVisible(back)
        if dialog.layout():
            dialog.layout().setContentsMargins(0, 0, 0, 0)
        holder.layout().addWidget(dialog, 1)
        keyboard_focus(dialog)
        for widget in hides:
            widget.hide()
        outer.show()
        self.docked[page] = dialog

        def finished(result):
            if self.docked.get(page) is dialog:
                self._undock(page)
            if done:
                done(result == QDialog.Accepted)

        dialog.finished.connect(finished)
        dialog.show()
        if self.pages.currentIndex() != page:
            self._show_page(page)

    def _undock(self, page):
        dialog = self.docked.pop(page, None)
        if page not in self.docks:
            return
        holder, outer, hides = self.docks[page]
        if dialog is not None and shiboken6.isValid(dialog) and not dialog.isHidden():
            dialog.reject()                 # its done() and the caller's callback still run
        self._clear(holder.layout())
        outer.hide()
        for widget in hides:
            widget.show()

    HINTS = {0: (("A", "qt_act_play", "_hint_play"), ("X", "qt_act_capture", "_capture"),
                 ("Y", "qt_act_install", "_hint_install"), ("B", "qt_back", "_hint_back")),
             1: (("A", "sync_button", "_push"), ("X", "qt_refresh_console", "_refresh_console"),
                 ("Y", "qt_edit_plugins", "_edit_plugins"), ("B", "qt_back", "_hint_back")),
             2: (("A", "qt_new_capture", "_capture"), ("X", "qt_act_clip", "_toggle_record"),
                 ("Y", "qt_open_folder", "_hint_folder"), ("B", "qt_back", "_hint_back")),
             3: (("A", "add_folder", "_add_folder"), ("B", "qt_back", "_hint_back")),
             4: (("A", "support_kofi", "_open_donation_page"), ("B", "qt_back", "_hint_back")),
             5: (("B", "qt_back", "_hint_back"),)}
    HINT_COLOURS = {"A": "#2fa12f", "B": "#d9453b", "X": "#2d7dd2", "Y": "#e8b421"}

    def _status_bar(self):
        """The bottom line: the A, X, Y, B actions of the page (click them or press the letter), the last log
        message, and the server's state."""
        bar = Panel(0)
        line = QHBoxLayout(bar)
        line.setContentsMargins(16, 6, MARGIN, 6)
        line.setSpacing(GAP)
        self.hint_line = QHBoxLayout()
        self.hint_line.setSpacing(4)
        line.addLayout(self.hint_line)
        self.last_line = QLabel(objectName="sub")
        self.last_line.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # a long message never widens the window
        line.addWidget(self.last_line, 1)
        self.server_line = QLabel(objectName="sub")
        line.addWidget(self.server_line)
        self.heart = HeartButton(tr("support_short"))
        self.heart.setToolTip(tr("qt_support"))
        self.heart.clicked.connect(lambda: self._show_page(4))
        line.addWidget(self.heart)
        if not hasattr(self, "letter_keys"):
            self.letter_keys = [QShortcut(QKeySequence(letter), self, activated=lambda l=letter: self._letter(l))
                                for letter in "AXYB"]
        self._show_hints(0)
        return bar

    def _show_hints(self, page):
        self._clear(self.hint_line)
        for letter, key, method in self.HINTS[page]:
            chip = QPushButton(objectName="chip")
            chip.setText("\u2002" + tr(key).split(" (")[0])
            chip.setIcon(self._letter_icon(letter))
            chip.setFocusPolicy(Qt.TabFocus)
            chip.clicked.connect(getattr(self, method))
            self.hint_line.addWidget(chip)

    def _letter_icon(self, letter):
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(self.HINT_COLOURS[letter]))
        p.setPen(Qt.NoPen)
        p.drawEllipse(0, 0, 20, 20)
        p.setPen(QColor("white"))
        font = QFont("Segoe UI", 8)
        font.setBold(True)
        p.setFont(font)
        p.drawText(pixmap.rect(), Qt.AlignCenter, letter)
        p.end()
        return QIcon(pixmap)

    def _letter(self, letter):
        """A letter key does what the bar shows, unless the user is typing."""
        if isinstance(QApplication.focusWidget(), (QLineEdit, QComboBox)):
            return
        for key_letter, _key, method in self.HINTS[self.pages.currentIndex()]:
            if key_letter == letter:
                getattr(self, method)()

    def _hint_play(self):
        tile = self._selected_tile()
        if tile:
            self._play_on_console(tile)

    def _hint_install(self):
        tile = self._selected_tile()
        if tile:
            self._install_god(tile)

    def _hint_back(self):
        if self.focused:
            self._toggle_focus()
        elif self.pages.currentIndex() in self.docked:    # B first closes the tool open in the page
            self._undock(self.pages.currentIndex())
        else:
            self._show_page(0)

    def _escape(self):
        """Leaves full screen, or closes the tool open in the page."""
        if self.focused or self.pages.currentIndex() in self.docked:
            self._hint_back()

    def _hint_folder(self):
        os.makedirs(video_folder(), exist_ok=True)
        os.startfile(video_folder())

    def _show_page(self, index):
        self.pages.setCurrentIndex(index)
        for i, pivot in enumerate(self.pivots):      # none is lit on the support page, reached from the heart
            pivot.setAutoExclusive(index < len(self.pivots))
            pivot.setChecked(i == index)
        self._show_hints(index)
        if index == 0:
            self.views.currentWidget().setFocus()      # the arrows move through the games at once
        if index == 1 and not getattr(self, "overview_busy", False):
            self._refresh_console()
        if index == 2:
            self._show_captures()
            if not self.audio_device.count():
                self._fill_outputs()
        if index == 4:
            self._show_support_facts()

    def _show_log_line(self, line):
        stamp, _, text = line.partition("  ")
        self.last_line.setText('<span style="color:%s">●</span>&nbsp;&nbsp;%s' % (GREEN, text.replace("<", "&lt;")))
        self.log.append('<span style="color:%s">●</span>&nbsp;&nbsp;<span style="color:#a3adb0">%s</span>'
                        '&nbsp;&nbsp;&nbsp;%s' % (GREEN, stamp, text.replace("<", "&lt;")))

    # ---- small helpers

    def _set_console_state(self, ok):
        """Dot above the console drawing: unknown (orange), reachable (green), not (red)."""
        colour, key = {None: (ORANGE, "qt_address_check"), True: (GREEN, "qt_console_ok"),
                       False: (RED, "qt_console_unreachable")}[ok]
        self.console_state.setText("● " + tr(key))
        self.console_state.setStyleSheet("color: %s;" % colour)

    def _set_view(self, index, mode):
        self.views.setCurrentIndex(index)
        self.settings["games_view"] = mode
        self._show_zoom()
        save_settings(self._collect_settings())

    def _set_shelf_style(self, name):
        self.carousel.set_style(name)
        self.settings["shelf_style"] = name
        self._show_zoom()
        save_settings(self._collect_settings())

    def _show_zoom(self):
        self.style_button.setVisible(self.views.currentIndex() == 2)
        self.style_button.setText(tr("qt_shelf_" + self.carousel.style_name))
        tiles = self.views.currentIndex() == 1
        self.zoom.setVisible(tiles)
        self.zoom_icon.setVisible(tiles)

    def _zoom_covers(self, width):
        self.grid.set_cover_width(width)
        self.settings["cover_width"] = width

    def _toggle_focus(self):
        """Full screen with the games alone; the same button, Esc or F11 bring the rest back."""
        self.focused = not self.focused
        for widget in self.around_games:
            widget.setVisible(not self.focused)
        self.focus_button.setIcon(icon(G["fullscreen_exit" if self.focused else "fullscreen"]))
        if self.focused:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()
        elif self.was_maximized:
            self.showMaximized()
        else:
            self.showNormal()

    def _selected_tile(self):
        row_ = self.table.currentRow()
        return self.tiles[row_] if 0 <= row_ < len(self.tiles) else None

    def _set_scene(self, name):
        self.body.set_scene(name)
        save_settings(self._collect_settings())

    def _select(self, index):
        """Keeps the list and the tiles on the same game, and tints the background with its cover."""
        if not 0 <= index < len(self.tiles):
            return
        item = self.grid.item(index)
        self.body.set_cover(item.icon().pixmap(COVER) if item else None)
        self._show_game(self.tiles[index])
        for view in (self.table, self.grid):
            view.blockSignals(True)
        self.table.selectRow(index)
        self.grid.setCurrentRow(index)
        for view in (self.table, self.grid):
            view.blockSignals(False)

    def _filter_games(self, text):
        kind = getattr(self, "kind", 0)
        for index, tile in enumerate(self.tiles):
            hidden = (text.lower() not in tile.name.lower()
                      or (kind == 1 and not any(game.is_xbla for game in tile.games))
                      or (kind == 2 and not tile.multi_disc))
            self.table.setRowHidden(index, hidden)
            self.grid.item(index).setHidden(hidden)
        self.carousel.sync()
        self._show_empty(sum(not self.grid.item(i).isHidden() for i in range(self.grid.count())))

    def _edit_logins(self, title, keys):
        dialog = LoginsDialog(self, title, keys)

        def done(accepted):
            if accepted:
                self.settings.update(dialog.values())
                save_settings(self._collect_settings())

        self._dock(3, dialog, done, back=False)

    def _change_language(self, code):
        if code == netiso_i18n.language():
            return
        for page in list(self.docked):
            self._undock(page)
        listening = self.audio_session is not None
        self._stop_audio()                     # its controls are rebuilt: start it again from the new ones
        self._collect_settings()
        self.settings["language"] = code
        save_settings(self.settings)
        netiso_i18n.set_language(code)
        QApplication.instance().setLayoutDirection(Qt.RightToLeft if code == "ar" else Qt.LeftToRight)
        self._build()
        if listening:
            self.audio_toggle.setChecked(True)
            self._toggle_audio()

    # ---- support

    def _open_donation_page(self):
        webbrowser.open(DONATION_URL)

    def _open_guide(self):
        for name in ("Guide_%s.html" % netiso_i18n.language(), "Guide_en.html"):
            for folder in DOCS_DIRS:
                path = os.path.abspath(os.path.join(folder, name))
                if os.path.exists(path):
                    webbrowser.open("file:///" + path.replace(os.sep, "/"))
                    return

    def _welcome(self):
        """First start: the installation, step by step."""
        self.settings["welcome_shown"] = True
        save_settings(self._collect_settings())
        self._show_page(5)

    # ---- first installation (StartPage)

    def start_state(self):
        results = self.start_results or []
        return {"folders": bool(self.tiles), "console": bool(self.links.get("ftp")),
                "plugin": bool(results) and all(status != netiso_tools.FAIL for status, _text in results),
                "restart": self.console_seen,
                "play": bool(self.played)}

    def start_note(self, step):
        if step == "folders":
            return tr("games_found", count=len(self.tiles)) if self.tiles else \
                tr("qt_empty_scanning") if self.settings["folders"] and self.scanned is None else ""
        if step == "console":
            return tr("qt_console_ok") if self.links.get("ftp") else tr("start_console_none")
        if step == "plugin":
            if self.busy or self.start_busy:
                return tr("start_working")
            if self.start_error:
                return tr("setup_failed", error=self.start_error)
            bad = [text for status, text in self.start_results or [] if status == netiso_tools.FAIL]
            return "\n".join(bad) if bad else tr("start_plugin_ok") if self.start_results else tr("start_console_none")
        if step == "restart":
            return tr("start_restart_ok") if self.start_state()["restart"] else tr("start_restart_wait") \
                if self.server.running else tr("server_stopped")
        if self.played:
            return tr("start_play_ok", name=self.played)
        return tr("start_working") if self.busy else self.log_history[-1].split("  ", 1)[-1] if self.log_history else ""

    def start_enter(self, step):
        """What a step needs as it opens: the setup test for the plugin, the server for the console to find."""
        if step == "plugin":
            self._start_checks()
        elif step == "restart" and not self.server.running and self.isVisible():
            self._toggle_server()

    def start_setup(self, device):
        settings = self._console_settings()
        pc_ip = local_ip(settings["console_ip"]) if settings else None
        if self.busy or pc_ip is None:
            return
        self.setup_device = device
        self._run_setup(settings, pc_ip, None)

    def _start_checks(self):
        if self.start_busy or not self.console_ip.text().strip() or not self.links.get("ftp"):
            return
        self.start_busy = True
        settings = dict(self._collect_settings())
        pc_ip = local_ip(settings["console_ip"])
        threading.Thread(target=lambda: self.events.put(
            ("startchecks", netiso_tools.run_checks(settings, pc_ip, True))), daemon=True).start()

    def _on_startchecks(self, results):
        self.start_busy = False
        self.start_results = results

    # ---- does it work for you?

    def _feedback_bar(self):
        """A quiet line above the bottom bar, shown once after the first game: it works, or it does not."""
        self.feedback = Panel(14)
        line = QHBoxLayout(self.feedback)
        line.setContentsMargins(PAD, 10, 12, 10)
        line.setSpacing(12)
        line.addWidget(glyph(G["pad"]))
        self.feedback_text = QLabel(tr("feedback_ask"))
        line.addWidget(self.feedback_text, 1)
        self.feedback_yes = QPushButton(tr("feedback_yes"), objectName="smallgo")
        self.feedback_yes.clicked.connect(self._feedback_good)
        self.feedback_no = QPushButton(tr("feedback_no"), objectName="small")
        self.feedback_no.clicked.connect(lambda: (self._close_feedback(), self._report_issue()))
        self.feedback_star = QPushButton(tr("support_star"), objectName="smallgo")
        self.feedback_star.clicked.connect(lambda: (self._close_feedback(), webbrowser.open(REPOSITORY)))
        self.feedback_star.hide()
        close = QPushButton(tr("feedback_close"), objectName="chip")
        close.clicked.connect(self._close_feedback)
        for button in (self.feedback_yes, self.feedback_no, self.feedback_star, close):
            line.addWidget(button)
        holder = QWidget(objectName="transparent")
        around = QVBoxLayout(holder)
        around.setContentsMargins(MARGIN, 0, MARGIN, 0)
        around.addWidget(self.feedback)
        self.feedback_holder = holder
        holder.hide()
        return holder

    def _ask_feedback(self):
        if not self.settings.get("feedback_asked"):
            self.feedback_holder.show()

    def _feedback_good(self):
        self.settings["feedback_asked"] = True
        self.feedback_text.setText(tr("feedback_thanks"))
        self.feedback_yes.hide()
        self.feedback_no.hide()
        self.feedback_star.show()

    def _close_feedback(self):
        self.settings["feedback_asked"] = True
        save_settings(self._collect_settings())
        self.feedback_holder.hide()

    def _on_played(self, name):
        if not self.played and not self.settings.get("feedback_asked"):
            self._timer(FEEDBACK_AFTER_MS, self._ask_feedback)
        self.played = name

    # ---- events

    def _server_event(self, kind, text):
        """Called from server threads: journal lines go to the window, traces to a file."""
        if kind == "client":
            self.console_seen = True
        if kind == "played":
            self.events.put(("played", text))
            return
        if kind == "disc":
            self.events.put(("disc", text))
            text = "%s -> disc %d" % (text[0], text[2])
        elif kind != "trace":
            self.events.put(("log", text))
        try:
            with open(TRACE_PATH, "a", encoding="utf-8") as f:
                f.write("%s  %s  %s\n" % (time.strftime("%H:%M:%S"), kind, text))
        except OSError:
            pass

    def _log(self, text):
        line = "%s  %s" % (time.strftime("%H:%M:%S"), text)
        self.log_history.append(line)
        self._show_log_line(line)

    def _drain_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                handler = getattr(self, "_on_" + kind, None)
                if handler:
                    handler(payload)
        except queue.Empty:
            pass

    def _on_log(self, text):
        self._log(text)

    def _on_scanned(self, payload):
        self._show_tiles(*payload)

    def _on_disc(self, payload):
        name, title_id, disc = payload
        self.settings["active_discs"]["%08X" % title_id] = disc
        save_settings(self._collect_settings())
        self._fill_tree()
        self._log(tr("disc_selected", name=name, disc=disc))

    def _on_watched(self, payload):
        self._compare_snapshot(payload)

    def _on_pushed(self, payload):
        self._set_busy(False)
        message, states = payload
        if states is not None:
            self.states = states
            self._fill_tree()
            self._set_console_state(True)
        self._log(message)

    def _on_packages(self, payload):
        self.pending_packages = payload
        if self.settings.get("packages_prompt", True):
            self._offer_packages(*payload)
        else:
            self._log(tr("packages_waiting", count=len(payload[1])))

    def _show_packages(self):
        if self.pending_packages is None:
            inform(self, tr("packages_none"))
        else:
            self._offer_packages(*self.pending_packages)

    def _on_view(self, payload):
        view, image, info, seconds = payload
        if view is self.view:
            view.show_capture(image, info, seconds)

    def _on_setup(self, payload):
        self._set_busy(False)
        self._setup_finished(payload)
        self._start_checks()

    def _on_update(self, tag):
        self._offer_update(tag)

    def _on_checks(self, results):
        self.last_checks = results
        self.test_button.setEnabled(True)
        if self.checks_window is not None:
            self.checks_window.show_results(results)

    def _on_found(self, payload):
        self._console_found(payload)

    def _on_network(self, category):
        if category != "Public":
            self.public_warned = False
        elif not self.public_warned:
            self.public_warned = True
            self._log(tr("network_public_log"))
            if ask(self, tr("network_public_dialog") + "\n\n" + tr("network_public_ask")):
                pc_ip = local_ip(self.console_ip.text().strip() or None)
                if netiso_network.make_private(pc_ip):
                    self._log(tr("network_private_asked"))
                    self.public_warned = False
                    QTimer.singleShot(8000, lambda: threading.Thread(target=lambda: self.events.put(
                        ("network", netiso_network.network_category(pc_ip))), daemon=True).start())

    def _on_address(self, payload):
        pc_ip, old, live = payload
        self.checked_ip = pc_ip
        self._set_console_state(True)
        if old is not None:
            self._refresh_pc_ip()
            if live:
                self._log(tr("address_fixed_live", ip=pc_ip))
            else:
                inform(self, tr("address_fixed_dialog"))

    def _on_unreachable(self, _payload):
        self._set_console_state(False)

    def _set_busy(self, busy):
        self.busy = busy
        self.push_button.setEnabled(not busy)
        self.setup_button.setEnabled(not busy)

    def _refresh_pc_ip(self):
        self.pc_ip.setText("%s : %s" % (tr("pc_ip"), local_ip(self.console_ip.text().strip())
                                        or tr("pc_ip_unknown")))

    def _collect_settings(self):
        self.settings.update({
            "language": netiso_i18n.language(),
            "folders": [self.folder_list.item(i).text() for i in range(self.folder_list.count())],
            "recursive": self.recursive.isChecked(),
            "auto_detect": self.auto_detect.isChecked(),
            "group_discs": self.group_discs.isChecked(),
            "fast_read": self.fast_read.isChecked(),
            "background": self.body.scene_name,
            "intro": self.intro_toggle.isChecked(),
            "log_window": self.log_toggle.isChecked(),
            "console_ip": self.console_ip.text().strip(),
            "autostart_server": self.autostart.isChecked(),
            "clip_quality": self.clip_quality.currentData(),
            "clip_audio": self.clip_audio.isChecked(),
            "clip_seconds": self.clip_length.currentData(),
            "clip_drive": self.clip_drive.currentData(),
            "audio_volume": self.audio_volume.value(),
            "audio_device": self.audio_prefs[0],
            "audio_latency": self.audio_prefs[1],
            "audio_autostart": self.audio_autostart.isChecked(),
        })
        return self.settings

    # ---- folders and games

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, tr("choose_folder"))
        if not folder:
            return
        folder = os.path.normpath(folder)
        if folder.lower() not in (f.lower() for f in self._collect_settings()["folders"]):
            self.folder_list.addItem(QListWidgetItem(icon(G["folder"], "#f2c14e"), folder))
            self._scan()

    def _remove_folder(self):
        for item in self.folder_list.selectedItems():
            self.folder_list.takeItem(self.folder_list.row(item))
        self._scan()

    def _library_path(self):
        return os.path.join(os.path.dirname(SETTINGS_PATH), "library.json")

    @staticmethod
    def _library_made_with(settings):
        return [netiso_tools.APP_VERSION, list(settings["folders"]), settings["recursive"], settings["group_discs"]]

    def _scan(self, prompt=False):
        settings = self._collect_settings()
        save_settings(settings)
        folders, recursive, group_discs = list(settings["folders"]), settings["recursive"], settings["group_discs"]
        self.prompt_next_scan = prompt
        self._log(tr("scanning", count=len(folders)))
        path, made_with = self._library_path(), self._library_made_with(settings)
        waiting = not self.tiles and not prompt

        def early(tiles):
            netiso_iso.remember(path, made_with, tiles)      # now: the check behind can take minutes, or be cut short
            if waiting:
                self.events.put(("scanned", (tiles, [], None)))

        def work():
            snapshot = netiso_iso.snapshot(folders, recursive)
            tiles, errors = netiso_iso.scan(folders, recursive, group_discs, early)
            netiso_iso.remember(path, made_with, tiles)
            self.events.put(("scanned", (tiles, errors, snapshot)))

        threading.Thread(target=work, daemon=True).start()

    def _show_tiles(self, tiles, errors, snapshot):
        """snapshot is None for a first list, shown while the disks are still being read."""
        before = {tile.name for tile in self.tiles}
        if tiles and netiso_iso.library_data(tiles) == netiso_iso.library_data(self.tiles):
            tiles = self.tiles                  # nothing new: the list on screen stays as it is
        for tile in tiles:
            chosen = self.settings["active_discs"].get("%08X" % tile.title_id)
            if chosen in [game.disc for game in tile.games]:
                tile.active = chosen
        shown, self.tiles = self.tiles, tiles
        self.scanned = snapshot
        if tiles is not shown:
            self.server.set_tiles(tiles)
            self._fill_tree()
            intro = self.findChild(Intro)
            if intro:
                intro.under = None        # it ends on a picture of this window
        self._log(tr("games_found", count=len(tiles)))
        self._fetch_covers()
        for path, message in errors:
            self._log(tr("ignored", path=path, reason=message))
        if self.prompt_next_scan:
            self.prompt_next_scan = False
            after = {tile.name for tile in tiles}
            self._offer_transfer(sorted(after - before), sorted(before - after))

    def _covers_folder(self):
        return os.path.join(os.path.dirname(SETTINGS_PATH), "covers")

    def _cover_path(self, title_id):
        return os.path.join(self._covers_folder(), "%08X.png" % title_id)

    def _cover(self, title_id, disc, size=COVER):
        return saved_cover(scaled_cover(self._cover_path(title_id), size), disc)

    def _sharp_cover(self, title_id, disc):
        cover = self._cover(title_id, disc, COVER_BIG)
        return cover.pixmap(COVER_BIG) if cover else None

    def _fetch_covers(self):
        """Covers the PC does not have yet, from XboxUnity. Silent when the site cannot be
        reached: tried again at the next scan."""
        missing = sorted({tile.title_id for tile in self.tiles if not os.path.exists(self._cover_path(tile.title_id))})
        if not missing or self.covers_busy:
            return
        self.covers_busy = True
        folder = self._covers_folder()

        def work():
            try:
                for title_id in netiso_content.download_covers(missing, folder):
                    self.events.put(("cover", title_id))
            finally:
                self.covers_busy = False

        threading.Thread(target=work, daemon=True).start()

    def _grid_menu(self, position):
        item = self.grid.itemAt(position)
        if item is not None:
            self._game_menu(self.tiles[self.grid.row(item)], self.grid.viewport().mapToGlobal(position))

    def _table_menu(self, position):
        row_ = self.table.rowAt(position.y())
        if row_ >= 0:
            self._game_menu(self.tiles[row_], self.table.viewport().mapToGlobal(position))

    def _game_menu(self, tile, position):
        title_id = tile.title_id
        menu = QMenu(self)
        menu.addAction(icon(G["destination"], GREEN), tr("send_tile"), lambda: self._send_tile(tile))
        menu.addAction(icon(G["download"], GREEN), tr("god_install"), lambda: self._install_god(tile))
        menu.addAction(icon(G["info"]), tr("tu_check"), lambda: self._check_updates(tile))
        menu.addAction(icon(G["play"]), tr("xenia_button"), self._play_on_pc)
        menu.addSeparator()
        menu.addAction(icon(G["download"]), tr("cover_unity"), lambda: self._import_cover(tile))
        menu.addAction(icon(G["folder"]), tr("cover_choose"), lambda: self._choose_cover(title_id))
        if os.path.exists(os.path.join(self._covers_folder(), "%08X.png" % title_id)):
            menu.addAction(icon(G["refresh"]), tr("cover_reset"), lambda: self._reset_cover(title_id, tile.name))
        menu.addSeparator()
        menu.addAction(icon(G["remove"], RED), tr("delete_pc"), lambda: self._delete_from_pc(tile))
        menu.addAction(icon(G["remove"], RED), tr("delete_console"), lambda: self._delete_from_console(tile))
        menu.exec(position)

    def _save_cover(self, title_id, image):
        os.makedirs(self._covers_folder(), exist_ok=True)
        front_cover(image).save(os.path.join(self._covers_folder(), "%08X.png" % title_id))
        self._on_cover(title_id)

    def _import_cover(self, tile):
        dialog = CoverPicker(self, tile)
        if dialog.exec() and dialog.chosen() is not None:
            self._save_cover(tile.title_id, dialog.chosen())

    def _on_cover_found(self, payload):
        dialog, data = payload
        if dialog.isVisible():
            dialog.add(data)

    def _is_playing(self, tile):
        playing, _total = self.server.status()
        if playing and playing[0] == tile.name:
            inform(self, tr("delete_playing"), "warning")
            return True
        return False

    def _delete_from_pc(self, tile):
        """To the Recycle Bin, one disc after the other: never a permanent deletion."""
        if self._is_playing(tile):
            return
        paths = [game.path for game in tile.games]
        paths += [game.path + ".data" for game in tile.games if game.is_god]   # the game itself: the header file alone is tiny
        if not ask(self, tr("delete_pc_ask", files="\n".join(paths)), default_yes=False):
            return
        for path in paths:
            if not QFile.moveToTrash(path)[0]:
                inform(self, tr("delete_pc_failed", path=path), "error")
                break
        else:
            self._log(tr("delete_pc_done", name=tile.name))
        self._scan()

    def _delete_from_console(self, tile):
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        self._set_busy(True)
        self._log(tr("delete_searching", name=tile.name))

        def work():
            try:
                self.events.put(("copies", (tile, settings) + netiso_console.console_copies(settings, tile)))
            except netiso_console.ConsoleError as error:
                self.events.put(("deleted", (tile, tr("delete_console_failed", error=error), False)))

        threading.Thread(target=work, daemon=True).start()

    def _on_copies(self, payload):
        """Shows exactly what would go, then deletes in the background if confirmed."""
        tile, settings, tile_name, folders = payload
        if not tile_name and not folders:
            self._set_busy(False)
            inform(self, tr("delete_console_none", name=tile.name))
            return
        lines = ([tr("delete_console_tile", name=tile_name)] if tile_name else []) + folders
        if not ask(self, tr("delete_console_ask", paths="\n".join(lines)), default_yes=False):
            self._set_busy(False)
            return

        def work():
            try:
                netiso_console.delete_from_console(settings, tile_name, folders,
                                                   lambda text: self.events.put(("log", text)))
                self.events.put(("deleted", (tile, tr("delete_console_done", name=tile.name), True)))
            except netiso_console.ConsoleError as error:
                self.events.put(("deleted", (tile, tr("delete_console_failed", error=error), False)))

        threading.Thread(target=work, daemon=True).start()

    def _on_deleted(self, payload):
        tile, message, done = payload
        self._set_busy(False)
        if done:
            self.states.pop(tile.name, None)
            self._fill_tree()
        self._log(message)

    def _choose_cover(self, title_id):
        """A picture from the PC (CoverCentury or anywhere) in place of this game's cover."""
        source, _ = QFileDialog.getOpenFileName(self, tr("cover_choose"), "",
                                                "%s (*.png *.jpg *.jpeg *.bmp *.webp)" % tr("cover_images"))
        if not source:
            return
        image = QImage(source)
        if image.isNull():
            inform(self, tr("cover_bad_image"), "error")
            return
        self._save_cover(title_id, image)

    def _reset_cover(self, title_id, name):
        os.remove(os.path.join(self._covers_folder(), "%08X.png" % title_id))
        for row in range(self.grid.count()):
            item = self.grid.item(row)
            item_id, disc = item.data(Qt.UserRole)
            if item_id == title_id:
                item.setIcon(placeholder_cover(item.text(), title_id, disc))
        self._fetch_covers()

    def _on_cover(self, title_id):
        for row in range(self.grid.count()):
            item = self.grid.item(row)
            item_id, disc = item.data(Qt.UserRole)
            if item_id == title_id:
                item.setIcon(self._cover(title_id, disc))

    def _fill_tree(self):
        labels = {"netiso": tr("state_netiso"), "console": tr("state_console")}
        selected = self._selected_tile()
        for button, key, count in zip(self.kind_buttons, ("qt_filter_all", "qt_filter_arcade", "qt_filter_multi"), (
                len(self.tiles), sum(any(g.is_xbla for g in tile.games) for tile in self.tiles),
                sum(tile.multi_disc for tile in self.tiles))):
            button.setText("%s  %d" % (tr(key), count))
        self.table.setRowCount(len(self.tiles))
        self.grid.clear()
        images = scaled_covers([self._cover_path(tile.title_id) for tile in self.tiles])
        for index, tile in enumerate(self.tiles):
            game = tile.game()
            disc = (tr("disc_of", disc=game.disc, count=len(tile.games))
                    + ("" if game.role == "game" else " (%s)" % tr("role_" + game.role))
                    if tile.multi_disc else "%d/%d" % (game.disc, game.discs))
            state = self.states.get(tile.name)
            colour = QColor(STATE_COLOURS.get(state, ORANGE))
            cells = ("●", tile.name, disc, gb(game.size), "%08X" % tile.title_id,
                     os.path.dirname(game.path), "●  " + labels.get(state, tr("state_pending")))
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if column in (0, len(cells) - 1):
                    item.setForeground(colour)
                if column == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(index, column, item)
            tile_disc = "%d/%d" % (game.disc, len(tile.games)) if tile.multi_disc else ""
            cover = QListWidgetItem(saved_cover(images[index], tile_disc) or
                                    placeholder_cover(tile.name, tile.title_id, tile_disc), tile.name)
            cover.setData(Qt.UserRole, (tile.title_id, tile_disc))
            cover.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            self.grid.addItem(cover)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, 30)
        self.table.setColumnWidth(5, 120)
        self.table.setColumnWidth(6, self.table.columnWidth(6) + 18)   # room for the scroll bar
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        if selected in self.tiles:
            self._select(self.tiles.index(selected))
        discs = [game for tile in self.tiles for game in tile.games]
        folders = sum(1 for game in discs if game.is_folder)
        text = tr("counts", games=len(self.tiles), isos=len(discs) - folders, folders=folders)
        if self.states:
            netiso = sum(1 for tile in self.tiles if self.states.get(tile.name) == "netiso")
            console = sum(1 for tile in self.tiles if self.states.get(tile.name) == "console")
            text += tr("counts_states", netiso=netiso, console=console)
        self.counts.setText(text)
        self._filter_games(self.search.text())

    def _next_disc(self):
        tile = self._selected_tile()
        if tile is None or not tile.multi_disc:
            inform(self, tr("select_multi_disc"))
            return
        disc = tile.next_disc()
        self.settings["active_discs"]["%08X" % tile.title_id] = disc
        save_settings(self._collect_settings())
        self._fill_tree()
        self._log(tr("disc_selected", name=tile.name, disc=disc))
        playing, _total = self.server.status()
        if playing and playing[0] == tile.name:
            self._log(tr("disc_in_use", name=tile.name))

    # ---- automatic detection

    def _watch(self):
        if not self.auto_detect.isChecked() or self.scanned is None or self.busy:
            return
        folders = self._collect_settings()["folders"]
        recursive = self.recursive.isChecked()

        def work():
            snapshot = netiso_iso.snapshot(folders, recursive)
            changed = [p for p in snapshot if snapshot[p] != (self.scanned or {}).get(p)]
            writing = any(netiso_iso.is_being_written(p) for p in changed)
            self.events.put(("watched", (snapshot, writing)))

        threading.Thread(target=work, daemon=True).start()

    def _compare_snapshot(self, payload):
        snapshot, writing = payload
        previous, self.last_seen = self.last_seen, snapshot
        if snapshot == self.scanned or self.prompt_next_scan:
            return
        # Act only once the files have stopped changing: a copy or a download
        # in progress would be read as a broken ISO.
        if writing or snapshot != previous:
            return
        self._scan(prompt=True)

    def _offer_transfer(self, added, removed):
        if not added and not removed:
            return
        lines = []
        for key, names in (("changes_added", added), ("changes_removed", removed)):
            if names:
                lines.append(tr(key))
                lines += ["   " + name for name in names[:PROMPT_NAMES_MAX]]
                if len(names) > PROMPT_NAMES_MAX:
                    lines.append("   " + tr("changes_more", count=len(names) - PROMPT_NAMES_MAX))
                lines.append("")
        lines.append(tr("changes_question"))
        QApplication.beep()
        self.showNormal()
        self.raise_()
        if ask(self, "\n".join(lines)):
            self._push()

    # ---- console

    def _console_settings(self):
        settings = self._collect_settings()
        save_settings(settings)
        self._refresh_pc_ip()
        if not settings["console_ip"]:
            inform(self, tr("need_ip"), "warning")
            return None
        return dict(settings)

    def _open_view(self):
        if self.view is not None:
            return
        settings = self._console_settings()
        if settings is not None:
            self.view = ConsoleView(self, settings)
            self._dock(1, self.view)

    def _push(self):
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        if not self.tiles:
            inform(self, tr("no_games"), "warning")
            return
        try:
            with open(STUB_PATH, "rb") as f:
                stub = f.read()
        except OSError as error:
            inform(self, tr("stub_missing", error=error), "error")
            return
        tiles = list(self.tiles)
        pc_ip = local_ip(settings["console_ip"])
        self._set_busy(True)
        self._log(tr("sync_start", count=len(tiles), host=settings["console_ip"]))
        pending = []

        def work():
            try:
                states = netiso_console.sync(
                    settings, tiles, stub, lambda text: self.events.put(("log", text)),
                    pc_ip, lambda old: self.events.put(("address", (pc_ip, old, netiso_xbdm.point_plugin_at(settings["console_ip"], pc_ip)))), pending)
                sent = sum(1 for state in states.values() if state == "netiso")
                message = tr("sync_done", netiso=sent, console=len(states) - sent)
            except (netiso_console.ConsoleError, netiso_iso.IsoError) as error:
                states, message = None, tr("sync_failed", error=error)
                self.events.put(("unreachable", None))
            self.events.put(("pushed", (message, states)))
            if pending:
                self.events.put(("packages", (settings, pending)))

        threading.Thread(target=work, daemon=True).start()

    def _console_job(self, job, event):
        """Runs job(ftp, settings) on a thread with one FTP connection; posts (event, result or error text)."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        self._set_busy(True)

        def work():
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    result = job(ftp, settings)
                finally:
                    try:
                        ftp.quit()
                    except (OSError, ftplib.Error):
                        pass
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                result = str(error)
            self.events.put((event, result))

        threading.Thread(target=work, daemon=True).start()

    def _edit_plugins(self):
        def job(ftp, _settings):
            ini_path, raw = netiso_content.find_launch_ini(ftp)
            if ini_path is None:
                raise netiso_console.ConsoleError(tr("no_launch_ini"))
            values = netiso_content.plugin_slots(raw.decode("latin-1"))
            hub, hub_raw = netiso_content.hub_slot(values), None
            if hub is not None:
                hub_raw = netiso_console.read_file(ftp, netiso_content.hub_list_path(values[hub]))
                values = values + netiso_content.hub_entries((hub_raw or b"").decode("latin-1"))
            return ini_path, raw, netiso_content.plugin_presence(ftp, values), hub_raw
        self._console_job(job, "plugineditor")

    def _on_plugineditor(self, result):
        self._set_busy(False)
        if isinstance(result, str):
            inform(self, tr("plugins_failed", error=result), "error")
            return
        self.plugin_editor = editor = PluginEditor(self, *result)
        editor.setMinimumHeight(620)

        def done(_accepted):
            self.plugin_editor = None
            self._refresh_console()          # the save may have changed what the columns show

        self._dock(1, editor, done)

    def _close_plugin_editor(self):
        self._undock(1)

    def _upload_plugin(self, editor, path, device, row):
        self._plugin_target = (editor, row)
        self._console_job(lambda ftp, _s: netiso_content.install_plugin_file(ftp, path, device), "pluginuploaded")

    def _on_pluginuploaded(self, result):
        self._set_busy(False)
        editor, row = self._plugin_target
        if isinstance(result, str) and result.startswith(("Hdd:", "Usb:")):
            editor.placed(row, result)
        else:
            inform(editor, tr("plugins_failed", error=result), "error")

    def _save_plugins(self, editor):
        values = editor.values()
        problems = netiso_content.plugin_conflicts(values, editor.present)
        hub = netiso_content.hub_slot(values)
        if hub is not None:
            problems += netiso_content.hub_conflicts(values, editor.hub_values(), editor.present)
        if problems and not ask(editor, tr("plugins_save_anyway", problems="\n".join(problems)), default_yes=False):
            return
        old = editor.raw.decode("latin-1")
        text = netiso_content.set_plugin_slots(old, values)
        hub_text = netiso_content.hub_text(editor.hub_values()) if hub is not None else None
        hub_changed = hub_text is not None and (
            editor.hub_raw is None or netiso_content.hub_entries(editor.hub_raw.decode("latin-1")) != editor.hub_values())
        if text == old and not hub_changed:
            inform(editor, tr("plugins_unchanged"))
            return
        self._plugin_target = (editor, text, hub_text if hub_changed else None)

        def job(ftp, _settings):
            if hub_changed:   # the list first: a new hub slot then finds it at the next start
                netiso_console.write_file(ftp, netiso_content.hub_list_path(values[hub]), hub_text.encode("latin-1"))
            if text != old:
                netiso_content.write_launch_ini(ftp, editor.ini_path, editor.raw, text)
            return ""
        self._console_job(job, "pluginsaved")

    def _on_pluginsaved(self, result):
        self._set_busy(False)
        editor, text, hub_text = self._plugin_target
        if result:
            inform(editor, tr("plugins_failed", error=result), "error")
            return
        if hub_text is not None:
            editor.hub_raw = hub_text.encode("latin-1")
        editor.raw = text.encode("latin-1")
        inform(editor, tr("plugins_saved", path=editor.ini_path + netiso_content.BACKUP_SUFFIX))

    def _restore_launch_ini(self, editor):
        if not ask(editor, tr("plugins_restore_ask", path=editor.ini_path + netiso_content.BACKUP_SUFFIX),
                   default_yes=False):
            return
        self._plugin_target = (editor, None)

        def job(ftp, _settings):
            backup = netiso_console.read_file(ftp, editor.ini_path + netiso_content.BACKUP_SUFFIX)
            if backup is None:
                raise netiso_console.ConsoleError(tr("plugins_no_backup"))
            netiso_console.write_file(ftp, editor.ini_path, backup)
            return backup
        self._console_job(job, "pluginrestored")

    def _on_pluginrestored(self, result):
        self._set_busy(False)
        editor = self._plugin_target[0]
        if isinstance(result, str):
            inform(editor, tr("plugins_failed", error=result), "error")
            return
        editor.raw = result
        editor.set_values(netiso_content.plugin_slots(result.decode("latin-1")))
        inform(editor, tr("plugins_restored"))

    def _check_updates(self, tile):
        """Title update and DLC state of each disc on the console; _on_tucheck shows it."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        self._set_busy(True)

        def work():
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    content_db = netiso_console.read_file(ftp, netiso_console.AURORA_CONTENT_DB)
                    if content_db is None:
                        raise netiso_content.TransferError(tr("aurora_db_missing"))
                    discs = {(game.title_id, game.media_id): game for game in tile.games}
                    result = [(game, netiso_content.title_status(ftp, content_db, title_id, media_id))
                              for (title_id, media_id), game in discs.items()]
                finally:
                    try:
                        ftp.quit()
                    except (OSError, ftplib.Error):
                        pass
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                result = str(error)
            self.events.put(("tucheck", (tile, result)))

        threading.Thread(target=work, daemon=True).start()

    def _on_tucheck(self, payload):
        self._set_busy(False)
        tile, result = payload
        if isinstance(result, str):
            inform(self, tr("tu_failed", error=result), "error")
            return
        inform(self, "\n\n".join(updates_text(game.name if len(result) > 1 else tile.name, status)
                                   for game, status in result))

    def _install_god(self, tile):
        """Lists the console's drives with their free space; _on_goddrives asks where the game goes."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        try:
            plans = [netiso_godwrite.Plan(game.path) for game in tile.games]
        except (netiso_iso.IsoError, OSError) as error:
            inform(self, tr("god_failed", error=error), "error")
            return
        size = sum(plan.block_count for plan in plans) * netiso_godwrite.BLOCK
        self._set_busy(True)

        def work():
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    result = netiso_content.drive_spaces(ftp, settings["console_ip"])
                finally:
                    try:
                        ftp.quit()
                    except (OSError, ftplib.Error):
                        pass
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                result = str(error)
            self.events.put(("goddrives", (tile, settings, size, result)))

        threading.Thread(target=work, daemon=True).start()

    def _god_box(self, tile, size, drives):
        """The question with one button per drive, off when the game does not fit: (box, {button: drive})."""
        lines, choices = [], []
        for drive, free, _total in drives:
            name = tr("drive_hdd") if drive.lower() == "hdd1" else tr("drive_usb", drive=drive)
            fits = free is None or free >= size * 1.01 + (1 << 20)
            lines.append(tr("drive_unknown", name=name) if free is None else
                         tr("drive_free" if fits else "drive_full", name=name, free=free / (1 << 30)))
            if fits:       # measured on HB's console: 7 MB/s to the hard disk, 2.4 to a USB stick
                rate = 7e6 if drive.lower() == "hdd1" else 2.4e6
                lines[-1] += ", " + tr("drive_time", minutes=max(1, round(size / rate / 60)))
            choices.append((drive, name, fits))
        box = QMessageBox(QMessageBox.Question, "NetISO Manager",
                          tr("god_ask", name=tile.name, size=size / (1 << 30), discs=len(tile.games)) + "\n\n" + "\n".join(lines), parent=self)
        buttons = {}
        for drive, name, fits in choices:
            button = box.addButton(name, QMessageBox.AcceptRole)
            button.setEnabled(fits)
            buttons[button] = drive
        box.setDefaultButton(box.addButton(tr("cancel"), QMessageBox.RejectRole))
        return box, buttons

    def _choose_drive(self, tile, size, drives):
        box, buttons = self._god_box(tile, size, drives)
        box.exec()
        return buttons.get(box.clickedButton())

    def _on_goddrives(self, payload):
        self._set_busy(False)
        tile, settings, size, drives = payload
        if isinstance(drives, str):
            inform(self, tr("god_failed", error=drives), "error")
            return
        drive = self._choose_drive(tile, size, drives)
        if drive is not None:
            self._send_god(tile, settings, drive)

    def _send_god(self, tile, settings, drive):
        """Every disc of the game to a console drive as Games on Demand, built while it is sent."""
        root = "/%s/" % drive
        games_folder = next((f for f in settings["console_game_folders"]
                             if ("/" + f.strip("/") + "/").lower().startswith(root.lower())), root + "Games")
        self._set_busy(True)

        def work():
            log = lambda text: self.events.put(("log", text))
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    for number, game in enumerate(tile.games, 1):
                        netiso_godwrite.install_over_ftp(
                            ftp, game.path, games_folder, tile.name, game_title=tile.name, log=log,
                            progress=lambda done, total, n=number: log(tr("god_part", disc=n, done=done, total=total)))
                    try:
                        ftp.sendcmd("SITE INITIATESCAN")   # NetDisc360 asks Aurora to scan this way; harmless if refused
                    except ftplib.Error:
                        pass
                finally:
                    try:
                        ftp.quit()
                    except (OSError, ftplib.Error):
                        pass
                result = (tr("god_done", name=tile.name, folder=games_folder), None)
            except (netiso_console.ConsoleError, netiso_iso.IsoError, netiso_godwrite.GodWriteError,
                    netiso_content.TransferError, OSError, ftplib.Error) as error:
                result = (tr("god_failed", error=error), None)
            self.events.put(("pushed", result))

        threading.Thread(target=work, daemon=True).start()

    def _send_tile(self, tile):
        """This game's tile alone, without the full sync."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        try:
            with open(STUB_PATH, "rb") as f:
                stub = f.read()
        except OSError as error:
            inform(self, tr("stub_missing", error=error), "error")
            return
        states = dict(self.states, **{tile.name: "netiso"})
        self._set_busy(True)

        def work():
            try:
                netiso_console.send_one(settings, tile, stub)
                result = (tr("send_tile_done", name=tile.name), states)
            except (netiso_console.ConsoleError, netiso_iso.IsoError) as error:
                result = (tr("sync_failed", error=error), None)
                self.events.put(("unreachable", None))
            self.events.put(("pushed", result))

        threading.Thread(target=work, daemon=True).start()

    def _setup(self, plugin_file=None):
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        pc_ip = local_ip(settings["console_ip"])
        if pc_ip is None:
            inform(self, tr("need_ip"), "warning")
            return
        if plugin_file is None:
            dialog = QDialog(self)
            dialog.setWindowTitle(tr("setup_button"))
            column = QVBoxLayout(dialog)
            column.addWidget(QLabel(tr("setup_confirm", ip=pc_ip) + "\n\n" + tr("setup_where"), wordWrap=True))
            for key, drive in (("setup_hdd", "Hdd:"), ("setup_usb", "Usb:")):
                button = QPushButton(tr(key), objectName="play" if drive == "Hdd:" else "")
                button.clicked.connect(lambda _on=False, d=drive: (setattr(self, "setup_device", d), dialog.accept()))
                column.addWidget(button)
            column.addStretch()
            self._dock(1, dialog, lambda accepted: accepted and self._run_setup(settings, pc_ip, None))
            return
        self._run_setup(settings, pc_ip, plugin_file)

    def _run_setup(self, settings, pc_ip, plugin_file):
        device = getattr(self, "setup_device", None)   # a retry with a chosen NetISO.xex keeps the drive
        self._set_busy(True)

        def work():
            try:
                changed = netiso_console.setup_console(
                    settings, pc_ip, plugin_file, lambda text: self.events.put(("log", text)), device)
                result = ("done", changed)
            except netiso_console.PluginMissing as error:
                result = ("plugin", str(error))
            except (netiso_console.ConsoleError, OSError) as error:
                result = ("failed", str(error))
            self.events.put(("setup", result))

        threading.Thread(target=work, daemon=True).start()

    def _setup_finished(self, result):
        kind, detail = result
        self.start_error = detail if kind == "failed" else ""
        if kind == "done":
            self._log(tr("setup_done_reboot") if detail else tr("setup_done"))
        elif kind == "plugin":
            self._log(detail)
            plugin_file, _ = QFileDialog.getOpenFileName(self, tr("choose_plugin"), "", "NetISO.xex (*.xex)")
            if plugin_file:
                self._setup(plugin_file)
        else:
            self._log(tr("setup_failed", error=detail))

    def _check_address(self):
        """Every few minutes, and once at launch: when this PC's address is not the one
        last confirmed on the console, makes sure the plugin points at it."""
        console_ip = self.console_ip.text().strip()
        pc_ip = local_ip(console_ip) if console_ip else None
        if not pc_ip:
            return
        threading.Thread(target=lambda: self.events.put(
            ("network", netiso_network.network_category(pc_ip))), daemon=True).start()
        if pc_ip == self.checked_ip or self.busy:
            return
        settings = dict(self._collect_settings())

        def work():
            try:
                old = netiso_console.fix_pc_address(settings, pc_ip, lambda text: self.events.put(("log", text)))
            except netiso_console.ConsoleError:
                self.events.put(("unreachable", None))
                return                   # console off: tried again later
            live = netiso_xbdm.point_plugin_at(settings["console_ip"], pc_ip)
            self.events.put(("address", (pc_ip, old, live)))

        threading.Thread(target=work, daemon=True).start()

    def _keep_marker(self):
        """Aurora uses the marker up each time it starts: written again every few seconds."""
        if self.server.running and not self.busy and not self.marker_busy:
            self._set_marker(True)

    def _set_marker(self, online, wait=0.0):
        """Writes (online) or removes the file that tells Aurora's NetISO subtitle and
        filter that the PC is serving games. Silent when the console is off."""
        settings = dict(self._collect_settings())
        if not settings["console_ip"]:
            return

        def work():
            self.marker_busy = True
            try:
                refresh = netiso_console.set_pc_online(settings, online)
                self.marker_written = online
            except netiso_console.ConsoleError:
                return
            finally:
                self.marker_busy = False
            # At most one restart every few minutes while online: no loop if the scripts are missing.
            if not refresh or (online and time.time() - self.last_refresh < REFRESH_PAUSE_S):
                return
            if settings.get("refresh_aurora", True) and netiso_content.restart_aurora_if_idle(
                    settings["console_ip"], settings["http_user"], settings["http_password"]):
                self.last_refresh = time.time()
                self.events.put(("log", tr("aurora_refreshed")))

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        if wait:
            worker.join(wait)

    # ---- server

    def _autostart_server(self, attempts=10):
        """Starts the server at launch, waiting for a previous instance to release the port."""
        if self.server.running:
            return
        try:
            self.server.start()
        except OSError:
            if attempts > 1:
                if attempts == 10:
                    self._log(tr("port_busy_retry", port=self.server.port))
                QTimer.singleShot(3000, lambda: self._autostart_server(attempts - 1))
            else:
                self._log(tr("server_failed", port=self.server.port))
        self._show_server_state()

    def _toggle_server(self):
        if self.server.running:
            self.server.stop()
            self._set_marker(False)
        else:
            try:
                self.server.start()
            except OSError:
                self._log(tr("server_failed", port=self.server.port))
                inform(self, tr("port_busy_dialog", port=self.server.port), "error")
        self._show_server_state()

    def _show_server_state(self):
        running = self.server.running
        self.server_line.setText('<span style="color:%s">\u25cf</span>&nbsp; %s' % (
            GREEN if running else "#a3ada5", tr("qt_server_line_on", port=self.server.port) if running
            else tr("qt_server_line_off")))
        self._show_ring()
        self.server_toggle.setChecked(running)
        self.server_state.setText('%s <span style="color:%s">●</span> %s' % (
            tr("qt_server"), GREEN if running else "#a3ada5", tr("qt_running") if running else tr("server_stopped")))

    def _show_playing(self):
        playing, total = self.server.status()
        rate = (total - self.last_bytes) / 1e6 / (STATUS_INTERVAL_MS / 1000)
        if total != self.last_bytes:
            self.last_read_at = time.time()
        self.last_bytes = total
        # A PC that sleeps mid-game crashes the game on the console: stay awake
        # while the console reads, give the permission back once it stops.
        awake = bool(playing) and time.time() - self.last_read_at < AWAKE_IDLE_S
        if awake != self.awake:
            self.awake = awake
            netiso_tools.keep_awake(awake)
            self._log(tr("awake_on") if awake else tr("awake_off"))
        self.playing.setText(tr("playing_value", name=playing[0], disc=playing[1], rate=rate)
                             if playing else tr("nothing_playing"))

    def _toggle_windows_start(self, on):
        try:
            netiso_winstart.set_enabled(on, SCRIPT_PATH)
        except OSError as error:
            self._log(str(error))
        self.with_windows.blockSignals(True)
        self.with_windows.setChecked(netiso_winstart.is_enabled())
        self.with_windows.blockSignals(False)

    # ---- tools

    def _look_for_update(self):
        """In the background at launch. An installed copy downloads the new installer by
        itself, then asks before installing; a portable copy or the sources get the page."""
        found = netiso_tools.newer_installer()
        if not found or found[0] == self.settings.get("update_dismissed"):
            return
        tag, url, sha256 = found
        if not netiso_tools.installed_copy():
            self.events.put(("update", (tag, None)))
            return
        self.events.put(("log", tr("update_downloading", tag=tag)))
        try:
            path = netiso_tools.download_installer(url, sha256, os.path.join(tempfile.gettempdir(), "NetISOManager"))
        except (OSError, ValueError) as error:
            self.events.put(("log", tr("update_failed", error=error)))
            path = None
        self.events.put(("update", (tag, path)))

    def _offer_update(self, payload):
        tag, installer = payload
        if installer and self.awake:   # a game is reading from the PC: closing would stop it
            QTimer.singleShot(60000, lambda: self._offer_update(payload))
            return
        if installer:
            if ask(self, tr("update_ready", tag=tag, current=netiso_tools.APP_VERSION)):
                netiso_tools.run_installer(installer)
                self.close()
                return
        elif ask(self, tr("update_available", tag=tag, current=netiso_tools.APP_VERSION)):
            webbrowser.open(netiso_tools.RELEASES_PAGE)
            return
        self.settings["update_dismissed"] = tag
        save_settings(self._collect_settings())

    def _offer_packages(self, settings, pending):
        """Game folders holding data the console never installed (Battlefield 4's HD
        content: the game waits on its loading screen without it). The player picks:
        required installs are ticked, DLC and language packs are not."""
        if self.busy:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("packages_title"))
        column = QVBoxLayout(dialog)
        column.addWidget(QLabel(tr("packages_ask"), wordWrap=True))
        boxes = QWidget()
        inner = QVBoxLayout(boxes)
        chosen = []
        total = QLabel()

        def update():
            total.setText(tr("packages_total", size=sum(p["size"] for p, b in chosen if b.isChecked()) / 2 ** 30))

        for package in sorted(pending, key=lambda p: (p["game"].lower(), p["name"].lower())):
            size = ("%.1f %s" % (package["size"] / 2 ** 30, tr("gigabytes")) if package["size"] >= 2 ** 30
                    else "%d %s" % (max(1, package["size"] // 2 ** 20), tr("megabytes")))
            box = QCheckBox("%s : %s (%s)" % (package["game"], package["name"], size))
            box.setChecked(netiso_content.is_required(package))
            box.toggled.connect(update)
            inner.addWidget(box)
            chosen.append((package, box))
        column.addWidget(scrolled(boxes, "choices"), 1)
        update()
        column.addWidget(total)
        never = QCheckBox(tr("packages_never"), checked=not self.settings.get("packages_prompt", True))
        column.addWidget(never)
        buttons = QDialogButtonBox()
        buttons.addButton(tr("packages_install"), QDialogButtonBox.AcceptRole)
        buttons.addButton(tr("cancel"), QDialogButtonBox.RejectRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        column.addWidget(buttons)

        def done(accepted):
            self.settings["packages_prompt"] = not never.isChecked()
            save_settings(self.settings)
            if accepted:
                selected = [p for p, b in chosen if b.isChecked()]
                if selected:
                    self.pending_packages = None   # installed: the next sending of the tiles finds what is still missing
                    self._install_packages(settings, selected)

        self._dock(1, dialog, done, back=False)

    def _backup_dlc(self):
        """Copies every DLC on the console to a PC folder, checked, so a dead console disk loses none."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        start = os.path.join(settings["folders"][0], "DLC") if settings["folders"] else ""
        folder = QFileDialog.getExistingDirectory(self, tr("dlc_backup_pick"), start)
        if not folder:
            return
        self._set_busy(True)

        def work():
            def log(package):
                self.events.put(("log", tr("dlc_backup_copying", file=package["file"], title=package["title_id"],
                                           size=package["size"] / 2 ** 20)))
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    copied, skipped, size = netiso_content.backup_dlc(ftp, folder, log)
                finally:
                    ftp.quit()
                message = tr("dlc_backup_done", copied=copied, skipped=skipped, size=size / 2 ** 30, folder=folder)
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                message = tr("dlc_backup_failed", error=error)
            self.events.put(("pushed", (message, None)))

        threading.Thread(target=work, daemon=True).start()

    def _show_homebrew(self):
        """Emulators and homebrew, in the console page: what is known and where it goes, what the player downloaded, and
        what is new on GitHub."""
        settings = dict(self._collect_settings())      # without a console the list can still be read
        dialog = QDialog(self, windowTitle=tr("hb_button"))
        column = QVBoxLayout(dialog)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(QLabel(tr("hb_intro"), objectName="hint", wordWrap=True))
        line = QHBoxLayout()
        line.setSpacing(8)
        for key, name, pick in (("hb_add_file", G["add_folder"], self._pick_download), ("hb_add_folder", G["folder"], self._pick_unpacked)):
            button = with_icon(QPushButton(tr(key)), name)
            button.clicked.connect(lambda _on=False, p=pick: p(dialog, settings))
            line.addWidget(button)
        line.addStretch()
        column.addLayout(line)
        line = QHBoxLayout()
        line.setSpacing(12)
        line.addWidget(QLabel(tr("hb_drive"), objectName="hint"))
        dialog.drive = QComboBox()
        dialog.drive.setAccessibleName(tr("hb_drive"))
        dialog.drive.addItem(tr("qt_drive_hdd"), "Hdd1")
        dialog.drive.currentIndexChanged.connect(lambda _i: dialog.payload and self._on_homebrew((dialog, settings, dialog.payload)))
        dialog.payload = None
        dialog.drive.setMinimumWidth(200)
        line.addWidget(dialog.drive)
        line.addStretch()
        column.addLayout(line)
        dialog.found = QVBoxLayout()
        column.addLayout(dialog.found)
        dialog.list = QVBoxLayout()
        dialog.list.setSpacing(8)
        column.addLayout(dialog.list)
        column.addStretch()
        dialog.list.addWidget(QLabel(tr("hb_loading"), objectName="hint"))
        self._dock(1, dialog)
        self._read_homebrew(dialog, settings)

    def _read_homebrew(self, dialog, settings):
        language = netiso_i18n.language()

        def work():
            cache = os.path.join(os.path.dirname(SETTINGS_PATH), "homebrew_cache.json")
            data = {"apps": [], "problems": [], "installed": {}, "drives": [], "console": "", "news": []}
            try:
                data["apps"], data["problems"] = netiso_homebrew.catalogue(language, cache)
                data["news"] = netiso_homebrew.news({(a.get("repo") or "").lower() for a in data["apps"]}
                                                    | {REPOSITORY.split("github.com/")[1].lower()}, cache)
            except (OSError, ValueError, KeyError) as error:
                text = tr("hb_github_limit") if getattr(error, "code", None) in (403, 429) else tr("hb_failed", error=error)
                if text not in data["problems"]:
                    data["problems"].append(text)
            try:
                if not settings["console_ip"]:
                    raise netiso_console.ConsoleError(tr("start_console_none"))
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    data["drives"] = netiso_content.drive_spaces(ftp, settings["console_ip"])
                    data["installed"] = {name: netiso_homebrew.installed(ftp, name) for name, _f, _t in data["drives"]}
                finally:
                    ftp.quit()
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                data["console"] = str(error)
            self.events.put(("homebrew", (dialog, settings, data)))

        threading.Thread(target=work, daemon=True).start()

    def _on_homebrew(self, payload):
        dialog, settings, data = payload
        if self.docked.get(1) is not dialog:
            return  # closed meanwhile
        fresh, dialog.payload = dialog.payload is not data, data
        if fresh and data["drives"]:
            chosen = dialog.drive.currentData()
            dialog.drive.blockSignals(True)
            dialog.drive.clear()
            for name, free, _total in data["drives"]:
                label = tr("qt_drive_hdd") if name.lower() == "hdd1" else tr("qt_drive_usb", name=name)
                dialog.drive.addItem(label + (" (%s)" % gb(free) if free is not None else ""), name)
            dialog.drive.setCurrentIndex(max(0, dialog.drive.findData(chosen)))
            dialog.drive.blockSignals(False)
        drive = dialog.drive.currentData()
        have = data["installed"].get(drive, {})
        self._clear(dialog.list)
        if data["console"]:
            dialog.list.addWidget(QLabel(tr("hb_console_off", error=data["console"]), objectName="todo", wordWrap=True))
        for problem in data["problems"]:
            dialog.list.addWidget(QLabel(problem, objectName="todo", wordWrap=True))
        seen = self.settings.get("guide_seen", {})
        for kind in ("emulators", "ports", "apps", "plugins"):
            apps = [app for app in data["apps"] if app["kind"] == kind]
            if apps:
                dialog.list.addSpacing(8)
                dialog.list.addWidget(QLabel(tr("hb_kind_" + kind), objectName="label"))
            for app in apps:
                self._homebrew_line(dialog, settings, app, drive, have.get(app["id"]), bool(data["console"]),
                                    bool(seen) and seen.get(app["id"]) != app.get("version", ""))
        if fresh and data["apps"]:                 # marked as seen for the next visit
            self.settings["guide_seen"] = {app["id"]: app.get("version", "") for app in data["apps"]}
            save_settings(self._collect_settings())
        if data["news"]:
            dialog.list.addSpacing(8)
            dialog.list.addWidget(QLabel(tr("hb_news"), objectName="label"))
            dialog.list.addWidget(QLabel(tr("hb_news_hint"), objectName="hint", wordWrap=True))
        for repo in data["news"]:
            sub = ", ".join(x for x in (repo["date"], repo["license"]) if x) + ". " + repo["sentence"]
            dialog.list.addWidget(item_line(G["code"], repo["name"], sub, self._page_button(repo["page"])))
        dialog.list.addSpacing(8)
        dialog.list.addWidget(QLabel(tr("hb_wikis"), objectName="label"))
        wikis = QHBoxLayout()
        wikis.setSpacing(8)
        for name, address in netiso_homebrew.WIKIS:
            button = QPushButton(name, objectName="small")
            button.clicked.connect(lambda _on=False, a=address: webbrowser.open(a))
            wikis.addWidget(button)
        wikis.addStretch()
        dialog.list.addLayout(wikis)
        keyboard_focus(dialog)

    def _page_button(self, address):
        button = QPushButton(tr("hb_page"), objectName="small")
        button.clicked.connect(lambda: webbrowser.open(address))
        return button

    def _homebrew_line(self, dialog, settings, app, drive, version, offline, new):
        """One app: its state and buttons, then where it goes and what the player supplies."""
        end = QWidget(objectName="transparent")
        line = QHBoxLayout(end)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(8)
        if new:
            line.addWidget(QLabel(tr("hb_new"), objectName="todo"))
        if app.get("page"):
            line.addWidget(self._page_button(app["page"]))
        installable = app.get("package") and not app.get("manual")
        if version is not None and version == app.get("version"):
            line.addWidget(QLabel("\u2713 " + tr("hb_installed"), objectName="ok"))
        elif installable and not offline:
            button = QPushButton(tr("hb_install") if version is None else tr("hb_update", version=app.get("version")),
                                 objectName="smallgo")
            button.clicked.connect(lambda _=False, a=app: self._install_homebrew(dialog, settings, a, drive))
            line.addWidget(button)
        facts = ", ".join(x for x in (app.get("version", ""), app.get("license", ""), app.get("author", "")) if x)
        dialog.list.addWidget(item_line(app["name"][:1], app["name"], facts + ". " + app.get("sentence", ""), end))
        where = []
        if installable:
            where.append(tr("hb_goes", folder="%s:\\apps\\%s" % (drive, app["id"])))
        if app.get("needs"):
            where.append(tr("hb_needs", needs=app["needs"]))
        if app.get("targets") and app["targets"][0][0]:
            where.append(tr("hb_put_in", folder=app["targets"][0][0] + "\\"))
        if where:
            hint = QLabel("  ".join(where), objectName="sub", wordWrap=True)
            hint.setContentsMargins(52, 0, 12, 0)
            dialog.list.addWidget(hint)
        if version is not None and app.get("targets") and not offline:
            folder = "/%s/apps/%s" % (drive, app["id"])
            sends = QHBoxLayout()
            sends.setContentsMargins(52, 0, 0, 0)
            for target in netiso_homebrew.player_targets(app):
                shown = "apps\\%s%s" % (app["id"], "\\" + target[0] if target[0] else "")
                send = QPushButton(tr("hb_send", folder=shown), objectName="small")
                send.clicked.connect(lambda _=False, a=app, f=folder, g=target: self._send_homebrew_files(settings, a, f, g))
                sends.addWidget(send)
            sends.addStretch()
            dialog.list.addLayout(sends)

    def _pick_download(self, dialog, settings):
        path, _ = QFileDialog.getOpenFileName(self, tr("hb_add_file"), "", "*.zip *.7z *.rar *.xex")
        if path:
            self._inspect_download(dialog, settings, path)

    def _pick_unpacked(self, dialog, settings):
        path = QFileDialog.getExistingDirectory(self, tr("hb_add_folder"))
        if path:
            self._inspect_download(dialog, settings, path)

    def _inspect_download(self, dialog, settings, path):
        self._clear(dialog.found)
        dialog.found.addWidget(QLabel(tr("hb_reading", name=os.path.basename(path)), objectName="hint"))
        entries = [app for app in (dialog.payload or {}).get("apps", []) if not app.get("files")]

        def work():
            try:
                result = netiso_homebrew.inspect(path, entries)
            except (netiso_homebrew.HomebrewError, OSError) as error:
                result = str(error)
            self.events.put(("inspected", (dialog, settings, result)))

        threading.Thread(target=work, daemon=True).start()

    def _on_inspected(self, payload):
        """Says what a downloaded file is and where it goes, and installs it on a click."""
        dialog, settings, found = payload
        if self.docked.get(1) is not dialog:
            if isinstance(found, dict):
                netiso_homebrew.discard(found)
            return
        self._clear(dialog.found)
        if isinstance(found, str):
            dialog.found.addWidget(QLabel(found, objectName="warn", wordWrap=True))
            return
        drive = dialog.drive.currentData()
        size = sum(found["files"].values())
        entry = found["entry"]
        folder = "%s:\\apps\\%s" % (drive, entry["id"] if entry else found["name"])
        text = tr("hb_is_" + found["kind"], name=found["name"], count=len(found["files"]), size="%.1f" % (size / 1e6),
                  folder=folder)
        if entry and entry.get("needs"):
            text += " " + tr("hb_needs", needs=entry["needs"])
        dialog.found.addWidget(QLabel(text, wordWrap=True))
        line = QHBoxLayout()
        line.setSpacing(8)
        if found["kind"] == "app":
            button = QPushButton(tr("hb_install_here"), objectName="smallgo")
            button.clicked.connect(lambda: self._install_found(dialog, settings, found, dialog.drive.currentData()))
            line.addWidget(button)
        elif found["kind"] == "plugin":
            button = QPushButton(tr("qt_edit_plugins"), objectName="smallgo")
            button.clicked.connect(lambda: (netiso_homebrew.discard(found), self._undock(1), self._edit_plugins()))
            line.addWidget(button)
        cancel = QPushButton(tr("cancel"), objectName="small")
        cancel.clicked.connect(lambda: (netiso_homebrew.discard(found), self._clear(dialog.found)))
        line.addWidget(cancel)
        line.addStretch()
        dialog.found.addLayout(line)
        keyboard_focus(dialog)

    def _homebrew_job(self, dialog, settings, name, job, prepare=lambda: None):
        """Runs job(ftp, prepare()) -> (drive, folder) on a thread, then has Aurora scan and says whether it will show the
        app. prepare comes before the connection: Aurora drops one left idle during a long download."""
        if self.busy:
            return
        self._set_busy(True)

        def work():
            try:
                prepared = prepare()
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    drive, folder = job(ftp, prepared)
                    shown = netiso_homebrew.aurora_scans(netiso_console.read_file(ftp, netiso_console.AURORA_CONTENT_DB),
                                                         netiso_console.read_file(ftp, netiso_console.AURORA_SETTINGS_DB),
                                                         drive, "\\apps")
                    try:
                        ftp.sendcmd("SITE INITIATESCAN")
                    except ftplib.Error:
                        pass
                finally:
                    ftp.quit()
                message = tr("hb_done", name=name, folder=folder) + " " + (
                    tr("hb_scanned") if shown else tr("hb_not_scanned", folder="%s:\\apps" % drive))
            except (netiso_homebrew.HomebrewError, netiso_content.TransferError, netiso_console.ConsoleError, OSError,
                    ftplib.Error) as error:
                message = tr("hb_install_failed", name=name, error=error)
            self.events.put(("pushed", (message, None)))
            self.events.put(("installedapp", (dialog, message)))
            self._read_homebrew(dialog, settings)

        threading.Thread(target=work, daemon=True).start()

    def _on_installedapp(self, payload):
        dialog, message = payload
        if self.docked.get(1) is dialog:
            self._clear(dialog.found)
            dialog.found.addWidget(QLabel(message, wordWrap=True))

    def _copy_progress(self, name):
        def progress(step, done, total):
            if step == "download":
                self.events.put(("log", tr("hb_downloading", name=name, done=done / 1e6, total=total / 1e6)))
            elif done == total or done % 10 == 0:
                self.events.put(("log", tr("hb_copying", name=name, done=done, total=total)))
        return progress

    def _install_homebrew(self, dialog, settings, app, drive):
        self._homebrew_job(dialog, settings, app["name"], lambda ftp, raw: (drive, netiso_homebrew.install(
            ftp, app, raw, drive, self._copy_progress(app["name"]), settings["console_ip"])),
            prepare=lambda: netiso_homebrew.download(app, self._copy_progress(app["name"])))

    def _install_found(self, dialog, settings, found, drive):
        def job(ftp, _prepared):
            try:
                return drive, netiso_homebrew.install_found(ftp, found, drive, self._copy_progress(found["name"]),
                                                            settings["console_ip"])
            finally:
                netiso_homebrew.discard(found)
        self._homebrew_job(dialog, settings, found["name"], job)

    def _send_homebrew_files(self, settings, app, folder, target):
        if self.busy:
            return
        extensions = target[1]
        pattern = (" ".join("*" + e for e in extensions) + ";;*.*") if extensions else ""
        paths, _ = QFileDialog.getOpenFileNames(self, tr("hb_pick", name=app["name"]), "", pattern)
        if not paths:
            return
        self._set_busy(True)
        remote = folder + ("/" + target[0] if target[0] else "")

        def work():
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    copied, skipped = netiso_homebrew.send_player_files(ftp, folder, target, paths)
                finally:
                    ftp.quit()
                message = tr("hb_sent", copied=copied, skipped=skipped, folder=remote)
            except (netiso_console.ConsoleError, netiso_content.TransferError, OSError, ftplib.Error) as error:
                message = tr("hb_send_failed", error=error)
            self.events.put(("pushed", (message, None)))

        threading.Thread(target=work, daemon=True).start()

    def _copy_packages_from_pc(self):
        """XBLA games (and their DLC or updates) are packages, not discs: they cannot be streamed, they are copied."""
        if self.busy:
            return
        settings = self._console_settings()
        if settings is None:
            return
        paths, _ = QFileDialog.getOpenFileNames(self, tr("xbla_pick"))
        if not paths:
            return
        packages = []
        for path in paths:
            info = netiso_content.stfs_info(path)
            if info is None or info[0] == "other":
                inform(self, tr("not_a_package", path=os.path.basename(path)), "warning")
            else:
                packages.append((path, info[3] or os.path.basename(path)))
        if not packages:
            return
        self._set_busy(True)

        def work():
            done = 0
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    for path, name in packages:
                        self.events.put(("log", tr("xbla_copying", name=name, size=os.path.getsize(path) / 2 ** 20)))
                        netiso_content.install_package(ftp, path)
                        done += 1
                finally:
                    ftp.quit()
                message = tr("xbla_done", count=done)
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                message = tr("packages_failed", count=done, error=error)
            self.events.put(("pushed", (message, None)))

        threading.Thread(target=work, daemon=True).start()

    def _install_packages(self, settings, pending):
        self._set_busy(True)

        def work():
            done = 0
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    for package in pending:
                        self.events.put(("log", tr("package_copying", game=package["game"],
                                                   size=package["size"] / 2 ** 30)))
                        netiso_content.copy_on_console(ftp, package["source"], package["destination"],
                                                       tempfile.gettempdir())
                        done += 1
                finally:
                    ftp.quit()
                message = tr("packages_done", count=done)
            except (netiso_console.ConsoleError, OSError, ftplib.Error) as error:
                message = tr("packages_failed", count=done, error=error)
            self.events.put(("pushed", (message, None)))

        threading.Thread(target=work, daemon=True).start()

    def _test_setup(self):
        settings = dict(self._collect_settings())
        save_settings(settings)
        pc_ip = local_ip(settings["console_ip"]) if settings["console_ip"] else None
        running = self.server.running
        if self.checks_window is None:
            self.checks_window = ChecksWindow(self)
            self._dock(1, self.checks_window)
        self.test_button.setEnabled(False)
        threading.Thread(target=lambda: self.events.put(
            ("checks", netiso_tools.run_checks(settings, pc_ip, running))), daemon=True).start()

    def _report(self):
        return netiso_tools.diagnostic_report(self._collect_settings(), self.last_checks, self.tiles,
                                              "\n".join(self.log_history), self.server.running)

    def _copy_report(self):
        QGuiApplication.clipboard().setText(self._report())
        inform(self, tr("report_copied"))

    def _report_issue(self):
        webbrowser.open(netiso_tools.issue_url(self._report()))

    def _find_console(self, quiet=False):
        """quiet: the search made at launch, which does not open a message when nothing answers."""
        self.find_button.setEnabled(False)
        self._log(tr("find_running"))
        pc_ip = local_ip(None)
        user = self.settings["http_user"] or "xboxhttp"
        password = self.settings["http_password"] or "xboxhttp"

        def work():
            hosts = netiso_tools.find_consoles(pc_ip) if pc_ip else []
            confirmed = [h for h in hosts if netiso_tools.is_aurora(h, user, password)]
            self.events.put(("found", (confirmed, hosts, quiet)))

        threading.Thread(target=work, daemon=True).start()

    def _record_section(self):
        """One Start/Stop button, and the settings under it. The rest is automatic: settings go with Start,
        clips are fetched and converted when the console FTP answers again."""
        self.clip_quality = QComboBox()
        for key in netiso_clip.PRESETS:
            self.clip_quality.addItem(tr("clip_q_" + key), key)
        found = self.clip_quality.findData(self.settings["clip_quality"])
        self.clip_quality.setCurrentIndex(found if found >= 0 else self.clip_quality.findData(netiso_clip.DEFAULT_QUALITY))
        self.clip_audio = Toggle(checked=self.settings["clip_audio"])
        self.clip_length = QComboBox()
        for seconds in netiso_clip.LENGTHS:
            self.clip_length.addItem(tr("clip_minutes", minutes=seconds // 60), seconds)
        found = self.clip_length.findData(self.settings["clip_seconds"])
        self.clip_length.setCurrentIndex(max(found, 0))
        self.clip_length.setToolTip(tr("clip_length_tip"))
        self.clip_drive = QComboBox()
        for drive in netiso_clip.DRIVES:
            self.clip_drive.addItem(tr("clip_drive_" + drive), drive)
        self.clip_drive.setCurrentIndex(max(self.clip_drive.findData(self.settings["clip_drive"]), 0))
        self.recording = False
        self.clips_pending = False
        self.watch_busy = False
        self.purge_busy = False
        self.watch_tick = 0
        self.record_button = QPushButton(tr("record_start"))
        self.record_button.clicked.connect(self._toggle_record)
        self.clip_status = QLabel("", objectName="hint", wordWrap=True)
        self.clip_fetch = QPushButton(tr("clip_fetch_now"))
        self.clip_fetch.clicked.connect(self._fetch_clips_now)
        self.clip_open = QPushButton(tr("clip_open_folder"))
        self.clip_open.clicked.connect(lambda: os.startfile(video_folder()))
        for hidden in (self.clip_status, self.clip_fetch, self.clip_open):
            hidden.hide()
        self.fetch_asked = False
        self.clip_purge = QPushButton(tr("purge_delete"), objectName="small")
        self.clip_purge.clicked.connect(self._purge_clips)
        box = QWidget()
        self.clip_timer = QTimer(box)           # box, not self: it goes with the page when the language changes
        self.clip_timer.timeout.connect(self._watch_clips)
        self.clip_timer.start(CLIP_WATCH_MS)
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.record_button)
        for shown_when_needed in (self.clip_status, self.clip_fetch, self.clip_open):
            layout.addWidget(shown_when_needed)
        layout.addWidget(collapsible(G["gear"], tr("record_section"), [
            row(G["gear"], tr("clip_quality"), self.clip_quality),
            row(G["gear"], tr("clip_length"), self.clip_length),
            row(G["gear"], tr("clip_drive"), self.clip_drive),
            row(G["volume"], tr("clip_audio"), self.clip_audio)], opened=False))
        return box

    def _toggle_record(self):
        host = self.console_ip.text().strip()
        if not host:
            inform(self, tr("find_none"))
            return
        action = "stop" if self.recording else "start"
        settings = self._collect_settings()
        self.record_button.setEnabled(False)

        def work():
            try:
                netiso_clip.send_record(host, action, settings["clip_quality"], settings["clip_audio"],
                                        settings["clip_seconds"], settings["clip_drive"])
                self.events.put(("recorded", (action, None)))
            except (OSError, netiso_xbdm.XbdmError) as error:
                self.events.put(("recorded", (action, str(error))))
        threading.Thread(target=work, daemon=True).start()

    def _on_recorded(self, payload):
        action, error = payload
        self.record_button.setEnabled(True)
        if error:
            self._log(tr("record_failed", error=error))
            return
        self._set_recording(action == "start")
        self._log(tr("record_requested_" + action))

    def _set_recording(self, recording):
        self.recording = recording
        self.record_button.setText(tr("record_stop" if recording else "record_start"))

    def _watch_clips(self):
        """Every few seconds: follow the recording state (also when it was started with Ctrl + 2 on the console), and,
        when no game runs and the console FTP answers, fetch and convert the clips that are not converted yet."""
        host = self.console_ip.text().strip()
        if not host or self.watch_busy or self.purge_busy:
            return
        self.watch_busy = True
        self.watch_tick += 1
        settings = self._collect_settings()
        fetch_now = self.clips_pending or self.watch_tick % CLIP_FETCH_EVERY == 0

        def work():
            try:
                try:
                    state = netiso_clip.read_state(host)
                except (OSError, netiso_xbdm.XbdmError):
                    state = None
                self.events.put(("recstate", state))
                if state is not None and state[0] == "REC":
                    return   # a game is running and recording: the FTP is off
                if not fetch_now:
                    return
                try:
                    socket.create_connection((host, 21), 2).close()
                    ftp = netiso_console.connect(host, settings["ftp_user"], settings["ftp_password"])
                except (OSError, netiso_console.ConsoleError):
                    self.events.put(("clipswait", None))
                    return   # Aurora is not up yet: try again later
                names = {"clip": ""}

                def log(text):
                    names["clip"] = text.split(":")[0]
                    self.events.put(("log", text))

                def progress(done, total):
                    if done % 20 == 0 or done == total:
                        self.events.put(("log", tr("clip_progress", name=names["clip"], done=done, total=total)))

                try:
                    with ftp:
                        # the hard disk's clips, then those the module wrote to a USB drive (Aurora names it Usb0, Usb1...)
                        folders = [settings["remote_root"] + "/Clips"] + [
                            "/%s/NetISO/Clips" % drive for drive in netiso_content.console_drives(ftp) if drive.lower().startswith("usb")]
                        made = []
                        for folder in folders:
                            made += netiso_clip.pull_clips(ftp, folder, video_folder(), 1, log, progress)
                    self.events.put(("clipsdone", made))
                except (OSError, netiso_console.ConsoleError, netiso_clip.ClipError) as error:
                    self.events.put(("log", tr("clip_failed", error=error)))
            finally:
                self.events.put(("watchdone", None))
        threading.Thread(target=work, daemon=True).start()

    def _on_watchdone(self, _payload):
        self.watch_busy = False

    def _fetch_clips_now(self):
        self.clips_pending = True
        self.fetch_asked = True
        self._watch_clips()

    def _clip_notice(self, text):
        """Under the record button, in the log, and a flash of the taskbar button when the window is behind."""
        self.clip_status.setText(text)
        self.clip_status.show()
        self._log(text)
        QApplication.alert(self)

    def _on_clipswait(self, _payload):
        if self.fetch_asked:   # the user clicked: say why nothing came
            self.fetch_asked = False
            self._clip_notice(tr("clip_wait_aurora"))

    def _on_clipsdone(self, made):
        self.clips_pending = False
        self.fetch_asked = False
        self.clip_fetch.hide()
        if made:
            name = os.path.basename(made[-1])
            self._clip_notice(tr("clip_ready", name=name) + ("" if name.lower().endswith(".mp4") else " " + tr("clip_no_ffmpeg")))
            self.clip_open.show()

    def _on_recstate(self, state):
        if state is None:
            return
        word, rest = state
        if word == "REC" and not self.recording:
            self._set_recording(True)
            self._log(tr("record_started_console"))
        elif word == "IDLE" and self.recording:
            self._set_recording(False)
            self.clips_pending = True
            self._log(tr("record_saved", info=rest))
            self._clip_notice(tr("clip_saved_notice"))
            self.clip_fetch.show()

    def _audio_section(self):
        """Live sound from the console for a player whose screen has no speakers: it comes out on the PC's default output or on the
        chosen one (the headset), keeps going across games, Aurora and the dashboard, and can start with the Manager."""
        self.audio_session = None
        self.audio_muted = False
        self.audio_prefs = (self.settings["audio_device"], self.settings["audio_latency"])
        self.audio_toggle = Toggle()
        self.audio_toggle.clicked.connect(self._toggle_audio)
        self.audio_volume = QSlider(Qt.Horizontal)
        self.audio_volume.setRange(0, 100)
        self.audio_volume.setValue(int(self.settings["audio_volume"]))
        self.audio_volume.setMinimumWidth(90)
        self.audio_mute = QPushButton(tr("audio_mute"), checkable=True)
        self.audio_mute.toggled.connect(self._mute_audio)
        volume = QWidget()
        volume_row = QHBoxLayout(volume)
        volume_row.setContentsMargins(0, 0, 0, 0)
        volume_row.addWidget(self.audio_volume, 1)
        volume_row.addWidget(self.audio_mute)
        self.audio_device = QComboBox()          # filled when the capture page opens: the sound library is slow to load
        self.audio_device.currentIndexChanged.connect(self._audio_prefs_changed)
        self.audio_latency = QComboBox()
        self.audio_latency.addItem(tr("audio_latency_low"), "low")
        self.audio_latency.addItem(tr("audio_latency_normal"), "normal")
        found = self.audio_latency.findData(self.settings["audio_latency"])
        self.audio_latency.setCurrentIndex(found if found >= 0 else 0)
        self.audio_latency.currentIndexChanged.connect(self._audio_prefs_changed)
        self.audio_autostart = Toggle(checked=bool(self.settings["audio_autostart"]))
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(row(G["wifi"], tr("audio_live"), self.audio_toggle))
        layout.addWidget(row(G["volume"], tr("audio_volume"), volume))
        layout.addWidget(collapsible(G["gear"], tr("audio_settings"), [
            row(G["screen"], tr("audio_device"), self.audio_device),
            row(G["gear"], tr("audio_latency"), self.audio_latency),
            row(G["volume"], tr("audio_autostart"), self.audio_autostart)], opened=False))
        self.audio_health = QTimer(box)         # same: gone with the page when the language changes
        self.audio_health.timeout.connect(self._audio_check_health)
        self.audio_health.start(10000)
        self.audio_underruns = 0
        self.audio_hinted = False
        if self.settings["audio_autostart"]:
            QTimer.singleShot(2500, self._autostart_audio)   # the console may still be starting: the session retries by itself
        return box

    def _fill_outputs(self):
        """The Windows default first, then each output by the name Windows shows; the remembered one is selected when it is still there."""
        self.audio_device.blockSignals(True)
        self.audio_device.clear()
        try:
            outputs, default_name = netiso_player.list_outputs()
            self.audio_device.addItem(tr("audio_default_output", name=default_name), "")
            for name, _index in outputs[1:]:
                self.audio_device.addItem(name, name)
        except netiso_player.PlayerError:
            self.audio_device.addItem(tr("audio_default_output", name="Windows"), "")
        found = self.audio_device.findData(self.audio_prefs[0])
        self.audio_device.setCurrentIndex(found if found >= 0 else 0)
        self.audio_device.blockSignals(False)

    def _audio_prefs_changed(self, _index=None):
        self.audio_prefs = (self.audio_device.currentData() or "", self.audio_latency.currentData() or "low")
        session = self.audio_session
        if session:
            threading.Thread(target=self._apply_audio_prefs, args=(session,), daemon=True).start()

    def _apply_audio_prefs(self, session):
        """A game keeps one connection for as long as it runs: switch the output of the stream playing now, not at the next one."""
        try:
            switched = session.listener.replace_sink()
        except Exception as error:
            self.events.put(("audio", ("fallback_api", str(error))))
            return
        sink = getattr(session.listener.stream, "sink", None)
        self.events.put(("audio", ("switched", getattr(sink, "device", "") or "Windows") if switched else ("next", "")))

    def _mute_audio(self, muted):
        self.audio_muted = muted   # the stream stays open: only the volume goes to zero

    def _audio_volume(self):
        return 0.0 if self.audio_muted else self.audio_volume.value() / 100.0

    def _audio_sink(self):
        device, latency = self.audio_prefs
        return netiso_player.make_sink(device, latency, lambda kind, text: self.events.put(("audio", (kind, text))))

    def _autostart_audio(self):
        if self.console_ip.text().strip() and not self.audio_session:
            self.audio_toggle.setChecked(True)
            self._toggle_audio()

    def _toggle_audio(self):
        host = self.console_ip.text().strip()
        if not self.audio_toggle.isChecked():
            self._stop_audio()
            return
        if not host:
            self.audio_toggle.setChecked(False)
            inform(self, tr("find_none"))
            return
        if self.audio_session:
            return
        self._fill_outputs()
        try:
            self.audio_session = netiso_audio.Session(
                host, local_ip(host), self._audio_sink, self._audio_volume,
                lambda kind, text: self.events.put(("audio", (kind, text))), layout=self.settings.get("audio_layout") or None)
        except (OSError, netiso_audio.AudioError) as error:
            self.audio_toggle.setChecked(False)
            self._log(tr("audio_failed", error=error))
            return
        self._log(tr("audio_started"))

    def _stop_audio(self):
        session, self.audio_session = self.audio_session, None
        if session:
            threading.Thread(target=session.stop, daemon=True).start()

    def _on_audio(self, payload):
        kind, text = payload
        if kind == "connected":
            self._log(tr("audio_connected", host=text))
        elif kind == "down":
            self._log(tr("audio_down", reason=text))
        elif kind == "recovered":
            self._log(tr("audio_recovered"))
        elif kind == "fallback":
            self._log(tr("audio_device_missing", name=text))
        elif kind == "switched":
            self._log(tr("audio_prefs_now", name=text))
        elif kind == "next":
            self._log(tr("audio_prefs_next"))
        elif kind == "fallback_api":
            self._log(tr("audio_old_output", error=text))

    def _audio_check_health(self):
        """Crackles come from a queue that runs dry: after a few of them in a row with the low latency, say once what to change."""
        session = self.audio_session
        stream = session.listener.stream if session else None
        sink = getattr(stream, "sink", None)
        underruns = getattr(sink, "underruns", None)
        if underruns is None:
            return
        gained, self.audio_underruns = underruns - self.audio_underruns, underruns
        if gained >= 5 and not self.audio_hinted and self.audio_prefs[1] == "low":
            self.audio_hinted = True
            self._log(tr("audio_crackles"))

    # ---- emptying the console's clip folder (the only deletion the Manager does on the console) ----

    def _purge_transport(self, host, settings):
        """(transport, ftp to close or None): FTP when Aurora answers, else xbdm (a game is running)."""
        try:
            socket.create_connection((host, 21), 2).close()
            ftp = netiso_console.connect(host, settings["ftp_user"], settings["ftp_password"])
            return netiso_purge.FtpTransport(ftp, settings["remote_root"] + "/Clips"), ftp
        except (OSError, netiso_console.ConsoleError):
            return netiso_purge.XbdmTransport(host), None

    def _purge_clips(self):
        host = self.console_ip.text().strip()
        if not host:
            inform(self, tr("find_none"))
            return
        if self.recording:
            inform(self, tr("purge_recording"), "warning")
            return
        if self.purge_busy or self.watch_busy:
            inform(self, tr("purge_busy"), "warning")
            return
        self.purge_busy = True
        self.clip_purge.setEnabled(False)
        settings = self._collect_settings()
        folder = video_folder()

        def work():
            ftp = None
            try:
                transport, ftp = self._purge_transport(host, settings)
                if transport.kind == "xbdm" and netiso_purge.recording_now(host):
                    raise netiso_purge.PurgeError(tr("purge_recording"))
                self.events.put(("purgeplan", (netiso_purge.make_plan(transport.list(), folder), transport.kind)))
            except (OSError, netiso_xbdm.XbdmError, netiso_console.ConsoleError, netiso_purge.PurgeError) as error:
                self.events.put(("purgedone", tr("purge_failed", error=error)))
            finally:
                if ftp:
                    try:
                        ftp.quit()
                    except Exception:
                        pass
        threading.Thread(target=work, daemon=True).start()

    def _on_purgeplan(self, payload):
        clips, kind = payload
        if not clips:
            self._on_purgedone(tr("purge_none"))
            return
        missing = [c for c in clips if not c.on_pc]
        box = QMessageBox(self)
        box.setWindowTitle("NetISO Manager")
        box.setIcon(QMessageBox.Warning)
        box.setText(tr("purge_confirm", count=len(clips), mb="%.0f" % (sum(c.size for c in clips) / 1e6),
                       missing=len(missing), safe=len(clips) - len(missing)))
        check = QCheckBox(tr("purge_unfetched"))
        check.setEnabled(bool(missing))
        box.setCheckBox(check)
        delete = box.addButton(tr("purge_delete"), QMessageBox.DestructiveRole)
        cancel = box.addButton(tr("cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        if box.clickedButton() is not delete:
            self._on_purgedone(None)
            return
        chosen, kept = netiso_purge.selection(clips, check.isChecked())
        if not chosen:
            self._on_purgedone(tr("purge_nothing"))
            return
        host = self.console_ip.text().strip()
        settings = self._collect_settings()

        def work():
            ftp = None
            try:
                transport, ftp = self._purge_transport(host, settings)
                if transport.kind == "xbdm" and netiso_purge.recording_now(host):
                    raise netiso_purge.PurgeError(tr("purge_recording"))
                deleted, skipped, freed = netiso_purge.purge(
                    transport, chosen, lambda line: self.events.put(("log", line)),
                    netiso_purge.free_bytes(host), lambda: netiso_purge.free_bytes(host))
                self.events.put(("purgedone", tr("purge_done", deleted=deleted, kept=len(kept) + skipped, mb="%.0f" % (freed / 1e6))))
            except (OSError, netiso_xbdm.XbdmError, netiso_console.ConsoleError, netiso_purge.PurgeError) as error:
                self.events.put(("purgedone", tr("purge_failed", error=error)))
            finally:
                if ftp:
                    try:
                        ftp.quit()
                    except Exception:
                        pass
        threading.Thread(target=work, daemon=True).start()

    def _on_purgedone(self, text):
        self.purge_busy = False
        self.clip_purge.setEnabled(True)
        if text:
            self._log(text)

    def _capture(self):
        host = self.console_ip.text().strip()
        if not host:
            inform(self, tr("find_none"))
            return
        self.capture_button.setEnabled(False)
        if self.view is not None:
            self.view.shot.setEnabled(False)
        self._log(tr("capture_running"))
        folder = video_folder()
        path = os.path.join(folder, time.strftime("Xbox360_%Y%m%d_%H%M%S.png"))

        def work():
            try:
                os.makedirs(folder, exist_ok=True)
                result = netiso_capture.capture(host, path)
                texts = [tr("capture_done", fmt=result.decoder, layout=result.layout, path=path)]
                texts += [tr("capture_warning", warning=w) for w in result.warnings]
                self.events.put(("captured", texts))
                self.events.put(("picture", path))
            except (netiso_capture.NoReport, netiso_capture.UnsupportedFormat) as error:
                self.events.put(("captured", [tr("capture_no_picture", error=error, raw=path[:-4] + ".raw")]))
            except (OSError, netiso_capture.CaptureError, KeyError) as error:
                self.events.put(("captured", [tr("capture_failed", error=error)]))

        threading.Thread(target=work, daemon=True).start()

    def _on_viewlive(self, payload):
        view, kind, text = payload
        if view is self.view:
            view.live_event(kind, text)

    def _on_picture(self, path):
        """The screenshot just taken, shown on screen: one window, reused by the next one."""
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return
        if self.shot_window is None:
            self.shot_window = QDialog(self)
            column = QVBoxLayout(self.shot_window)
            self.shot_picture = QLabel(alignment=Qt.AlignCenter)
            self.shot_path = QLabel(wordWrap=True, textInteractionFlags=Qt.TextSelectableByMouse)
            folder = QPushButton(tr("capture_folder"))
            folder.clicked.connect(lambda: os.startfile(video_folder()))
            for widget in (self.shot_picture, self.shot_path, folder):
                column.addWidget(widget)
        self.shot_window.setWindowTitle(os.path.basename(path))
        self.shot_picture.setPixmap(pixmap.scaled(960, 540, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.shot_path.setText(path)
        self.shot_window.show()
        self.shot_window.raise_()

    def _on_captured(self, texts):
        self.capture_button.setEnabled(True)
        for text in texts:
            self._log(text)
        if self.view is not None:        # the view's own button: re-enabled, and the file name shown under the picture
            self.view.shot.setEnabled(True)
            self.view.status.setText(texts[0])

    def _console_found(self, payload):
        confirmed, hosts, quiet = payload
        self.find_button.setEnabled(True)
        best = (confirmed or hosts or [None])[0]
        if best is None:
            self._log(tr("find_none"))
            if not quiet:
                inform(self, tr("find_none"))
            return
        self.console_ip.setText(best)
        save_settings(self._collect_settings())
        self._refresh_pc_ip()
        self.checked_ip = None
        self._set_console_state(True)
        self._log(tr("find_found", host=best))
        self._check_links()
        others = [h for h in hosts if h != best]
        if others:
            self._log(tr("find_others", hosts=", ".join(others)))

    def _xenia_text(self):
        path = self.settings.get("xenia_path", "")
        return '%s<br><span style="color:#a3adb0; font-size:9pt">%s</span>' % (
            tr("xenia_setting"), path.replace("&", "&amp;").replace("<", "&lt;") if path else tr("xenia_not_set"))

    def _choose_xenia(self):
        """Asks where xenia_canary.exe is; True when one was chosen."""
        current = self.settings.get("xenia_path", "")
        xenia, _ = QFileDialog.getOpenFileName(self, tr("xenia_pick"), os.path.dirname(current), "Xenia (*.exe)")
        if not xenia:
            return False
        self.settings["xenia_path"] = os.path.normpath(xenia)
        save_settings(self._collect_settings())
        self.xenia_row.label.setText(self._xenia_text())
        return True

    def _play_on_pc(self):
        tile = self._selected_tile()
        if tile is None:
            inform(self, tr("xenia_no_game"))
            return
        xenia = self.settings.get("xenia_path", "")
        if (not xenia or not os.path.isfile(xenia)) and not self._choose_xenia():
            return
        try:
            netiso_tools.launch_xenia(self.settings["xenia_path"], tile.game())
            self._log(tr("xenia_started", name=tile.name))
        except OSError as error:
            self._log(tr("xenia_failed", error=error))
            inform(self, tr("xenia_failed", error=error), "error")

    def closeEvent(self, event):
        if self.awake:
            netiso_tools.keep_awake(False)
        save_settings(self._collect_settings())
        if self.view is not None:
            self.view.done(0)
        self.server.stop()
        if self.marker_written:
            self._set_marker(False, wait=4)
        event.accept()


def icon_file():
    from PySide6.QtGui import QIcon
    return QIcon(os.path.join(APP_DIR, "icon.ico"))


def main():
    app = QApplication(sys.argv[:1])
    app.setStyleSheet(STYLE)
    if load_settings()["language"] == "ar":
        app.setLayoutDirection(Qt.RightToLeft)
    window = App(minimized=netiso_winstart.MINIMIZED_FLAG in sys.argv[1:])
    if netiso_winstart.MINIMIZED_FLAG not in sys.argv[1:]:
        if window.settings["intro"]:
            window.play_intro()
        window.showMaximized()
    app.exec()


if __name__ == "__main__":
    multiprocessing.freeze_support()   # the clip converter starts worker processes
    main()
