; Inno Setup 6 script for the NOVA POS Windows print agent.
; Build the payload first:  packaging/build-windows-portable.sh
; Then compile:            iscc packaging/tos-print-agent.iss
;
; Installs per-user under %LOCALAPPDATA%, no admin prompt, no Windows service.

#define MyAppName "NOVA POS Print Agent"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "NOVA POS"
#define PayloadDir "..\dist\win\novapos-print-agent-win64"

[Setup]
AppId={{A45E1B77-31C8-4E5D-8F2B-9C6D4E7A1B33}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\NOVA POS\PrintAgent
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=novapos-print-agent-setup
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

[InstallDelete]
; 4.11.x 的代理装在 %LOCALAPPDATA%\TOS ERP\PrintAgent，且以自启动方式常驻。
; 不清掉会和新代理同时抢打印队列（同一台机器两个 worker 抢同一批任务）。
Type: filesandordirs; Name: "{localappdata}\TOS ERP\PrintAgent"
Type: files; Name: "{userstartup}\TOS Print Agent.lnk"

[Icons]
Name: "{userstartup}\NOVA POS Print Agent"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\start-agent.vbs"""; WorkingDir: "{app}"; Tasks: autostart
Name: "{group}\NOVA POS Print Agent (probar)"; Filename: "{app}\start-agent.bat"; WorkingDir: "{app}"
Name: "{group}\Desinstalar NOVA POS Print Agent"; Filename: "{uninstallexe}"

[Run]
; 先杀掉旧目录里还在跑的代理进程（只杀路径匹配旧目录的 node，不动别的 node）
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Get-Process node -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '*TOS ERP*' }} | Stop-Process -Force"""; Flags: runhidden; RunOnceId: "KillOldAgent"
Filename: "{sys}\wscript.exe"; Parameters: """{app}\start-agent.vbs"""; WorkingDir: "{app}"; Description: "Iniciar el agente ahora"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\windows\stop-agent.ps1"" -Quiet"; Flags: runhidden

[UninstallDelete]
Type: files; Name: "{app}\agent.log"
Type: files; Name: "{app}\agent.log.1"
Type: files; Name: "{app}\agent.pid"
