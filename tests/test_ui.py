from __future__ import annotations

import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from vs import settings as settings_store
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
    win.close()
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
    window.show_preferences  # The menus exist and are wired.
    assert window.menu_update.text() == "Check for updates"


def test_themes_switch_live(window):
    from vs import theme

    for mode in ("Light", "Dark"):
        window.settings.theme_mode = mode
        window.apply_theme()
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
