"""NetISO Manager 2.0 window (Qt): pick ISO folders, show the games in Aurora, serve them to the console.

Same engine and same behaviour as NetISOManager.pyw (Tkinter), which stays the
reference until this window does everything it does. Layout: HB's three-column
design, look: HB's UI kit (netiso_qtui).
"""

import ftplib
import json
import os
import queue
import socket
import sys
import tempfile
import threading
import time
import webbrowser

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

import netiso_console
import netiso_content
import netiso_i18n
import netiso_iso
import netiso_network
import netiso_nova
import netiso_server
import netiso_tools
import netiso_winstart
from netiso_i18n import tr
from netiso_qtui import (BLUE, COVER, G, GREEN, ORANGE, RED, STYLE, Background, CoverGrid, HeaderBand, Toggle, TransferFlow, scrolled,
                         art, card, collapsible, front_cover, glyph, icon, placeholder_cover, row,
                         saved_cover)

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.abspath(__file__)
STUB_PATH = os.path.join(APP_DIR, "stub.xex")
SETTINGS_PATH = os.path.join(os.environ.get("APPDATA", APP_DIR), "NetISOManager", "settings.json")
TRACE_PATH = os.path.join(os.path.dirname(SETTINGS_PATH), "server_trace.log")
netiso_iso.CHECKED_PATH = os.path.join(os.path.dirname(SETTINGS_PATH), "checked_isos.json")
netiso_iso.load_checked()
DONATION_URL = "https://ko-fi.com/x360remap"
DOCS_DIRS = (os.path.join(APP_DIR, "docs"), os.path.join(APP_DIR, "..", "docs"))
WATCH_INTERVAL_MS = 15000
STATUS_INTERVAL_MS = 1000
ADDRESS_CHECK_MS = 5 * 60 * 1000
MARKER_INTERVAL_MS = 8000           # Aurora uses the marker up at each start
REFRESH_PAUSE_S = 180
PROMPT_NAMES_MAX = 8
AWAKE_IDLE_S = 600
# shortcut: settings defaults duplicated from NetISOManager.pyw; keep in step until the Tkinter window is removed.
DEFAULTS = {
    "language": "en", "folders": [], "recursive": True, "auto_detect": True, "group_discs": True,
    "fast_read": True, "console_ip": "", "ftp_user": "xboxftp", "ftp_password": "xboxftp",
    "remote_root": "/Hdd1/NetISO", "http_user": "xboxhttp", "http_password": "xboxhttp",
    "console_game_folders": ["/Hdd1/Games"], "autostart_server": True, "welcome_shown": False,
    "active_discs": {}, "xenia_path": "", "update_dismissed": "", "refresh_aurora": True,
    "games_view": "list",
}
STATE_COLOURS = {"netiso": GREEN, "console": BLUE}


def load_settings():
    settings = json.loads(json.dumps(DEFAULTS))
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            settings.update(json.load(f))
    except (OSError, ValueError):
        pass
    for key in ("ftp_user", "ftp_password", "http_user", "http_password"):
        if not settings.get(key):
            settings[key] = DEFAULTS[key]  # a login left blank means Aurora's factory one
    return settings


def save_settings(settings):
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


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


def ask(parent, text):
    return QMessageBox.question(parent, "NetISO Manager", text) == QMessageBox.Yes


def inform(parent, text, kind="info"):
    {"info": QMessageBox.information, "warning": QMessageBox.warning,
     "error": QMessageBox.critical}[kind](parent, "NetISO Manager", text)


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
        self.resize(680, 440)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.open:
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

    def show_capture(self, image, info, seconds):
        if not self.open:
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


