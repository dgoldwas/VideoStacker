# Video Stacker Project Notes

## Purpose

Video Stacker combines two videos into one MP4: stacked (A above B, playing together) or stitched (A, then B). It is a Python and Qt (PySide6) app with the same look, settings, updater, and installer as QuickResize, and the same glass styling as FrameGrabber and VideoTrimmer.

## Architecture

- `videostacker.py` is the entry point. `VideoStacker.exe --check` confirms the bundled FFmpeg runs, writes `%TEMP%\videostacker-check.txt`, and exits; `build.ps1` runs it on every build.
- `vs/core.py` probes videos, makes preview frames, builds the FFmpeg commands, and runs them with progress and cancel. It has no UI dependency. A video is made in `VideoStacker-<random>.partial.mp4` beside its destination and renamed when complete, so a failed or canceled run deletes only that file. `core.run` replaces an existing file only when told to; `MainWindow.start` asks first.
- `vs/window.py` is the main window: the two video cards, the output panel with its layout drawing, the menus and the status bar. Probing and FFmpeg runs happen on worker threads that report back through Qt signals.
- `vs/topbar.py` is the two-row top bar shared with Spreadshot and WBTunes: icon, name chip, open videos, gear and window buttons above the menus. Its stylesheet is `_TOP_BAR` in `vs/theme.py`. It knows nothing about videos, so other Qt apps can copy it with `vs/frame.py`.
- `vs/frame.py` merges the Windows title bar into the window's own top bar. The window is frameless to Qt but keeps its native frame styles, so resizing, snapping, the shadow and animations stay Windows' own. It answers `WM_NCCALCSIZE` and `WM_NCHITTEST`, and reports the maximize button as `HTMAXBUTTON` so Windows 11 shows snap layouts there. All of the title row except its buttons drags the window; the menu row does not. It also opens the system menu on a right-click, which Windows does only over its own caption.
- `vs/theme.py` holds the shared Warm Butter colors and accents, the glass tokens, the Qt stylesheet, and the icons. The backdrop takes a few pixels of color from each video's preview, muted, at 22% (dark) or 16% (light).
- `vs/glass.py` holds the WBTunes-style parts a stylesheet can't draw: message dialogs (`ask`, `GlassDialog`), notifications (`ToastStack`), side tabs, and the keyboard focus ring. The controls' stylesheet is `_CONTROLS` in `vs/theme.py`. QuickResize has the same parts. Use `ask` rather than `QMessageBox`, and `MainWindow.notify` for news that isn't about the video being made; the status bar covers that.
- `vs/help_window.py` is the Help window (F1) and the Help menu's web pages. Its text is `docs/HELP.md`, which the build puts inside the app: `#` headings are groups and `##` headings are topics. Keep that file for users, and update it with every change they can see. It draws only the Markdown named at the top of the module, one line per list item.
- `vs/preferences.py` is the Preferences window. It previews the look and holds the choices; `MainWindow._keep_look` saves them on OK.
- `vs/placement.py` remembers where each window was, under `windows` in `settings.json`. The main window draws its own title bar, so Qt's `normalGeometry()` is wrong while it is maximized; the last normal place is tracked instead.
- `vs/settings.py` reads and writes `settings.json`: beside a portable EXE, or `%APPDATA%\VideoStacker` for an installed copy or from source. Another program may briefly hold the file, so reads and writes are retried. A read that is still refused must never lead to a save: after a failed startup read nothing is saved that session, and a window whose place couldn't be read doesn't save one. A copy counts as installed when Inno Setup's `unins000.exe` sits beside the EXE.
- `vs/updates.py` asks GitHub for the latest release of `dgoldwas/VideoStacker`, downloads and verifies its `-Setup.exe`, and starts a hidden PowerShell helper that waits for the app to exit, runs setup through UAC, and reopens the app. `vs/update_ui.py` drives Help → Check for Updates and the status-bar link, and answers in the update window (`vs/update_window.py`), which looks and works the same in every Warm Butter app. Automatic checks never open it. Releases without a Setup.exe that are older than the running version are ignored.
- `installer/VideoStacker.iss` installs the folder build into `C:\Program Files\WarmButter\VideoStacker`. Never change its `AppId`.

## FFmpeg

The build ships the pinned GPL shared FFmpeg build that VideoTrimmer uses (BtbN `autobuild-2026-10-27-18-38`, checked by SHA-256), in `_internal\tools`. `build.ps1` downloads it once from [our copy](https://github.com/dgoldwas/ffmpeg-builds/releases/tag/ffmpeg-n9.0.2-36-g6882969ce9-win64-gpl-shared-9.0) into `.cache`, then runs the tests against it. GPL is required for libx264.

Installed Warm Butter apps share one copy of each FFmpeg build in `C:\Program Files\WarmButter\_Common\FFmpeg\<build>`. The installer leaves `_internal\tools` out of the app folder and installs `build\tools` there instead, with Inno Setup's `sharedfile` flag, so Windows counts the apps using each file and the last uninstall removes it. `core.tool_path` looks in that folder first, then in the app's own `tools` (the portable zip), then on `PATH`. The build id is `SHARED_FFMPEG_BUILD` in `vs/core.py` and `FfmpegBuild` in the installer script; `build-installer.ps1` refuses to build when they differ. `FFmpeg-BUILD.txt` must stay byte-identical across apps. A new FFmpeg build gets a new folder, so apps can move to it one at a time. Inno Setup adds one to the shared count on every install, so each app writes a mark under HKLM\SOFTWARE\WarmButter\SharedFiles\FFmpeg\<build> and installs the shared files only when its mark is missing (or the files are). Reinstalls and updates append to the same uninstall log, which keeps the first count, so each app counts exactly once.

## Encoding

`core.ENCODERS` holds the three encoder settings. Best quality is x264 `medium` at CRF 20. Faster tries NVENC (`p5`, `hq`, VBR at CQ 26, spatial and temporal AQ) when `core.nvenc_available()` finds an NVIDIA GPU, then x264 `veryfast`. The NVENC settings were chosen to give files the same size as Best quality: on a 30 s pair of 1080p test clips, x264 `medium` took 11.7 s (57 MB) and NVENC 6.8 s (59 MB, SSIM 0.993 against the x264 output). If the NVENC run fails, the window reruns it with x264.

## Tests

`tests/conftest.py` points settings and temporary files at a throwaway folder and blocks the network, and `tests/throwaway.py` stops the run if anything would still reach the real ones. Any script that opens the app's windows should call `throwaway.use(folder)` before importing `vs`.

## Version policy

`YYYY.MM.DD.counter`. Keep `VERSION`, `APP_VERSION` in `vs/__init__.py`, the changelog, the README title, and the release tag in step. `build.ps1` refuses to build when `VERSION` and `vs/__init__.py` disagree.

## Release checklist

- Update `VERSION`, `APP_VERSION`, `CHANGELOG.md`, and the README title.
- Run `./build-installer.ps1 -Install` to build, test, and install the Setup.exe, then confirm the installed copy opens and makes a video.
- Commit, push `main`, then run `./build-installer.ps1 -Release`. It creates release `v<version>` at the built commit with the Setup.exe, the portable zip, and `THIRD-PARTY-NOTICES.txt`. Installed copies only see releases that include the Setup.exe.
