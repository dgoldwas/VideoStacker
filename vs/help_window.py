"""The Help window and the Help menu's web pages.

The text is docs/HELP.md, which is built into the app so Help works offline and says the same as GitHub.
Each # heading is a group in the list and each ## heading a topic. `to_html` draws only the Markdown that
file uses: headings, paragraphs, lists, tables, bold, code, and links.
"""

from __future__ import annotations

import ctypes
import html
import re
import sys
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, QObject, QRectF, QSize, QSysInfo, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QKeyEvent, QPainter, QPen, QResizeEvent, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
    QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
)

from . import APP_VERSION, DISPLAY_NAME, theme
from .glass import ask
from .updates import REPOSITORY
from .widgets import button, glass, label

GITHUB_URL = f"https://github.com/{REPOSITORY}"
CHANGELOG_URL = f"{GITHUB_URL}/blob/main/CHANGELOG.md"
ISSUE_URL = f"{GITHUB_URL}/issues/new"
WARM_BUTTER_URL = "https://warmbutter.com"
FAQ, SHORTCUTS = "frequently-asked-questions", "keyboard-shortcuts"
TEXT_WIDTH = 760  # Longer lines are hard to read in a wide window.

# ---------------------------------------------------------------- web pages


def open_web(parent: QWidget | None, url: str) -> None:
    """Open a page in the browser, or show its address when that fails."""
    if not QDesktopServices.openUrl(QUrl(url)):
        ask(parent, "Couldn’t open your web browser", f"The page is at:\n{url.partition('?')[0]}")


def report_url() -> str:
    """A new GitHub issue with the versions filled in. Nothing is sent until the user submits it there."""
    system = f"{QSysInfo.prettyProductName()} ({QSysInfo.kernelVersion()}) · {QSysInfo.currentCpuArchitecture()}"
    body = (
        "**What happened**\n\n\n**What you expected to happen**\n\n\n**How to make it happen**\n\n1. \n\n"
        f"---\n{DISPLAY_NAME} {APP_VERSION} · {system}"
    )
    return f"{ISSUE_URL}?body={urllib.parse.quote(body, safe='')}"


def report_problem(parent: QWidget | None) -> None:
    open_web(parent, report_url())


# ---------------------------------------------------------------- the text


@dataclass(frozen=True)
class Topic:
    group: str
    title: str
    body: str
    anchors: tuple[str, ...]  # As GitHub names them, for the topic and the headings inside it.
    search_text: str


