# Video Stacker

Version: **v2026.09.04**

Video Stacker is a simple Windows desktop application for compositing or stitching two videos. It can place Video A above Video B, or play Video A followed immediately by Video B.

## Features

- Drag and drop videos onto either preview panel.
- Thumbnail previews for both selected videos.
- Remove or swap the selected videos.
- Automatic aspect-ratio-aware balancing and scaling.
- Stitch Video A followed by Video B as one sequential video.
- For stitched output, choose Video A's resolution, Video B's resolution, or a custom resolution.
- Stitched clips are scaled proportionally and padded with black to preserve their original aspect ratios.
- Live merge progress bar with FFmpeg-based percentage updates.
- FFmpeg runs without flashing a Command Prompt window.
- Custom multi-size Windows application icon.
- Choose whether the final length follows Video A or Video B.
- If the other video is shorter, its panel is black for the remaining time; if it is longer, it is trimmed.
- Select audio from Video A, Video B, or a composite mix of both.
- MP4 output using H.264 video and AAC audio.
- Portable standalone Windows executable with FFmpeg and FFprobe embedded inside it.

## Download

Run [VideoStacker.exe](dist/VideoStacker.exe). No Python, FFmpeg, or separate supporting files are required.

## Run from source

```powershell
python app.py
```

Running from source requires FFmpeg and FFprobe to be available on `PATH`, plus the packages in `requirements-build.txt`.

## Build the portable executable

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

The build creates `dist\VideoStacker.exe` as a one-file PyInstaller application. The executable embeds FFmpeg and FFprobe, so only the EXE needs to be distributed.

## Versioning

Versions use `vYYYY.MM.DD.N`, where `N` increments for each release or meaningful change made on that date. For example, `v2026.08.02.1` is the first release on August 2, 2026.

## License

This project is currently distributed without a separate license declaration.
