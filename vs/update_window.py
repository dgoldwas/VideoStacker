"""The update window, the same in every Warm Butter app.

It only shows a state and says which button was pressed; update_ui.py decides what to show and does the work.
To reuse it in another app, copy this file and the "update" lines of _CONTROLS in theme.py.
"""

from __future__ import annotations

import ctypes
import html
import sys
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from .widgets import button, label

WIDTH, MARGIN = 504, 24


@dataclass(frozen=True)
class UpdateMessage:
    title: str
    heading: str
    body: str = ""
    dismiss: str = "Close"  # Also what Esc and the title bar's close button mean.
    on_dismiss: Callable[[], object] | None = None
    action: str = ""  # The main button, in the accent.
    on_action: Callable[[], object] | None = None
    unasked: bool = False  # Opens by itself, so the keyboard starts on the dismiss button.
    other: str = ""  # A plain button before the dismiss button.
    on_other: Callable[[], object] | None = None
    notes_url: str = ""  # Adds a Release notes button, which leaves the window open.
    progress: float | None = None  # 0 to 1 for a progress bar, or -1 when the end is not known.


class UpdateWindow(QDialog):
    """Shows one message at a time. A button closes the window, then does its work."""

    about_to_act = Signal()

    def __init__(self, message: UpdateMessage, parent: QWidget | None):
        flags = Qt.WindowType.Dialog | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint
        super().__init__(parent, flags | Qt.WindowType.WindowSystemMenuHint | Qt.WindowType.WindowCloseButtonHint)
        self.setObjectName("UpdateWindow")
        self.setModal(True)
        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        layout.setContentsMargins(0, 0, 0, 0)
        self._page: QWidget | None = None
        self._chosen: Callable[[], object] | None = None
        self.finished.connect(self._closed)
        self.show_message(message)

    def show_message(self, message: UpdateMessage) -> None:
        """Show this message, in place of the one before it if the window is open."""
        self.message = message
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        layout.setSpacing(0)
        self.heading = label("", "updateHeading", wrap=True)
        self.body = label("", "updateBody", wrap=True)
        self.bar: QProgressBar | None = None
        layout.addWidget(self.heading)
        layout.addSpacing(12)
        if message.progress is not None:
            self.bar = QProgressBar()
            self.bar.setTextVisible(False)
            self.bar.setAccessibleName(message.heading)
            layout.addWidget(self.bar)
            if message.body:
                layout.addSpacing(12)
        layout.addWidget(self.body)
        self.body.setVisible(bool(message.body))
        layout.addSpacing(20)
        self._row = QHBoxLayout()
        self._row.setSpacing(8)
        self._row.addStretch(1)
        layout.addLayout(self._row)
        self.buttons: list[QPushButton] = []
        if message.notes_url:
            self._add("Release notes", self._open_notes).setToolTip("Open the release notes in your browser")
        if message.other:
            self._add(message.other, lambda: self._choose(message.on_other))
        main = self._add(message.dismiss, self.reject)
        if message.action:
            action = self._add(message.action, lambda: self._choose(message.on_action), "primary")
            main = main if message.unasked else action

        old, self._page = self._page, page
        if old is not None:
            self.layout().removeWidget(old)
            old.hide()
            old.deleteLater()
        self.layout().addWidget(page)
        # After the page has a parent, so that the app's style sheet has set the fonts.
        self._write(self.heading, message.heading)
        self.set_progress(message.progress, message.body)
        self.setWindowTitle(message.title)
        self.setAccessibleName(message.heading)
        main.setDefault(True)
        main.setFocus()
        if self.isVisible():
            self.layout().activate()
            self._place()

    def set_progress(self, progress: float | None, body: str) -> None:
        if self.bar is not None and progress is not None:
            self.bar.setRange(0, 0 if progress < 0 else 100)
            self.bar.setValue(int(progress * 100))
        self._write(self.body, body)
        self.setAccessibleDescription(body)

    @staticmethod
    def _write(widget: QLabel, text: str) -> None:
        widget.setTextFormat(Qt.TextFormat.RichText)
        # A file path may break after each folder; Qt would otherwise cut it off.
        widget.setText(html.escape(text).replace("\n", "<br>").replace("\\", "\\&#8203;"))
        widget.setAccessibleName(text)
        widget.setFixedWidth(WIDTH - MARGIN * 2)
        widget.ensurePolished()
        widget.setFixedHeight(widget.heightForWidth(WIDTH - MARGIN * 2))

    def _add(self, text: str, act: Callable[[], object], kind: str | None = None) -> QPushButton:
        widget = button(text, kind)
        widget.setAutoDefault(True)  # Enter presses the focused button.
        widget.clicked.connect(lambda: act())
        self._row.addWidget(widget)
        self.buttons.append(widget)
        return widget

    def _choose(self, act: Callable[[], object] | None) -> None:
        self._chosen = act
        self.accept()

    def _closed(self, result: int) -> None:
        act = self._chosen if result == QDialog.DialogCode.Accepted else self.message.on_dismiss
        self._chosen = None
        self.about_to_act.emit()
        if act is not None:
            act()

    def _open_notes(self) -> None:
        if not QDesktopServices.openUrl(QUrl(self.message.notes_url)):
            self._write(self.body, f"Couldn't open the browser. The release notes are at {self.message.notes_url}")

    def _place(self) -> None:
        """Center on the main window, within its monitor."""
        if sys.platform == "win32":
            # Qt adds the app's name to the title, which the icon beside it already says.
            ctypes.windll.user32.SetWindowTextW(ctypes.c_void_p(int(self.winId())), ctypes.c_wchar_p(self.message.title))
        owner = self.parentWidget()
        if owner is None:
            return
        place = self.frameGeometry()
        place.moveCenter(owner.window().frameGeometry().center())
        work = owner.screen().availableGeometry()
        self.move(
            max(work.left(), min(place.left(), work.right() + 1 - place.width())),
            max(work.top(), min(place.top(), work.bottom() + 1 - place.height())),
        )

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        if not event.spontaneous():
            self._place()