def help_path() -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root / "docs" / "HELP.md"


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading."""
    return "".join(char for char in heading.strip().lower().replace(" ", "-") if char.isalnum() or char in "-_")


def plain(text: str) -> str:
    """For matching: any case, and either kind of apostrophe."""
    return text.replace("’", "'").lower()


def parse_topics(markdown: str) -> list[Topic]:
    topics: list[Topic] = []
    # Pairs of a # heading and what follows it. Text before the first one is for GitHub only.
    parts = re.split(r"^# (.+)$", markdown.replace("\r\n", "\n"), flags=re.MULTILINE)
    for group, content in zip(parts[1::2], parts[2::2]):
        sections = re.split(r"^## (.+)$", content, flags=re.MULTILINE)
        for index, (title, body) in enumerate(zip(sections[1::2], sections[2::2])):
            headings = [title, *re.findall(r"^### (.+)$", body, flags=re.MULTILINE)]
            if index == 0:
                headings.append(group)
            words = re.sub(r"\]\([^)]*\)|\*\*|[`\[]", "", f"{title}\n{body}")
            topics.append(Topic(group, title, body.strip(), tuple(slug(item) for item in headings), plain(words)))
    return topics


def load_topics() -> list[Topic]:
    try:
        topics = parse_topics(help_path().read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        topics = []
    if topics:
        return topics
    body = f"This copy of {DISPLAY_NAME} is missing its help pages. Read them on [GitHub]({GITHUB_URL}/blob/main/docs/HELP.md)."
    return [Topic("Help", "Help is missing", body, (), plain(body))]


# ---------------------------------------------------------------- drawing


def _inline(text: str) -> str:
    c = theme.colors
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", rf'<span style="font-family:Cascadia Mono,Consolas; font-size:12px; color:{c.TEXT}">\1</span>', text)
    text = re.sub(r"\*\*(.+?)\*\*", rf'<span style="font-weight:600; color:{c.TEXT}">\1</span>', text)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", rf'<a href="\2" style="color:{c.ACCENT_TEXT}; text-decoration:none">\1</a>', text)


def _table(rows: list[str]) -> str:
    cells = [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]
    del cells[1]  # The dashes under the header.
    line = f"border-bottom:1px solid {theme.colors.MENU_BORDER}"
    drawn = []
    for index, row in enumerate(cells):
        style = f"color:{theme.colors.MUTED}; font-weight:600" if index == 0 else ""
        drawn.append("<tr>" + "".join(f'<td style="{line}; padding:7px 18px 7px 0; {style}">{_inline(cell)}</td>' for cell in row) + "</tr>")
    return f'<table cellspacing="0" style="border-collapse:collapse; margin:6px 0 14px 0">{"".join(drawn)}</table>'


def to_html(topic: Topic) -> str:
    c = theme.colors
    blocks = [f'<p style="font-size:21px; font-weight:600; color:{c.TEXT}; margin:0 0 12px 0">{html.escape(topic.title)}</p>']
    for block in re.split(r"\n\s*\n", topic.body):
        lines = block.strip("\n").split("\n")
        if lines[0].startswith("### "):
            blocks.append(f'<p style="font-size:15px; font-weight:600; color:{c.TEXT}; margin:14px 0 6px 0">{_inline(lines[0][4:])}</p>')
        elif lines[0].startswith("|"):
            blocks.append(_table(lines))
        elif match := re.match(r"(- |\d+\. )", lines[0]):
            tag = "ul" if match[1] == "- " else "ol"
            items = "".join(f'<li style="margin:0 0 6px 0; line-height:140%">{_inline(re.sub(r"^(- |[0-9]+[.] )", "", line))}</li>' for line in lines)
            blocks.append(f'<{tag} style="margin:0 0 10px 0; -qt-list-indent:1">{items}</{tag}>')
        elif lines[0]:
            blocks.append(f'<p style="margin:0 0 10px 0; line-height:145%">{_inline(" ".join(lines))}</p>')
    return f'<div style="font-size:14px; color:{c.TEXT_BODY}">{"".join(blocks)}</div>'


class HelpPage(QTextBrowser):
    """One topic. Links are reported, not followed."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("HelpPage")
        self.setAccessibleName("Help page")
        self.setOpenLinks(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setLineWrapMode(QTextEdit.LineWrapMode.FixedPixelWidth)
        self.document().setDocumentMargin(20)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.setLineWrapColumnOrWidth(min(TEXT_WIDTH, self.viewport().width()))

    def show_topic(self, topic: Topic, marks: list[str]) -> None:
        self.setHtml(to_html(topic))
        self.setLineWrapColumnOrWidth(min(TEXT_WIDTH, self.viewport().width()))
        look = QTextCharFormat()
        look.setBackground(QColor(theme.colors.ACCENT))
        look.setForeground(QColor(theme.colors.ON_ACCENT))
        found = []
        # The plain text has one character for each position in the document.
        for match in re.finditer("|".join(map(re.escape, marks)), plain(self.toPlainText())) if marks else ():
            selection = QTextEdit.ExtraSelection()
            selection.format = look
            selection.cursor = QTextCursor(self.document())
            selection.cursor.setPosition(match.start())
            selection.cursor.setPosition(match.end(), QTextCursor.MoveMode.KeepAnchor)
            found.append(selection)
        self.setExtraSelections(found)


class _TopicDelegate(QStyledItemDelegate):
    """Draws a topic like a Preferences tab, and a group's name above its topics."""

    def sizeHint(self, _option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(100, 32 if index.data(Qt.ItemDataRole.UserRole) else 36)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        c = theme.colors
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        row = QRectF(option.rect).adjusted(1, 1, -1, -1)
        text = index.data()
        if index.data(Qt.ItemDataRole.UserRole) is None:
            painter.setFont(theme.ui_font(8.5, QFont.Weight.Bold))
            painter.setPen(QColor(c.MUTED))
            painter.drawText(row.adjusted(10, 0, -4, -5), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft, text)
            painter.restore()
            return
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.setPen(Qt.PenStyle.NoPen)
        if selected or option.state & QStyle.StateFlag.State_MouseOver:
            painter.setBrush(QColor(c.SELECTED if selected else c.HOVER))
            painter.drawRoundedRect(row, 7, 7)
        if selected:
            painter.setBrush(QColor(c.SELECTION_MARK))
            painter.drawRoundedRect(QRectF(row.left(), row.center().y() - 7, 3, 14), 1.5, 1.5)
            window = option.widget.window()
            if option.widget.hasFocus() and window.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange):
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(c.ACCENT_TEXT), 2))
                painter.drawRoundedRect(row.adjusted(1, 1, -1, -1), 7, 7)
        font = theme.ui_font(10, QFont.Weight.DemiBold if selected else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(c.TEXT))
        box = row.adjusted(14, 0, -8, 0)
        shown = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(box.width()))
        painter.drawText(box, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, shown)
        painter.restore()


