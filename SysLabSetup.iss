# Inno Setup script - compile after running build_windows.bat
#define MyAppName "SysLab"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "SysLab"

[Setup]
AppId={{7A962769-0E26-4D0E-9CD8-BA6B4D417EC7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\SysLab
DefaultGroupName=SysLab
OutputDir=installer
OutputBaseFilename=SysLab_Setup
SetupIconFile=SysLab.ico
UninstallDisplayIcon={app}\SysLab.exe
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le bureau"; Flags: unchecked

[Files]
Source: "dist\SysLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SysLab"; Filename: "{app}\SysLab.exe"; IconFilename: "{app}\SysLab.exe"
Name: "{autodesktop}\SysLab"; Filename: "{app}\SysLab.exe"; IconFilename: "{app}\SysLab.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SysLab.exe"; Description: "Lancer SysLab"; Flags: nowait postinstall skipifsilent
