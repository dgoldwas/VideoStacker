# Changelog

## v2026.12.29.2 — 2026-12-29

- Video Stacker no longer forgets your settings or where its windows were when another program, such as a virus scanner or a backup, briefly holds its settings file. It waits a moment and tries again.
- If the file still can't be read when Video Stacker starts, it uses the standard settings, tells you, and leaves the file alone. Your own settings are back the next time it can be read.

## v2026.12.29.1 — 2026-12-29

- **Help → Video Stacker Help** (F1) opens a searchable guide that works offline, with questions and answers and what to do when something goes wrong. F1 used to open the keyboard shortcuts, which are still in the Help menu.
- The Help menu can also report a problem, show what's new, and open Video Stacker's GitHub page and the Warm Butter Design website.
- About shows the copyright and both web addresses.
- Creating a video now asks before it replaces an existing file, also when you chose the name yourself earlier. If the save window has just asked, you are not asked again.
- An older video you are replacing stays as it was until the new one is completely finished. Canceling, closing Video Stacker, or a failure no longer loses it. If it is open in another program, the new video is saved beside it with a number added.

## v2026.12.28.3 — 2026-12-28

- Checking for updates now answers in a window that is the same in every Warm Butter app: up to date, a new version with its release notes, or why the check failed. A slow check and a download can be watched and canceled there. Automatic checks stay quiet.
- A downloaded update no longer closes Video Stacker by itself. It asks first, and Later keeps it under Help → Install update.

## v2026.12.28.2 — 2026-12-28

- The top bar now matches Spreadshot and WBTunes: the icon, the app's name, and the names of the open videos are in one row with a gear for Preferences, and the menus are in a row below. The mode, size, and length that used to be in the title are still in the Output panel.
- Right-clicking the top bar opens the window's system menu.
- Menus reached with the keyboard have an accent ring.
- The Start menu shortcut is now in the WarmButter folder, with the other Warm Butter apps. Updating moves it there. Uninstalling removes that folder once it is empty.

## v2026.12.28.1 — 2026-12-28

- Settings is now Preferences, with a tab down the side and Cancel and OK. The theme and accent still preview at once, but nothing is kept until you choose OK. If an update is ready to install while Preferences has unsaved changes, Video Stacker asks about them first.
- Preferences remembers its place and size, as the main window does. Both are saved shortly after each move, not only on closing, and reopen on the same monitor. If that monitor is gone, or the place is off screen, the window moves to where it can be reached. A window closed while maximized no longer comes back a little smaller each time it is restored.
- Buttons, fields, tooltips, and dialogs match WBTunes. Buttons reached with the keyboard have an accent ring.
- News about updates appears as notifications at the bottom right of the video cards. Warnings stay until dismissed.
- Dialog buttons say what they do, such as Stop and close, and a wrong custom size is explained under its fields.
- Closing Video Stacker while a video is being made no longer leaves a partial file behind.
- When a video can't be made, the reason is in plain words instead of FFmpeg's own.

## v2026.12.02.2 — 2026-12-02

- The installed copy uses FFmpeg from `C:\Program Files\WarmButter\_Common\FFmpeg`, shared with the other Warm Butter apps that use the same build, instead of keeping its own 184 MB copy. Windows counts the apps using it, and the last one uninstalled removes it. The portable zip still carries its own FFmpeg.

## v2026.12.02.1 — 2026-12-02

- Rebuilt in Qt with the Warm Butter glass look shared with FrameGrabber, VideoTrimmer, and QuickResize: glass panels over a backdrop tinted by the chosen videos, a title bar merged with the File, Edit, and Help menus, and light, dark, and system themes with seven accents.
- New app icon in the Warm Butter style.
- Installs into `C:\Program Files\WarmButter\VideoStacker` with a Setup.exe, and updates itself from GitHub releases (Help → Check for updates). A portable zip is also available.
- Each video card shows a preview frame, size, length, frame rate, and audio; a live drawing shows the finished layout, size, and length.
- Drop two videos at once to fill both cards. Swap, remove, and clear from the cards, the Edit menu, or the keyboard.
- Cancel a running video; a canceled or failed run leaves no partial file. Play the result or show it in its folder when done.
- Save names follow Video A and never replace an earlier result. Choices and the window size are remembered.
- Rotated phone videos are sized by how they display, and outputs start playing before fully downloaded.
- Ships the same pinned FFmpeg build as VideoTrimmer.
- Encoding → Faster renders on an NVIDIA GPU (NVENC) when available, about 1.7× as fast with files the same size, falling back to x264 automatically. Best quality (x264) stays the default.
- Sharper preview frames on high-DPI displays. On a short window the output options scroll while Create video stays in view.

## v2026.09.04 — 2026-09-04

- Added a live merge progress bar driven by FFmpeg rendering timestamps.
- Prevented FFmpeg and FFprobe helper windows from appearing during video processing.
- Added a custom multi-size Windows application icon.

## v2026.08.05.1 — 2026-08-05

- Added sequential stitching mode for playing Video A and then Video B.
- Added Video A, Video B, and custom output-resolution choices for stitched videos.
- Added aspect-ratio-preserving scale and black padding for mismatched source resolutions.

## v2026.08.02.1 — 2026-08-02

- Initial documented release.
- Added drag-and-drop video loading and thumbnail previews.
- Added remove and swap controls for Video A and Video B.
- Added duration indicators and source-locked output duration selection.
- Added audio selection for Video A, Video B, or a composite mix.
- Added automatic balanced scaling, black padding, synchronization, and portable one-file EXE packaging.
