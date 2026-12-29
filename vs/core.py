"""Probing videos and building and running the FFmpeg jobs. No UI dependency."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

VIDEO_SUFFIXES = frozenset({".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".mts", ".m2ts", ".ts", ".mpg", ".mpeg"})
VIDEO_FILTER = "Video files (" + " ".join(f"*{s}" for s in sorted(VIDEO_SUFFIXES)) + ");;All files (*.*)"

STACK_GAP = 32  # Black band between the two stacked videos, in pixels.
STACK_AREA = 1280 * 720  # Each stacked source gets roughly this many pixels.
STACK_LONGEST = 1440
STITCH_FPS = 30


class JobError(Exception):
    """A job that failed in a way worth telling the user about."""


class Cancelled(Exception):
    """The user canceled the running job."""


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    duration: float
    has_audio: bool
    codec: str = ""
    fps: float = 0.0


# ---------------------------------------------------------------- tools


# Installed Warm Butter apps share one copy of this FFmpeg build. Setup puts it in Program Files\WarmButter\_Common.
SHARED_FFMPEG_BUILD = "9.0.2-btbn-2026-10-27"


def shared_tools_folder() -> Path:
    program_files = os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or r"C:\Program Files"
    return Path(program_files) / "WarmButter" / "_Common" / "FFmpeg" / SHARED_FFMPEG_BUILD


def tool_path(name: str) -> str:
    """ffmpeg.exe or ffprobe.exe: the shared copy an installed app uses, else the one a portable copy bundles,
    else the bare name, to find it on PATH when running from source."""
    roots = [shared_tools_folder()]
    unpacked = getattr(sys, "_MEIPASS", None)
    if unpacked:
        roots.append(Path(unpacked))
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)
    for root in roots:
        for candidate in (root / "tools" / name, root / name):
            if candidate.is_file():
                return str(candidate)
    return name


def hidden() -> dict:
    """Keep FFmpeg from flashing a console window."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


# ---------------------------------------------------------------- probing


def _rate(text: object) -> float:
    try:
        top, _, bottom = str(text or "0").partition("/")
        return float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def parse_probe(text: str, name: str = "the file") -> VideoInfo:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise JobError(f"Could not read {name}.") from exc
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")), None)
    if not video or not video.get("width") or not video.get("height"):
        raise JobError(f"{name} has no video picture.")
    try:
        duration = float(video.get("duration") or data.get("format", {}).get("duration") or 0)
    except ValueError:
        duration = 0.0
    width, height = int(video["width"]), int(video["height"])
    rotation = _rotation(video)
    if rotation in (90, 270):
        width, height = height, width
    return VideoInfo(
        width=width,
        height=height,
        duration=duration,
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        codec=str(video.get("codec_name") or "").upper(),
        fps=_rate(video.get("avg_frame_rate") or video.get("r_frame_rate")),
    )


def _rotation(stream: dict) -> int:
    for side in stream.get("side_data_list") or []:
        if "rotation" in side:
            try:
                return abs(int(float(side["rotation"]))) % 360
            except ValueError:
                return 0
    try:
        return abs(int(float((stream.get("tags") or {}).get("rotate", 0)))) % 360
    except ValueError:
        return 0


