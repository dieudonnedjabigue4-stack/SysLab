
#define MyAppName "SysLab"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "SysLab"
#define MyAppExeName "SysLab.exe"

[Setup]
AppId={{A7D52E91-5C32-4E8B-9A41-7B2F3C6D8E10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
UninstallDisplayName=SysLab
DefaultDirName={localappdata}\Programs\SysLab
DefaultGroupName=SysLab
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=SysLab-Setup
SetupIconFile=sys-logo.ico
UninstallDisplayIcon={app}\SysLab.exe
Compression=lzma
SolidCompression=yes
WizardStyle=modern
Uninstallable=yes

[Files]
Source: "dist\SysLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "sys-logo.ico"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
Type: files; Name: "{autodesktop}\SysLab.lnk"
Type: files; Name: "{group}\SysLab.lnk"

[Icons]
Name: "{group}\SysLab"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\sys-logo.ico"
Name: "{autodesktop}\SysLab"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\sys-logo.ico"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer SysLab"; Flags: postinstall nowait skipifsilent
