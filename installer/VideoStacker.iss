; Installs the portable folder build into Program Files. Built by build-installer.ps1.
#ifndef AppVersion
  #error AppVersion must be supplied by build-installer.ps1
#endif
#ifndef PayloadRoot
  #error PayloadRoot must be supplied by build-installer.ps1
#endif
; The FFmpeg build shared by installed Warm Butter apps. Keep in step with SHARED_FFMPEG_BUILD in vs\core.py.
#define FfmpegBuild "9.0.2-btbn-2026-10-27"
#define SharedFfmpegKey "Software\WarmButter\SharedFiles\FFmpeg\" + FfmpegBuild
#ifndef FfmpegRoot
  #error FfmpegRoot must be supplied by build-installer.ps1
#endif
[Setup]
; Never change AppId: updates find the existing installation by it.
AppId={{604C10E3-1F0A-4FAA-B31D-D7011AFD5656}
AppName=Video Stacker
AppVersion={#AppVersion}
AppVerName=Video Stacker {#AppVersion}
VersionInfoVersion={#AppVersion}
AppPublisher=Warm Butter Design
AppPublisherURL=https://github.com/dgoldwas/VideoStacker
AppUpdatesURL=https://github.com/dgoldwas/VideoStacker/releases
DefaultDirName={autopf}\WarmButter\VideoStacker
UsePreviousAppDir=no
DisableDirPage=yes
DefaultGroupName=WarmButter
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=VideoStacker-{#AppVersion}-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\assets\VideoStacker.ico
UninstallDisplayIcon={app}\VideoStacker.exe
UninstallDisplayName=Video Stacker
CloseApplications=yes
RestartApplications=no

[InstallDelete]
; Replace the whole runtime on update rather than mixing files from two builds.
Type: filesandordirs; Name: "{app}\_internal"
; Earlier versions put the Start menu shortcut at the top level; it now lives in the WarmButter folder.
Type: files; Name: "{autoprograms}\Video Stacker.lnk"

[Files]
; The portable notes, any settings from testing the folder build, and the portable copy's own FFmpeg stay out.
Source: "{#PayloadRoot}\*"; DestDir: "{app}"; Excludes: "README.txt,settings.json,\_internal\tools"; Flags: ignoreversion recursesubdirs createallsubdirs
; Shared with other Warm Butter apps. Windows counts the apps using each file (SharedDLLs); the last uninstall removes it.
Source: "{#FfmpegRoot}\*"; DestDir: "{autopf}\WarmButter\_Common\FFmpeg\{#FfmpegBuild}"; Flags: sharedfile uninsnosharedfileprompt; Check: CountSharedFfmpeg


[Registry]
; Marks that VideoStacker is already counted among the apps using this FFmpeg build (see CountSharedFfmpeg).
Root: HKLM64; Subkey: "{#SharedFfmpegKey}"; ValueType: dword; ValueName: "VideoStacker"; ValueData: 1; Flags: uninsdeletevalue uninsdeletekeyifempty

[UninstallDelete]
Type: dirifempty; Name: "{autopf}\WarmButter\_Common\FFmpeg\{#FfmpegBuild}"
Type: dirifempty; Name: "{autopf}\WarmButter\_Common\FFmpeg"
Type: dirifempty; Name: "{autopf}\WarmButter\_Common"
; Shared with other Warm Butter apps. Setup only removes a folder it created itself, and another app may have created this one.
Type: dirifempty; Name: "{autoprograms}\WarmButter"

[Icons]
; Not {group}: an update reuses the group name the earlier version recorded, "Video Stacker".
Name: "{autoprograms}\WarmButter\Video Stacker"; Filename: "{app}\VideoStacker.exe"
Name: "{autodesktop}\Video Stacker"; Filename: "{app}\VideoStacker.exe"; Tasks: desktopicon

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\VideoStacker.exe"; Description: "Launch Video Stacker"; Flags: nowait postinstall skipifsilent

[Code]
// Windows counts the apps using each shared file, but Inno Setup adds one on every install, so reinstalls and
// updates would inflate the count and the last uninstall would leave FFmpeg behind. Install (and count) the shared
// files only the first time VideoStacker installs this build, or if they have gone missing. Later installs append to the
// same uninstall log, which keeps that first count, so uninstalling still subtracts exactly one.
function CountSharedFfmpeg: Boolean;
begin
  Result := not RegValueExists(HKLM64, '{#SharedFfmpegKey}', 'VideoStacker')
    or not FileExists(ExpandConstant('{autopf}\WarmButter\_Common\FFmpeg\{#FfmpegBuild}\ffmpeg.exe'));
end;
