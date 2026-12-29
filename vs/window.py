"""The main window: two video cards, the output panel, and the merged title and status bars."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMenuBar,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import APP_VERSION, DISPLAY_NAME, core, frame, settings as settings_store, theme
from .glass import GlassDialog, ToastStack, ask
from .help_window import CHANGELOG_URL, FAQ, GITHUB_URL, WARM_BUTTER_URL, HelpWindow, open_web, report_problem
from .placement import WindowPlacement
from .preferences import PreferencesDialog
from .topbar import TopBar
from .update_ui import UpdateController
from .widgets import ElidedLabel, Segmented, button, glass, label, repolish, set_prop

SLOTS = ("a", "b")
FRAME_HINT = "Each clip keeps its shape, with black bars where it doesn’t fill the frame."


def asset_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root / "assets" / name


@dataclass
class Clip:
    path: str
    info: core.VideoInfo | None = None
    image: QImage | None = None
    error: str = ""


def file_mark(path: str) -> tuple[str, int, int] | None:
    """Tells one file from another, or from itself after a change. None when there is no file."""
    try:
        facts = os.stat(path)
    except OSError:
        return None
    return os.path.normcase(os.path.abspath(path)), facts.st_mtime_ns, facts.st_size


# ---------------------------------------------------------------- painting helpers


def fit(size: QSize, box: QRectF) -> QRectF:
    """The largest rectangle of `size`'s shape centered in `box`."""
    if size.width() <= 0 or size.height() <= 0:
        return QRectF(box)
    scale = min(box.width() / size.width(), box.height() / size.height())
    w, h = size.width() * scale, size.height() * scale
    return QRectF(box.x() + (box.width() - w) / 2, box.y() + (box.height() - h) / 2, w, h)


