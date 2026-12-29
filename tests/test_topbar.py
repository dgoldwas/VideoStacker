"""The two-row top bar shared with Spreadshot and WBTunes."""

from __future__ import annotations

from ctypes import wintypes

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QAccessible, QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vs import frame, glass, theme
from vs.window import Clip
from tests.test_ui import use_preferences, wait, window  # noqa: F401


def place(win, widget) -> QRect:
    return QRect(widget.mapTo(win, QPoint()), widget.size())


def menu_items(win) -> list[QRect]:
    bar = win.menu_bar
    return [bar.actionGeometry(action).translated(bar.mapTo(win, QPoint())) for action in bar.actions()]


@pytest.mark.parametrize("size", [(1180, 760), (960, 620)])
def test_the_rows_have_the_shared_sizes_and_nothing_overlaps(window, size):  # noqa: F811
    window.clips["a"] = Clip("C:/made-up/" + "W" * 300 + ".mp4")
    window._refresh()
    window.resize(*size)
    QApplication.processEvents()
    top = window.top_bar
    parts = [place(window, item) for item in (top.icon, top.wordmark, top.open_name, top.gear, top.minimize, top.maximize, top.close_button)]
    icon, chip, name, gear, *buttons = parts
    assert all(left.right() < right.left() for left, right in zip(parts, parts[1:]))
    assert place(window, top) == QRect(0, 0, window.width(), 72) and top.title_row.height() == 40
    assert icon == QRect(14, 10, 20, 20) and chip.left() - icon.right() - 1 == 8 and name.left() - chip.right() - 1 == 8
    assert gear.size().toTuple() == (36, 32) and buttons[0].left() - gear.right() - 1 == 6
    assert [item.size().toTuple() for item in buttons] == [(46, 40)] * 3 and buttons[-1].right() == window.width() - 1
    menus = menu_items(window)
    assert len(menus) == 3 and menus[0].left() == 10 and all(b.left() - a.right() - 1 == 2 for a, b in zip(menus, menus[1:]))
    assert all(item.top() == 40 and item.bottom() < 72 for item in menus)  # 26 high in the real font.


def test_it_names_the_open_videos(window):  # noqa: F811
    assert window.top_bar.open_name.text() == ""
    window.clips["b"] = Clip("C:/made-up/City lights.mp4")
    window._refresh()
    assert window.top_bar.open_name.text() == "— City lights.mp4"
    window.clips["a"] = Clip("C:/made-up/Harbor.mp4")
    window._refresh()
    assert window.top_bar.open_name.text() == "— Harbor.mp4 + City lights.mp4"


def test_only_the_first_row_drags_and_its_buttons_do_not(window):  # noqa: F811
    top = window.top_bar
    chrome = frame.WindowChrome(window, top.title_row, top.maximize)
    chrome.user32 = type("Stub", (), {"ScreenToClient": staticmethod(lambda _hwnd, _point: True)})()

    def hit(point: QPoint) -> int:
        msg = wintypes.MSG()
        msg.lParam = point.y() << 16 | point.x()
        return chrome._hit_test(msg)

    def middle(widget) -> int:
        return hit(place(window, widget).center())

    assert [middle(item) for item in (top.icon, top.wordmark, top.open_name)] == [frame.HTCAPTION] * 3
    assert [middle(item) for item in (top.gear, top.minimize, top.close_button)] == [frame.HTCLIENT] * 3
    assert middle(top.maximize) == frame.HTMAXBUTTON
    assert hit(QPoint(500, 39)) == frame.HTCAPTION and hit(QPoint(500, 40)) == frame.HTCLIENT
    assert hit(menu_items(window)[0].center()) == frame.HTCLIENT
    assert hit(QPoint(500, 2)) == frame.HTTOP and hit(QPoint(2, 300)) == frame.HTLEFT


def test_a_point_left_of_the_main_monitor_is_negative():
    assert frame._point((-5 & 0xFFFF) << 16 | (-2560 & 0xFFFF)) == (-2560, -5)


def test_the_window_buttons_work_and_are_named(window):  # noqa: F811
    top = window.top_bar

    def spoken(widget) -> str:
        return QAccessible.queryAccessibleInterface(widget).text(QAccessible.Text.Name)

    assert [spoken(item) for item in (top.wordmark, top.gear, top.minimize, top.maximize, top.close_button)] == ["Video Stacker", "Preferences", "Minimize", "Maximize", "Close"]
    assert top.gear.toolTip() == "Preferences (Ctrl+,)"
    top.maximize.click()
    assert window.isMaximized() and spoken(top.maximize) == top.maximize.toolTip() == "Restore down"
    top.maximize.click()
    assert not window.isMaximized() and spoken(top.maximize) == top.maximize.toolTip() == "Maximize"
    top.minimize.click()
    assert window.isMinimized()
    window.showNormal()
    top.close_button.click()
    assert not window.isVisible()


def test_the_gear_opens_preferences(window, monkeypatch):  # noqa: F811
    seen = []
    use_preferences(monkeypatch, lambda dialog: seen.append(dialog.windowTitle()) or dialog.reject())
    window.top_bar.gear.click()
    assert seen == ["Preferences"]


def test_menus_work_from_the_keyboard_with_a_ring_that_fits_between_them(window):  # noqa: F811
    def ring() -> list[QRect]:
        return [child.geometry() for child in window.children() if isinstance(child, glass._RingOverlay) and child.isVisible()]

    window.activateWindow()
    wait(window.isActiveWindow, 5)
    file, edit, _help = menu_items(window)
    window.menu_bar.setFocus()
    window.menu_bar.setActiveAction(window.menu_bar.actions()[0])
    QApplication.activePopupWidget().close()
    window.menu_bar.setActiveAction(window.menu_bar.actions()[0])
    assert ring() == [file.adjusted(-2, -2, 2, 2)]
    QTest.keyClick(window.menu_bar, Qt.Key.Key_Right)
    assert ring() == [edit.adjusted(-2, -2, 2, 2)] and not ring()[0].intersects(file)
    window.backdrop.setFocus()
    assert ring() == []
    QTest.keyClick(window, Qt.Key.Key_E, Qt.KeyboardModifier.AltModifier)
    menu = QApplication.activePopupWidget()
    assert menu is window.menu_bar.actions()[1].menu()
    assert menu.pos() == window.mapToGlobal(edit.bottomLeft() + QPoint(0, 1)) + QPoint(-4, 4)
    menu.close()


@pytest.mark.parametrize("mode", ["Dark", "Light"])
def test_the_name_follows_the_accent_and_stays_readable(window, mode):  # noqa: F811
    for name, accent in theme.ACCENTS.items():
        window.show_look(mode, name)
        assert accent.dark in window.top_bar.wordmark.text()
        behind = QColor(theme.colors.BG)
        chip = [round(over * 0.72 + under * 0.28) for over, under in zip((13, 15, 19), behind.getRgb())]
        for color in ("#F2F4F8", accent.dark):
            assert theme.contrast(color, QColor(*chip).name()) >= 3, name
