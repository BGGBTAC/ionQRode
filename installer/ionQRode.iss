; Inno Setup script for ionQRode — QR Generator for ETISCAN
; Produces a single installer .exe (ionQRode-Setup-<version>.exe).
;
; Requires: Inno Setup 6.x  (https://jrsoftware.org/isinfo.php)
;
; Local build:
;   1. Run PyInstaller so dist\ionQRode.exe exists
;   2. Compile this script:  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\ionQRode.iss
;
; CI: see .github/workflows/build-windows.yml

#ifndef AppVersion
#define AppVersion "1.0.0"
#endif

#define AppName        "ionQRode"
#define AppPublisher   "ionBond / ionQRode"
#define AppURL         "https://github.com/"
#define AppExeName     "ionQRode.exe"

[Setup]
AppId={{B4F3C7D2-6A0F-4B8E-9C1B-6B2A7D9E5F21}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist\installer
OutputBaseFilename=ionQRode-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName} {#AppVersion}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md";          DestDir: "{app}"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\{#AppName}";                Filename: "{app}\{#AppExeName}"
Name: "{group}\Uninstall {#AppName}";      Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}";          Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
