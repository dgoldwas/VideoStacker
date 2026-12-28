"""Windows reopen where they were, and always where they can be reached."""

from __future__ import annotations

import json

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QMainWindow

from vs.placement import Monitor, Placement, fit, from_json, to_json
from vs.settings import Settings, load, load_placement, save, save_placement, settings_path
from vs.window import MainWindow
from tests.test_ui import use_preferences, wait, window  # noqa: F401

MAIN = Monitor("DEL|U27|A|1", QRect(0, 0, 1920, 1080), QRect(0, 0, 1920, 1040))
LEFT = Monitor("LG|C|B|2", QRect(-2560, -200, 2560, 1440), QRect(-2560, -200, 2560, 1400))
ABOVE = Monitor("AOC|D|C|3", QRect(300, -1080, 1280, 1080), QRect(300, -1080, 1280, 1040))


def placed(x, y, width, height, monitor=MAIN, **kwargs):
    return Placement(QRect(x, y, width, height), screen=monitor.name, offset=QPoint(x, y) - monitor.area.topLeft(), **kwargs)


@pytest.mark.parametrize("saved", [placed(100, 100, 900, 700), placed(-2400, -150, 1000, 700, LEFT), placed(320, -1000, 900, 700, ABOVE)])
def test_a_visible_place_is_kept_exactly(saved):
    monitor = next(item for item in (MAIN, LEFT, ABOVE) if item.name == saved.screen)
    assert fit(saved, [MAIN, LEFT, ABOVE]) == (saved.rect, monitor)


def test_a_window_across_two_monitors_stays_there():
    saved = placed(-300, 100, 900, 700)
    assert fit(saved, [MAIN, LEFT])[0] == saved.rect


@pytest.mark.parametrize("saved", [placed(-2400, -150, 1000, 700, LEFT), placed(-2560, -168, 2560, 1368, LEFT), placed(320, -1000, 900, 700, ABOVE)])
def test_a_removed_monitor_moves_the_window_onto_the_main_one(saved):
    rect, monitor = fit(saved, [MAIN])
    assert monitor is MAIN and MAIN.work.adjusted(0, 32, 0, 0).contains(rect)
    assert rect.size() == saved.rect.size().boundedTo(MAIN.work.adjusted(0, 32, 0, 0).size())


@pytest.mark.parametrize(("x", "y"), [(5000, 5000), (-9000, 100), (1800, 1000), (100, -400), (100, 0)])
def test_an_off_screen_window_comes_back_with_its_title_bar(x, y):
    rect, _monitor = fit(placed(x, y, 900, 700), [MAIN])
    assert MAIN.work.contains(rect.adjusted(0, -32, 0, 0)) and rect.size() == placed(x, y, 900, 700).rect.size()


def test_a_monitor_is_followed_when_it_moves_or_is_renumbered():
    saved = placed(-2400, -150, 1000, 700, LEFT)
    moved = Monitor("LG|C|B|1", QRect(1920, 0, 2560, 1440), QRect(1920, 0, 2560, 1400))
    assert fit(saved, [MAIN, moved]) == (QRect(2080, 50, 1000, 700), moved)


def test_a_new_display_scale_shrinks_the_window_to_its_monitor():
    saved = placed(-1500, 100, 1400, 1000, LEFT)
    scaled = Monitor(LEFT.name, QRect(-2560, -200, 1280, 720), QRect(-2560, -200, 1280, 680))
    rect, monitor = fit(saved, [MAIN, scaled])
    assert monitor is scaled and rect == QRect(-2560, -168, 1280, 648)


def test_saved_form_round_trips_and_damage_is_ignored():
    saved = placed(-2400, -150, 1000, 700, LEFT, maximized=True)
    assert from_json(json.loads(json.dumps(to_json(saved)))) == saved
    good = to_json(saved)
    for damage in ({"x": "9"}, {"width": 0}, {"height": -5}, {"y": None}, {"width": True}, {"x": 10**12}, {"height": 7.5}):
        assert from_json({**good, **damage}) is None
    for value in (None, [], "x", 4, {}):
        assert from_json(value) is None
    assert from_json({**good, "screen": 5, "screen_x": "?", "maximized": "yes"}) == Placement(saved.rect)


def test_a_window_with_its_own_title_bar_may_touch_the_top():
    saved = placed(0, 0, 960, 1040)  # Snapped to the left half.
    assert fit(saved, [MAIN], title_bar=0)[0] == saved.rect
    assert fit(placed(100, -400, 900, 700), [MAIN], title_bar=0)[0] == QRect(100, 0, 900, 700)


# ---------------------------------------------------------------- real windows


def pump():
    for _ in range(5):
        QApplication.processEvents()


