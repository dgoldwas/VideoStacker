"""Colors, fonts, the application stylesheet, and the icon set.

The palette matches FrameGrabber, VideoTrimmer and QuickResize: a near-black (or near-white) base tinted by the
videos, glass panels that are lit along their top edge, and one accent. The controls match WBTunes.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

MODES = ("System", "Light", "Dark")
DEFAULT_MODE = "Dark"
DEFAULT_ACCENT = "Butter"


@dataclass(frozen=True)
class Accent:
    dark: str
    light: str
    ink: str
    swatch_deep: str


# Shared with FrameGrabber, VideoTrimmer and QuickResize.
ACCENTS = {
    "Butter": Accent("#F5C451", "#F5C451", "#8F6400", "#9A6B00"),
    "Graphite": Accent("#E6E6E6", "#2B2B2B", "#2B2B2B", "#161616"),
    "Sky": Accent("#6CB6FF", "#3B82D9", "#2F6FC0", "#1F6FD0"),
    "Mint": Accent("#7FD1A6", "#3FA676", "#2B7F57", "#1E7F52"),
    "Rose": Accent("#F29BB0", "#D9577A", "#B8405F", "#C2476A"),
    "Violet": Accent("#B9A4F5", "#7C62D6", "#6A4FC8", "#6A4FD0"),
    "Coral": Accent("#FF9B7A", "#E5673F", "#C2502C", "#BF4A26"),
}


@dataclass(frozen=True)
class Colors:
    DARK: bool
    BG: str
    WINDOW_BORDER: str
    GLASS: str
    GLASS_EDGE: str
    GLASS_EDGE_TOP: str
    CONTROL: str
    CONTROL_HOVER: str
    HAIRLINE: str
    OUTLINE: str
    WELL: str
    STAGE: str
    MENU: str
    MENU_BORDER: str
    TEXT: str
    MUTED: str
    FAINT: str
    SUCCESS: str
    DANGER: str
    WARNING: str
    BACKDROP_OPACITY: float
    # Control fills shared with WBTunes. They are #AARRGGBB, so they sit on any background.
    PANEL: str
    TEXT_BODY: str
    QUIET: str
    QUIET_HOVER: str
    QUIET_PRESSED: str
    SUBTLE: str
    HOVER: str
    SELECTED: str
    TRACK: str
    SEGMENT: str
    SEGMENT_ON: str
    FIELD: str
    FIELD_FOCUS: str
    FIELD_BORDER: str
    DIVIDER: str
    DIALOG_BORDER: str
    TOAST: str
    TOAST_BORDER: str
    SCROLL: str
    SCROLL_HOVER: str
    ERROR_BORDER: str
    # The top bar.
    OPEN_NAME: str
    MENU_BAR_HOVER: str
    DANGER_FILL: str = "#C4453B"
    ACCENT: str = ACCENTS[DEFAULT_ACCENT].dark
    ACCENT_TEXT: str = ACCENTS[DEFAULT_ACCENT].dark
    ON_ACCENT: str = "#1A1A1C"
    SELECTION_MARK: str = ACCENTS[DEFAULT_ACCENT].dark
    WORDMARK_ACCENT: str = ACCENTS[DEFAULT_ACCENT].dark  # Its chip is dark in both themes.
    ACCENT_SOFT: str = "rgba(245, 196, 81, 40)"


def _rgba(r: int, g: int, b: int, a: int) -> str:
    return f"rgba({r}, {g}, {b}, {a})"


DARK = Colors(
    DARK=True, BG="#0D0F13", WINDOW_BORDER="#282C34",
    GLASS=_rgba(255, 255, 255, 14), GLASS_EDGE=_rgba(255, 255, 255, 22), GLASS_EDGE_TOP=_rgba(255, 255, 255, 44),
    CONTROL=_rgba(255, 255, 255, 16), CONTROL_HOVER=_rgba(255, 255, 255, 30),
    HAIRLINE=_rgba(255, 255, 255, 20),
    OUTLINE=_rgba(255, 255, 255, 40), WELL="#121419", STAGE="#07080B",
    MENU="#1B1F27", MENU_BORDER="#363B46", TEXT="#F2F4F8", MUTED="#A6AEBD", FAINT="#8C95A6",
    SUCCESS="#3DDC97", DANGER="#FF8A8A", WARNING="#E9B44C", BACKDROP_OPACITY=0.22,
    PANEL="#1B1F27",
    TEXT_BODY="#D6D6DA", QUIET="#12FFFFFF", QUIET_HOVER="#1FFFFFFF", QUIET_PRESSED="#0DFFFFFF", SUBTLE="#09FFFFFF",
    HOVER="#0FFFFFFF", SELECTED="#17FFFFFF", TRACK="#24FFFFFF", SEGMENT="#0FFFFFFF", SEGMENT_ON="#21FFFFFF",
    FIELD="#0FFFFFFF", FIELD_FOCUS="#17FFFFFF", FIELD_BORDER="#17FFFFFF", DIVIDER="#12FFFFFF",
    DIALOG_BORDER="#1AFFFFFF", TOAST="#343439", TOAST_BORDER="#24FFFFFF", SCROLL="#33FFFFFF", SCROLL_HOVER="#59FFFFFF",
    ERROR_BORDER="#E5645A", OPEN_NAME="#9A9AA2", MENU_BAR_HOVER="#1CFFFFFF",
)
LIGHT = Colors(
    DARK=False, BG="#F0F0F3", WINDOW_BORDER="#C8C8CE",
    GLASS=_rgba(255, 255, 255, 158), GLASS_EDGE=_rgba(0, 0, 0, 24), GLASS_EDGE_TOP=_rgba(255, 255, 255, 255),
    CONTROL=_rgba(0, 0, 0, 13), CONTROL_HOVER=_rgba(0, 0, 0, 23),
    HAIRLINE=_rgba(0, 0, 0, 22),
    OUTLINE=_rgba(0, 0, 0, 40), WELL="#E8E8EC", STAGE="#16181D",
    MENU="#FCFCFD", MENU_BORDER="#D6D6DB", TEXT="#1B1B1E", MUTED="#55555C", FAINT="#6A6A74",
    SUCCESS="#2E7D4F", DANGER="#B3261E", WARNING="#825806", BACKDROP_OPACITY=0.16,
    PANEL="#FCFCFD",
    TEXT_BODY="#2C2C31", QUIET="#0D000000", QUIET_HOVER="#17000000", QUIET_PRESSED="#08000000", SUBTLE="#08000000",
    HOVER="#0D000000", SELECTED="#12000000", TRACK="#1F000000", SEGMENT="#0D000000", SEGMENT_ON="#FFFFFF",
    FIELD="#FFFFFF", FIELD_FOCUS="#FFFFFF", FIELD_BORDER="#1F000000", DIVIDER="#12000000",
    DIALOG_BORDER="#17000000", TOAST="#FFFFFF", TOAST_BORDER="#1F000000", SCROLL="#33000000", SCROLL_HOVER="#59000000",
    ERROR_BORDER="#D93025", OPEN_NAME="#6B6B73", MENU_BAR_HOVER="#12000000",
)
colors = DARK


def mode_name(value: object) -> str:
    return next((mode for mode in MODES if isinstance(value, str) and mode.casefold() == value.casefold()), DEFAULT_MODE)


def accent_name(value: object) -> str:
    return next((name for name in ACCENTS if isinstance(value, str) and name.casefold() == value.casefold()), DEFAULT_ACCENT)


def _luminance(color: str) -> float:
    rgb = QColor(color)
    channels = (rgb.redF(), rgb.greenF(), rgb.blueF())
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(first: str, second: str) -> float:
    low, high = sorted((_luminance(first), _luminance(second)))
    return (high + 0.05) / (low + 0.05)


def apply(dark: bool, name: str) -> bool:
    """Restyle the whole application. Returns False when nothing changed."""
    global colors
    base = DARK if dark else LIGHT
    tint = ACCENTS[accent_name(name)]
    fill = tint.dark if dark else tint.light
    ink = tint.dark if dark else tint.ink
    on_fill = max(("#1A1A1C", "#FFFFFF"), key=lambda color: contrast(color, fill))
    soft = QColor(ink)
    selected = replace(base, ACCENT=fill, ACCENT_TEXT=ink, ON_ACCENT=on_fill, SELECTION_MARK=ink if dark else base.TEXT, WORDMARK_ACCENT=tint.dark,
                       ACCENT_SOFT=_rgba(soft.red(), soft.green(), soft.blue(), 46 if dark else 34))
    app = QApplication.instance()
    if colors == selected and app.styleSheet():
        return False
    colors = selected

    role = QPalette.ColorRole
    palette = QPalette()
    for key, value in {
        role.Window: colors.BG, role.WindowText: colors.TEXT, role.Base: colors.WELL,
        role.AlternateBase: colors.WELL, role.Text: colors.TEXT, role.Button: colors.MENU,
        role.ButtonText: colors.TEXT, role.ToolTipBase: colors.MENU, role.ToolTipText: colors.TEXT,
        role.Highlight: colors.ACCENT, role.Accent: colors.ACCENT, role.HighlightedText: colors.ON_ACCENT,
        role.Link: colors.ACCENT_TEXT, role.PlaceholderText: colors.FAINT,
    }.items():
        palette.setColor(key, QColor(value))
    for key in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, key, QColor(colors.FAINT))
    QApplication.setPalette(palette)
    app.setStyleSheet((_CONTROLS + _TOP_BAR + _APP).format_map({
        **vars(colors),
        "ACCENT_HOVER": _translucent(colors.ACCENT, 230),
        "ACCENT_PRESSED": _translucent(colors.ACCENT, 194),
        "DANGER_HOVER": _translucent(colors.DANGER_FILL, 230),
        "DANGER_PRESSED": _translucent(colors.DANGER_FILL, 194),
    }))
    return True


def is_dark() -> bool:
    return colors.DARK


def _translucent(color: str, alpha: int) -> str:
    result = QColor(color)
    result.setAlpha(alpha)
    return result.name(QColor.NameFormat.HexArgb)


_ICONS = {
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "film": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M10 9.5v5l4-2.5z"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "swap": '<path d="M4 8h15.5M16 4.5 19.5 8 16 11.5M20 16H4.5M8 12.5 4.5 16 8 19.5"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.4v.2"/>',
    "stack": '<rect x="4" y="3" width="16" height="8" rx="2"/><rect x="4" y="13" width="16" height="8" rx="2"/>',
    "stitch": '<rect x="2" y="7" width="8.5" height="10" rx="2"/><rect x="13.5" y="7" width="8.5" height="10" rx="2"/>',
    "speaker": '<path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "resize": '<rect x="3" y="3" width="18" height="18" rx="2.5"/><path d="M14 7h3v3M10 17H7v-3M17 7l-4.5 4.5M7 17l4.5-4.5"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/>',
    "upload": '<path d="M12 16V5M7 10l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.2"/>',
    "palette": '<path d="M12 3a9 9 0 0 0 0 18c1.5 0 2.2-.9 2.2-2 0-1.3-1-1.6-1-2.7 0-1 .8-1.7 1.9-1.7H17a4 4 0 0 0 4-4C21 6.4 17 3 12 3z"/><circle cx="7.6" cy="12.4" r=".9"/><circle cx="9.6" cy="8.2" r=".9"/><circle cx="14.6" cy="7.6" r=".9"/>',
    "monitor": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M12 16v4M8 20h8"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
    "moon": '<path d="M20 15A8 8 0 1 1 9 4a7 7 0 0 0 11 11z"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z"/>',
    "open": '<path d="M14 4h6v6M20 4l-9 9M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4"/>',
}


def icon_pixmap(name: str, color: str, size: int, ratio: float = 2.0, stroke: float = 1.8) -> QPixmap:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{_ICONS[name]}</svg>'
    )
    side = round(size * ratio)
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, side, side))
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def icon(name: str, color: str | None = None, size: int = 18) -> QIcon:
    return _icon(name, color or colors.TEXT, colors.FAINT, size)


@lru_cache(maxsize=200)
def _icon(name: str, color: str, disabled: str, size: int) -> QIcon:
    result = QIcon()
    for ratio in (1.0, 1.5, 2.0, 3.0):
        result.addPixmap(icon_pixmap(name, color, size, ratio), QIcon.Mode.Normal)
        result.addPixmap(icon_pixmap(name, disabled, size, ratio), QIcon.Mode.Disabled)
    return result


def _family(*names: str) -> str:
    available = set(QFontDatabase.families())
    return next((name for name in names if name in available), names[-1])


def ui_font(point_size: float = 10, weight: QFont.Weight = QFont.Weight.Normal, display: bool = False) -> QFont:
    names = ("Segoe UI Variable Display", "Segoe UI") if display else ("Segoe UI Variable Text", "Segoe UI")
    font = QFont(_family(*names))
    font.setPointSizeF(point_size)
    font.setWeight(weight)
    return font


def mono_font(point_size: float = 9.5) -> QFont:
    font = QFont(_family("Cascadia Mono", "Consolas"))
    font.setPointSizeF(point_size)
    return font


# The standard controls, matching WBTunes. QuickResize has the same block. Keyboard focus is drawn by glass.FocusRing.
_CONTROLS = """
* {{ outline: none; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-size: 18px; font-weight: 600; }}
QLabel[role="dialogTitle"] {{ font-size: 17px; font-weight: 600; }}
QLabel[role="dialogBody"] {{ color: {TEXT_BODY}; font-size: 13px; }}
QLabel[role="updateHeading"] {{ font-size: 21px; font-weight: 600; }}
QLabel[role="updateBody"] {{ color: {MUTED}; font-size: 13px; }}
QLabel[role="field"] {{ color: {MUTED}; font-size: 13px; }}
QLabel[role="heading"] {{ font-size: 13px; font-weight: 600; }}
QLabel[role="hint"] {{ color: {FAINT}; font-size: 13px; }}
QLabel[role="hint"][tone="warn"] {{ color: {WARNING}; }}
QLabel[role="hint"][tone="error"] {{ color: {DANGER}; }}

