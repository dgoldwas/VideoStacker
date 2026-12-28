"""The Preferences window. Choices preview at once, and are kept only with OK."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QDialog, QHBoxLayout, QVBoxLayout, QWidget

from . import theme
from .glass import SideTabs, Swatch, field_grid
from .widgets import Segmented, button, label


class PreferencesDialog(QDialog):
    """Holds the choices until it is accepted. The window then applies `mode` and `accent`."""

    previewed = Signal(str, str)

    def __init__(self, mode: str, accent: str, parent: QWidget):
        super().__init__(parent)
        self._original = (mode, accent)
        self.setObjectName("Preferences")
        self.setWindowTitle("Preferences")
        self.setMinimumSize(720, 440)
        self.resize(760, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(0)
        layout.addWidget(label("Preferences", "title"))
        layout.addSpacing(14)
        self.tabs = SideTabs()
        layout.addWidget(self.tabs, 1)
        self._fill_appearance(self.tabs.add_page("Appearance", "palette"), mode, accent)

        layout.addSpacing(16)
        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.cancel_button = button("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        self.cancel_button.setAutoDefault(True)  # Enter presses Cancel only when it has focus. Otherwise it is OK.
        self.ok_button = button("OK", "primary")
        self.ok_button.clicked.connect(self.accept)
        for widget in (self.cancel_button, self.ok_button):
            widget.setMinimumWidth(84)
            footer.addWidget(widget)
        layout.addLayout(footer)
        self.ok_button.setDefault(True)
        self.tabs.tabs[0].setFocus()

    def _fill_appearance(self, page: QVBoxLayout, mode: str, accent: str) -> None:
        grid = field_grid()
        self.mode = Segmented([(name, name) for name in theme.MODES], icons={"System": "monitor", "Light": "sun", "Dark": "moon"})
        self.mode.setFixedWidth(280)
        self.mode.setAccessibleName("Theme")
        for name in theme.MODES:
            self.mode.segment(name).setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.mode.set_value(mode)
        theme_name = label("Theme", "field")
        theme_name.setFixedHeight(32)
        grid.addWidget(theme_name, 0, 0, Qt.AlignmentFlag.AlignTop)
        theme_column = QVBoxLayout()
        theme_column.setSpacing(6)
        theme_column.addWidget(self.mode, 0, Qt.AlignmentFlag.AlignLeft)
        theme_column.addWidget(label("System follows Windows’ app mode.", "hint", wrap=True))
        grid.addLayout(theme_column, 0, 1)

        swatches = QHBoxLayout()
        swatches.setSpacing(8)
        group = QButtonGroup(self)
        group.setExclusive(True)
        self.accents: dict[str, Swatch] = {}
        for name, tint in theme.ACCENTS.items():
            swatch = Swatch(name, tint)
            swatch.setChecked(name == accent)
            group.addButton(swatch)
            self.accents[name] = swatch
            swatches.addWidget(swatch)
        self.accent_name = label(accent, "dialogBody")
        swatches.addSpacing(2)
        swatches.addWidget(self.accent_name)
        swatches.addStretch(1)
        grid.addWidget(label("Accent", "field"), 1, 0)
        grid.addLayout(swatches, 1, 1)
        page.addLayout(grid)

        self.mode.changed.connect(self._look_chosen)
        group.buttonClicked.connect(self._look_chosen)

    def look(self) -> tuple[str, str]:
        return self.mode.value(), next(name for name, swatch in self.accents.items() if swatch.isChecked())

    def has_changes(self) -> bool:
        return self.look() != self._original

    def _look_chosen(self, *_args: object) -> None:
        mode, accent = self.look()
        self.accent_name.setText(accent)
        self.previewed.emit(mode, accent)
