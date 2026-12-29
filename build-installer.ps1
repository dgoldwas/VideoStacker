# Builds dist\VideoStacker-<version>-Setup.exe, which installs into C:\Program Files\WarmButter\VideoStacker.
#   ./build-installer.ps1             build all release files (runs build.ps1 first)
#   ./build-installer.ps1 -Install    also install the new Setup.exe on this PC
#   ./build-installer.ps1 -Release    also publish GitHub release v<version>, which installed copies offer as an update
param(
  [string]$Compiler = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
  [switch]$Install,
  [switch]$Release
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path -LiteralPath $Compiler)) {
  $Compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
  if (!(Test-Path -LiteralPath $Compiler)) { throw 'Inno Setup 6 not found. Install it with: winget install JRSoftware.InnoSetup --scope user' }
}
if ($Release -and (& git status --porcelain)) { throw 'Commit your changes before releasing, so the release tag matches the build.' }

$version = (Get-Content VERSION -Raw).Trim()
& .\build.ps1
$payload = Join-Path $PSScriptRoot 'dist\VideoStacker'
$ffmpeg = Join-Path $PSScriptRoot 'build\tools'
$shared = (Select-String -Path vs\core.py -Pattern 'SHARED_FFMPEG_BUILD = "([^"]+)"').Matches[0].Groups[1].Value
if (!(Select-String -Path installer\VideoStacker.iss -SimpleMatch "#define FfmpegBuild ""$shared""")) { throw "installer\VideoStacker.iss and vs\core.py name different FFmpeg builds." }
& $Compiler /Q "/DAppVersion=$version" "/DPayloadRoot=$payload" "/DFfmpegRoot=$ffmpeg" installer\VideoStacker.iss
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
$setup = Join-Path $PSScriptRoot "dist\VideoStacker-$version-Setup.exe"
Write-Host "Built $setup (SHA-256 $((Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash))."

if ($Install) {
  # Setup elevates through UAC and closes a running Video Stacker itself.
  $process = Start-Process -FilePath $setup -ArgumentList '/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS' -Verb RunAs -Wait -PassThru
  if ($process.ExitCode -ne 0) { throw "Setup exited with code $($process.ExitCode)." }
  $installed = Join-Path $env:ProgramFiles 'WarmButter\VideoStacker\VideoStacker.exe'
  if (!(Test-Path -LiteralPath $installed)) { throw "Setup finished but $installed is missing." }
  Write-Host "Installed Video Stacker $version to $(Split-Path $installed)."
}

if ($Release) {
  $tag = "v$version"
  $commit = (& git rev-parse HEAD).Trim()
  & git fetch --quiet origin
  if (!(& git branch -r --contains $commit)) { throw "Push $commit to GitHub before releasing." }
  $notes = @"
Video Stacker $version. See [CHANGELOG.md](https://github.com/dgoldwas/VideoStacker/blob/$commit/CHANGELOG.md).

- **VideoStacker-$version-Setup.exe**: installs into Program Files\WarmButter\VideoStacker and updates itself. Installed copies offer this release from Help > Check for updates.
- **VideoStacker-$version-portable.zip**: portable folder, nothing to install.
"@
  # Tag the commit that was built, not whatever the default branch points at.
  & gh release create $tag $setup "dist\VideoStacker-$version-portable.zip" THIRD-PARTY-NOTICES.txt `
    --repo dgoldwas/VideoStacker --target $commit --title "Video Stacker $tag" --notes $notes
  if ($LASTEXITCODE -ne 0) { throw "Creating GitHub release $tag failed." }
  Write-Host "Released $tag."
}

# Keep only the newest installer on disk. A cleanup problem must not make a finished build look failed.
try { & (Join-Path $PSScriptRoot 'prune-installers.ps1') -JustBuilt $setup }
catch { Write-Warning "Could not clean up older builds: $($_.Exception.Message)" }