LOGIN_KEYS = (("ftp_user", False), ("ftp_password", True), ("http_user", False), ("http_password", True))
FOLDER_KEYS = (("remote_root", False), ("console_folders", False))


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
        self._build()
        self._timer(100, self._drain_events, repeat=True)
        self._timer(WATCH_INTERVAL_MS, self._watch, repeat=True)
        self._timer(STATUS_INTERVAL_MS, self._show_playing, repeat=True)
        self._timer(ADDRESS_CHECK_MS, self._check_address, repeat=True)
        QTimer.singleShot(3000, self._check_address)
        if not self.settings["console_ip"]:
            QTimer.singleShot(1500, lambda: self._find_console(quiet=True))
        self._timer(MARKER_INTERVAL_MS, self._keep_marker, repeat=True)
        if self.settings["folders"]:
            self._scan()
        if self.settings["autostart_server"]:
            self._autostart_server()
        threading.Thread(target=self._look_for_update, daemon=True).start()
        if minimized:
            self.showMinimized()
        elif not self.settings["welcome_shown"]:
            QTimer.singleShot(800, self._welcome)

    def _timer(self, ms, action, repeat=False):
        timer = QTimer(self, interval=ms, singleShot=not repeat)
        timer.timeout.connect(action)
        timer.start()
        return timer

    # ---- layout

    def _build(self):
        body = Background()
        root = QVBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 10)
        root.setSpacing(12)
        root.addWidget(self._header())
        columns = QHBoxLayout()
        columns.setContentsMargins(12, 0, 12, 0)
        columns.setSpacing(14)
        columns.addWidget(self._sources(), 25)
        columns.addWidget(self._games(), 47)
        columns.addWidget(self._console(), 28)
        root.addLayout(columns, 1)
        journal = QHBoxLayout()
        journal.setContentsMargins(12, 0, 12, 0)
        journal.addWidget(self._journal())
        root.addLayout(journal)
        self.setCentralWidget(body)
        for line in self.log_history:
            self._show_log_line(line)
        self._refresh_pc_ip()
        self._show_server_state()
        self._set_busy(self.busy)

    def _header(self):
        box = HeaderBand()
        line = QHBoxLayout(box)
        line.setContentsMargins(16, 10, 12, 12)
        line.setSpacing(14)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        logo = QLabel()
        drawn = art("logo")
        if drawn:   # HB's logo with the name drawn in it
            logo.setPixmap(drawn.scaledToHeight(64, Qt.SmoothTransformation))
        else:       # one label: the name keeps its Latin order in the Arabic layout too
            logo.setText('<span style="font-size:27pt; font-weight:700; color:%s">NetISO</span>'
                         '<span style="font-size:27pt; font-weight:300; color:#cfd6d9"> Manager</span>' % GREEN)
        texts.addWidget(logo)
        texts.addWidget(QLabel("%s  ·  v%s" % (tr("qt_tagline"), netiso_tools.APP_VERSION), objectName="subtitle"))
        line.addLayout(texts, 1)
        language = QPushButton(netiso_i18n.LANGUAGES[netiso_i18n.language()], objectName="link")
        language.setIcon(icon(G["globe"], size=20))
        menu = QMenu(language)
        for code, label in netiso_i18n.LANGUAGES.items():
            menu.addAction(label, lambda c=code: self._change_language(c))
        language.setMenu(menu)
        line.addWidget(language)
        for name, text, colour, action in ((G["help"], tr("qt_guide"), "#edf1f2", self._open_guide),
                                           (G["heart"], tr("qt_support"), "#ff4d4d", self._open_donation_page)):
            button = QPushButton(text, objectName="link")
            button.setIcon(icon(name, colour, 20))
            button.clicked.connect(action)
            line.addWidget(button)
        return box

    def _sources(self):
        box, column = card(G["folder"], tr("qt_sources"))
        buttons = QHBoxLayout()
        buttons.addStretch()
        add = QPushButton(tr("add_folder"))
        add.setIcon(icon(G["add_folder"], GREEN))
        add.clicked.connect(self._add_folder)
        remove = QPushButton(tr("remove"))
        remove.clicked.connect(self._remove_folder)
        buttons.addWidget(add)
        buttons.addWidget(remove)
        column.addLayout(buttons)
        self.folder_list = QListWidget()
        self.folder_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        for folder in self.settings["folders"]:
            self.folder_list.addItem(QListWidgetItem(icon(G["folder"], "#f2c14e"), folder))
        column.addWidget(self.folder_list, 1)
        refresh = QPushButton(tr("refresh"))
        refresh.setIcon(icon(G["refresh"]))
        refresh.clicked.connect(lambda: self._scan())
        column.addWidget(refresh)
        toggles = QHBoxLayout()
        self.recursive = Toggle(tr("qt_subfolders"), self.settings["recursive"])
        self.recursive.toggled.connect(lambda _on: self._scan())
        self.auto_detect = Toggle(tr("qt_autodetect"), self.settings["auto_detect"])
        toggles.addWidget(self.recursive)
        toggles.addWidget(self.auto_detect)
        toggles.addStretch()
        column.addLayout(toggles)
        return box

    def _games(self):
        self.search = QLineEdit(placeholderText=tr("qt_search"))
        self.search.addAction(icon(G["search"], "#c2cbc4"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(260)
        self.search.textChanged.connect(self._filter_games)
        box, column = card(G["pad"], tr("qt_games_pc"), self.search)
        counts = QHBoxLayout()
        self.counts = QLabel(objectName="hint")
        counts.addWidget(self.counts, 1)
        self.views = QStackedWidget()
        for index, (name, key, mode) in enumerate(((G["list"], "qt_view_list", "list"),
                                                    (G["tiles"], "qt_view_tiles", "tiles"))):
            button = QPushButton(tr(key), objectName="view", checkable=True, autoExclusive=True,
                                 checked=self.settings["games_view"] == mode)
            button.setIcon(icon(name))
            button.clicked.connect(lambda _on, i=index, m=mode: self._set_view(i, m))
            counts.addWidget(button)
        column.addLayout(counts)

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
        self.grid = CoverGrid()
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._cover_menu)
        self.grid.itemSelectionChanged.connect(lambda: self._select(self.grid.currentRow()))
        self.views.addWidget(self.table)
        self.views.addWidget(self.grid)
        self.views.setCurrentIndex(1 if self.settings["games_view"] == "tiles" else 0)
        column.addWidget(self.views, 1)
        buttons = QHBoxLayout()
        for name, key, action in ((G["disc"], "next_disc", self._next_disc),
                                  (G["play"], "xenia_button", self._play_on_pc)):
            button = QPushButton(tr(key))
            button.setIcon(icon(name))
            button.clicked.connect(action)
            buttons.addWidget(button)
        column.addLayout(buttons)
        self._fill_tree()
        return box

    def _console(self):
        box, column = card(G["screen"], tr("qt_console_aurora"))
        self.console_state = QLabel()
        column.addWidget(self.console_state, 0, Qt.AlignRight)
        self.flow = TransferFlow((("PC", tr("qt_flow_pc")), ("NetISO", tr("qt_flow_netiso")),
                                  ("Xbox 360", tr("qt_flow_console"))))
        column.addWidget(self.flow)
        address = QHBoxLayout()
        self.console_ip = QLineEdit(self.settings["console_ip"], placeholderText=tr("console_ip"))
        address.addWidget(self.console_ip, 1)
        self.find_button = QPushButton(tr("find_button"))
        self.find_button.clicked.connect(self._find_console)
        address.addWidget(self.find_button)
        column.addLayout(address)
        self.push_button = QPushButton(tr("sync_button"), objectName="sync")
        self.push_button.setIcon(icon(G["sync"], "white", 22))
        self.push_button.setIconSize(QSize(22, 22))
        self.push_button.clicked.connect(self._push)
        column.addWidget(self.push_button)

        server = QFrame(objectName="section")
        lines = QVBoxLayout(server)
        lines.setContentsMargins(14, 10, 14, 10)
        top = QHBoxLayout()
        top.addWidget(glyph(G["wifi"]))
        self.server_state = QLabel()
        top.addWidget(self.server_state, 1)
        self.server_toggle = Toggle()
        self.server_toggle.clicked.connect(self._toggle_server)
        top.addWidget(self.server_toggle)
        lines.addLayout(top)
        self.playing = QLabel(tr("nothing_playing"), objectName="hint")
        self.pc_ip = QLabel(objectName="hint")
        lines.addWidget(self.playing)
        lines.addWidget(self.pc_ip)
        column.addWidget(server)

        logins = row(G["user"], tr("qt_logins"))
        logins.clicked.connect(lambda: self._edit_logins(tr("qt_logins"), LOGIN_KEYS))
        destination = row(G["destination"], tr("qt_destination"))
        destination.clicked.connect(lambda: self._edit_logins(tr("qt_destination"), FOLDER_KEYS))
        self.group_discs = Toggle(checked=self.settings["group_discs"])
        self.group_discs.toggled.connect(lambda _on: self._scan())
        self.autostart = Toggle(checked=self.settings["autostart_server"])
        self.with_windows = Toggle(checked=netiso_winstart.is_enabled())
        self.with_windows.toggled.connect(self._toggle_windows_start)
        column.addWidget(collapsible(G["gear"], tr("qt_sync_settings"), [
            logins, destination,
            row(G["tiles"], tr("group_discs"), self.group_discs),
            row(G["power"], tr("autostart"), self.autostart),
            row(G["info"], tr("start_with_windows"), self.with_windows),
        ], opened=False))
        tools = []
        for name, key, action in ((G["list"], "test_button", self._test_setup),
                                  (G["download"], "setup_button", lambda: self._setup()),
                                  (G["screen"], "view_button", self._open_view)):
            line = row(name, tr(key))
            line.clicked.connect(action)
            tools.append(line)
        self.test_button, self.setup_button = tools[0], tools[1]
        column.addWidget(collapsible(G["wrench"], tr("qt_tools"), tools))
        self.fast_read = Toggle(checked=self.settings["fast_read"])
        column.addWidget(row(G["bolt"], "<b>%s</b>" % tr("qt_fast_loading"), self.fast_read))
        column.addStretch()
        self._set_console_state(None)
        return scrolled(box)

    def _journal(self):
        box, column = card(G["file"], tr("log_frame").split(". ", 1)[-1])
        self.log = QTextBrowser(objectName="journal")
        self.log.setFixedHeight(86)
        column.addWidget(self.log)
        return box

    def _show_log_line(self, line):
        stamp, _, text = line.partition("  ")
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
        save_settings(self._collect_settings())

    def _selected_tile(self):
        row_ = self.table.currentRow()
        return self.tiles[row_] if 0 <= row_ < len(self.tiles) else None

    def _select(self, index):
        """Keeps the list and the tiles on the same game."""
        if not 0 <= index < len(self.tiles):
            return
        for view in (self.table, self.grid):
            view.blockSignals(True)
        self.table.selectRow(index)
        self.grid.setCurrentRow(index)
        for view in (self.table, self.grid):
            view.blockSignals(False)

    def _filter_games(self, text):
        for index, tile in enumerate(self.tiles):
            hidden = text.lower() not in tile.name.lower()
            self.table.setRowHidden(index, hidden)
            self.grid.item(index).setHidden(hidden)

    def _edit_logins(self, title, keys):
        dialog = LoginsDialog(self, title, keys)
        if dialog.exec():
            self.settings.update(dialog.values())
            save_settings(self._collect_settings())

    def _change_language(self, code):
        if code == netiso_i18n.language():
            return
        self._collect_settings()
        self.settings["language"] = code
        save_settings(self.settings)
        netiso_i18n.set_language(code)
        QApplication.instance().setLayoutDirection(Qt.RightToLeft if code == "ar" else Qt.LeftToRight)
        self._build()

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
        self.settings["welcome_shown"] = True
        save_settings(self._collect_settings())
        if ask(self, tr("welcome")):
            self._open_donation_page()

    # ---- events

    def _server_event(self, kind, text):
        """Called from server threads: journal lines go to the window, traces to a file."""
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
        self._offer_packages(*payload)

    def _on_view(self, payload):
        view, image, info, seconds = payload
        if view is self.view:
            view.show_capture(image, info, seconds)

    def _on_setup(self, payload):
        self._set_busy(False)
        self._setup_finished(payload)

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
        pc_ip, old = payload
        self.checked_ip = pc_ip
        self._set_console_state(True)
        if old is not None:
            self._refresh_pc_ip()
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
            "console_ip": self.console_ip.text().strip(),
            "autostart_server": self.autostart.isChecked(),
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

    def _scan(self, prompt=False):
        settings = self._collect_settings()
        save_settings(settings)
        folders, recursive, group_discs = list(settings["folders"]), settings["recursive"], settings["group_discs"]
        self.prompt_next_scan = prompt
        self._log(tr("scanning", count=len(folders)))

        def work():
            snapshot = netiso_iso.snapshot(folders, recursive)
            self.events.put(("scanned", netiso_iso.scan(folders, recursive, group_discs) + (snapshot,)))

        threading.Thread(target=work, daemon=True).start()

    def _show_tiles(self, tiles, errors, snapshot):
        before = {tile.name for tile in self.tiles}
        for tile in tiles:
            chosen = self.settings["active_discs"].get("%08X" % tile.title_id)
            if chosen in [game.disc for game in tile.games]:
                tile.active = chosen
        self.tiles = tiles
        self.scanned = snapshot
        self.server.set_tiles(tiles)
        self._fill_tree()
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

    def _cover(self, title_id, disc):
        path = os.path.join(self._covers_folder(), "%08X.png" % title_id)
        return saved_cover(path, disc) if os.path.exists(path) else None

    def _fetch_covers(self):
        """Covers the PC does not have yet, from the addresses Aurora keeps. Silent when
        the console or XboxUnity cannot be reached: tried again at the next scan."""
        settings = dict(self._collect_settings())
        missing = sorted({tile.title_id for tile in self.tiles if self._cover(tile.title_id, "") is None})
        if not settings["console_ip"] or not missing or self.covers_busy:
            return
        self.covers_busy = True
        folder = self._covers_folder()

        def work():
            try:
                ftp = netiso_console.connect(settings["console_ip"], settings["ftp_user"], settings["ftp_password"])
                try:
                    for title_id in netiso_content.download_covers(ftp, missing, folder):
                        self.events.put(("cover", title_id))
                finally:
                    ftp.quit()
            except (OSError, ftplib.Error, netiso_console.ConsoleError):
                pass
            finally:
                self.covers_busy = False

        threading.Thread(target=work, daemon=True).start()

    def _cover_menu(self, position):
        item = self.grid.itemAt(position)
        if item is None:
            return
        title_id, disc = item.data(Qt.UserRole)
        path = os.path.join(self._covers_folder(), "%08X.png" % title_id)
        menu = QMenu(self.grid)
        menu.addAction(icon(G["folder"]), tr("cover_choose"), lambda: self._choose_cover(title_id))
        if os.path.exists(path):
            menu.addAction(icon(G["refresh"]), tr("cover_reset"), lambda: self._reset_cover(title_id, item.text()))
        menu.exec(self.grid.viewport().mapToGlobal(position))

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
        os.makedirs(self._covers_folder(), exist_ok=True)
        front_cover(image).save(os.path.join(self._covers_folder(), "%08X.png" % title_id))
        self._on_cover(title_id)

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
        self.table.setRowCount(len(self.tiles))
        self.grid.clear()
        for index, tile in enumerate(self.tiles):
            game = tile.game()
            disc = (tr("disc_of", disc=game.disc, count=len(tile.games))
                    + ("" if game.role == "game" else " (%s)" % tr("role_" + game.role))
                    if tile.multi_disc else "%d/%d" % (game.disc, game.discs))
            state = self.states.get(tile.name)
            colour = QColor(STATE_COLOURS.get(state, ORANGE))
            cells = ("●", tile.name, disc, tr("size_gb", size=game.size / 1e9), "%08X" % tile.title_id,
                     os.path.dirname(game.path), "●  " + labels.get(state, tr("state_pending")))
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if column in (0, len(cells) - 1):
                    item.setForeground(colour)
                if column == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(index, column, item)
            tile_disc = "%d/%d" % (game.disc, len(tile.games)) if tile.multi_disc else ""
            cover = QListWidgetItem(self._cover(tile.title_id, tile_disc) or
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
            self.view.raise_()
            return
        settings = self._console_settings()
        if settings is not None:
            self.view = ConsoleView(self, settings)
            self.view.show()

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
                    pc_ip, lambda old: self.events.put(("address", (pc_ip, old))), pending)
                sent = sum(1 for state in states.values() if state == "netiso")
                message = tr("sync_done", netiso=sent, console=len(states) - sent)
            except (netiso_console.ConsoleError, netiso_iso.IsoError) as error:
                states, message = None, tr("sync_failed", error=error)
                self.events.put(("unreachable", None))
            self.events.put(("pushed", (message, states)))
            if pending:
                self.events.put(("packages", (settings, pending)))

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
        if plugin_file is None and not ask(self, tr("setup_confirm", ip=pc_ip)):
            return
        self._set_busy(True)

        def work():
            try:
                changed = netiso_console.setup_console(
                    settings, pc_ip, plugin_file, lambda text: self.events.put(("log", text)))
                result = ("done", changed)
            except netiso_console.PluginMissing as error:
                result = ("plugin", str(error))
            except (netiso_console.ConsoleError, OSError) as error:
                result = ("failed", str(error))
            self.events.put(("setup", result))

        threading.Thread(target=work, daemon=True).start()

    def _setup_finished(self, result):
        kind, detail = result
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
            self.events.put(("address", (pc_ip, old)))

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
        self.server_toggle.setChecked(running)
        self.flow.set_active(running)
        self.server_state.setText('<b>%s</b> &nbsp;·&nbsp; %s %d &nbsp;·&nbsp; <span style="color:%s">●</span> %s'
                                  % (tr("qt_server"), tr("qt_port"), self.server.port,
                                     GREEN if running else "#8d9699",
                                     tr("qt_running") if running else tr("server_stopped")))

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
        buttons = QDialogButtonBox()
        buttons.addButton(tr("packages_install"), QDialogButtonBox.AcceptRole)
        buttons.addButton(tr("cancel"), QDialogButtonBox.RejectRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        column.addWidget(buttons)
        dialog.resize(640, 560)
        if dialog.exec():
            selected = [p for p, b in chosen if b.isChecked()]
            if selected:
                self._install_packages(settings, selected)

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
            self.checks_window.show()
        else:
            self.checks_window.raise_()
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
        others = [h for h in hosts if h != best]
        if others:
            self._log(tr("find_others", hosts=", ".join(others)))

    def _play_on_pc(self):
        tile = self._selected_tile()
        if tile is None:
            inform(self, tr("xenia_no_game"))
            return
        xenia = self.settings.get("xenia_path", "")
        if not xenia or not os.path.isfile(xenia):
            xenia, _ = QFileDialog.getOpenFileName(self, tr("xenia_pick"), "", "Xenia (*.exe)")
            if not xenia:
                return
            self.settings["xenia_path"] = os.path.normpath(xenia)
            save_settings(self._collect_settings())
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
        window.showMaximized()
    app.exec()


if __name__ == "__main__":
    main()
