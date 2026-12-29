from __future__ import annotations

import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from vs import core

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def info(w=1920, h=1080, d=10.0, audio=True):
    return core.VideoInfo(w, h, d, audio)


def test_probe_reads_size_length_audio_and_rotation():
    text = json.dumps({
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080, "avg_frame_rate": "30000/1001",
             "side_data_list": [{"rotation": -90}]},
            {"codec_type": "audio"},
        ],
        "format": {"duration": "12.5"},
    })
    result = core.parse_probe(text)
    assert (result.width, result.height, result.duration, result.has_audio) == (1080, 1920, 12.5, True)
    assert result.codec == "H264" and round(result.fps, 2) == 29.97


def test_probe_rejects_audio_only_and_cover_art():
    text = json.dumps({"streams": [{"codec_type": "audio"}, {"codec_type": "video", "width": 600, "height": 600, "disposition": {"attached_pic": 1}}]})
    with pytest.raises(core.JobError):
        core.parse_probe(text, "song.m4a")


def test_stacked_sources_get_similar_area_and_even_sizes():
    (aw, ah), (bw, bh) = core.balanced_dimensions(info(3840, 2160), info(720, 1280))
    assert all(v % 2 == 0 for v in (aw, ah, bw, bh))
    assert abs(aw * ah - bw * bh) / (aw * ah) < 0.05
    assert max(aw, ah, bw, bh) <= core.STACK_LONGEST
    assert core.stack_size(info(3840, 2160), info(720, 1280)) == (max(aw, bw), ah + core.STACK_GAP + bh)


def test_stitch_size_choices():
    a, b = info(1919, 1081), info(720, 1280)
    assert core.stitch_size("a", a, b) == (1920, 1080)
    assert core.stitch_size("b", a, b) == (720, 1280)
    assert core.stitch_size("custom", a, b, "1280", "720") == (1280, 720)
    for width, height in (("x", "720"), ("1", "720"), ("9000", "720")):
        with pytest.raises(core.JobError):
            core.stitch_size("custom", a, b, width, height)


def test_progress_lines():
    assert core.progress_fraction("out_time_us=5000000", 10) == 0.5
    assert core.progress_fraction("out_time_ms=20000000", 10) == 1.0
    assert core.progress_fraction("out_time_us=N/A", 10) is None
    assert core.progress_fraction("frame=12", 10) is None


@pytest.mark.parametrize(("audio", "a_audio", "b_audio", "expect"), [
    ("a", True, True, "[0:a:0]apad"),
    ("b", True, True, "[1:a:0]apad"),
    ("mix", True, True, "amix=inputs=2"),
    ("mix", False, True, "[1:a:0]apad"),
    ("a", False, True, None),
])
def test_stack_audio_choice(audio, a_audio, b_audio, expect):
    args, duration = core.stack_command("a.mp4", "b.mp4", "out.mp4", info(audio=a_audio), info(d=4, audio=b_audio), core.StackOptions(audio, "a"))
    graph = args[args.index("-filter_complex") + 1]
    assert duration == 10
    if expect:
        assert expect in graph and args.count("-map") == 2
    else:
        assert ":a:" not in graph and args.count("-map") == 1
    assert args[-1] == "out.mp4"


def test_default_output_never_replaces(tmp_path):
    source = tmp_path / "clip.mov"
    source.write_bytes(b"")
    first = core.default_output(str(source), "stack")
    assert first.endswith("clip_stacked.mp4")
    (tmp_path / "clip_stacked.mp4").write_bytes(b"")
    assert core.default_output(str(source), "stack").endswith("clip_stacked (2).mp4")
    assert core.default_output(str(source), "stitch").endswith("clip_stitched.mp4")


def make_clip(path, size, seconds, audio):
    command = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}:r=30:d={seconds}"]
    if audio:
        command += ["-f", "lavfi", "-i", f"sine=f=440:d={seconds}"]
    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast"]
    if audio:
        command += ["-c:a", "aac", "-shortest"]
    subprocess.run(command + [str(path)], check=True)
    return str(path)


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_stack_and_stitch_end_to_end(tmp_path):
    a_path = make_clip(tmp_path / "a.mp4", "640x360", 2, True)
    b_path = make_clip(tmp_path / "b.mp4", "360x640", 1, False)
    a, b = core.probe(a_path), core.probe(b_path)
    seen = []

    args, total = core.stack_command(a_path, b_path, str(tmp_path / "stack.mp4"), a, b, core.StackOptions("mix", "a"))
    core.run(args, total, seen.append, threading.Event())
    stacked = core.probe(str(tmp_path / "stack.mp4"))
    assert (stacked.width, stacked.height) == core.stack_size(a, b)
    assert abs(stacked.duration - 2) < 0.2 and stacked.has_audio
    assert seen and seen[-1] > 0.5

    args, total, size = core.stitch_command(a_path, b_path, str(tmp_path / "stitch.mp4"), a, b, core.StitchOptions("custom", "320", "240"))
    core.run(args, total, lambda _: None, threading.Event())
    stitched = core.probe(str(tmp_path / "stitch.mp4"))
    assert (stitched.width, stitched.height) == size == (320, 240)
    assert abs(stitched.duration - 3) < 0.2 and stitched.has_audio
    assert core.thumbnail(str(tmp_path / "stitch.mp4"), stitched, 160).startswith(b"P6")


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_cancel_and_failure_leave_no_file(tmp_path):
    a_path = make_clip(tmp_path / "a.mp4", "640x360", 20, True)
    a = core.probe(a_path)
    output = tmp_path / "out.mp4"
    cancel = threading.Event()
    args, total = core.stack_command(a_path, a_path, str(output), a, a, core.StackOptions())
    with pytest.raises(core.Cancelled):
        core.run(args, total, lambda _: cancel.set(), cancel)
    assert not output.exists()
    with pytest.raises(core.JobError):
        core.run(["ffmpeg", "-y", "-i", str(tmp_path / "missing.mp4"), str(output)], 1, lambda _: None, threading.Event())
    assert not output.exists() and not partials(tmp_path)


