from __future__ import annotations

import time
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QMargins, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from vs import glass, settings as settings_store, theme, updates
from vs.preferences import PreferencesDialog
from tests.test_core import HAS_FFMPEG, make_clip


@pytest.fixture
def window(monkeypatch, tmp_path):
    monkeypatch.setattr(settings_store, "settings_path", lambda: tmp_path / "settings.json")
    import videostacker
    from vs.window import MainWindow

    app = QApplication.instance() or videostacker.create_application([])
    win = MainWindow()
    win.show()
    yield win
    win.is_running = False
    win.close()
    win.deleteLater()  # Closed windows would still be restyled by every later theme change.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def wait(condition, seconds=60):
    end = time.monotonic() + seconds
    while not condition():
        QApplication.processEvents()
        if time.monotonic() > end:
            raise TimeoutError
        time.sleep(0.02)


def test_starts_empty_and_waits_for_two_videos(window):
    assert not window.create_button.isEnabled()
    assert window.status.text() == "Choose two videos to begin."
    assert window.menu_update.text() == "Check for updates"


def test_themes_switch_live(window):
    for mode in ("Light", "Dark"):
        window.show_look(mode, "Butter")
        assert theme.colors.DARK is (mode == "Dark")


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_makes_a_stacked_video_then_a_stitched_one(window, tmp_path):
    a = make_clip(tmp_path / "a.mp4", "640x360", 2, True)
    b = make_clip(tmp_path / "b.mp4", "360x640", 1, False)
    window.set_video("a", a)
    window.set_video("b", b)
    wait(lambda: all(c and c.info for c in window.clips.values()))
    assert window.clips["a"].image is not None
    assert window.output_path == str(tmp_path / "a_stacked.mp4")
    assert window.create_button.isEnabled()
    window.start()
    wait(lambda: not window.is_running)
    assert Path(window.output_path).name == "a_stacked (2).mp4"  # The next run won't replace the first.
    assert (tmp_path / "a_stacked.mp4").stat().st_size > 0

    window.swap()
    assert Path(window.clips["a"].path).name == "b.mp4"
    window.mode.set_value("stitch")
    window._mode_changed("stitch")
    assert window.output_path.endswith("b_stitched.mp4")
    window.start()
    wait(lambda: not window.is_running)
    assert (tmp_path / "b_stitched.mp4").stat().st_size > 0
    assert window.status.text() == "Saved b_stitched.mp4"


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_output_must_differ_from_inputs(window, tmp_path):
    a = make_clip(tmp_path / "a.mp4", "320x240", 1, False)
    window.set_video("a", a)
    window.set_video("b", a)
    wait(lambda: all(c and c.info for c in window.clips.values()))
    window.output_path = a
    window.output_custom = True
    window._refresh()
    assert not window.create_button.isEnabled()
    assert "different name" in window.status.text()


def test_remembered_custom_size_survives_startup(monkeypatch, tmp_path):
    path = tmp_path / "settings.json"
    settings_store.save(settings_store.Settings(mode="stitch", resolution="custom", width="1280", height="720"), path)
    monkeypatch.setattr(settings_store, "settings_path", lambda: path)
    import videostacker
    from vs.window import MainWindow

    QApplication.instance() or videostacker.create_application([])
    win = MainWindow()
    assert (win.width_edit.text(), win.height_edit.text()) == ("1280", "720")
    assert (win.settings.width, win.settings.height) == ("1280", "720")
    win.close()


def test_an_error_clears_when_something_changes(window):
    window._say("Couldn’t create the video. Boom", "error")
    window._option("audio", "b")
    assert window.status.property("tone") is None
    assert window.status.text() == "Choose two videos to begin."


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_faster_falls_back_when_the_gpu_encode_fails(window, tmp_path, monkeypatch):
    from vs import core

    monkeypatch.setattr(core, "nvenc_available", lambda: True)
    monkeypatch.setitem(core.ENCODERS, "nvenc", ["-c:v", "no_such_encoder"])
    a = make_clip(tmp_path / "a.mp4", "320x240", 1, True)
    window.set_video("a", a)
    window.set_video("b", a)
    wait(lambda: all(c and c.info for c in window.clips.values()))
    window.speed.set_value("fast")
    window._option("speed", "fast")
    window.output_path = str(tmp_path / "out.mp4")
    window.output_custom = True
    window.start()
    wait(lambda: not window.is_running)
    assert window.status.text() == "Saved out.mp4"
    assert core.probe(str(tmp_path / "out.mp4")).duration > 0.5


def test_an_unexpected_failure_is_told_in_plain_words(window):
    window._on_failed("The disk is full.")
    assert window.status.text() == "Couldn’t create the video. The disk is full." and window.toasts.toasts == []


# ---------------------------------------------------------------- Preferences


def use_preferences(monkeypatch, act):
    """Run `act` with the open dialog in place of waiting for a person."""

    def run(dialog):
        dialog.show()
        act(dialog)
        return dialog.result()

    monkeypatch.setattr(PreferencesDialog, "exec", run)