def probe(path: str) -> VideoInfo:
    command = [tool_path("ffprobe.exe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path]
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **hidden())
    except FileNotFoundError as exc:
        raise JobError("FFprobe is missing. Reinstall Video Stacker.") from exc
    except subprocess.TimeoutExpired as exc:
        raise JobError(f"{Path(path).name} took too long to read.") from exc
    if result.returncode != 0:
        raise JobError(f"{Path(path).name} is not a video FFmpeg can read.")
    return parse_probe(result.stdout, Path(path).name)


def thumbnail(path: str, info: VideoInfo, width: int = 960) -> bytes:
    """A PPM of one frame from early in the video, `width` pixels wide: sharp on a card at 150% scale.
    The size barely changes the cost, which is mostly FFmpeg starting up."""
    at = min(1.0, info.duration / 2) if info.duration else 0
    command = [
        tool_path("ffmpeg.exe"), "-v", "error", "-ss", f"{at:.3f}", "-i", path, "-an", "-sn", "-dn", "-frames:v", "1",
        "-vf", f"scale='min({width},iw)':-2", "-f", "image2pipe", "-c:v", "ppm", "pipe:1",
    ]
    result = subprocess.run(command, capture_output=True, timeout=60, **hidden())
    if result.returncode != 0 or not result.stdout:
        raise JobError("No preview")
    return result.stdout


# ---------------------------------------------------------------- geometry


def even(value: float) -> int:
    return max(2, int(round(value / 2.0) * 2))


def format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def balanced_dimensions(a: VideoInfo, b: VideoInfo) -> tuple[tuple[int, int], tuple[int, int]]:
    """Give each source roughly the same pixel area while keeping the output practical."""
    sizes = []
    for info in (a, b):
        scale = (STACK_AREA / (info.width * info.height)) ** 0.5
        width, height = info.width * scale, info.height * scale
        longest = max(width, height)
        if longest > STACK_LONGEST:
            width *= STACK_LONGEST / longest
            height *= STACK_LONGEST / longest
        sizes.append((even(width), even(height)))
    return sizes[0], sizes[1]


def stack_size(a: VideoInfo, b: VideoInfo) -> tuple[int, int]:
    (aw, ah), (bw, bh) = balanced_dimensions(a, b)
    return max(aw, bw), ah + STACK_GAP + bh


def parse_size(width: str, height: str) -> tuple[int, int]:
    try:
        w, h = int(str(width).strip()), int(str(height).strip())
    except ValueError as exc:
        raise JobError("Use whole numbers for the custom width and height.") from exc
    if w < 2 or h < 2:
        raise JobError("The custom size must be at least 2 × 2 pixels.")
    if w > 8192 or h > 8192:
        raise JobError("The custom size can be at most 8192 pixels on a side.")
    return even(w), even(h)


def stitch_size(mode: str, a: VideoInfo, b: VideoInfo, custom_width: str = "", custom_height: str = "") -> tuple[int, int]:
    if mode == "a":
        return even(a.width), even(a.height)
    if mode == "b":
        return even(b.width), even(b.height)
    return parse_size(custom_width, custom_height)


def stack_duration(length: str, a: VideoInfo, b: VideoInfo) -> float:
    return a.duration if length == "a" else b.duration


# ---------------------------------------------------------------- commands


@dataclass(frozen=True)
class StackOptions:
    audio: str = "a"  # "a", "b", or "mix"
    length: str = "a"  # "a" or "b"


@dataclass(frozen=True)
class StitchOptions:
    resolution: str = "a"  # "a", "b", or "custom"
    width: str = "1920"
    height: str = "1080"


# How the video is compressed. "quality" is the default. "nvenc" uses an NVIDIA GPU: about 1.7 times as fast, with files
# the same size as "quality" and nearly the same quality. "fast" is x264's quicker preset, for PCs without one.
ENCODERS = {
    "quality": ["-c:v", "libx264", "-preset", "medium", "-crf", "20"],
    "fast": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"],
    "nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "26", "-b:v", "0", "-spatial-aq", "1", "-temporal-aq", "1"],
}
AUDIO_AND_CONTAINER = ["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]


def encode_args(encoder: str = "quality") -> list[str]:
    return [*ENCODERS[encoder], *AUDIO_AND_CONTAINER]


@lru_cache(maxsize=1)
def nvenc_available() -> bool:
    """True when the bundled FFmpeg can encode on an NVIDIA GPU here. Asked once per session."""
    command = [
        tool_path("ffmpeg.exe"), "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.1", "-frames:v", "1",
        "-c:v", "h264_nvenc", "-f", "null", "-",
    ]
    try:
        return subprocess.run(command, capture_output=True, timeout=20, **hidden()).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def encoders_for(speed: str) -> list[str]:
    """The encoders to try in order: a GPU encode that fails falls back to x264."""
    if speed != "fast":
        return ["quality"]
    return ["nvenc", "fast"] if nvenc_available() else ["fast"]


def stack_command(a_path: str, b_path: str, output: str, a: VideoInfo, b: VideoInfo, options: StackOptions, encoder: str = "quality") -> tuple[list[str], float]:
    """A above B, each scaled to a similar size, with a black band between. Returns the arguments and the output length."""
    (aw, ah), (bw, bh) = balanced_dimensions(a, b)
    width = max(aw, bw)
    duration = max(0.001, stack_duration(options.length, a, b))
    a_pad = max(0.0, duration - a.duration)
    b_pad = max(0.0, duration - b.duration)
    # tpad adds black after a shorter clip; trim cuts a longer one.
    parts = [
        f"[0:v]setpts=PTS-STARTPTS,scale={aw}:{ah}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{ah}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,tpad=stop_mode=add:stop_duration={a_pad:.6f},"
        f"trim=duration={duration:.6f}[va]",
        f"[1:v]setpts=PTS-STARTPTS,scale={bw}:{bh}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{bh}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,tpad=stop_mode=add:stop_duration={b_pad:.6f},"
        f"trim=duration={duration:.6f}[vb]",
        f"color=c=black:s={width}x{STACK_GAP}:d={duration:.6f}[gap]",
        "[va][gap][vb]vstack=inputs=3,format=yuv420p[v]",
    ]
    maps = ["-map", "[v]"]
    sources = [i for i, (wanted, info) in enumerate(((options.audio in ("a", "mix"), a), (options.audio in ("b", "mix"), b))) if wanted and info.has_audio]
    if len(sources) == 1:
        parts.append(f"[{sources[0]}:a:0]apad,atrim=duration={duration:.6f}[a]")
        maps += ["-map", "[a]"]
    elif len(sources) == 2:
        parts.append(f"[0:a:0][1:a:0]amix=inputs=2:duration=longest:dropout_transition=0,apad,atrim=duration={duration:.6f}[a]")
        maps += ["-map", "[a]"]
    args = [
        tool_path("ffmpeg.exe"), "-y", "-hide_banner", "-loglevel", "error", "-i", a_path, "-i", b_path,
        "-filter_complex", ";".join(parts), *maps, *encode_args(encoder), "-t", f"{duration:.6f}", output,
    ]
    return args, duration


def stitch_command(a_path: str, b_path: str, output: str, a: VideoInfo, b: VideoInfo, options: StitchOptions, encoder: str = "quality") -> tuple[list[str], float, tuple[int, int]]:
    """A, then B, both fitted into one frame size with black bars. Returns the arguments, length, and size."""
    width, height = stitch_size(options.resolution, a, b, options.width, options.height)
    durations = (max(0.001, a.duration), max(0.001, b.duration))
    parts = []
    for index, (info, duration) in enumerate(zip((a, b), durations)):
        parts.append(
            f"[{index}:v]setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={STITCH_FPS},"
            f"trim=duration={duration:.6f},setpts=PTS-STARTPTS[v{index}]"
        )
        if info.has_audio:
            parts.append(
                f"[{index}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"apad,atrim=duration={duration:.6f},asetpts=PTS-STARTPTS[a{index}]"
            )
        else:
            parts.append(f"anullsrc=r=48000:cl=stereo:d={duration:.6f}[a{index}]")
    parts.append("[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
    args = [
        tool_path("ffmpeg.exe"), "-y", "-hide_banner", "-loglevel", "error", "-i", a_path, "-i", b_path,
        "-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]", *encode_args(encoder), output,
    ]
    return args, sum(durations), (width, height)


def progress_fraction(line: str, total: float) -> float | None:
    """Read one line of FFmpeg's -progress output. out_time_ms is in microseconds too, despite its name."""
    key, sep, value = line.strip().partition("=")
    if not sep or key not in ("out_time_us", "out_time_ms") or total <= 0:
        return None
    try:
        return min(1.0, max(0.0, int(value) / 1_000_000 / total))
    except ValueError:
        return None


def describe_failure(details: str) -> str:
    """Why FFmpeg stopped, in plain words rather than its own."""
    text = details.lower()
    saving = "error opening output" in text
    if "no space left" in text:
        return "The disk is full."
    if "permission denied" in text:
        if saving:
            return "Windows didn’t allow saving there. The folder may be protected."
        return "Windows didn’t allow one of the videos to be read."
    if "no such file or directory" in text:
        return "The folder to save into no longer exists." if saving else "One of the videos was moved or deleted."
    if "invalid data found" in text and not saving:
        return "One of the videos is damaged or incomplete."
    return "The video tools stopped before it was finished."


def run(args: list[str], total: float, progress: Callable[[float], None], cancel: threading.Event, replace: bool = False) -> str:
    """Run FFmpeg, reporting progress from 0 to 1, and return where the video was saved.

    It is made in a temporary file in the same folder, which takes the name in `args` only once it is complete.
    A failed or canceled run deletes that file and leaves any older video alone. An older video of that name is
    replaced only with `replace`, and only if Windows allows it. Otherwise the new one gets a free name.
    """
    output = args[-1]
    partial = str(Path(output).with_name(f"VideoStacker-{uuid.uuid4().hex[:12]}.partial.mp4"))
    try:
        _encode([*args[:-1], partial], total, progress, cancel)
        return _keep(partial, output, replace)
    finally:
        _remove(partial)


def _encode(args: list[str], total: float, progress: Callable[[float], None], cancel: threading.Event) -> None:
    command = args[:-1] + ["-progress", "pipe:1", "-nostats", args[-1]]
    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace", bufsize=1, **hidden(),
        )
    except FileNotFoundError as exc:
        raise JobError("FFmpeg is missing. Reinstall Video Stacker.") from exc
    errors: list[str] = []
    reader = threading.Thread(target=lambda: errors.extend(process.stderr), daemon=True)
    reader.start()

    def watch() -> None:
        while process.poll() is None:
            if cancel.wait(0.2):
                process.kill()
                return

    threading.Thread(target=watch, daemon=True).start()
    try:
        for line in process.stdout:
            fraction = progress_fraction(line, total)
            if fraction is not None:
                progress(fraction)
        code = process.wait()
        reader.join(timeout=5)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    if cancel.is_set():
        raise Cancelled()
    if code != 0:
        details = "".join(errors).strip()
        logging.getLogger(__name__).warning("FFmpeg stopped with code %s: %s", code, details)
        raise JobError(describe_failure(details))


def _patiently(act: Callable[[], None]) -> None:
    """Try for a second: a virus scanner may briefly hold a new file."""
    for _ in range(10):
        try:
            return act()
        except PermissionError:
            time.sleep(0.1)
    act()


def _keep(partial: str, output: str, replace: bool) -> str:
    """Give the finished video its name, and return it."""
    if replace:
        try:
            _patiently(lambda: os.replace(partial, output))
            return output
        except PermissionError:
            pass  # The older video is open in another program, or read-only.
        except OSError as exc:
            raise JobError("The finished video couldn’t be saved there.") from exc
    while True:
        target = free_name(output)
        try:
            _patiently(lambda: os.rename(partial, target))  # Unlike os.replace, never over another file.
            return target
        except FileExistsError:
            continue
        except OSError as exc:
            raise JobError("The finished video couldn’t be saved there.") from exc


def _remove(path: str) -> None:
    try:
        _patiently(lambda: Path(path).unlink(missing_ok=True))
    except OSError:
        pass


def free_name(path: str) -> str:
    """`path` itself, or with the first number that is free, such as clip (2).mp4."""
    wanted = candidate = Path(path)
    number = 2
    while candidate.exists():
        candidate = wanted.with_name(f"{wanted.stem} ({number}){wanted.suffix}")
        number += 1
    return str(candidate)


def default_output(a_path: str, mode: str) -> str:
    """A free name beside Video A, such as clip_stacked.mp4 or clip_stacked (2).mp4."""
    source = Path(a_path)
    stem = f"{source.stem}_{'stacked' if mode == 'stack' else 'stitched'}"
    return free_name(str(source.with_name(f"{stem}.mp4")))
