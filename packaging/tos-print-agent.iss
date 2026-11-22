; Inno Setup 6 skeleton for the TOS ERP Windows print agent.
; Build the payload first:  packaging/build-windows-portable.sh
; Then compile:            iscc packaging/tos-print-agent.iss
;
; Installs per-user under %LOCALAPPDATA%, no admin prompt, no Windows service.

#define MyAppName "TOS ERP Print Agent"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "TOS ERP"
#define PayloadDir "..\dist\win\tos-print-agent-win64"

[Setup]
AppId={{68D7C36D-3EC5-4724-AD1A-0572A0F2D56D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\TOS ERP\PrintAgent
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=tos-print-agent-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
UninstallDisplayName={#MyAppName}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "autostart"; Description: "Iniciar el agente al iniciar sesion en Windows"; GroupDescription: "Opciones:"; Flags: checkedonce

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userstartup}\TOS Print Agent"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\start-agent.vbs"""; WorkingDir: "{app}"; Tasks: autostart
Name: "{group}\TOS ERP Print Agent (probar)"; Filename: "{app}\start-agent.bat"; WorkingDir: "{app}"
Name: "{group}\Desinstalar TOS ERP Print Agent"; Filename: "{uninstallexe}"

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\start-agent.vbs"""; WorkingDir: "{app}"; Description: "Iniciar el agente ahora"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\windows\stop-agent.ps1"" -Quiet"; Flags: runhidden

[UninstallDelete]
Type: files; Name: "{app}\agent.log"
Type: files; Name: "{app}\agent.log.1"
Type: files; Name: "{app}\agent.pid"
