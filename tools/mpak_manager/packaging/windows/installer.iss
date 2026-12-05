; Inno Setup installer for MPAK Manager.
; iscc /DAppVersion=0.1.0 /DArch=x64 /DOutputName=name packaging\windows\installer.iss
#define AppName "MPAK Manager"
#define AppExe "MPAK Manager.exe"

[Setup]
AppId={{7C1F0C52-3B0E-4E57-9C55-6E0B0A6F9D41}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Zathu Software
AppPublisherURL=https://github.com/cgarst/MusicPackSpec
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
; Installs for the current user without elevation; the dialog offers "all users".
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
#if Arch == "arm64"
ArchitecturesAllowed=arm64
ArchitecturesInstallIn64BitMode=arm64
#else
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#endif
ChangesAssociations=yes
SetupIconFile=..\icons\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
LicenseFile=..\..\..\..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
OutputDir=..\..\out
OutputBaseFilename={#OutputName}

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; A new version brings its own libraries; leftovers of the old ones must not be picked up.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; Adds MPAK Manager to "Open with" for .mpak without taking the default from a player.
Root: HKA; Subkey: "Software\Classes\.mpak\OpenWithProgids"; ValueType: string; ValueName: "MpakManager.mpak"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\MpakManager.mpak"; ValueType: string; ValueData: "Music Pack"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\MpakManager.mpak\DefaultIcon"; ValueType: string; ValueData: "{app}\{#AppExe},0"
Root: HKA; Subkey: "Software\Classes\MpakManager.mpak\shell\open\command"; ValueType: string; ValueData: """{app}\{#AppExe}"" ""%1"""

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