def test_encoders_and_fallback_order(monkeypatch):
    args, _ = core.stack_command("a.mp4", "b.mp4", "o.mp4", info(), info(), core.StackOptions(), "nvenc")
    assert "h264_nvenc" in args and "libx264" not in args and "yuv420p" in args
    assert core.encoders_for("quality") == ["quality"]
    monkeypatch.setattr(core, "nvenc_available", lambda: True)
    assert core.encoders_for("fast") == ["nvenc", "fast"]
    monkeypatch.setattr(core, "nvenc_available", lambda: False)
    assert core.encoders_for("fast") == ["fast"]


def test_installed_copies_use_the_shared_ffmpeg(monkeypatch, tmp_path):
    monkeypatch.setenv("ProgramW6432", str(tmp_path))
    shared = tmp_path / "WarmButter" / "_Common" / "FFmpeg" / core.SHARED_FFMPEG_BUILD
    assert core.shared_tools_folder() == shared
    monkeypatch.setattr(core.sys, "frozen", False, raising=False)
    assert core.tool_path("ffmpeg.exe") == "ffmpeg.exe"
    shared.mkdir(parents=True)
    (shared / "ffmpeg.exe").write_bytes(b"")
    assert core.tool_path("ffmpeg.exe") == str(shared / "ffmpeg.exe")


@pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg is not on PATH")
def test_ffmpeg_failures_are_told_in_plain_words(tmp_path):
    good = make_clip(tmp_path / "good.mp4", "320x240", 1, False)
    (tmp_path / "bad.mp4").write_bytes(b"not a video")
    out = str(tmp_path / "out.mp4")
    cases = [
        ([str(tmp_path / "gone.mp4"), out], "moved or deleted"),
        ([str(tmp_path / "bad.mp4"), out], "damaged or incomplete"),
        ([good, str(tmp_path / "nowhere" / "out.mp4")], "folder to save into no longer exists"),
    ]
    for (source, output), words in cases:
        with pytest.raises(core.JobError, match=words):
            core.run(["ffmpeg", "-y", "-loglevel", "error", "-i", source, output], 1, lambda _: None, threading.Event())
    assert "allow saving there" in core.describe_failure("Error opening output out.mp4: Permission denied")
    assert core.describe_failure("x: No space left on device") == "The disk is full."
    assert core.describe_failure("Conversion failed!") == "The video tools stopped before it was finished."


# ---------------------------------------------------------------- replacing an older video


def partials(folder: Path) -> list[Path]:
    return list(folder.glob("*.partial.mp4"))


def fake_encode(monkeypatch, during=lambda: None):
    """Stand in for FFmpeg: write a new video, and let the test act while it is being made."""

    def encode(args, _total, _progress, _cancel):
        Path(args[-1]).write_bytes(b"new")
        during()

    monkeypatch.setattr(core, "_encode", encode)


def finish(output: Path, replace: bool) -> str:
    return core.run(["ffmpeg", str(output)], 1, lambda _: None, threading.Event(), replace)


def test_an_older_video_is_replaced_only_at_the_end(tmp_path, monkeypatch):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"old")
    seen = []
    fake_encode(monkeypatch, lambda: seen.append((output.read_bytes(), len(partials(tmp_path)))))
    assert finish(output, True) == str(output)
    assert seen == [(b"old", 1)] and output.read_bytes() == b"new" and not partials(tmp_path)


@pytest.mark.parametrize("error", [core.JobError, core.Cancelled, RuntimeError])
def test_a_run_that_stops_leaves_the_older_video(tmp_path, monkeypatch, error):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"old")

    def stop():
        raise error()

    fake_encode(monkeypatch, stop)
    with pytest.raises(error):
        finish(output, True)
    assert output.read_bytes() == b"old" and [item.name for item in tmp_path.iterdir()] == ["out.mp4"]


def test_a_file_that_appears_meanwhile_is_not_replaced(tmp_path, monkeypatch):
    output = tmp_path / "out.mp4"
    fake_encode(monkeypatch, lambda: output.write_bytes(b"someone else's"))
    assert finish(output, False) == str(tmp_path / "out (2).mp4")
    assert output.read_bytes() == b"someone else's" and (tmp_path / "out (2).mp4").read_bytes() == b"new" and not partials(tmp_path)


@pytest.mark.skipif(core.sys.platform != "win32", reason="Windows locks open files")
def test_an_older_video_that_is_open_is_kept_and_the_new_one_too(tmp_path, monkeypatch):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"old")
    fake_encode(monkeypatch)
    with output.open("rb"):
        assert finish(output, True) == str(tmp_path / "out (2).mp4")
    assert output.read_bytes() == b"old" and (tmp_path / "out (2).mp4").read_bytes() == b"new" and not partials(tmp_path)
