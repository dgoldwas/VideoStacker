"""Small reusable controls."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QIcon, QPainter, QPaintEvent
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from . import theme


def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    return widget


def repolish(widget: QWidget) -> None:
    """Re-evaluate stylesheet rules after a dynamic property changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def set_prop(widget: QWidget, name: str, value: object) -> None:
    if widget.property(name) != value:
        widget.setProperty(name, value)
        repolish(widget)


class IconButton(QPushButton):
    """A button whose icon follows the theme."""

    def __init__(self, text: str, name: str, color_role: str, size: int = 16):
        super().__init__(f" {text}" if text else "")  # Qt leaves no gap between icon and text.
        self._name = name
        self._color_role = color_role
        self._size = size
        self.refresh_icon()

    def set_icon_name(self, name: str, color_role: str | None = None) -> None:
        self._name = name
        self._color_role = color_role or self._color_role
        self.refresh_icon()

    def refresh_icon(self) -> None:
        self.setIcon(theme.icon(self._name, getattr(theme.colors, self._color_role), self._size))

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self.refresh_icon()

    def enterEvent(self, event: object) -> None:
        super().enterEvent(event)
        if self._color_role == "MUTED" and not self.text():  # A bare icon brightens under the pointer.
            self.setIcon(theme.icon(self._name, theme.colors.TEXT, self._size))

    def leaveEvent(self, event: object) -> None:
        super().leaveEvent(event)
        self.refresh_icon()


class IconLabel(QWidget):
    """Draws an icon at paint time, so it stays sharp at any display scale."""

    def __init__(self, icon: Callable[[], QIcon], side: int, parent: QWidget | None = None):
        super().__init__(parent)
        self._icon = icon
        self.setFixedSize(side, side)

    def paintEvent(self, _event: QPaintEvent) -> None:
        self._icon().paint(QPainter(self), self.rect())


def button(text: str = "", kind: str | None = None, icon_name: str | None = None, color_role: str = "TEXT", tooltip: str = "") -> QPushButton:
    widget = IconButton(text, icon_name, color_role) if icon_name else QPushButton(text)
    if kind:
        widget.setProperty("kind", kind)
    if tooltip:
        widget.setToolTip(tooltip)
        widget.setAccessibleName(tooltip)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setAutoDefault(False)
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # The focus ring is for keyboard users.
    return widget


def glass(parent: QWidget | None = None) -> QFrame:
    """A pane of glass: translucent, rounded, lit along its top edge."""
    frame = QFrame(parent)
    frame.setObjectName("Glass")
    frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    return frame


class ElidedLabel(QLabel):
    """A one-line label that shortens long text instead of widening its parent."""

    def __init__(self, role: str = "muted", mode: Qt.TextElideMode = Qt.TextElideMode.ElideMiddle, parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("role", role)
        self._mode = mode
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setPen(self.palette().windowText().color())
        painter.setFont(self.font())
        text = self.fontMetrics().elidedText(self.text(), self._mode, self.contentsRect().width())
        painter.drawText(self.contentsRect(), int(self.alignment()) or int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)


class Segmented(QWidget):
    """An always-visible single choice."""

    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], parent: QWidget | None = None, *, icons: dict[str, str] | None = None):
        super().__init__(parent)
        self.setObjectName("Segmented")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QHBoxLayout(self)
        self.setFixedHeight(32)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        for value, text in options:
            segment = button(text, "segment", icon_name=icons.get(value) if icons else None, color_role="MUTED")
            segment.setCheckable(True)
            self._group.addButton(segment)
            self._buttons[value] = segment
            layout.addWidget(segment, 1)
            segment.clicked.connect(lambda _checked=False, chosen=value: self.changed.emit(chosen))

    def value(self) -> str:
        return next((value for value, segment in self._buttons.items() if segment.isChecked()), "")

    def set_value(self, value: str) -> None:
        if value in self._buttons:
            self._buttons[value].setChecked(True)

    def segment(self, value: str) -> QPushButton:
        return self._buttons[value]
