# Video Stacker v2026.12.29.2

Video Stacker is a Windows app that combines two videos into one MP4. **Stack** puts Video A above Video B, both playing at once. **Stitch** plays Video A, then Video B.

![Video Stacker stacking a wide shot above a vertical clip](docs/screenshots/stack.png)

## Download

Get one from [Releases](https://github.com/dgoldwas/VideoStacker/releases). Both are the same app, for 64-bit Windows 10 or later, with FFmpeg built in.

| | `VideoStacker-<version>-Setup.exe` | `VideoStacker-<version>-portable.zip` |
| --- | --- | --- |
| **Best for** | Everyday use on your own PC | Running without installing |
| **To run** | Run setup, then open Video Stacker from the Start menu | Unzip it, then open `VideoStacker.exe` inside the folder |
| **Installs to** | `C:\Program Files\WarmButter\VideoStacker` | Nowhere |
| **Updates** | Installs new versions itself | Download the new version |
| **Settings** | `%APPDATA%\VideoStacker\settings.json` | `settings.json` beside the EXE |
| **FFmpeg** | Shared with other Warm Butter apps in `C:\Program Files\WarmButter\_Common` | Inside the folder |

To remove the installed copy, uninstall it from Settings > Apps. To remove a portable copy, delete its folder.

### Updates

**Help → Check for Updates** asks GitHub for the latest release and answers in a window: up to date, a new version, or why the check failed. It also checks quietly at startup and every six hours; when one is out, the menu item changes to **Update to …** and a link appears in the status bar. Both open the same window. An installed copy downloads the new Setup.exe while you keep working and checks it against GitHub's SHA-256. It then asks before closing, installs after a Windows permission prompt, and opens again. If you choose Later, **Help → Install update** installs it when you are ready. A portable copy opens the release page.

Because the app is not code-signed, Windows may warn about an unrecognized app the first time. Choose More info, then Run anyway.

## Help

Press F1 in the app for a searchable guide that works offline, or read [the same guide here](docs/HELP.md). To report a problem, choose **Help → Report a problem**.

## Highlights

- Drop videos anywhere on the window, onto a card, or click a card to browse. Dropping two at once fills both.
- Each card shows a preview frame, the size, length, frame rate, and whether there is audio.
- A live drawing of the finished video shows the layout and its final size and length before you start.
- **Stack**: both videos are scaled to a similar size, centered, and separated by a black band. Choose whose audio to keep (A, B, or a mix of both) and whose length the result takes. A shorter video ends in black; a longer one is cut.
- **Stitch**: choose Video A's frame size, Video B's, or a custom one. Each clip keeps its shape, with black bars where it doesn't fill the frame. Clips without audio get silence.
- Swap A and B with one click. The save name follows Video A, such as `interview_stacked.mp4`, and gets a number if that is taken. If you choose a name that already exists, Video Stacker asks before replacing it.
- Live progress, cancel at any time, and a canceled or failed run leaves no partial file and any older video as it was. Play the result or show it in its folder when it's done.
- H.264 video and AAC audio in an MP4 that starts playing before it has fully downloaded.
- **Encoding → Faster** uses an NVIDIA graphics card when there is one: about 1.7 times as fast as **Best quality**, with files the same size. Without one it uses x264's quicker preset, and if the graphics card fails the video is made with x264 instead.
- The Warm Butter look shared with FrameGrabber, VideoTrimmer, and QuickResize: glass panels over a backdrop tinted by your videos, and the top bar shared with Spreadshot and WBTunes. **Edit → Preferences**, or the gear at the top right, sets the theme (System, Light, or Dark) and the accent (Butter, Graphite, Sky, Mint, Rose, Violet, or Coral), previewed at once and kept when you choose OK.
- Windows reopen where you left them, on the same monitor, or where you can reach them if that monitor is gone.

![Stitching, in Video A’s frame](docs/screenshots/stitch.png)

![The light theme](docs/screenshots/light.png)

The screenshots use frames from [*Tears of Steel*](https://mango.blender.org/), (CC) Blender Foundation | mango.blender.org, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The vertical clip is cropped.

## Keyboard

| Keys | Action |
| --- | --- |
| Ctrl+1 / Ctrl+2 | Open Video A / Video B |
| Ctrl+E | Swap A and B |
| Ctrl+S | Choose where to save |
| Ctrl+Enter | Create the video, or cancel |
| Esc | Cancel |
| Ctrl+, | Preferences |
| F1 | Help |

## Run from source

Install Python 3.10+ and FFmpeg (with `ffmpeg` and `ffprobe` on `PATH`), then:

```powershell
py -m pip install -r requirements.txt
py videostacker.py
```

## Tests and build

```powershell
py -m pip install -r requirements-dev.txt
py -m pytest tests
./build.ps1             # dist\VideoStacker folder and the portable zip
./build-installer.ps1   # also dist\VideoStacker-<version>-Setup.exe
```

See [PROJECT.md](PROJECT.md) for how the app is put together and the release checklist.

## Versioning

Versions use `YYYY.MM.DD.N`: `2026.12.02.1` is the first release on December 2, 2026.

## License

Video Stacker ships FFmpeg, a GPL build, and Qt for Python under the LGPL. See [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).