def saved_look():
    saved = settings_store.load()
    return saved.theme_mode, saved.accent


def test_ctrl_comma_previews_and_ok_saves(window, monkeypatch):
    seen = []

    def act(dialog):
        assert dialog.windowTitle() == "Preferences" and [tab.text() for tab in dialog.tabs.tabs] == ["Appearance"]
        assert dialog.look() == ("Dark", "Butter") and not dialog.has_changes()
        QTest.mouseClick(dialog.mode.segment("Light"), Qt.MouseButton.LeftButton)
        QTest.mouseClick(dialog.accents["Graphite"], Qt.MouseButton.LeftButton)
        assert not theme.colors.DARK and theme.colors.ACCENT == theme.ACCENTS["Graphite"].light
        assert theme.colors.ON_ACCENT == "#FFFFFF" and dialog.has_changes()
        settings_store.save(window.settings)  # Something else saving meanwhile must not keep the preview.
        seen.append(saved_look())
        QTest.keyClick(dialog, Qt.Key.Key_Return)
        assert not dialog.isVisible()

    use_preferences(monkeypatch, act)
    edit = window.menu_bar.actions()[1].menu()
    assert edit.actions()[-1].text() == "&Preferences…"
    window.activateWindow()
    wait(window.isActiveWindow, 5)
    QTest.keyClick(window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    assert seen == [("Dark", "Butter")] and saved_look() == ("Light", "Graphite")
    assert not theme.colors.DARK and window.preferences is None


@pytest.mark.parametrize("cancel", ["button", "escape", "enter on Cancel"])
def test_cancel_restores_every_setting(window, monkeypatch, cancel):
    settings_store.save(window.settings)
    before = settings_store.load()

    def act(dialog):
        dialog.mode.segment("Light").click()
        dialog.accents["Rose"].click()
        assert theme.colors.ACCENT == theme.ACCENTS["Rose"].light
        if cancel == "button":
            dialog.cancel_button.click()
        elif cancel == "escape":
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
        else:
            dialog.activateWindow()
            dialog.cancel_button.setFocus()
            QTest.keyClick(dialog.cancel_button, Qt.Key.Key_Return)
        assert not dialog.isVisible()

    use_preferences(monkeypatch, act)
    window.show_preferences()
    assert window.settings == before and settings_store.load() == before
    assert theme.colors.DARK and theme.colors.ACCENT == theme.ACCENTS["Butter"].dark


@pytest.mark.parametrize(("answer", "closes", "accent"), [("Cancel", False, "Butter"), (None, False, "Butter"), ("Don’t save", True, "Butter"), ("Save", True, "Sky")])
def test_an_update_asks_about_unsaved_preferences(window, tmp_path, monkeypatch, answer, closes, accent):
    asked, launched = [], []
    monkeypatch.setattr("vs.window.ask", lambda _parent, title, *_a, **_k: asked.append(title) or answer)
    monkeypatch.setattr(updates, "launch_installer_after_exit", lambda *args: launched.append(args))
    window.updater.available = updates.AvailableUpdate("2099.01.01.1", "", "", "", "", 0, None)

    def act(dialog):
        dialog.accents["Sky"].click()
        window.updater._on_downloaded(tmp_path / "Setup.exe")
        assert asked == ["Save your Preferences changes?"]
        assert window.isVisible() is not closes and dialog.isVisible() is not closes and bool(launched) is closes
        if not closes:
            assert dialog.has_changes() and window.menu_update.text() == "Install update" and window.menu_update.isEnabled()
            assert "update is ready" in window.toasts.toasts[-1].text
            dialog.reject()

    use_preferences(monkeypatch, act)
    window.show_preferences()
    assert window.settings.accent == accent
    if closes:
        assert saved_look()[1] == accent
    window.updater.pending_setup = None


def test_closing_with_unchanged_preferences_does_not_ask(window, monkeypatch):
    monkeypatch.setattr("vs.window.ask", lambda *_a, **_k: pytest.fail("asked"))
    use_preferences(monkeypatch, lambda _dialog: window.close())
    window.show_preferences()
    assert not window.isVisible()


def test_closing_while_a_video_is_made_asks_first(window, monkeypatch):
    window.is_running = True
    monkeypatch.setattr("vs.window.ask", lambda *_a, **_k: "Cancel")
    window.close()
    assert window.isVisible() and not window._cancel.is_set()
    asked = []
    monkeypatch.setattr("vs.window.ask", lambda *a, **k: asked.append((a[3], k)) or a[3][-1])
    window.close()
    assert not window.isVisible() and window._cancel.is_set()
    assert asked == [(("Cancel", "Stop and close"), {"danger": True})]


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_stopping_and_closing_leaves_no_partial_file(window, tmp_path, monkeypatch):
    a = make_clip(tmp_path / "a.mp4", "1920x1080", 20, False)
    window.set_video("a", a)
    window.set_video("b", a)
    wait(lambda: all(c and c.info for c in window.clips.values()))
    output = Path(window.output_path)
    window.start()
    wait(output.exists)
    monkeypatch.setattr("vs.window.ask", lambda *_a, **_k: "Stop and close")
    window.close()
    assert not window._job.is_alive() and not output.exists()


@pytest.mark.parametrize(("installed", "action"), [(False, "Open download page"), (True, "Download and install")])
def test_update_questions_name_their_action(window, monkeypatch, installed, action):
    asked, opened, downloads = [], [], []
    monkeypatch.setattr(updates, "is_installed", lambda: installed)
    monkeypatch.setattr("vs.update_ui.QDesktopServices.openUrl", opened.append)
    monkeypatch.setattr(window.updater, "_run", downloads.append)
    window.updater.available = updates.AvailableUpdate("2099.01.01.1", "", "https://x/r", "", "", 0, None)
    for answer in ("Cancel", None, action):
        assert not opened and not downloads
        monkeypatch.setattr("vs.update_ui.ask", lambda *a, **_k: asked.append(a[3]) or answer)
        window.updater.install()
    assert asked == [("Cancel", action)] * 3 and (len(opened), len(downloads)) == ((0, 1) if installed else (1, 0))


def test_a_wrong_custom_size_is_explained_under_the_fields(window):
    window.mode.segment("stitch").click()
    window.resolution.segment("custom").click()
    hint = window.frame_note.text()
    window.width_edit.setText("1")
    assert window.frame_note.text() == "The custom size must be at least 2 × 2 pixels."
    assert window.frame_note.property("tone") == "error" and window.width_edit.property("invalid") == "true"
    assert window.frame_note.palette().windowText().color().name().upper() == theme.colors.DANGER
    window.width_edit.setText("1280")
    assert window.frame_note.text() == hint and window.frame_note.property("tone") is None


# ---------------------------------------------------------------- dialogs, toasts, and controls


@pytest.mark.parametrize(("key", "result"), [(Qt.Key.Key_Return, "OK"), (Qt.Key.Key_Escape, None)])
def test_dialog_buttons_and_keys(window, monkeypatch, key, result):
    seen = []

    def run(dialog):
        dialog.show()
        row = sorted(dialog.findChildren(QPushButton), key=lambda item: item.x())
        seen.extend((item.text(), item.property("kind"), item.height()) for item in row)
        QTest.keyClick(dialog, key)

    monkeypatch.setattr(glass.GlassDialog, "exec", run)
    assert glass.ask(window, "Title", "Words", ("Cancel", "OK")) == result
    assert seen == [("Cancel", None, 32), ("OK", "primary", 32)]
    seen.clear()
    window.show_about()
    window.show_shortcuts()
    assert [text for text, *_ in seen] == ["OK", "OK"]


def test_toasts_stack_time_out_and_do_not_repeat(window):
    assert glass.notice_ms("Short") == 8000 and glass.notice_ms("x" * 90) == 12000 and glass.notice_ms("x" * 900) == 30000
    window.notify("First")
    window.notify("Second")
    window.notify("First")
    first, second = window.toasts.toasts
    area = first.parentWidget()
    assert first.width() == 380 and area.width() - second.geometry().right() - 1 == 16
    assert area.height() - second.geometry().bottom() - 1 == 44 and second.y() - first.geometry().bottom() - 1 == 8
    first.timer.timeout.emit()
    assert window.toasts.toasts == [second]


def test_update_news_is_a_toast_and_leaves_the_status_bar_alone(window):
    status = window.status.text()
    window.updater._on_checked(None, manual=True)
    window.updater._on_check_failed("No connection to GitHub.", manual=True)
    news, problem = window.toasts.toasts
    assert "up to date" in news.text and news.timer.isActive()
    assert "No connection" in problem.text and problem.warning and not problem.timer.isActive()
    problem.close_button.click()
    assert window.toasts.toasts == [news] and window.status.text() == status


def test_focus_ring_is_for_the_keyboard(window):
    def ring():
        return [child for child in window.children() if isinstance(child, glass._RingOverlay) and child.isVisible()]

    window.activateWindow()
    wait(window.isActiveWindow, 5)
    target = window.output_button
    target.setFocus()
    assert ring() == []
    QTest.keyClick(target, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)
    assert QApplication.focusWidget() is target
    overlay, = ring()
    assert overlay.size() == target.size().grownBy(QMargins(2, 2, 2, 2))


def test_standard_control_sizes(window):
    window.mode.segment("stitch").click()
    window.resolution.segment("custom").click()
    window.result_row.show()
    QApplication.processEvents()
    for control in (window.create_button, window.play_button, window.mode, window.speed, window.resolution, window.width_edit, window.swap_button):
        assert control.height() == 32, control
    assert window.swap_button.width() == 32
