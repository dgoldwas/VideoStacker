$ErrorActionPreference = 'Stop'
$python = 'C:\Users\dsg\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$ffmpeg = (Get-Command ffmpeg).Source
$ffprobe = (Get-Command ffprobe).Source

& $python -m pip install --disable-pip-version-check -r requirements-build.txt
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --name VideoStacker --icon assets\video-stacker-icon.ico --add-binary "$ffmpeg;." --add-binary "$ffprobe;." app.py
Remove-Item -LiteralPath dist\ffmpeg.exe,dist\ffprobe.exe -Force -ErrorAction SilentlyContinue
Write-Output "Built dist\VideoStacker.exe as a portable one-file application."
