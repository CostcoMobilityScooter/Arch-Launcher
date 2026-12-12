; ARCH installer (Inno Setup 6). Built by BUILD_INSTALLER.bat, which passes the version in.
#define AppName "ARCH"
#ifndef AppVersion
  #define AppVersion "0.0"
#endif

[Setup]
AppId={{3B1F6C2D-9E47-4A8B-B5D2-7C0E1A9F4E63}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=CostcoMobilityScooter
AppPublisherURL=https://github.com/CostcoMobilityScooter/Arch-Launcher
DefaultDirName={localappdata}\Programs\ARCH
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ARCH-Setup-{#AppVersion}
SetupIconFile=..\arch.ico
UninstallDisplayIcon={app}\arch.ico
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
LicenseFile=..\LICENSE.txt

[Tasks]
Name: "desktopicon"; Description: "Put ARCH on my desktop"; Flags: unchecked
Name: "autostart"; Description: "Start ARCH when I sign in to Windows"; Flags: unchecked

[Files]
Source: "..\build\app\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; old code is replaced cleanly on update (your data lives in %APPDATA%\ARCH and is never touched)
Type: filesandordirs; Name: "{app}\archlib"

[Icons]
Name: "{autoprograms}\ARCH"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\arch.py"""; WorkingDir: "{app}"; IconFilename: "{app}\arch.ico"
Name: "{autoprograms}\ARCH (safe mode)"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\arch.py"" --safe"; WorkingDir: "{app}"; IconFilename: "{app}\arch.ico"
Name: "{autodesktop}\ARCH"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\arch.py"""; WorkingDir: "{app}"; IconFilename: "{app}\arch.ico"; Tasks: desktopicon
Name: "{userstartup}\ARCH"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\arch.py"""; WorkingDir: "{app}"; IconFilename: "{app}\arch.ico"; Tasks: autostart

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\arch.py"""; WorkingDir: "{app}"; Description: "Start ARCH now"; Flags: postinstall nowait skipifsilent
; after a silent update from inside ARCH, start it again
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\arch.py"""; WorkingDir: "{app}"; Flags: nowait; Check: WizardSilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\archlib"
Type: filesandordirs; Name: "{app}\update_backups"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if MsgBox('Also delete your ARCH settings, vault, notes and backups?' + #13#10 + #13#10 +
              'Choose No to keep them (for example if you might reinstall).',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      DelTree(ExpandConstant('{userappdata}\ARCH'), True, True, True);
      DelTree(ExpandConstant('{userdocs}\ARCH backups'), True, True, True);
    end;
end;
