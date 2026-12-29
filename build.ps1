# Builds the portable folder in a private .venv, leaving global Python alone:
#   dist\VideoStacker\                           the app, with FFmpeg inside
#   dist\VideoStacker-<version>-portable.zip     the same folder, zipped
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Invoke-Checked {
    # Exit codes decide failure. PyInstaller logs normal progress to stderr.
    $ErrorActionPreference = "Continue"
    & $args[0] $args[1..($args.Count - 1)]
    if ($LASTEXITCODE -ne 0) { throw "Failed: $args" }
}

$version = (Get-Content VERSION -Raw).Trim()
if ($version -notmatch '^\d{4}\.\d{2}\.\d{2}\.\d+$') { throw "Unexpected version '$version'." }
$appVersion = (Select-String -Path vs\__init__.py -Pattern 'APP_VERSION = "([^"]+)"').Matches[0].Groups[1].Value
if ($appVersion -ne $version) { throw "VERSION says $version but vs\__init__.py says $appVersion." }

if (-not (Test-Path .venv\Scripts\python.exe)) { Invoke-Checked py -m venv .venv }
$python = ".venv\Scripts\python.exe"
Invoke-Checked $python -m pip install --quiet --disable-pip-version-check -r requirements-dev.txt

# Pinned GPL shared FFmpeg build, the same one VideoTrimmer ships. libx264 needs a GPL build.
$ffmpegRelease = 'autobuild-2026-10-27-18-38'
$ffmpegName = 'ffmpeg-n9.0.2-36-g6882969ce9-win64-gpl-shared-9.0'
$ffmpegSha256 = 'dbfef481021a393424c9bd4e588c8d568f0ebba780c01c63dfcb87c87be901c7'
$cache = Join-Path $PSScriptRoot ".cache\ffmpeg-$ffmpegRelease"
$archive = Join-Path $cache "$ffmpegName.zip"
New-Item -ItemType Directory -Path $cache -Force | Out-Null
if (!(Test-Path -LiteralPath $archive)) {
    Invoke-WebRequest -Uri "https://github.com/dgoldwas/ffmpeg-builds/releases/download/$ffmpegName/$ffmpegName.zip" -OutFile $archive
}
$actual = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $ffmpegSha256) { throw "FFmpeg archive checksum mismatch. Expected $ffmpegSha256; got $actual." }
$extracted = Join-Path $cache 'extracted'
$ffmpegRoot = Join-Path $extracted $ffmpegName
if (!(Test-Path -LiteralPath (Join-Path $ffmpegRoot 'bin\ffmpeg.exe'))) { Expand-Archive -LiteralPath $archive -DestinationPath $extracted -Force }

$tools = Join-Path $PSScriptRoot 'build\tools'
if (Test-Path -LiteralPath $tools) { Remove-Item -LiteralPath $tools -Recurse -Force }
New-Item -ItemType Directory -Path $tools -Force | Out-Null
Get-ChildItem -LiteralPath (Join-Path $ffmpegRoot 'bin') -File | Where-Object { $_.Extension -eq '.dll' -or $_.Name -in @('ffmpeg.exe', 'ffprobe.exe') } |
    ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $tools }
Copy-Item -LiteralPath (Join-Path $ffmpegRoot 'LICENSE.txt') -Destination (Join-Path $tools 'FFmpeg-LICENSE.txt')
# Byte-identical in every Warm Butter app, since installed apps share this folder: UTF-8 without BOM, CRLF.
$buildNote = @(
    "Build source: https://github.com/dgoldwas/ffmpeg-builds/releases/tag/$ffmpegName"
    "FFmpeg archive: $ffmpegName.zip (SHA-256 $ffmpegSha256)"
    'This is a GPL build of FFmpeg (it includes libx264). See FFmpeg-LICENSE.txt and https://ffmpeg.org/legal.html.'
) -join "`r`n"
[IO.File]::WriteAllText((Join-Path $tools 'FFmpeg-BUILD.txt'), "$buildNote`r`n", (New-Object Text.UTF8Encoding $false))

# The tests run against the same FFmpeg that ships.
$env:PATH = "$tools;$env:PATH"
Invoke-Checked $python -m pytest tests -q

Invoke-Checked $python -m PyInstaller --noconfirm --clean --workpath build\pyinstaller VideoStacker.spec
$folder = "dist\VideoStacker"
foreach ($required in "$folder\VideoStacker.exe", "$folder\_internal\tools\ffmpeg.exe", "$folder\_internal\tools\ffprobe.exe") {
    if (!(Test-Path -LiteralPath $required)) { throw "The build is missing $required." }
}
# A GUI app, so wait for its self-check explicitly.
$check = Start-Process -FilePath "$folder\VideoStacker.exe" -ArgumentList '--check' -WindowStyle Hidden -Wait -PassThru
$checkResult = (Get-Content -LiteralPath (Join-Path $env:TEMP 'videostacker-check.txt') -Raw).Trim()
if ($check.ExitCode -ne 0 -or $checkResult -ne 'ok') { throw "Self-check failed: $checkResult" }
Copy-Item packaging\README.txt, THIRD-PARTY-NOTICES.txt $folder
$zip = "dist\VideoStacker-$version-portable.zip"
if (Test-Path $zip) { Remove-Item $zip }
# The archive holds a single top-level VideoStacker folder.
Compress-Archive -Path $folder -DestinationPath $zip -CompressionLevel Optimal
Write-Host "Built $folder and $zip"
