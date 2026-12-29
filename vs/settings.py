"""Remembered choices.

A portable copy keeps settings.json beside its EXE, so they travel with it. An installed copy
(Program Files is not writable) and a run from source use %APPDATA%\\VideoStacker instead.
Failing to read or write settings is never fatal.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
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
    _read_failed = False  # Session only. Never save defaults over an unreadable file.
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


_writer = threading.Lock()


def _retry(action, waits=(0.02,) * 9):
    for wait in (*waits, None):
        try:
            return action()
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def _read_raw(path: Path) -> dict[str, object]:
    # Let a refused read reach the caller. A save must never merge into defaults.
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _read(path: Path) -> dict[str, object]:
    try:
        return _retry(lambda: _read_raw(path))
    except OSError:
        return {}


def _merge(path: Path, changes: dict[str, object]) -> None:
    """Read once per attempt, keeping both other windows and other settings."""
    def write() -> None:
        raw = _read_raw(path)
        windows = raw.get("windows")
        raw.update(changes)
        if isinstance(windows, dict) and isinstance(changes.get("windows"), dict):
            raw["windows"] = {**windows, **changes["windows"]}
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=path.parent)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(raw, stream, indent=2)
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    try:
        with _writer:
            _retry(write)
    except OSError:
        pass


def load(path: Path | None = None) -> Settings:
    try:
        return parse(_retry(lambda: _read_raw(path or settings_path()), waits=(0.1,) * 20))
    except OSError:
        fallback = Settings()
        fallback._read_failed = True
        return fallback


def save(settings: Settings, path: Path | None = None) -> None:
    if not settings._read_failed:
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
    _merge(settings_path(), {"windows": {name: to_json(placement)}})