QPushButton {{
    background: {QUIET}; border: none; border-radius: 8px;
    padding: 0 14px; font-size: 13px; min-height: 32px;
}}
QPushButton:hover {{ background: {QUIET_HOVER}; }}
QPushButton:pressed {{ background: {QUIET_PRESSED}; color: {TEXT_BODY}; }}
QPushButton:disabled {{ background: {SUBTLE}; color: {FAINT}; }}

QPushButton[kind="primary"] {{ background: {ACCENT}; color: {ON_ACCENT}; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[kind="primary"]:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton[kind="primary"]:disabled {{ background: {QUIET}; color: {FAINT}; }}

QPushButton[kind="danger"] {{ background: {DANGER_FILL}; color: #FFFFFF; font-weight: 600; }}
QPushButton[kind="danger"]:hover {{ background: {DANGER_HOVER}; }}
QPushButton[kind="danger"]:pressed {{ background: {DANGER_PRESSED}; }}
QPushButton[kind="danger"]:disabled {{ background: {QUIET}; color: {FAINT}; }}

QPushButton[kind="ghost"] {{ background: transparent; color: {MUTED}; padding: 0 10px; }}
QPushButton[kind="ghost"]:hover {{ background: {QUIET_HOVER}; }}
QPushButton[kind="ghost"]:pressed {{ background: {QUIET_PRESSED}; }}
QPushButton[kind="ghost"]:disabled {{ background: transparent; color: {FAINT}; }}

QPushButton[kind="icon"] {{ background: transparent; padding: 0; min-width: 32px; max-width: 32px; max-height: 32px; }}
QPushButton[kind="icon"]:hover {{ background: {QUIET_HOVER}; }}
QPushButton[kind="icon"]:pressed {{ background: {QUIET_PRESSED}; }}
QPushButton[kind="icon"]:disabled {{ background: transparent; }}
QPushButton[kind="toastClose"] {{ background: transparent; padding: 0; border-radius: 7px; min-width: 26px; max-width: 26px; min-height: 26px; max-height: 26px; }}
QPushButton[kind="toastClose"]:hover {{ background: {QUIET_HOVER}; }}
QPushButton[kind="toastClose"]:pressed {{ background: {QUIET_PRESSED}; }}

#Segmented {{ background: {SEGMENT}; border: none; border-radius: 8px; }}
QPushButton[kind="segment"] {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0 2px; color: {MUTED}; min-height: 24px; max-height: 24px; }}
QPushButton[kind="segment"]:hover {{ color: {TEXT}; }}
QPushButton[kind="segment"]:checked {{ background: {SEGMENT_ON}; border-color: {DIVIDER}; color: {TEXT}; font-weight: 600; }}
QPushButton[kind="segment"]:disabled {{ color: {FAINT}; }}
QPushButton[kind="segment"]:checked:disabled {{ background: {QUIET}; color: {MUTED}; }}

QLineEdit {{
    background: {FIELD}; border: 1px solid {FIELD_BORDER}; border-radius: 7px; padding: 0 7px; min-height: 30px;
    font-size: 13px; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}
QLineEdit:focus {{ background: {FIELD_FOCUS}; border-color: {ACCENT_TEXT}; }}
QLineEdit:disabled {{ background: {SUBTLE}; color: {FAINT}; }}
QLineEdit[invalid="true"] {{ border-color: {ERROR_BORDER}; }}

QProgressBar {{ background: {TRACK}; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 2px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {SCROLL}; border-radius: 3px; min-height: 28px; margin: 3px; }}
QScrollBar::handle:vertical:hover {{ background: {SCROLL_HOVER}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QToolTip {{ background: {MENU}; color: {TEXT}; border: 1px solid {MENU_BORDER}; border-radius: 8px; padding: 1px 3px; font-size: 12px; }}

QDialog#GlassDialog {{ background: transparent; }}
QDialog#Preferences, QDialog#UpdateWindow {{ background: {PANEL}; }}
#PageScroll, #Page {{ background: transparent; border: none; }}
#HelpTopics, #HelpPage {{ background: transparent; border: none; }}
#Toast {{ background: {TOAST}; border: 1px solid {TOAST_BORDER}; border-radius: 10px; }}
#Toast QLabel {{ font-size: 13px; }}
"""


# The two-row top bar in topbar.py, shared with Spreadshot and WBTunes.
_TOP_BAR = """
#TopBar {{ background: transparent; }}
#Wordmark {{ background: rgba(13, 15, 19, 184); color: #F2F4F8; border-radius: 6px; padding: 1px 8px 2px 8px; font-size: 13px; }}
QLabel[role="openName"] {{ color: {OPEN_NAME}; font-size: 13px; padding-bottom: 2px; }}
QPushButton[kind="gear"], QPushButton[kind="caption"], QPushButton[kind="close"] {{
    background: transparent; color: {TEXT}; border: none; padding: 0; font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets";
}}
QPushButton[kind="gear"] {{ border-radius: 8px; font-size: 14px; min-width: 36px; max-width: 36px; min-height: 32px; max-height: 32px; }}
QPushButton[kind="caption"], QPushButton[kind="close"] {{ border-radius: 0; font-size: 10px; min-width: 46px; max-width: 46px; min-height: 40px; max-height: 40px; }}
QPushButton[kind="gear"]:hover, QPushButton[kind="caption"]:hover, QPushButton[kind="caption"][hover="true"] {{ background: {QUIET_HOVER}; }}
QPushButton[kind="gear"]:pressed, QPushButton[kind="caption"]:pressed, QPushButton[kind="caption"][hover="pressed"] {{ background: {QUIET_PRESSED}; }}
QPushButton[kind="close"]:hover {{ background: #C42B1C; color: #FFFFFF; }}
QPushButton[kind="close"]:pressed {{ background: #A32A1E; color: #FFFFFF; }}
QMenuBar {{ background: transparent; border: none; padding: 0; spacing: 2px; font-size: 13px; }}
QMenuBar::item {{ background: transparent; padding: 4px 9px; border-radius: 7px; color: {TEXT_BODY}; }}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {MENU_BAR_HOVER}; color: {TEXT}; }}
"""


# Video Stacker's own panels, labels, and compact controls.
_APP = """
QMainWindow, QDialog {{ background: {BG}; }}

#Glass {{
    background: {GLASS}; border: 1px solid {GLASS_EDGE}; border-top-color: {GLASS_EDGE_TOP}; border-radius: 12px;
}}
#Glass[drop="true"] {{ border-color: {ACCENT_TEXT}; background: {ACCENT_SOFT}; }}
#Stage {{ background: {STAGE}; border-radius: 10px; }}
#StatusBar, #Body {{ background: transparent; }}
#PanelScroll, #PanelScroll > QWidget, #PanelContent {{ background: transparent; border: none; }}

QLabel[role="section"] {{ color: {MUTED}; font-size: 8.5pt; font-weight: 700; }}
QLabel[role="caption"] {{ color: {FAINT}; font-size: 8.5pt; }}
QLabel[role="caption"][tone="error"] {{ color: {DANGER}; }}
QLabel[role="muted"] {{ color: {MUTED}; font-size: 9pt; }}
QLabel[role="name"] {{ font-size: 10.5pt; font-weight: 600; }}
QLabel[role="value"] {{ color: {ACCENT_TEXT}; font-size: 9pt; font-weight: 600; }}
QLabel[role="chip"] {{
    background: {CONTROL}; border: 1px solid {HAIRLINE}; border-radius: 7px; padding: 3px 6px; font-size: 8.5pt;
}}
QLabel[role="slot"] {{
    background: {ACCENT}; color: {ON_ACCENT}; border-radius: 6px; padding: 1px 7px; font-size: 8.5pt; font-weight: 700;
}}
QLabel[role="percent"] {{ color: {ACCENT_TEXT}; font-size: 9pt; font-weight: 700; }}
QLabel[role="status"] {{ color: {MUTED}; font-size: 9pt; }}
QLabel[role="status"][tone="error"] {{ color: {DANGER}; }}
QLabel[role="credit"] {{ color: {FAINT}; font-size: 8.5pt; }}
QLabel[role="credit"] a {{ color: {ACCENT_TEXT}; }}

QPushButton[kind="link"] {{ background: transparent; color: {ACCENT_TEXT}; font-size: 9.5pt; font-weight: 600; padding: 2px 4px; min-height: 16px; }}
QPushButton[kind="link"]:hover {{ color: {TEXT}; }}
QPushButton[kind="link"]:disabled {{ color: {FAINT}; }}

QMenu {{ background: {MENU}; color: {TEXT}; border: 1px solid {MENU_BORDER}; border-radius: 8px; padding: 5px; }}
QMenu::item {{ padding: 6px 28px 6px 10px; border-radius: 5px; }}
QMenu::item:selected {{ background: {ACCENT}; color: {ON_ACCENT}; }}
QMenu::item:disabled {{ color: {FAINT}; }}
QMenu::separator {{ height: 1px; margin: 4px 6px; background: {MENU_BORDER}; }}
"""
