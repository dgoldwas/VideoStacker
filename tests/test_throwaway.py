"""The guard that keeps tests off the real settings. Opens no window."""

from __future__ import annotations

import pytest

from tests import throwaway
from vs import settings, updates


def test_tests_run_in_a_throwaway_profile():
    throwaway.check()
    assert throwaway.REAL_ROAMING not in settings.settings_path().parents
    assert updates.work_folder() != throwaway.REAL_UPDATE_FOLDER


def test_the_guard_refuses_the_real_settings(monkeypatch):
    monkeypatch.setenv("APPDATA", str(throwaway.REAL_ROAMING))
    with pytest.raises(SystemExit, match="outside the throwaway profile"):
        throwaway.check()


def test_the_guard_refuses_the_real_update_folder(monkeypatch):
    monkeypatch.setattr(updates, "work_folder", lambda: throwaway.REAL_UPDATE_FOLDER)
    with pytest.raises(SystemExit, match="outside the throwaway profile"):
        throwaway.check()


def test_the_guard_refuses_a_profile_inside_the_real_one(monkeypatch):
    monkeypatch.setattr(throwaway, "_folder", throwaway.REAL_ROAMING / "VideoStacker")
    with pytest.raises(SystemExit, match="inside the real profile"):
        throwaway.check()


def test_the_guard_refuses_a_packaged_copy(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, "app_folder", lambda: tmp_path)
    with pytest.raises(SystemExit, match="packaged copy"):
        throwaway.check()
