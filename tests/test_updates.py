from __future__ import annotations

import json

import pytest

from vs import updates


def release(tag: str = "v2026.12.01.1", assets: list[dict] | None = None, **extra) -> str:
    if assets is None:
        assets = [
            {"name": "VideoStacker.exe", "browser_download_url": "https://x/exe", "size": 1},
            {
                "name": f"VideoStacker-{tag[1:]}-Setup.exe",
                "browser_download_url": "https://x/setup",
                "size": 42,
                "digest": "sha256:ABCD",
            },
        ]
    return json.dumps({"tag_name": tag, "name": f"VideoStacker {tag}", "html_url": "https://x/r", "assets": assets, **extra})


@pytest.mark.parametrize(
    ("candidate", "current", "newer"),
    [
        ("2026.11.09.10", "2026.11.09.9", True),
        ("2026.11.09.1", "2026.11.03.2", True),
        ("2026.11.03.2", "2026.11.03.2", False),
        ("2026.11.03.1", "2026.11.03.2", False),
        ("v2026.11.09.1", "2026.11.03.2", True),
        ("2026.11.09.1", "dev", True),
        ("latest", "2026.11.03.2", False),
    ],
)
def test_versions_compare_numerically(candidate, current, newer):
    assert updates.is_newer(candidate, current) is newer


def test_finds_the_setup_asset_of_a_newer_release():
    found = updates.parse_latest_release(release(), "2026.11.09.1")
    assert found == updates.AvailableUpdate(
        version="2026.12.01.1",
        title="VideoStacker v2026.12.01.1",
        release_url="https://x/r",
        asset_name="VideoStacker-2026.12.01.1-Setup.exe",
        download_url="https://x/setup",
        size=42,
        sha256="abcd",
    )


def test_nothing_to_do_when_current_or_prerelease():
    assert updates.parse_latest_release(release(), "2026.12.01.1") is None
    assert updates.parse_latest_release(release(prerelease=True), "2026.11.09.1") is None
    assert updates.parse_latest_release(release(draft=True), "2026.11.09.1") is None


def test_newer_release_without_installer_is_an_error():
    with pytest.raises(updates.UpdateError, match="no installer"):
        updates.parse_latest_release(release(assets=[]), "2026.11.09.1")


def test_older_release_without_installer_is_ignored():
    # Releases before the installer existed shipped only the EXE and the zip.
    assert updates.parse_latest_release(release("v2026.11.03.2", assets=[]), "2026.11.09.1") is None


def test_unreadable_response_is_an_error():
    with pytest.raises(updates.UpdateError):
        updates.parse_latest_release("<html>", "2026.11.09.1")


def test_only_a_copy_with_an_uninstaller_counts_as_installed(monkeypatch, tmp_path):
    import sys

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "VideoStacker.exe"))
    assert not updates.is_installed()
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert updates.is_installed()


def test_last_result_is_read_once(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, "work_folder", lambda: tmp_path)
    assert updates.take_last_result() is None
    (tmp_path / "last-result.txt").write_text("installed 2026.12.01.1\n", encoding="utf-8-sig")
    assert updates.take_last_result() == "installed 2026.12.01.1"
    assert updates.take_last_result() is None


def test_helper_is_not_started_detached(monkeypatch, tmp_path):
    import subprocess

    # PowerShell started without a console exits at once, so the update would never install.
    seen = {}
    monkeypatch.setattr(updates, "work_folder", lambda: tmp_path)
    monkeypatch.setattr(subprocess, "Popen", lambda args, **kwargs: seen.update(kwargs))
    updates.launch_installer_after_exit(tmp_path / "Setup.exe", "2026.12.01.1")
    assert not seen["creationflags"] & subprocess.DETACHED_PROCESS
    assert seen["creationflags"] & subprocess.CREATE_NO_WINDOW


def test_installs_into_warm_butter_program_files(monkeypatch):
    monkeypatch.setenv("ProgramW6432", r"C:\Program Files")
    assert str(updates.installed_exe()) == r"C:\Program Files\WarmButter\VideoStacker\VideoStacker.exe"
    assert updates.REPOSITORY == "dgoldwas/VideoStacker"


def test_the_tkinter_release_without_installer_is_ignored():
    # v2026.09.04 shipped only a portable EXE.
    assert updates.parse_latest_release(release("v2026.09.04", assets=[]), "2026.12.02.1") is None


def test_update_problems_are_told_in_plain_words():
    raw = PermissionError(13, "Access is denied", "C:/x")
    assert updates.describe(raw) == "Windows didn't allow it."
    assert "WinError" not in updates.describe(OSError(22, "[WinError 87] The parameter is incorrect"))
    assert updates.describe_failure("failed: setup did not run") == "Setup didn't start."
    assert updates.describe_failure("failed: setup exited with code 5") == "Setup was canceled."
    assert "permission" in updates.describe_failure("failed: This command cannot be run due to the error: The operation was canceled by the user.")
