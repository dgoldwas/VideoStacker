"""Video Stacker - stack two videos, or play one after the other, as a single MP4.

Run with: python videostacker.py
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from vs import APP_NAME, APP_VERSION, DISPLAY_NAME, theme
from vs.glass import FocusRing
from vs.window import MainWindow, asset_path


def create_application(argv: list[str]) -> QApplication:
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(DISPLAY_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")
    app.setFont(theme.ui_font(10))
    FocusRing(app)
    app.setWindowIcon(QIcon(str(asset_path("VideoStacker.ico"))))
    return app


def self_check() -> int:
    """`VideoStacker.exe --check`: confirm the bundled FFmpeg runs. Writes %TEMP%/videostacker-check.txt."""
    from vs import core

    problems = []
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        path = core.tool_path(name)
        if getattr(sys, "frozen", False) and not Path(path).is_file():
            problems.append(f"{name} is not bundled")
            continue
        try:
            result = subprocess.run([path, "-version"], capture_output=True, timeout=30, **core.hidden())
            if result.returncode != 0:
                problems.append(f"{name} exited with {result.returncode}")
        except OSError as error:
            problems.append(f"{name}: {error}")
    report = "; ".join(problems) or "ok"
    Path(os.environ.get("TEMP", "."), "videostacker-check.txt").write_text(report, encoding="utf-8")
    return 0 if not problems else 1


def main() -> int:
    if "--check" in sys.argv:
        return self_check()
    if sys.platform == "win32":
        # Group the window under the app's own taskbar icon when run from source.
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WarmButter.VideoStacker")
        except (AttributeError, OSError):
            pass
    app = create_application(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
