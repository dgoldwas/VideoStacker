"""Remembered choices.

A portable copy keeps settings.json beside its EXE, so they travel with it. An installed copy
(Program Files is not writable) and a run from source use %APPDATA%\\VideoStacker instead.
Failing to read or write settings is never fatal.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from . import APP_NAME, theme
from .placement import Placement, from_json, from_qt_geometry, to_json
from .updates import app_folder, is_installed


def settings_path() -> Path:
    folder = None if is_installed() else app_folder()
    if folder is not None:
        return folder / "settings.json"
    appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    return appdata / APP_NAME / "settings.json"


CHOICES = {
    "mode": ("stack", "stitch"),
    "audio": ("a", "b", "mix"),
    "length": ("a", "b"),
    "resolution": ("a", "b", "custom"),
    "speed": ("quality", "fast"),
}


@dataclass
class Settings:
    theme_mode: str = theme.DEFAULT_MODE
    accent: str = theme.DEFAULT_ACCENT
    mode: str = "stack"
    audio: str = "a"
    length: str = "a"
    resolution: str = "a"
    speed: str = "quality"
    width: str = "1920"
    height: str = "1080"
    last_folder: str = ""


def parse(raw: object) -> Settings:
    result = Settings()
    if not isinstance(raw, dict):
        return result
    for item in fields(Settings):
        value = raw.get(item.name)
        if isinstance(value, str):
            setattr(result, item.name, value[:4096])
    result.theme_mode = theme.mode_name(result.theme_mode)
    result.accent = theme.accent_name(result.accent)
    for name, allowed in CHOICES.items():
        if getattr(result, name) not in allowed:
            setattr(result, name, allowed[0])
    for name, default in (("width", "1920"), ("height", "1080")):
        value = getattr(result, name)
        if not (value.isdecimal() and 2 <= int(value) <= 8192):
            setattr(result, name, default)
    return result


def _read(path: Path) -> dict[str, object]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _merge(path: Path, changes: dict[str, object]) -> None:
    """Write `changes` into the file, leaving everything else in it alone."""
    try:
        if path.exists():
            path.read_bytes()  # If it can't be read just now, don't replace it with less.
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=path.parent)
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump({**_read(path), **changes}, stream, indent=2)
        os.replace(temporary, path)
    except OSError:
        pass


def load(path: Path | None = None) -> Settings:
    return parse(_read(path or settings_path()))


def save(settings: Settings, path: Path | None = None) -> None:
    _merge(path or settings_path(), asdict(settings))


def load_placement(name: str) -> Placement | None:
    """Where the window called `name` was last, or None when unknown or damaged."""
    raw = _read(settings_path())
    windows = raw.get("windows")
    saved = from_json(windows.get(name)) if isinstance(windows, dict) else None
    if saved is None and name == "main":
        return from_qt_geometry(raw.get("geometry"))
    return saved


def save_placement(name: str, placement: Placement) -> None:
    """Remember one window's place."""
    path = settings_path()
    windows = _read(path).get("windows")
    _merge(path, {"windows": {**(windows if isinstance(windows, dict) else {}), name: to_json(placement)}})
