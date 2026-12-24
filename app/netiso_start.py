"""The first installation, one step at a time: each step says what to do, does it, and lights up when it really worked."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from netiso_i18n import tr
from netiso_qtui import G, GAP, MARGIN, scrolled, with_icon
from netiso_scene import Panel

STEPS = ("folders", "console", "plugin", "restart", "play")


class StartPage(QWidget):
    """app gives start_state() -> {step: done} and start_note(step) -> text, and the actions."""

    def __init__(self, app):
        super().__init__(objectName="transparent")
        self.app = app
        line = QHBoxLayout(self)
        line.setContentsMargins(MARGIN, 0, MARGIN, 0)
        line.setSpacing(GAP)

        side = Panel()
        column = QVBoxLayout(side)
        column.setContentsMargins(20, 20, 20, 20)
        column.setSpacing(8)
        column.addWidget(QLabel(tr("start_title"), objectName="card_title", wordWrap=True))
        column.addWidget(QLabel(tr("start_intro"), objectName="hint", wordWrap=True))
        column.addSpacing(8)
        self.marks, self.lines = [], []
        for index, step in enumerate(STEPS):
            button = QPushButton(objectName="row", checkable=True, autoExclusive=True)
            button.setAccessibleName(tr("start_%s_title" % step))
            inside = QHBoxLayout(button)
            inside.setContentsMargins(8, 4, 12, 4)
            inside.setSpacing(12)
            mark = QLabel(str(index + 1), objectName="key", alignment=Qt.AlignCenter)
            mark.setFixedSize(28, 28)
            inside.addWidget(mark)
            inside.addWidget(QLabel(tr("start_%s_title" % step)), 1)
            button.clicked.connect(lambda _on, i=index: self.go(i))
            column.addWidget(button)
            self.marks.append(mark)
            self.lines.append(button)
        column.addStretch()
        side.setFixedWidth(340)
        line.addWidget(side)

        main = Panel(24)
        column = QVBoxLayout(main)
        column.setContentsMargins(32, 28, 32, 24)
        column.setSpacing(16)
        self.stack = QStackedWidget()
        self.notes = []
        for step in STEPS:
            self.stack.addWidget(scrolled(self._step(step)))
        column.addWidget(self.stack, 1)
        foot = QHBoxLayout()
        foot.setSpacing(12)
        self.previous = QPushButton(tr("start_previous"))
        self.previous.clicked.connect(lambda: self.go(self.stack.currentIndex() - 1))
        self.next = QPushButton()
        self.next.clicked.connect(self._next)
        foot.addWidget(self.previous)
        foot.addStretch()
        foot.addWidget(self.next)
        column.addLayout(foot)
        line.addWidget(main, 1)

        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.refresh)
        self.done = {}
        self.go(0)

    def _step(self, step):
        box = QWidget(objectName="transparent")
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(QLabel(tr("start_%s_title" % step), objectName="hero", wordWrap=True))
        # remote_root is an FTP path (/Hdd1/NetISO); Aurora shows the same folder as Hdd1:\\NetISO
        folder = self.app.settings["remote_root"].strip("/").replace("/", ":\\", 1).replace("/", "\\")
        values = {"folder": folder} if step == "play" else {}
        text = QLabel(tr("start_%s_text" % step, **values), wordWrap=True)
        text.setMaximumWidth(760)               # a line stays easy to read in a wide window
        column.addWidget(text)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        app = self.app

        def button(text, icon, action, main=True):
            made = with_icon(QPushButton(text, objectName="play" if main else ""), icon, "white" if main else "#e8ede9")
            made.clicked.connect(lambda: (action(), self.refresh()))
            actions.addWidget(made)
            return made

        if step == "folders":
            button(tr("add_folder"), G["add_folder"], app._add_folder)
        elif step == "console":
            button(tr("start_search"), G["wifi"], app._find_console)
            self.address = QLineEdit(placeholderText=tr("console_ip"))
            self.address.setAccessibleName(tr("console_ip"))
            self.address.setFixedWidth(200)
            self.address.textEdited.connect(app.console_ip.setText)
            self.address.editingFinished.connect(app._check_links)
            actions.addWidget(self.address)
        elif step == "plugin":
            button(tr("setup_hdd"), G["drive"], lambda: app.start_setup("Hdd:"))
            button(tr("setup_usb"), G["drive"], lambda: app.start_setup("Usb:"), main=False)
        elif step == "play":
            button(tr("sync_button"), G["sync"], app._push)
            button(tr("start_my_games"), G["pad"], lambda: app._show_page(0), main=False)
        actions.addStretch()
        column.addLayout(actions)
        note = QLabel(objectName="hint", wordWrap=True)
        self.notes.append(note)
        column.addWidget(note)
        column.addStretch()
        return box

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()
        self.done = self.app.start_state()
        self.go(next((i for i, step in enumerate(STEPS) if not self.done[step]), 0))

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def go(self, index):
        index = max(0, min(len(STEPS) - 1, index))
        self.stack.setCurrentIndex(index)
        self.lines[index].setChecked(True)
        self.app.start_enter(STEPS[index])
        self.refresh()

    def _next(self):
        if self.stack.currentIndex() == len(STEPS) - 1:
            self.app._show_page(0)
        else:
            self.go(self.stack.currentIndex() + 1)

    def refresh(self):
        self.done = self.app.start_state()
        index = self.stack.currentIndex()
        step = STEPS[index]
        for i, name in enumerate(STEPS):
            self.marks[i].setText("\u2713" if self.done[name] else str(i + 1))
            if self.marks[i].property("hub") != self.done[name]:
                self.marks[i].setProperty("hub", self.done[name])         # the green badge
                self.marks[i].style().polish(self.marks[i])
        if step == "plugin" and self.app.start_results is None:
            self.app._start_checks()                 # the console may have answered only now
        self.notes[index].setText(self.app.start_note(step))
        if step == "console" and not self.address.hasFocus():
            self.address.setText(self.app.console_ip.text())
        self.previous.setVisible(index > 0)
        last = index == len(STEPS) - 1
        self.next.setText(tr("start_finish") if last else tr("start_next") if self.done[step] else tr("start_skip"))
        name = "play" if self.done[step] and not last else ""
        if self.next.objectName() != name:
            self.next.setObjectName(name)
            self.next.style().polish(self.next)