def tint_image(images: list[QImage | None]) -> QImage | None:
    """A few pixels of color from each video, side by side, muted so the window never competes with them."""
    present = [image for image in images if image is not None and not image.isNull()]
    if not present:
        return None
    columns = 4
    tint = QImage(columns * len(images), 5, QImage.Format.Format_RGB32)
    tint.fill(QColor(theme.colors.BG))
    painter = QPainter(tint)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    for index, image in enumerate(images):
        if image is not None and not image.isNull():
            painter.drawImage(QRect(index * columns, 0, columns, 5), image.scaled(columns * 4, 20, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
    painter.end()
    for y in range(tint.height()):
        for x in range(tint.width()):
            color = tint.pixelColor(x, y)
            gray = 0.2126 * color.red() + 0.7152 * color.green() + 0.0722 * color.blue()
            mix = 0.55
            tint.setPixelColor(x, y, QColor(*(round(gray + (c - gray) * mix) for c in (color.red(), color.green(), color.blue()))))
    return tint


class Backdrop(QWidget):
    """The window's base color, washed with a little color from the chosen videos."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Backdrop")
        self._tint: QImage | None = None
        self._scaled: QImage | None = None

    def set_tint(self, tint: QImage | None) -> None:
        self._tint = tint
        self._scaled = None
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        self._scaled = None
        super().resizeEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.colors.BG))
        if self._tint is None:
            return
        if self._scaled is None:
            size = QSize(max(1, self.width() // 3), max(1, self.height() // 3))
            self._scaled = self._tint.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(theme.colors.BACKDROP_OPACITY)
        painter.drawImage(self.rect(), self._scaled)


class Stage(QWidget):
    """A video card's picture, or the drop prompt when it is empty. Clicking it browses for a video."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.image: QImage | None = None
        self.message = ""
        self.busy = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, _event: QPaintEvent) -> None:
        c = theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        box = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(box, 10, 10)
        painter.fillPath(path, QColor(c.STAGE))
        if self.image is not None and not self.image.isNull():
            painter.setClipPath(path)
            painter.drawImage(fit(self.image.size(), box), self.image)
            return
        dashed = QPen(QColor(255, 255, 255, 46), 1.2, Qt.PenStyle.DashLine)
        dashed.setDashPattern([4, 4])
        painter.setPen(dashed)
        painter.drawRoundedRect(box.adjusted(8.5, 8.5, -8.5, -8.5), 8, 8)
        icon = theme.icon_pixmap("film", "#A6AEBD", 30, self.devicePixelRatioF())
        center = box.center()
        painter.drawPixmap(QPoint(round(center.x() - 15), round(center.y() - 34)), icon)
        painter.setPen(QColor("#F2F4F8"))
        painter.setFont(theme.ui_font(10.5, QFont.Weight.DemiBold))
        painter.drawText(QRectF(box.x(), center.y() + 2, box.width(), 22), Qt.AlignmentFlag.AlignCenter, self.message or "Drop a video here")
        painter.setPen(QColor("#8C95A6"))
        painter.setFont(theme.ui_font(9))
        hint = "Reading…" if self.busy else "or click to browse"
        painter.drawText(QRectF(box.x(), center.y() + 24, box.width(), 20), Qt.AlignmentFlag.AlignCenter, hint)


class VideoCard(QFrame):
    """One source: its picture, name, and facts."""

    browse = Signal(str)
    remove = Signal(str)

    def __init__(self, slot: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.slot = slot
        self.setObjectName("Glass")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.badge = label(slot.upper(), "slot")
        header.addWidget(self.badge)
        self.title = label(f"VIDEO {slot.upper()}", "section")
        header.addWidget(self.title)
        self.role = label("", "caption")
        header.addWidget(self.role)
        header.addStretch(1)
        self.remove_button = button("", "icon", icon_name="close", color_role="MUTED", tooltip=f"Remove Video {slot.upper()}")
        self.remove_button.clicked.connect(lambda: self.remove.emit(self.slot))
        policy = self.remove_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.remove_button.setSizePolicy(policy)
        header.addWidget(self.remove_button)
        layout.addLayout(header)

        self.stage = Stage()
        self.stage.clicked.connect(lambda: self.browse.emit(self.slot))
        layout.addWidget(self.stage, 1)

        self.name = ElidedLabel("name", Qt.TextElideMode.ElideMiddle)
        self.path = ElidedLabel("caption", Qt.TextElideMode.ElideMiddle)
        layout.addWidget(self.name)
        layout.addWidget(self.path)
        chips = QHBoxLayout()
        chips.setSpacing(4)
        self.chips = [label("", "chip") for _ in range(4)]
        for chip in self.chips:
            chips.addWidget(chip)
        chips.addStretch(1)
        layout.addLayout(chips)
        self.show_clip(None)

    def set_role(self, text: str) -> None:
        self.role.setText(text)

    def set_drop(self, active: bool) -> None:
        set_prop(self, "drop", "true" if active else None)

    def show_clip(self, clip: Clip | None, busy: bool = False) -> None:
        self.stage.image = clip.image if clip else None
        self.stage.busy = busy
        self.stage.message = "Couldn't read this video" if clip and clip.error else ""
        self.stage.update()
        self.remove_button.setVisible(clip is not None)
        if clip is None:
            self.name.setText("No video yet")
            self.path.setText("MP4, MOV, MKV, AVI, WEBM and more")
            facts: list[str] = []
        else:
            self.name.setText(Path(clip.path).name)
            self.path.setText(clip.error or str(Path(clip.path).parent))
            info = clip.info
            facts = [] if info is None else [
                f"{info.width} × {info.height}",
                core.format_duration(info.duration),
                f"{info.fps:.3g} fps" if info.fps else info.codec,
                "Audio" if info.has_audio else "No audio",
            ]
        for chip, fact in zip(self.chips, facts + [""] * 4):
            chip.setText(fact)
            chip.setVisible(bool(fact))


class LayoutPreview(QWidget):
    """A small drawing of the finished video: A above B, or A then B."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.mode = "stack"
        self.clips: dict[str, Clip | None] = {"a": None, "b": None}
        self.stitch_size: tuple[int, int] | None = None
        self.setMinimumHeight(110)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(300, 120)

    def _info(self, slot: str) -> core.VideoInfo:
        clip = self.clips.get(slot)
        if clip is not None and clip.info is not None:
            return clip.info
        return core.VideoInfo(1920, 1080, 0, False)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        a, b = self._info("a"), self._info("b")
        if self.mode == "stack":
            (aw, ah), (bw, bh) = core.balanced_dimensions(a, b)
            width, height = core.stack_size(a, b)
            canvas = fit(QSize(width, height), area)
            scale = canvas.width() / width
            self._frame(painter, canvas)
            top = QRectF(canvas.x(), canvas.y(), canvas.width(), ah * scale)
            bottom = QRectF(canvas.x(), canvas.y() + (ah + core.STACK_GAP) * scale, canvas.width(), bh * scale)
            self._picture(painter, "a", top, QSize(aw, ah))
            self._picture(painter, "b", bottom, QSize(bw, bh))
        else:
            width, height = self.stitch_size or (a.width, a.height)
            gap = 22.0
            single = fit(QSize(width, height), QRectF(area.x(), area.y(), (area.width() - gap) / 2, area.height()))
            left = QRectF(area.center().x() - gap / 2 - single.width(), single.y(), single.width(), single.height())
            right = QRectF(area.center().x() + gap / 2, single.y(), single.width(), single.height())
            for slot, box in (("a", left), ("b", right)):
                self._frame(painter, box)
                info = self._info(slot)
                self._picture(painter, slot, box, QSize(info.width, info.height))
            painter.setPen(QPen(QColor(theme.colors.MUTED), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            mid = QPoint(round(area.center().x()), round(left.center().y()))
            painter.drawLine(mid.x() - 5, mid.y(), mid.x() + 5, mid.y())
            painter.drawLine(mid.x() + 1, mid.y() - 4, mid.x() + 5, mid.y())
            painter.drawLine(mid.x() + 1, mid.y() + 4, mid.x() + 5, mid.y())

    def _frame(self, painter: QPainter, box: QRectF) -> None:
        painter.setPen(QPen(_qcolor(theme.colors.OUTLINE), 1))
        painter.setBrush(QColor("#000000"))
        painter.drawRoundedRect(box.adjusted(-0.5, -0.5, 0.5, 0.5), 4, 4)

    def _picture(self, painter: QPainter, slot: str, region: QRectF, size: QSize) -> None:
        clip = self.clips.get(slot)
        target = fit(size, region)
        if clip is not None and clip.image is not None and not clip.image.isNull():
            painter.drawImage(fit(clip.image.size(), target), clip.image)
            return
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_qcolor(theme.colors.CONTROL_HOVER))
        painter.drawRect(target.adjusted(1, 1, -1, -1))
        painter.setPen(QColor(theme.colors.MUTED))
        painter.setFont(theme.ui_font(11, QFont.Weight.Bold))
        painter.drawText(target, Qt.AlignmentFlag.AlignCenter, slot.upper())


def _qcolor(text: str) -> QColor:
    """Parse the stylesheet's rgba(r, g, b, a) as well as #RRGGBB."""
    if text.startswith("rgba("):
        r, g, b, a = (int(part) for part in text[5:-1].split(","))
        return QColor(r, g, b, a)
    return QColor(text)


# ---------------------------------------------------------------- the window


class MainWindow(QMainWindow):
    _loaded = Signal(str, int, object, object, str)  # slot, token, info, png bytes, error
    _job_progress = Signal(float)
    _job_done = Signal(str)
    _job_failed = Signal(str)
    _job_cancelled = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.settings = settings_store.load()
        self.clips: dict[str, Clip | None] = {"a": None, "b": None}
        self._tokens = {"a": 0, "b": 0}
        self.output_path = ""
        self.output_custom = False
        self._replace_ok: tuple[str, int, int] | None = None  # The file the save dialog has just asked about.
        self.is_running = False
        self._cancel = threading.Event()
        self._job: threading.Thread | None = None
        self._last_output = ""
        self._chrome: frame.WindowChrome | None = None
        self._look = (self.settings.theme_mode, self.settings.accent)  # What is on screen, which Preferences may be previewing.
        self.preferences: PreferencesDialog | None = None
        self.help_window: HelpWindow | None = None

        self.setWindowTitle(DISPLAY_NAME)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowSystemMenuHint)
        self.setAcceptDrops(True)
        self.resize(1180, 760)
        self.setMinimumSize(960, 620)

        self._build()
        self._apply_settings_to_controls()
        self._loaded.connect(self._on_loaded)
        self._job_progress.connect(self._on_progress)
        self._job_done.connect(self._on_done)
        self._job_failed.connect(self._on_failed)
        self._job_cancelled.connect(self._on_cancelled)
        QApplication.styleHints().colorSchemeChanged.connect(self._system_appearance_changed, Qt.ConnectionType.QueuedConnection)

        self.show_look(*self._look)
        self.placement = self._remember_place(self, "main")
        if self.settings._read_failed:
            self.notify(
                f"{DISPLAY_NAME} couldn't read your settings, so it's using the standard settings. "
                f"Changes to settings and window positions won't be saved until you restart {DISPLAY_NAME}.",
                warning=True,
            )
        self.updater = UpdateController(self, self.menu_update, automatic=getattr(sys, "frozen", False))
        self.updater.report_last_result()
        self._refresh()

    def _remember_place(self, widget: QWidget, name: str) -> WindowPlacement:
        blocked, saved = self.settings._read_failed, None
        if not blocked:
            try:
                saved = settings_store.load_placement(name)
            except OSError:
                blocked = True
        if blocked:  # The remembered place stays in the file; this window has the default one.
            return WindowPlacement(widget, lambda: None, lambda place: None)
        return WindowPlacement(widget, lambda: saved, lambda place: settings_store.save_placement(name, place))

    # ---------------------------------------------------------------- building

    def _build(self) -> None:
        root = Backdrop()
        root.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.backdrop = root
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_top_bar())

        body = QWidget()
        body.setObjectName("Body")
        columns = QHBoxLayout(body)
        columns.setContentsMargins(14, 4, 14, 0)
        columns.setSpacing(14)

        self.card_area = QWidget()
        cards = QHBoxLayout(self.card_area)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setSpacing(0)
        self.cards = {slot: VideoCard(slot) for slot in SLOTS}
        for card in self.cards.values():
            card.browse.connect(self.choose_video)
            card.remove.connect(self.remove_video)
        swap_column = QVBoxLayout()
        swap_column.setContentsMargins(6, 0, 6, 0)
        swap_column.addStretch(1)
        self.swap_button = button("", "icon", icon_name="swap", color_role="MUTED", tooltip="Swap Video A and Video B (Ctrl+E)")
        self.swap_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.swap_button.clicked.connect(self.swap)
        swap_column.addWidget(self.swap_button)
        swap_column.addStretch(1)
        cards.addWidget(self.cards["a"], 1)
        cards.addLayout(swap_column)
        cards.addWidget(self.cards["b"], 1)
        columns.addWidget(self.card_area, 1)
        self.toasts = ToastStack(self.card_area)  # Clear of the output panel, where Create video is.
        columns.addWidget(self._build_output_panel())
        outer.addWidget(body, 1)
        outer.addWidget(self._build_status_bar())

    def _build_top_bar(self) -> TopBar:
        self.menu_bar = self._build_menus()
        self.top_bar = TopBar(("Video ", "Stacker"), QIcon(str(asset_path("VideoStacker.ico"))), self.menu_bar)
        self.top_bar.preferences_clicked.connect(self.show_preferences)
        return self.top_bar

    def _build_menus(self) -> QMenuBar:
        bar = QMenuBar()
        file = bar.addMenu("&File")
        self._command(file, "Open Video &A…", lambda: self.choose_video("a"), "Ctrl+1")
        self._command(file, "Open Video &B…", lambda: self.choose_video("b"), "Ctrl+2")
        file.addSeparator()
        self._command(file, "&Save as…", self.choose_output, "Ctrl+S")
        self.menu_create = self._command(file, "&Create video", self.start_or_cancel, "Ctrl+Return")
        file.addSeparator()
        self._command(file, "E&xit\tAlt+F4", self.close)

        edit = bar.addMenu("&Edit")
        self.menu_swap = self._command(edit, "S&wap A and B", self.swap, "Ctrl+E")
        self.menu_remove_a = self._command(edit, "Remove Video A", lambda: self.remove_video("a"))
        self.menu_remove_b = self._command(edit, "Remove Video B", lambda: self.remove_video("b"))
        self.menu_clear = self._command(edit, "C&lear both", self.clear)
        edit.addSeparator()
        self._command(edit, "&Preferences…", self.show_preferences, "Ctrl+,")

        help_menu = bar.addMenu("&Help")
        self._command(help_menu, f"{DISPLAY_NAME} &Help", lambda: self.show_help(), "F1")
        self._command(help_menu, "&Frequently asked questions", lambda: self.show_help(FAQ))
        self._command(help_menu, "&Keyboard shortcuts", self.show_shortcuts)
        help_menu.addSeparator()
        self._command(help_menu, "&Report a problem…", lambda: report_problem(self))
        self._command(help_menu, "&What's new", lambda: open_web(self, CHANGELOG_URL))
        self._command(help_menu, f"{DISPLAY_NAME} on &GitHub", lambda: open_web(self, GITHUB_URL))
        self._command(help_menu, "Warm Butter &Design website", lambda: open_web(self, WARM_BUTTER_URL))
        help_menu.addSeparator()
        self.menu_update = help_menu.addAction("Check for Updates…")
        self._command(help_menu, f"&About {DISPLAY_NAME}", self.show_about)
        self.addActions([action for menu in (file, edit, help_menu) for action in menu.actions()])
        return bar

    def _command(self, menu: QMenu, text: str, callback, shortcut: str = "") -> QAction:
        action = menu.addAction(text)
        action.triggered.connect(callback)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        return action

    def _build_output_panel(self) -> QWidget:
        panel = glass()
        panel.setFixedWidth(340)
        holder = QVBoxLayout(panel)
        holder.setContentsMargins(0, 0, 0, 0)
        # On a short window the options scroll instead of squeezing together.
        scroll = QScrollArea()
        scroll.setObjectName("PanelScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        content = QWidget()
        content.setObjectName("PanelContent")
        content.setAutoFillBackground(False)
        scroll.setWidget(content)
        holder.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 14, 16, 4)
        layout.setSpacing(8)

        layout.addWidget(label("OUTPUT", "section"))
        self.mode = Segmented([("stack", "Stack"), ("stitch", "Stitch")], icons={"stack": "stack", "stitch": "stitch"})
        self.mode.setAccessibleName("Layout")
        self.mode.changed.connect(self._mode_changed)
        layout.addWidget(self.mode)
        self.mode_caption = label("", "caption", wrap=True)
        layout.addWidget(self.mode_caption)

        self.preview = LayoutPreview()
        layout.addWidget(self.preview, 1)
        self.result_size = label("", "value")
        self.result_size.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.result_size)
        layout.addSpacing(4)

        # Stack options
        self.stack_options = QWidget()
        stack = QVBoxLayout(self.stack_options)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(6)
        stack.addWidget(label("AUDIO", "section"))
        self.audio = Segmented([("a", "Video A"), ("b", "Video B"), ("mix", "Mix both")])
        self.audio.setAccessibleName("Audio")
        self.audio.changed.connect(lambda value: self._option("audio", value))
        stack.addWidget(self.audio)
        stack.addSpacing(4)
        stack.addWidget(label("LENGTH", "section"))
        self.length = Segmented([("a", "Video A’s"), ("b", "Video B’s")])
        self.length.setAccessibleName("Length")
        self.length.changed.connect(lambda value: self._option("length", value))
        stack.addWidget(self.length)
        self.length_caption = label("", "caption", wrap=True)
        stack.addWidget(self.length_caption)
        layout.addWidget(self.stack_options)

        # Stitch options
        self.stitch_options = QWidget()
        stitch = QVBoxLayout(self.stitch_options)
        stitch.setContentsMargins(0, 0, 0, 0)
        stitch.setSpacing(6)
        stitch.addWidget(label("FRAME SIZE", "section"))
        self.resolution = Segmented([("a", "Video A’s"), ("b", "Video B’s"), ("custom", "Custom")])
        self.resolution.setAccessibleName("Frame size")
        self.resolution.changed.connect(lambda value: self._option("resolution", value))
        stitch.addWidget(self.resolution)
        self.custom_row = QWidget()
        custom = QHBoxLayout(self.custom_row)
        custom.setContentsMargins(0, 0, 0, 0)
        custom.setSpacing(6)
        self.width_edit = QLineEdit()
        self.height_edit = QLineEdit()
        for edit, name in ((self.width_edit, "Width"), (self.height_edit, "Height")):
            edit.setPlaceholderText(name)
            edit.setAccessibleName(f"Custom {name.lower()}")
            edit.setMaxLength(5)
            edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
            edit.textChanged.connect(self._custom_changed)
        custom.addWidget(self.width_edit, 1)
        custom.addWidget(label("×", "muted"))
        custom.addWidget(self.height_edit, 1)
        custom.addWidget(label("px", "caption"))
        stitch.addWidget(self.custom_row)
        self.frame_note = label(FRAME_HINT, "caption", wrap=True)
        self.frame_note.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        stitch.addWidget(self.frame_note)
        layout.addWidget(self.stitch_options)

        layout.addSpacing(4)
        layout.addWidget(label("ENCODING", "section"))
        self.speed = Segmented([("quality", "Best quality"), ("fast", "Faster")])
        self.speed.setAccessibleName("Encoding")
        self.speed.setToolTip("Faster uses an NVIDIA graphics card when there is one: about 1.7 times as fast, with files the same size.")
        self.speed.changed.connect(lambda value: self._option("speed", value))
        layout.addWidget(self.speed)
        layout.addSpacing(4)
        layout.addWidget(label("SAVE AS", "section"))
        save_row = QHBoxLayout()
        save_row.setSpacing(6)
        self.output_label = ElidedLabel("muted", Qt.TextElideMode.ElideMiddle)
        save_row.addWidget(self.output_label, 1)
        self.output_button = button("Change", "link", tooltip="Choose where to save (Ctrl+S)")
        self.output_button.clicked.connect(self.choose_output)
        save_row.addWidget(self.output_button)
        layout.addLayout(save_row)

        # The progress bar and Create button stay in view even when the options scroll.
        footer = QVBoxLayout()
        footer.setContentsMargins(16, 6, 16, 16)
        footer.setSpacing(8)
        holder.addLayout(footer)
        progress_row = QHBoxLayout()
        progress_row.setSpacing(8)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        progress_row.addWidget(self.progress, 1)
        self.percent = label("", "percent")
        progress_row.addWidget(self.percent)
        self.progress_holder = QWidget()
        self.progress_holder.setLayout(progress_row)
        progress_row.setContentsMargins(0, 0, 0, 0)
        footer.addWidget(self.progress_holder)

        self.create_button = button("Create video", "primary", icon_name="play", color_role="ON_ACCENT")
        self.create_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.create_button.clicked.connect(self.start_or_cancel)
        footer.addWidget(self.create_button)

        self.result_row = QWidget()
        result = QHBoxLayout(self.result_row)
        result.setContentsMargins(0, 2, 0, 0)
        result.setSpacing(4)
        self.play_button = button("Play", "ghost", icon_name="play", color_role="MUTED")
        self.play_button.clicked.connect(self.play_output)
        self.reveal_button = button("Show in folder", "ghost", icon_name="folder", color_role="MUTED")
        self.reveal_button.clicked.connect(self.reveal_output)
        result.addStretch(1)
        result.addWidget(self.play_button)
        result.addWidget(self.reveal_button)
        result.addStretch(1)
        footer.addWidget(self.result_row)
        self.result_row.hide()
        return panel

    def _build_status_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("StatusBar")
        bar.setFixedHeight(36)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(8)
        self.status_dot = QWidget()
        self.status_dot.setFixedSize(8, 8)
        layout.addWidget(self.status_dot)
        self.status = ElidedLabel("status", Qt.TextElideMode.ElideRight)
        layout.addWidget(self.status, 1)
        self.update_link = button("", "link")
        self.update_link.clicked.connect(self.menu_update.trigger)
        self.update_link.hide()
        layout.addWidget(self.update_link)
        self.credit = label("", "credit")
        self.credit.setOpenExternalLinks(True)
        self.credit.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.credit)
        return bar

    # ---------------------------------------------------------------- appearance

    def show_look(self, mode: str, accent: str) -> None:
        """Change the look on screen. Only Preferences' OK saves it."""
        self._look = (mode, accent)
        # Windows draws the Preferences title bar and the file pickers to match.
        QApplication.styleHints().setColorScheme(getattr(Qt.ColorScheme, mode, Qt.ColorScheme.Unknown))
        self.apply_theme()

    def apply_theme(self) -> None:
        mode, accent = self._look
        dark = mode == "Dark" or (mode == "System" and QApplication.styleHints().colorScheme() != Qt.ColorScheme.Light)
        theme.apply(dark, accent)
        c = theme.colors
        self.credit.setText(
            f'Developed by <a href="{WARM_BUTTER_URL}" style="color:{c.ACCENT_TEXT}">Warm Butter Design</a>'
            f' · <a href="{GITHUB_URL}" style="color:{c.ACCENT_TEXT}">GitHub</a>'
        )
        self.backdrop.set_tint(tint_image([self._image("a"), self._image("b")]))
        for button_widget in self.findChildren(QPushButton):
            if hasattr(button_widget, "refresh_icon"):
                button_widget.refresh_icon()
        if self._chrome is not None:
            self._chrome.recolor(c.DARK, c.WINDOW_BORDER)
        self._set_status_tone(self.status.property("tone"))
        if self.help_window is not None:
            self.help_window.refresh()
        self.update()

    def _system_appearance_changed(self) -> None:
        if self._look[0] == "System":
            self.apply_theme()

    def show_preferences(self) -> None:
        dialog = PreferencesDialog(self.settings.theme_mode, self.settings.accent, self)
        dialog.previewed.connect(self.show_look)
        # Signals rather than exec()'s result, so closing the app applies the answer before it saves.
        dialog.accepted.connect(lambda: self._keep_look(*dialog.look()))
        dialog.rejected.connect(lambda: self.show_look(self.settings.theme_mode, self.settings.accent))
        self._remember_place(dialog, "preferences")
        self.preferences = dialog
        try:
            dialog.exec()
        finally:
            self.preferences = None
            dialog.deleteLater()

    def _keep_look(self, mode: str, accent: str) -> None:
        self.settings.theme_mode, self.settings.accent = mode, accent
        self.show_look(mode, accent)
        settings_store.save(self.settings)

    def _settle_preferences(self) -> bool:
        """Before the app closes, ask about unsaved Preferences changes. False means stay open."""
        dialog = self.preferences
        if dialog is None or not dialog.isVisible():
            return True
        if dialog.has_changes():
            answer = ask(
                dialog, "Save your Preferences changes?",
                f"{DISPLAY_NAME} is about to close, and Preferences has changes you haven’t saved.",
                ("Cancel", "Don’t save", "Save"),
            )
            if answer == "Save":
                dialog.accept()
                return True
            if answer != "Don’t save":
                return False
        dialog.reject()
        return True

    def show_help(self, anchor: str = "") -> None:
        """Open Help, or bring it forward, at the topic with this heading if one is given."""
        if self.help_window is None:
            self.help_window = HelpWindow(self)
            self.help_window.finished.connect(self._forget_help)
            self._remember_place(self.help_window, "help")
            self.help_window.show()
        else:
            self.help_window.raise_()
            self.help_window.activateWindow()
        if anchor:
            self.help_window.show_topic(anchor)

    def _forget_help(self) -> None:
        self.help_window.deleteLater()
        self.help_window = None

    def show_shortcuts(self) -> None:
        dialog = GlassDialog(self, "Keyboard shortcuts")
        layout = QGridLayout()
        dialog.body.addLayout(layout)
        layout.setVerticalSpacing(8)
        layout.setHorizontalSpacing(24)
        layout.setColumnStretch(0, 1)
        shortcuts = (
            ("Open Video A", "Ctrl+1"),
            ("Open Video B", "Ctrl+2"),
            ("Swap A and B", "Ctrl+E"),
            ("Choose where to save", "Ctrl+S"),
            ("Create video, or cancel", "Ctrl+Enter"),
            ("Cancel", "Esc"),
            ("Preferences", "Ctrl+,"),
            ("Help", "F1"),
            ("Exit", "Alt+F4"),
        )
        for row, (name, keys) in enumerate(shortcuts):
            layout.addWidget(label(name, "dialogBody"), row, 0)
            layout.addWidget(label(keys, "value"), row, 1, Qt.AlignmentFlag.AlignRight)
        dialog.add_button("OK", "primary")
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def show_about(self) -> None:
        dialog = GlassDialog(self, f"{DISPLAY_NAME} {APP_VERSION}")
        dialog.add_text(
            "Warm Butter Design\n\n"
            "Stack two videos one above the other, or play one after the other, as a single MP4.\n\n"
            "Copyright © 2026 Warm Butter Design. Uses FFmpeg, licensed under the GPL."
        )
        for url in (WARM_BUTTER_URL, GITHUB_URL):
            link = label(f'<a href="{url}" style="color:{theme.colors.ACCENT_TEXT}">{url}</a>', "dialogBody")
            link.linkActivated.connect(lambda address: open_web(dialog, address))
            dialog.body.addWidget(link)
        dialog.add_button("OK", "primary")
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def show_update(self, text: str) -> None:
        """The status bar's link about an update, or nothing."""
        self.update_link.setText(text)
        self.update_link.setVisible(bool(text))

    # ---------------------------------------------------------------- choosing videos

    @property
    def has_videos(self) -> bool:
        return any(self.clips.values())

    def _image(self, slot: str) -> QImage | None:
        clip = self.clips.get(slot)
        return clip.image if clip else None

    def _start_folder(self) -> str:
        for clip in self.clips.values():
            if clip:
                return str(Path(clip.path).parent)
        folder = self.settings.last_folder
        return folder if folder and Path(folder).is_dir() else str(Path.home() / "Videos")

    def choose_video(self, slot: str) -> None:
        if self.is_running:
            return
        path, _ = QFileDialog.getOpenFileName(self, f"Choose Video {slot.upper()}", self._start_folder(), core.VIDEO_FILTER)
        if path:
            self.set_video(slot, path)

    def set_video(self, slot: str, path: str) -> None:
        self._clear_error()
        if self.is_running:
            return
        path = str(Path(path.strip().strip('"')))
        if not Path(path).is_file():
            self._say(f"{Path(path).name} was not found.", "error")
            return
        self.settings.last_folder = str(Path(path).parent)
        self._tokens[slot] += 1
        token = self._tokens[slot]
        self.clips[slot] = Clip(path)
        self.cards[slot].show_clip(self.clips[slot], busy=True)
        if slot == "a" and not self.output_custom:
            self.output_path = core.default_output(path, self.mode.value() or "stack")
        self._refresh()

        def work() -> None:
            try:
                info = core.probe(path)
            except core.JobError as error:
                self._loaded.emit(slot, token, None, None, str(error))
                return
            try:
                png = core.thumbnail(path, info)
            except (core.JobError, OSError, subprocess.SubprocessError):
                png = None
            self._loaded.emit(slot, token, info, png, "")

        threading.Thread(target=work, name="probe", daemon=True).start()

    def _on_loaded(self, slot: str, token: int, info: object, png: object, error: str) -> None:
        clip = self.clips.get(slot)
        if token != self._tokens[slot] or clip is None:
            return
        clip.info = info if isinstance(info, core.VideoInfo) else None
        clip.error = error
        if isinstance(png, bytes):
            image = QImage.fromData(png)
            clip.image = None if image.isNull() else image
        self.cards[slot].show_clip(clip)
        if error:
            self._say(error, "error")
        self._clips_changed()

    def remove_video(self, slot: str) -> None:
        self._clear_error()
        if self.is_running or self.clips.get(slot) is None:
            return
        self._tokens[slot] += 1
        self.clips[slot] = None
        self.cards[slot].show_clip(None)
        if slot == "a" and not self.output_custom:
            self.output_path = ""
        self._clips_changed()

    def clear(self) -> None:
        for slot in SLOTS:
            self.remove_video(slot)
        self.output_custom = False
        self.output_path = ""
        self._refresh()

    def swap(self) -> None:
        self._clear_error()
        if self.is_running or not self.has_videos:
            return
        self.clips["a"], self.clips["b"] = self.clips["b"], self.clips["a"]
        self._tokens["a"], self._tokens["b"] = self._tokens["b"], self._tokens["a"]
        for slot in SLOTS:
            clip = self.clips[slot]
            busy = clip is not None and clip.info is None and not clip.error
            self.cards[slot].show_clip(clip, busy=busy)
        if not self.output_custom:
            a = self.clips["a"]
            self.output_path = core.default_output(a.path, self.mode.value()) if a else ""
        self._clips_changed()

    def _clips_changed(self) -> None:
        self.backdrop.set_tint(tint_image([self._image("a"), self._image("b")]))
        self.result_row.hide()
        self._refresh()

    # ---------------------------------------------------------------- options

    def _apply_settings_to_controls(self) -> None:
        s = self.settings
        self.mode.set_value(s.mode)
        self.audio.set_value(s.audio)
        self.length.set_value(s.length)
        self.resolution.set_value(s.resolution)
        self.speed.set_value(s.speed)
        # Setting one box saves both, so read the remembered size before either changes.
        width, height = s.width, s.height
        self.width_edit.setText(width)
        self.height_edit.setText(height)

    def _mode_changed(self, mode: str) -> None:
        self._clear_error()
        self.settings.mode = mode
        a = self.clips["a"]
        if a and not self.output_custom:
            self.output_path = core.default_output(a.path, mode)
        self.result_row.hide()
        self._refresh()

    def _option(self, name: str, value: str) -> None:
        self._clear_error()
        setattr(self.settings, name, value)
        self._refresh()

    def _custom_changed(self) -> None:
        self._clear_error()
        self.settings.width = self.width_edit.text().strip()
        self.settings.height = self.height_edit.text().strip()
        self._refresh()

    def choose_output(self) -> None:
        if self.is_running:
            return
        start = self.output_path or str(Path(self._start_folder()) / "stacked.mp4")
        path, _ = QFileDialog.getSaveFileName(self, "Save the new video as", start, "MP4 video (*.mp4)")
        if path:
            self._replace_ok = file_mark(path)
            if Path(path).suffix.lower() != ".mp4":
                path += ".mp4"  # Another file than the dialog asked about, so file_mark won't match.
            self.output_path = str(Path(path))
            self.output_custom = True
            self._refresh()

    # ---------------------------------------------------------------- state

    def _infos(self) -> tuple[core.VideoInfo | None, core.VideoInfo | None]:
        return tuple(clip.info if clip else None for clip in (self.clips["a"], self.clips["b"]))  # type: ignore[return-value]

    def _problem(self) -> str:
        """Why the video can't be made yet, or an empty string."""
        a, b = self._infos()
        if self.clips["a"] is None or self.clips["b"] is None:
            return "Choose two videos to begin."
        if a is None or b is None:
            return "Reading the videos…" if not any(c.error for c in self.clips.values() if c) else "Replace the video that couldn’t be read."
        if self.mode.value() == "stitch" and self.resolution.value() == "custom":
            try:
                core.parse_size(self.width_edit.text(), self.height_edit.text())
            except core.JobError:
                return "Correct the custom size to continue."  # The reason is under the fields.
        if not self.output_path:
            return "Choose where to save the video."
        output = Path(self.output_path).resolve()
        if any(Path(clip.path).resolve() == output for clip in self.clips.values() if clip):
            return "Save the new video under a different name from its sources."
        if not output.parent.is_dir():
            return "The folder to save into no longer exists."
        return ""

    def _refresh(self) -> None:
        stitching = self.mode.value() == "stitch"
        a, b = self._infos()
        self.stack_options.setVisible(not stitching)
        self.stitch_options.setVisible(stitching)
        self.custom_row.setVisible(stitching and self.resolution.value() == "custom")
        self.mode_caption.setText("Video B plays straight after Video A, as one video." if stitching else "Video A sits above Video B, and both play at once.")
        self.cards["a"].set_role("· first" if stitching else "· top")
        self.cards["b"].set_role("· second" if stitching else "· bottom")

        size_problem = ""
        if stitching and self.resolution.value() == "custom":
            try:
                core.parse_size(self.width_edit.text(), self.height_edit.text())
            except core.JobError as error:
                size_problem = str(error)
        for edit in (self.width_edit, self.height_edit):
            set_prop(edit, "invalid", "true" if size_problem else None)
        # Two lines either way, so the fields stay put while a size is typed.
        self.frame_note.setMinimumHeight(self.frame_note.fontMetrics().lineSpacing() * 2)
        self.frame_note.setText(size_problem or FRAME_HINT)
        set_prop(self.frame_note, "tone", "error" if size_problem else None)

        # The drawing and the size under it.
        self.preview.mode = "stitch" if stitching else "stack"
        self.preview.clips = dict(self.clips)
        summary = ""
        if a and b:
            if stitching:
                try:
                    size = core.stitch_size(self.resolution.value(), a, b, self.width_edit.text(), self.height_edit.text())
                except core.JobError:
                    size = None
                self.preview.stitch_size = size
                total = core.format_duration(a.duration + b.duration)
                summary = f"{size[0]} × {size[1]}  ·  {total}" if size else f"?  ·  {total}"
            else:
                width, height = core.stack_size(a, b)
                summary = f"{width} × {height}  ·  {core.format_duration(core.stack_duration(self.length.value(), a, b))}"
        else:
            self.preview.stitch_size = None
        self.preview.update()
        self.result_size.setText(summary)
        self.top_bar.set_open_name(" + ".join(Path(clip.path).name for clip in self.clips.values() if clip))

        if a and b and not stitching:
            longer, shorter = ("A", "B") if self.length.value() == "a" else ("B", "A")
            target = a.duration if self.length.value() == "a" else b.duration
            other = b.duration if self.length.value() == "a" else a.duration
            if abs(target - other) < 0.05:
                note = "Both videos are the same length."
            elif other < target:
                note = f"Video {shorter} ends early, then its half stays black."
            else:
                note = f"Video {shorter} is cut when Video {longer} ends."
            self.length_caption.setText(note)
        else:
            self.length_caption.setText("The other video is cut, or ends in black, to match.")

        self.output_label.setText(self.output_path or "Chosen once Video A is in")
        self.output_label.setToolTip(self.output_path)
        problem = self._problem()
        self.create_button.setEnabled(self.is_running or not problem)
        self.menu_create.setEnabled(self.is_running or not problem)
        self.menu_swap.setEnabled(not self.is_running and self.has_videos)
        self.menu_remove_a.setEnabled(not self.is_running and self.clips["a"] is not None)
        self.menu_remove_b.setEnabled(not self.is_running and self.clips["b"] is not None)
        self.menu_clear.setEnabled(not self.is_running and self.has_videos)
        self.swap_button.setEnabled(not self.is_running and self.has_videos)
        for widget in (self.mode, self.audio, self.length, self.resolution, self.speed, self.width_edit, self.height_edit, self.output_button):
            widget.setEnabled(not self.is_running)
        for card in self.cards.values():
            card.remove_button.setEnabled(not self.is_running)
            card.stage.setEnabled(not self.is_running)
        self.progress_holder.setVisible(self.is_running)
        if not self.is_running and self.status.property("tone") != "error" and not self.result_row.isVisible():
            self._say(problem or "Ready.", None)

    def _clear_error(self) -> None:
        """An error stays up until the user changes something."""
        if self.status.property("tone") == "error":
            set_prop(self.status, "tone", None)

    def notify(self, text: str, warning: bool = False) -> None:
        """Show news that is not about the video as a toast. A warning stays until dismissed."""
        self.toasts.show(text, warning)

    def _say(self, text: str, tone: str | None = None) -> None:
        self.status.setText(text)
        self._set_status_tone(tone)

    def _set_status_tone(self, tone: object) -> None:
        set_prop(self.status, "tone", tone)
        c = theme.colors
        color = {"error": c.DANGER, "busy": c.ACCENT, "done": c.SUCCESS}.get(str(tone), c.SUCCESS if self.status.text() == "Ready." else c.FAINT)
        self.status_dot.setStyleSheet(f"background: {color}; border-radius: 4px;")

    # ---------------------------------------------------------------- making the video

    def start_or_cancel(self) -> None:
        if self.is_running:
            self.cancel()
        else:
            self.start()

    def cancel(self) -> None:
        if self.is_running:
            self._cancel.set()
            self.create_button.setEnabled(False)
            self._say("Canceling…", "busy")

    def start(self) -> None:
        set_prop(self.status, "tone", None)
        problem = self._problem()
        if problem:
            self._say(problem, "error")
            return
        a_clip, b_clip = self.clips["a"], self.clips["b"]
        a, b = a_clip.info, b_clip.info
        if not self.output_custom:  # Something may have taken the name since it was chosen.
            self.output_path = core.default_output(a_clip.path, self.mode.value())
        output = self.output_path
        if self.mode.value() == "stitch":
            stitch = core.StitchOptions(self.resolution.value(), self.width_edit.text(), self.height_edit.text())

            def command(encoder: str) -> tuple[list[str], float]:
                args, total, _ = core.stitch_command(a_clip.path, b_clip.path, output, a, b, stitch, encoder)
                return args, total
        else:
            stack = core.StackOptions(self.audio.value(), self.length.value())

            def command(encoder: str) -> tuple[list[str], float]:
                return core.stack_command(a_clip.path, b_clip.path, output, a, b, stack, encoder)
        try:
            command("quality")  # Catches a bad custom size before anything starts.
            if self.mode.value() == "stitch":
                size = core.stitch_size(stitch.resolution, a, b, stitch.width, stitch.height)
                action = f"Stitching at {size[0]} × {size[1]}"
            else:
                action = "Stacking"
        except core.JobError as error:
            self._say(str(error), "error")
            return
        mark = file_mark(output)
        if mark is not None and mark != self._replace_ok:
            answer = ask(
                self, "Replace the existing video?",
                f"{Path(output).name} already exists in this folder:\n{Path(output).parent}\n\nIt stays as it is until the new video is finished.",
                ("Cancel", "Replace"), danger=True,
            )
            if answer != "Replace":
                self._refresh()
                return
        self._replace_ok = None  # One yes is for one video.
        self._wanted = output
        self.is_running = True
        self._cancel.clear()
        self._action = action
        self.result_row.hide()
        self.progress.setValue(0)
        self.percent.setText("0%")
        self.create_button.setText(" Cancel")
        self.create_button.setProperty("kind", None)
        self.create_button.set_icon_name("close", "TEXT")
        repolish(self.create_button)
        self._refresh()
        self._say(f"{action}…", "busy")
        cancel = self._cancel
        speed = self.speed.value()

        def work() -> None:
            saved = output
            try:
                encoders = core.encoders_for(speed)
                for index, encoder in enumerate(encoders):
                    args, total = command(encoder)
                    try:
                        saved = core.run(args, total, self._job_progress.emit, cancel, replace=mark is not None)
                        break
                    except core.JobError:
                        # A GPU encode can fail on an old driver or a busy card; x264 always works.
                        if index == len(encoders) - 1:
                            raise
            except core.Cancelled:
                self._job_cancelled.emit()
            except core.JobError as error:
                self._job_failed.emit(str(error))
            except Exception:  # Anything unexpected still ends the job cleanly.
                logging.getLogger(__name__).exception("Making the video failed")
                self._job_failed.emit("Something unexpected went wrong.")
            else:
                self._job_done.emit(saved)

        self._job = threading.Thread(target=work, name="ffmpeg", daemon=True)
        self._job.start()

    def _on_progress(self, fraction: float) -> None:
        if not self.is_running or self._cancel.is_set():
            return
        shown = min(0.99, fraction)
        self.progress.setValue(round(shown * 1000))
        self.percent.setText(f"{shown:.0%}")
        self._say(f"{self._action}… {shown:.0%}", "busy")

    def _finish(self) -> None:
        self.is_running = False
        self.create_button.setText(" Create video")
        self.create_button.setProperty("kind", "primary")
        self.create_button.set_icon_name("play", "ON_ACCENT")
        repolish(self.create_button)

    def _on_done(self, output: str) -> None:
        self._finish()
        self._last_output = output
        self.result_row.show()
        self._refresh()
        kept = "" if output == self._wanted else f", because {Path(self._wanted).name} couldn’t be replaced"
        self._say(f"Saved {Path(output).name}{kept}", "done")
        if not self.output_custom and self.clips["a"]:
            # The next run gets a fresh name rather than replacing this one.
            self.output_path = core.default_output(self.clips["a"].path, self.mode.value())
            self._refresh()
        QApplication.alert(self)

    def _on_failed(self, message: str) -> None:
        self._finish()
        self._refresh()
        self._say(f"Couldn’t create the video. {message}", "error")

    def _on_cancelled(self) -> None:
        self._finish()
        self._refresh()
        self._say("Canceled. Nothing was saved.", None)

    def play_output(self) -> None:
        if self._last_output and Path(self._last_output).is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._last_output))

    def reveal_output(self) -> None:
        if self._last_output and Path(self._last_output).is_file():
            subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(self._last_output)])

    # ---------------------------------------------------------------- drag and drop

    @staticmethod
    def _dropped_videos(event: QDropEvent | QDragEnterEvent | QDragMoveEvent) -> list[str]:
        if not event.mimeData().hasUrls():
            return []
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        return [p for p in paths if Path(p).suffix.lower() in core.VIDEO_SUFFIXES]

    def _card_at(self, pos: QPoint) -> str | None:
        for slot, card in self.cards.items():
            if card.rect().contains(card.mapFrom(self, pos)):
                return slot
        return None

    def _highlight(self, slot: str | None, count: int = 1) -> None:
        targets = set(SLOTS) if count > 1 else ({slot} if slot else set())
        for name, card in self.cards.items():
            card.set_drop(name in targets)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        videos = self._dropped_videos(event)
        if videos and not self.is_running:
            event.acceptProposedAction()
            self._highlight(self._card_at(event.position().toPoint()) or self._next_slot(), len(videos))
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        videos = self._dropped_videos(event)
        if videos and not self.is_running:
            event.acceptProposedAction()
            self._highlight(self._card_at(event.position().toPoint()) or self._next_slot(), len(videos))

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._highlight(None)

    def dropEvent(self, event: QDropEvent) -> None:
        self._highlight(None)
        videos = self._dropped_videos(event)
        if not videos or self.is_running:
            return
        event.acceptProposedAction()
        if len(videos) >= 2:
            self.set_video("a", videos[0])
            self.set_video("b", videos[1])
            return
        self.set_video(self._card_at(event.position().toPoint()) or self._next_slot(), videos[0])

    def _next_slot(self) -> str:
        return "a" if self.clips["a"] is None else "b"

    # ---------------------------------------------------------------- window plumbing

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self.is_running:
            self.cancel()
            return
        super().keyPressEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._chrome is None and frame.supported():
            self._chrome = frame.WindowChrome(self, self.top_bar.title_row, self.top_bar.maximize)
            self._chrome.install()
            self._chrome.recolor(theme.colors.DARK, theme.colors.WINDOW_BORDER)
            self.backdrop.setFocus()

    def nativeEvent(self, event_type, message):
        if self._chrome is not None:
            handled = self._chrome.handle(event_type, message)
            if handled is not None:
                return handled
        return super().nativeEvent(event_type, message)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.top_bar.show_window_state()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # Off Windows (or if the native hit test is unavailable), the top bar still maximizes.
        if self._chrome is None and event.position().y() < self.top_bar.title_row.height():
            self.top_bar.toggle_maximized()
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._chrome is None and event.button() == Qt.MouseButton.LeftButton and event.position().y() < self.top_bar.title_row.height():
            handle = self.windowHandle()
            if handle is not None:
                handle.startSystemMove()
        super().mousePressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.is_running:
            answer = ask(self.preferences or self, "Stop and close?", "A video is still being made. Closing now stops it, and nothing is saved.", ("Cancel", "Stop and close"), danger=True)
            if answer != "Stop and close":
                event.ignore()
                self.updater.show_state()
                return
        if not self._settle_preferences():
            event.ignore()
            return
        self._cancel.set()
        if self._job is not None:
            self._job.join(5)  # The app must not exit before FFmpeg has stopped and its partial file is gone.
        settings_store.save(self.settings)
        if self.help_window is not None:
            self.help_window.close()
        self.updater.shutdown()
        self.updater.launch_pending()
        super().closeEvent(event)
