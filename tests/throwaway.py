"""A throwaway profile for tests and screenshots, so they can never reach the real settings.

Import this before any part of the app, call `use`, and call `check` again before opening a window.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# From the home folder, because APPDATA and TEMP are redirected for the whole run.
REAL_ROAMING = Path.home() / "AppData" / "Roaming"
REAL_UPDATE_FOLDER = Path.home() / "AppData" / "Local" / "Temp" / "VideoStacker-Update"
_folder: Path | None = None


def use(folder: Path) -> None:
    """Point settings, caches, and temporary files at `folder`, then confirm it."""
    global _folder
    _folder = folder.resolve()
    for name in ("Roaming", "Local", "Temp"):
        (_folder / name).mkdir(parents=True, exist_ok=True)
    os.environ["APPDATA"] = str(_folder / "Roaming")
    os.environ["LOCALAPPDATA"] = str(_folder / "Local")
    os.environ["TEMP"] = os.environ["TMP"] = str(_folder / "Temp")
    tempfile.tempdir = None  # Forget the real one, in case it was already looked up.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    check()


def check() -> None:
    """Stop at once if the app would read or write anything outside the throwaway profile."""
    from vs import settings, updates

    if _folder is None:
        raise SystemExit("No throwaway profile is set.")
    if _folder == REAL_ROAMING.resolve() or REAL_ROAMING.resolve() in _folder.parents:
        raise SystemExit(f"{_folder} is inside the real profile.")
    if updates.app_folder() is not None:
        raise SystemExit("This is a packaged copy, which keeps its own settings.")
    for path in (settings.settings_path(), updates.work_folder(), Path(tempfile.gettempdir())):
        resolved = path.resolve()
        if _folder not in resolved.parents:
            raise SystemExit(f"{resolved} is outside the throwaway profile.")
