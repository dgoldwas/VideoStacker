"""Asking before a video replaces an older file, and keeping that file until the new one is complete."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_core import HAS_FFMPEG, info, make_clip, partials
from tests.test_ui import wait, window  # noqa: F401
from vs import core
from vs.window import Clip


@pytest.fixture
def ready(window, tmp_path, monkeypatch):  # noqa: F811
    """A window with two made-up videos. `asked` collects the questions, `answer` is the reply, `ran` the runs."""
    for slot in "ab":
        path = tmp_path / f"{slot}.mp4"
        path.write_bytes(b"source")
        window.clips[slot] = Clip(str(path), info())
    window.output_path = core.default_output(str(tmp_path / "a.mp4"), "stack")
    window.asked, window.ran, window.answer = [], [], "Replace"

    def ask(_parent, title, _text, choices, **_options):
        window.asked.append((title, choices))
        return window.answer

    def run(args, _total, _progress, _cancel, replace=False):
        window.ran.append((Path(args[-1]).name, replace))
        Path(args[-1]).write_bytes(b"new")
        return args[-1]

    monkeypatch.setattr("vs.window.ask", ask)
    monkeypatch.setattr(core, "run", run)
    window._refresh()
    return window


def choose(win, monkeypatch, path) -> None:
    monkeypatch.setattr("vs.window.QFileDialog.getSaveFileName", lambda *_a: (str(path), ""))
    win.choose_output()


def create(win) -> None:
    win.start()
    wait(lambda: not win.is_running)


QUESTION = ("Replace the existing video?", ("Cancel", "Replace"))


def test_a_name_chosen_earlier_asks_the_next_time(ready, tmp_path, monkeypatch):
    choose(ready, monkeypatch, tmp_path / "mine.mp4")
    create(ready)
    assert ready.asked == [] and ready.ran == [("mine.mp4", False)]
    create(ready)
    create(ready)
    assert ready.asked == [QUESTION, QUESTION] and ready.ran[1:] == [("mine.mp4", True)] * 2


def test_answering_cancel_makes_nothing(ready, tmp_path, monkeypatch):
    choose(ready, monkeypatch, tmp_path / "mine.mp4")
    (tmp_path / "mine.mp4").write_bytes(b"old")  # It appeared after the name was chosen.
    ready.answer = None
    ready.start()
    assert ready.asked == [QUESTION] and ready.ran == [] and not ready.is_running
    assert (tmp_path / "mine.mp4").read_bytes() == b"old" and ready.create_button.isEnabled()


def test_the_save_dialogs_question_counts_once(ready, tmp_path, monkeypatch):
    (tmp_path / "mine.mp4").write_bytes(b"old")
    choose(ready, monkeypatch, tmp_path / "mine.mp4")
    create(ready)
    assert ready.asked == [] and ready.ran == [("mine.mp4", True)]
    create(ready)
    assert ready.asked == [QUESTION]


def test_the_save_dialogs_question_does_not_cover_a_file_changed_since(ready, tmp_path, monkeypatch):
    (tmp_path / "mine.mp4").write_bytes(b"old")
    choose(ready, monkeypatch, tmp_path / "mine.mp4")
    (tmp_path / "mine.mp4").write_bytes(b"something newer")
    create(ready)
    assert ready.asked == [QUESTION]


def test_a_name_completed_with_mp4_is_asked_about(ready, tmp_path, monkeypatch):
    (tmp_path / "mine").write_bytes(b"old")
    (tmp_path / "mine.mp4").write_bytes(b"old")
    choose(ready, monkeypatch, tmp_path / "mine")
    create(ready)
    assert ready.asked == [QUESTION] and ready.ran == [("mine.mp4", True)]


def test_an_automatic_name_never_asks_or_replaces(ready, tmp_path):
    (tmp_path / "a_stacked.mp4").write_bytes(b"old")  # It appeared after Video A was chosen.
    create(ready)
    assert ready.asked == [] and ready.ran == [("a_stacked (2).mp4", False)]


def test_it_says_when_the_older_video_could_not_be_replaced(ready, tmp_path, monkeypatch):
    choose(ready, monkeypatch, tmp_path / "mine.mp4")
    monkeypatch.setattr(core, "run", lambda *_a, **_k: str(tmp_path / "mine (2).mp4"))
    create(ready)
    assert ready.status.text() == "Saved mine (2).mp4, because mine.mp4 couldn’t be replaced"
    assert ready._last_output == str(tmp_path / "mine (2).mp4")


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
@pytest.mark.parametrize("ending", ["finish", "cancel", "close", "fail"])
def test_the_older_video_with_the_real_ffmpeg(window, tmp_path, monkeypatch, ending):  # noqa: F811
    clip = make_clip(tmp_path / "a.mp4", "320x240" if ending == "finish" else "1920x1080", 1 if ending == "finish" else 20, False)
    for slot in "ab":
        window.set_video(slot, clip)
    wait(lambda: all(c and c.info for c in window.clips.values()))
    output = tmp_path / "mine.mp4"
    output.write_bytes(b"old")
    monkeypatch.setattr("vs.window.ask", lambda _p, _t, _x, choices, **_o: choices[-1])
    window.output_path, window.output_custom = str(output), True
    if ending == "fail":
        Path(clip).write_bytes(b"damaged since it was chosen")
    window.start()
    if ending in ("cancel", "close"):
        wait(lambda: partials(tmp_path))
        assert output.read_bytes() == b"old"
        window.cancel() if ending == "cancel" else window.close()
    wait(lambda: not window._job.is_alive())
    wait(lambda: not window.is_running)
    assert not partials(tmp_path) and sorted(item.name for item in tmp_path.glob("*.mp4")) == ["a.mp4", "mine.mp4"]
    if ending == "finish":
        assert core.probe(str(output)).height == core.stack_size(info(320, 240), info(320, 240))[1]
    else:
        assert output.read_bytes() == b"old"


def test_a_long_path_is_not_cut_off_in_a_dialog(window):  # noqa: F811
    from vs.glass import GlassDialog

    dialog = GlassDialog(window, "Title")
    dialog.add_text("C:\\" + "\\".join(["A_folder_with_a_long_name"] * 8))
    text = dialog.body.itemAt(0).widget()
    assert text.minimumSizeHint().width() <= dialog.text_width and text.height() > 40
    dialog.deleteLater()
