; Installs the portable folder build into Program Files. Built by build-installer.ps1.
#ifndef AppVersion
  #error AppVersion must be supplied by build-installer.ps1
#endif
#ifndef PayloadRoot
  #error PayloadRoot must be supplied by build-installer.ps1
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
DefaultGroupName=Video Stacker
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

[Files]
; The portable notes and any settings from testing the folder build stay out of the installed copy.
Source: "{#PayloadRoot}\*"; DestDir: "{app}"; Excludes: "README.txt,settings.json"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Video Stacker"; Filename: "{app}\VideoStacker.exe"
Name: "{autodesktop}\Video Stacker"; Filename: "{app}\VideoStacker.exe"; Tasks: desktopicon

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\VideoStacker.exe"; Description: "Launch Video Stacker"; Flags: nowait postinstall skipifsilent
