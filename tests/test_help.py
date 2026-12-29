"""The Help menu, the Help window, and the guide in it. No web page is really opened."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

import pytest
from PySide6.QtCore import QRect, QSysInfo, Qt, QUrl
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from vs import APP_VERSION, core, glass, help_window, theme, updates
from vs.settings import load_placement
from tests.test_ui import use_preferences, wait, window  # noqa: F401

MENU = [
    "Video Stacker Help", "Frequently asked questions", "Keyboard shortcuts", "",
    "Report a problem…", "What's new", "Video Stacker on GitHub", "Warm Butter Design website", "",
    "Check for Updates…", "About Video Stacker",
]


@pytest.fixture
def opened(monkeypatch):
    urls: list[QUrl] = []
    monkeypatch.setattr("PySide6.QtGui.QDesktopServices.openUrl", lambda url: urls.append(url) or True)
    return urls


def name(action) -> str:
    return action.text().replace("&", "").partition("\t")[0]


def commands(win):
    return {name(action): action for menu in win.menu_bar.actions() for action in menu.menu().actions() if action.text()}


def open_help(win, anchor: str = "") -> help_window.HelpWindow:
    win.show_help(anchor)
    QApplication.processEvents()
    return win.help_window


def shown_topics(dialog) -> list[str]:
    return [item.text() for item in dialog._items()]


# ---------------------------------------------------------------- the menu


def test_the_help_menu(window):  # noqa: F811
    menus = window.menu_bar.actions()
    assert name(menus[-1]) == "Help"
    assert [name(action) for action in menus[-1].menu().actions()] == MENU
    keys = {name(action): action.shortcut().toString() for action in menus[-1].menu().actions() if not action.shortcut().isEmpty()}
    assert keys == {"Video Stacker Help": "F1"}
    letters = re.findall(r"&(.)", " ".join(action.text() for action in menus[-1].menu().actions()).lower())
    assert len(letters) == len(set(letters))


def test_the_update_command_is_only_in_the_help_menu(window):  # noqa: F811
    for menu in window.menu_bar.actions()[:-1]:
        assert not any("update" in action.text().lower() for action in menu.menu().actions())


def test_f1_opens_help_once(window):  # noqa: F811
    window.activateWindow()
    wait(window.isActiveWindow, 5)
    QTest.keyClick(window, Qt.Key.Key_F1)
    first = window.help_window
    assert first.isVisible() and not first.isModal() and first.windowTitle() == "Video Stacker Help"
    assert first.current().title == "Get started"
    commands(window)["Frequently asked questions"].trigger()
    assert window.help_window is first and first.current().title == "Videos and files"
    first.close()
    assert window.help_window is None


def test_the_web_items(window, opened):  # noqa: F811
    for text in ("What's new", "Video Stacker on GitHub", "Warm Butter Design website"):
        commands(window)[text].trigger()
    assert [url.toString() for url in opened] == [
        "https://github.com/dgoldwas/VideoStacker/blob/main/CHANGELOG.md", "https://github.com/dgoldwas/VideoStacker", "https://warmbutter.com",
    ]


def test_report_a_problem_fills_in_the_versions(window, opened):  # noqa: F811
    commands(window)["Report a problem…"].trigger()
    sent, = opened
    address = urlsplit(sent.toString(QUrl.ComponentFormattingOption.FullyEncoded))
    assert f"{address.scheme}://{address.netloc}{address.path}" == "https://github.com/dgoldwas/VideoStacker/issues/new"
    query = parse_qs(address.query, strict_parsing=True)
    assert list(query) == ["body"]
    body = query["body"][0]
    assert body.startswith("**What happened**\n\n\n**What you expected to happen**\n\n\n**How to make it happen**\n\n1. \n\n---\n")
    system = f"{QSysInfo.prettyProductName()} ({QSysInfo.kernelVersion()}) · {QSysInfo.currentCpuArchitecture()}"
    assert body.endswith(f"\nVideo Stacker {APP_VERSION} · {system}")


def test_the_address_is_shown_when_the_browser_cannot_open(window, monkeypatch):  # noqa: F811
    monkeypatch.setattr("PySide6.QtGui.QDesktopServices.openUrl", lambda _url: False)
    said = []
    monkeypatch.setattr(help_window, "ask", lambda _parent, title, text: said.append((title, text)))
    commands(window)["Report a problem…"].trigger()
    commands(window)["Warm Butter Design website"].trigger()
    assert said == [
        ("Couldn’t open your web browser", "The page is at:\nhttps://github.com/dgoldwas/VideoStacker/issues/new"),
        ("Couldn’t open your web browser", "The page is at:\nhttps://warmbutter.com"),
    ]


def test_about(window, monkeypatch, opened):  # noqa: F811
    seen = []

    def run(dialog):
        dialog.show()
        for item in dialog.findChildren(QLabel):
            seen.append(re.sub(r"<[^>]+>", " ", item.text()))
            for url in re.findall(r'href="([^"]+)"', item.text()):
                item.linkActivated.emit(url)

    monkeypatch.setattr(glass.GlassDialog, "exec", run)
    commands(window)["About Video Stacker"].trigger()
    text = " ".join(seen)
    for part in (f"Video Stacker {APP_VERSION}", "Warm Butter Design", "Copyright © 2026", "https://warmbutter.com", "https://github.com/dgoldwas/VideoStacker"):
        assert part in text
    assert [url.toString() for url in opened] == ["https://warmbutter.com", "https://github.com/dgoldwas/VideoStacker"]


# ---------------------------------------------------------------- the window


def test_search(window):  # noqa: F811
    dialog = open_help(window)
    field = dialog.search
    everything = shown_topics(dialog)
    assert field.hasFocus() and field.text() == "" and field.placeholderText() == "Search help"
    QTest.keyClicks(field, "graphics nvidia")
    assert shown_topics(dialog) == ["Best quality or Faster"] and dialog.current().title == "Best quality or Faster"
    marked = {selection.cursor.selectedText().lower() for selection in dialog.page.extraSelections()}
    assert marked == {"nvidia", "graphics"}
    field.setText("couldn't read")  # The guide and the keyboard may differ in apostrophes.
    assert shown_topics(dialog) == ["Messages and what to do"]
    assert dialog.page.extraSelections()[0].cursor.selectedText() == "Couldn't read"
    field.setText("zebra")
    assert shown_topics(dialog) == [] and dialog.no_match.isVisible() and not dialog.list.isVisible()
    QTest.keyClick(field, Qt.Key.Key_Escape)
    assert field.text() == "" and shown_topics(dialog) == everything and dialog.isVisible() and dialog.page.extraSelections() == []
    QTest.keyClick(field, Qt.Key.Key_Escape)
    assert window.help_window is None


def test_the_arrow_keys_move_between_topics(window):  # noqa: F811
    dialog = open_help(window)
    titles = shown_topics(dialog)
    QTest.keyClick(dialog.search, Qt.Key.Key_Up)
    assert dialog.current().title == titles[0]
    for expected in titles[1:] + titles[-1:]:
        QTest.keyClick(dialog.search, Qt.Key.Key_Down)
        assert dialog.current().title == expected


def test_links_in_a_page(window, opened):  # noqa: F811
    dialog = open_help(window)
    dialog.search.setText("drop two videos")
    dialog.page.anchorClicked.emit(QUrl("#preferences"))
    assert dialog.current().title == "Preferences" and dialog.search.text() == "" and opened == []
    dialog.page.anchorClicked.emit(QUrl("https://example.com/a"))
    assert [url.toString() for url in opened] == ["https://example.com/a"]


def test_the_links_at_the_bottom_left(window, opened):  # noqa: F811
    dialog = open_help(window)
    for link in dialog.links:
        link.click()
    assert [url.path() for url in opened] == ["/dgoldwas/VideoStacker/issues/new", "/dgoldwas/VideoStacker/blob/main/CHANGELOG.md", "/dgoldwas/VideoStacker", ""]


def test_the_page_follows_the_theme(window, monkeypatch):  # noqa: F811
    dialog = open_help(window)
    assert theme.DARK.TEXT_BODY.lower() in dialog.page.toHtml().lower()

    def light(preferences):
        preferences.mode.segment("Light").click()
        assert theme.LIGHT.TEXT_BODY.lower() in dialog.page.toHtml().lower()
        preferences.reject()

    use_preferences(monkeypatch, light)
    window.show_preferences()
    assert theme.DARK.TEXT_BODY.lower() in dialog.page.toHtml().lower()


def test_help_remembers_its_place_and_closes_with_the_app(window):  # noqa: F811
    dialog = open_help(window)
    dialog.setGeometry(20, 60, 720, 450)
    QApplication.processEvents()
    dialog.close()
    dialog = open_help(window)
    assert dialog.geometry() == QRect(20, 60, 720, 450)
    dialog.showMaximized()
    QApplication.processEvents()
    window.close()
    assert window.help_window is None and not window.isVisible()
    saved = load_placement("help")
    assert saved.maximized and saved.rect == QRect(20, 60, 720, 450)


def test_help_comes_back_to_a_visible_monitor(window):  # noqa: F811
    from vs.placement import Placement
    from vs.settings import save_placement

    save_placement("help", Placement(QRect(-9000, 5000, 740, 500), False, "gone"))
    dialog = open_help(window)
    assert dialog.screen().availableGeometry().contains(dialog.geometry())


def test_a_copy_without_its_guide_says_so(window, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(help_window, "help_path", lambda: tmp_path / "gone.md")
    dialog = open_help(window)
    assert shown_topics(dialog) == ["Help is missing"] and "GitHub" in dialog.page.toPlainText()


# ---------------------------------------------------------------- the guide


TOPICS = help_window.load_topics()
GUIDE = help_window.help_path().read_text(encoding="utf-8")


def test_the_guide_is_complete_and_its_links_work():
    groups = list(dict.fromkeys(topic.group for topic in TOPICS))
    assert groups == ["Start here", "Frequently asked questions", "Using Video Stacker", "If something goes wrong"]
    anchors = [anchor for topic in TOPICS for anchor in topic.anchors]
    assert len(anchors) == len(set(anchors))
    assert {help_window.FAQ, help_window.SHORTCUTS} <= set(anchors)
    for target in re.findall(r"\]\(([^)]+)\)", GUIDE):
        assert target.startswith("https://github.com/dgoldwas/VideoStacker/") or target[1:] in anchors, target


@pytest.mark.parametrize("topic", TOPICS, ids=lambda topic: topic.title)
def test_every_topic_is_drawn_without_stray_markdown(window, topic):  # noqa: F811
    dialog = open_help(window, topic.anchors[0])
    text = dialog.page.toPlainText()
    assert dialog.current() == topic and text.startswith(topic.title)
    assert not re.search(r"\*\*|`|\]\(|^#|\|", text, re.MULTILINE)
    assert dialog.page.horizontalScrollBar().maximum() == 0


def test_the_shortcuts_agree_with_the_menus(window, monkeypatch):  # noqa: F811
    actual = {action.shortcut().toString() for action in commands(window).values()} - {""}
    actual |= {action.text().partition("\t")[2] for action in commands(window).values()} - {""}
    body = next(topic.body for topic in TOPICS if topic.title == "Keyboard shortcuts")
    listed = re.findall(r"^\| ([^|]+) \|", body, re.MULTILINE)[2:]
    seen = []
    monkeypatch.setattr(glass.GlassDialog, "exec", lambda dialog: seen.extend(item.text() for item in dialog.findChildren(QLabel) if item.property("role") == "value"))
    window.show_shortcuts()

    def same(keys):
        return {QKeySequence(key).toString().replace("Enter", "Return") for key in keys}

    assert same(listed) == same(seen) == actual | {"Esc"}


def test_the_commands_the_guide_names_exist(window):  # noqa: F811
    known = {text.rstrip("…") for text in commands(window)} | {"Install update"}
    for menu, item in re.findall(r"\*\*(File|Edit|Help) → ([^*]+)\*\*", GUIDE):
        assert item in known, f"{menu} → {item}"


def test_the_facts_in_the_guide():
    listed = re.search(r"^(MP4.+?) files can be dropped", GUIDE, re.MULTILINE)[1]
    assert {f".{kind.lower()}" for kind in re.findall(r"[A-Z0-9]{2,}", listed)} == core.VIDEO_SUFFIXES
    hd = core.VideoInfo(1920, 1080, 10, True)
    assert "two 1920 × 1080 videos make one of {} × {}".format(*core.stack_size(hd, hd)) in GUIDE
    assert core.parse_size("2", "8192") == (2, 8192) and "from 2 to 8192" in GUIDE
    assert f"always has {core.STITCH_FPS} frames per second" in GUIDE
    for accent in theme.ACCENTS:
        assert accent in GUIDE
    assert updates.RELEASES_URL in GUIDE
