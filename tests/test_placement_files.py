from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect

from vs import settings
from vs.placement import Placement

if sys.platform != "win32":
    pytest.skip("Windows sharing modes", allow_module_level=True)

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel32.CreateFileW.restype = ctypes.c_void_p
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


class Hold:
    """Opens a file the way a virus scanner does, and lets go after a while or at the end of the block."""

    def __init__(self, path: Path, share: int, seconds: float | None = None):
        self.handle = _kernel32.CreateFileW(str(path), 0x80000000, share, None, 3, 0, None)
        assert self.handle != ctypes.c_void_p(-1).value
        self.timer = threading.Timer(seconds, self.release) if seconds else None

    def release(self) -> None:
        handle, self.handle = self.handle, None
        if handle:
            _kernel32.CloseHandle(handle)

    def __enter__(self) -> Hold:
        if self.timer:
            self.timer.start()
        return self

    def __exit__(self, *_args: object) -> None:
        if self.timer:
            self.timer.join()
        self.release()


@pytest.mark.parametrize("share", [0, 1])
def test_save_during_short_hold(tmp_path, monkeypatch, share):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "settings_path", lambda: path)
    path.write_text('{"other": 42}')
    place = Placement(QRect(30, 40, 900, 700), offset=QPoint(30, 40))
    settings.save_placement("main", place)
    with Hold(path, share, 0.06):
        settings.save_placement("help", place)
    assert settings.load_placement("help") == settings.load_placement("main") == place
    assert settings._read(path)["other"] == 42
    before = path.read_bytes()
    with Hold(path, 0):
        settings.save_placement("blocked", place)
    assert path.read_bytes() == before


def test_restore_during_short_hold(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "settings_path", lambda: path)
    place = Placement(QRect(30, 40, 900, 700), offset=QPoint(30, 40))
    settings.save_placement("main", place)
    with Hold(path, 0, 0.06):
        assert settings.load_placement("main") == place


def test_hold_only_during_first_read(tmp_path, monkeypatch):
    """The lock is gone by the time the file can be replaced."""
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "settings_path", lambda: path)
    place = Placement(QRect(30, 40, 900, 700), offset=QPoint(30, 40))
    settings.save_placement("main", place)
    original = Path.read_text

    def read_once(target, *args, **kwargs):
        monkeypatch.setattr(Path, "read_text", original)
        with Hold(path, 0):
            return original(target, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_once)
    settings.save_placement("help", place)
    assert settings.load_placement("main") == place
    assert settings.load_placement("help") == place


def test_failed_startup_read_cannot_replace_settings(tmp_path):
    path = tmp_path / "settings.json"
    settings.save(settings.Settings(mode="stitch"), path)
    with Hold(path, 0):
        fallback = settings.load(path)
    settings.save(fallback, path)
    assert settings.load(path).mode == "stitch"