@pytest.fixture
def reopen(monkeypatch):
    """Opens main windows. The offscreen test display is 800 x 800, smaller than the usual minimum."""
    import videostacker

    QApplication.instance() or videostacker.create_application([])
    monkeypatch.setattr(MainWindow, "setMinimumSize", lambda self, *_a: QMainWindow.setMinimumSize(self, 200, 200))
    opened = []

    def run() -> MainWindow:
        opened.append(MainWindow())
        opened[-1].show()
        pump()
        return opened[-1]

    yield run
    for item in opened:
        item.close()
        item.deleteLater()


def write_settings(text):
    settings_path().parent.mkdir(parents=True, exist_ok=True)
    settings_path().write_text(text, encoding="utf-8")


def test_main_window_reopens_in_place(reopen):
    first = reopen()
    first.setGeometry(40, 0, 700, 600)
    pump()
    first.close()
    second = reopen()
    assert second.geometry() == QRect(40, 0, 700, 600) and not second.isMaximized()


def test_a_move_is_saved_without_closing_and_kept_when_minimized(reopen):
    first = reopen()
    first.setGeometry(50, 70, 710, 610)
    wait(lambda: (place := load_placement("main")) is not None and place.rect == QRect(50, 70, 710, 610), 5)
    first.showMinimized()
    pump()
    first.close()
    second = reopen()
    assert not second.isMinimized() and second.geometry() == QRect(50, 70, 710, 610)


def test_maximized_reopens_maximized_and_restores_to_the_normal_place(reopen):
    first = reopen()
    first.setGeometry(40, 60, 700, 600)
    pump()
    first.showMaximized()
    pump()
    first.close()
    second = reopen()
    assert second.isMaximized() and load_placement("main").maximized
    second.showNormal()
    pump()
    assert second.geometry() == QRect(40, 60, 700, 600)
    second.close()
    assert not load_placement("main").maximized


def test_the_normal_size_does_not_shrink_while_maximized(reopen, monkeypatch):
    # On Windows, Qt takes the frame off a window that draws its own title bar.
    monkeypatch.setattr(MainWindow, "normalGeometry", lambda self: QMainWindow.normalGeometry(self).adjusted(7, 7, -7, -7))
    first = reopen()
    first.setGeometry(40, 60, 700, 600)
    pump()
    first.showMaximized()
    pump()
    first.close()
    for _ in range(2):
        reopen().close()
        assert load_placement("main") is not None and load_placement("main").rect == QRect(40, 60, 700, 600)


@pytest.mark.parametrize("content", ["not json", '{"windows": 5}', '{"windows": {"main": {"x": "left"}}, "geometry": "zz"}', '{"geometry": "AdnQywAD"}', '{"geometry": 7}'])
def test_damaged_placement_opens_centered(reopen, content):
    write_settings(content)
    opened = reopen()
    work = opened.screen().availableGeometry()
    offset = opened.geometry().center() - work.center()
    assert work.contains(opened.geometry()) and abs(offset.x()) <= 3 and abs(offset.y()) <= 3


@pytest.mark.parametrize("maximized", [False, True])
def test_a_place_saved_by_an_earlier_version_is_used(reopen, maximized):
    old = QMainWindow()
    old.setGeometry(33, 77, 640, 580)
    old.showMaximized() if maximized else old.show()
    pump()
    write_settings(json.dumps({"geometry": bytes(old.saveGeometry().toBase64()).decode(), "mode": "stitch"}))
    old.close()
    assert load_placement("main") == Placement(QRect(33, 77, 640, 580), maximized)
    opened = reopen()
    assert opened.isMaximized() is maximized and (maximized or opened.geometry() == QRect(33, 77, 640, 580))
    assert opened.settings.mode == "stitch"


def test_preferences_remembers_its_place_even_when_canceled(window, monkeypatch):  # noqa: F811
    place = QRect(30, 80, 740, 470)

    def move(dialog):
        dialog.setGeometry(place)
        pump()
        dialog.accents["Sky"].click()
        dialog.reject()

    use_preferences(monkeypatch, move)
    window.show_preferences()
    assert load_placement("preferences").rect == place and load().accent == "Butter"
    seen = []
    use_preferences(monkeypatch, lambda dialog: seen.append(dialog.geometry()) or dialog.reject())
    window.show_preferences()
    assert seen == [place]


def test_preferences_and_placements_do_not_overwrite_each_other():
    save_placement("main", placed(1, 40, 900, 700))
    save_placement("preferences", placed(5, 50, 800, 600))
    save(Settings(accent="Mint"))
    save_placement("main", placed(2, 40, 900, 700))
    assert load_placement("main").rect.x() == 2 and load_placement("preferences").rect.x() == 5
    assert load().accent == "Mint"