# ---------------------------------------------------------------- the window


class HelpWindow(QDialog):
    """Topics and search on the left, the page on the right. The app stays usable beside it."""

    def __init__(self, parent: QWidget):
        kind = Qt.WindowType
        super().__init__(parent, kind.Window | kind.WindowTitleHint | kind.WindowSystemMenuHint | kind.WindowMaximizeButtonHint | kind.WindowCloseButtonHint)
        self.setObjectName("HelpWindow")
        self.setWindowTitle(f"{DISPLAY_NAME} Help")
        self.setMinimumSize(700, 420)
        self.resize(QSize(1040, 740).boundedTo(parent.screen().availableGeometry().size() - QSize(16, 48)))
        self.topics = load_topics()
        self._marks: list[str] = []

        columns = QHBoxLayout(self)
        columns.setContentsMargins(14, 14, 14, 14)
        columns.setSpacing(10)
        side = glass()
        side.setFixedWidth(270)
        left = QVBoxLayout(side)
        left.setContentsMargins(10, 12, 10, 12)
        left.setSpacing(0)
        heading = QHBoxLayout()
        heading.setContentsMargins(4, 0, 0, 12)
        heading.setSpacing(8)
        heading.addWidget(label(f"{DISPLAY_NAME} Help", "dialogTitle"))
        heading.addWidget(label(APP_VERSION, "caption"), 1, Qt.AlignmentFlag.AlignBottom)
        left.addLayout(heading)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search help")
        self.search.setAccessibleName("Search help")
        self.search.textChanged.connect(self._search)
        self.search.installEventFilter(self)
        left.addWidget(self.search)
        left.addSpacing(4)
        self.list = QListWidget()
        self.list.setObjectName("HelpTopics")
        self.list.setAccessibleName("Help topics")
        self.list.setItemDelegate(_TopicDelegate(self.list))
        self.list.setMouseTracking(True)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.currentItemChanged.connect(lambda *_: self._show_current())
        left.addWidget(self.list, 1)
        self.no_match = label("No topic mentions that.", "hint")
        self.no_match.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.no_match.setContentsMargins(0, 20, 0, 0)
        self.no_match.hide()
        left.addWidget(self.no_match, 1)
        left.addSpacing(8)
        self.links = [
            self._link(left, "Report a problem…", lambda: report_problem(self), "Open a new issue on GitHub, with your versions filled in"),
            self._link(left, "What's new", lambda: open_web(self, CHANGELOG_URL), "The changes in each version, on GitHub"),
            self._link(left, f"{DISPLAY_NAME} on GitHub", lambda: open_web(self, GITHUB_URL), GITHUB_URL),
            self._link(left, "Warm Butter Design", lambda: open_web(self, WARM_BUTTER_URL), WARM_BUTTER_URL),
        ]
        columns.addWidget(side)

        frame = glass()
        right = QVBoxLayout(frame)
        right.setContentsMargins(4, 4, 4, 4)
        self.page = HelpPage()
        self.page.anchorClicked.connect(self._open_link)
        right.addWidget(self.page)
        columns.addWidget(frame, 1)
        self._fill(self.topics)
        self.search.setFocus()

    @staticmethod
    def _link(layout: QVBoxLayout, text: str, act: Callable[[], object], tip: str):
        widget = button(text, "link", tooltip=tip)
        widget.setAccessibleName(text)
        widget.clicked.connect(lambda: act())
        layout.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft)
        return widget

    # ---------------------------------------------------------------- topics

    def _items(self) -> list[QListWidgetItem]:
        """The topics in the list, without the group names."""
        items = (self.list.item(row) for row in range(self.list.count()))
        return [item for item in items if item.data(Qt.ItemDataRole.UserRole) is not None]

    def current(self) -> Topic | None:
        item = self.list.currentItem()
        return self.topics[item.data(Qt.ItemDataRole.UserRole)] if item is not None else None

    def _fill(self, shown: list[Topic]) -> None:
        """List these topics, staying on the current one if it is among them."""
        before = self.current()
        self.list.blockSignals(True)
        self.list.clear()
        group = ""
        for topic in shown:
            if topic.group != group:
                group = topic.group
                name = QListWidgetItem(group.upper(), self.list)
                name.setFlags(Qt.ItemFlag.NoItemFlags)
            item = QListWidgetItem(topic.title, self.list)
            item.setData(Qt.ItemDataRole.UserRole, self.topics.index(topic))
        self.list.blockSignals(False)
        self.list.setVisible(bool(shown))
        self.no_match.setVisible(not shown)
        if shown:
            self._select(before if before in shown else shown[0])

    def _select(self, topic: Topic) -> None:
        index = self.topics.index(topic)
        item = next(item for item in self._items() if item.data(Qt.ItemDataRole.UserRole) == index)
        if item is self.list.currentItem():
            self._show_current()  # Again, with other words marked.
        else:
            self.list.setCurrentItem(item)
        if item is self._items()[0]:
            self.list.scrollToTop()  # With its group's name.

    def _show_current(self) -> None:
        topic = self.current()
        if topic is not None:
            self.page.show_topic(topic, self._marks)

    def show_topic(self, anchor: str) -> bool:
        """Go to the topic with this heading. False when there is none."""
        topic = next((topic for topic in self.topics if anchor in topic.anchors), None)
        if topic is None:
            return False
        self.search.clear()
        self._select(topic)
        return True

    def refresh(self) -> None:
        """Draw the page again in the current colors."""
        bar = self.page.verticalScrollBar()
        place = bar.value()
        self._show_current()
        bar.setValue(place)

    def _open_link(self, url: QUrl) -> None:
        if url.scheme():
            open_web(self, url.toString())
        else:
            self.show_topic(url.fragment())

    # ---------------------------------------------------------------- search

    def _search(self, text: str) -> None:
        """Show the topics that have every word, and mark the words."""
        words = [word for word in plain(text).split() if len(word) > 1]
        # The phrase, then its longer words. "in" would light up half the page.
        self._marks = [mark for mark in (" ".join(words), *words) if len(mark) > 2]
        self._fill([topic for topic in self.topics if all(word in topic.search_text for word in words)])

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            key = QKeyEvent.key(event)
            if key == Qt.Key.Key_Escape and self.search.text():
                self.search.clear()
                return True
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                items = self._items()
                if items:
                    row = items.index(self.list.currentItem()) + (1 if key == Qt.Key.Key_Down else -1)
                    self.list.setCurrentItem(items[max(0, min(row, len(items) - 1))])
                return True
        return False

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        if sys.platform == "win32" and not event.spontaneous():
            # Qt adds the app's name to the title, which already has it.
            ctypes.windll.user32.SetWindowTextW(ctypes.c_void_p(int(self.winId())), ctypes.c_wchar_p(self.windowTitle()))
