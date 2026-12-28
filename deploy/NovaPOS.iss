; NOVA POS - Inno Setup Script
; Compatible with Inno Setup 6.x and 7.x

#define MyAppName "NOVA POS"
; 版本号唯一来源：app/__init__.py 的 __version__。
; deploy\build_setup.bat 与 .github/workflows/windows-build.yml 会读取它，
; 再通过 ISCC /DMyAppVersion=<版本> 传入；不要在本文件手写版本号。
#ifndef MyAppVersion
  #error MyAppVersion is not defined: build with deploy\build_setup.bat or pass /DMyAppVersion=<app.__version__>
#endif
#define MyAppPublisher "Elias Liang"
#define MyAppContactEmail "l19928921314@gmail.com"
#define MyAppExeName "NovaPOS.exe"
#define PgInstallerName "postgresql-16.x-windows-x64.exe"
#define PrintAgentPayload "..\dist\win\novapos-print-agent-win64"
#define WEBVIEW2_GUID "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"

[Setup]
AppId={{2C7A9E14-88B3-4F62-9D5A-6F1E3B7C4A21}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=mailto:{#MyAppContactEmail}
AppSupportURL=mailto:{#MyAppContactEmail}
AppUpdatesURL=mailto:{#MyAppContactEmail}
DefaultDirName=C:\NovaPOS
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\build_setup
OutputBaseFilename=NovaPOS_Setup_{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\frontend\public\brand\windows\nova-desktop.ico
; 安装向导左侧竖图与小图（都是 2 倍尺寸，Inno 按 DPI 缩放）
WizardImageFile=novapos-wizard.bmp
WizardSmallImageFile=novapos-wizard-small.bmp
DisableWelcomePage=no
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Tareas adicionales:"; Flags: checkedonce
Name: "printagent"; Description: "Instalar agente de impresión silenciosa (POS-80)"; GroupDescription: "Tareas adicionales:"; Flags: checkedonce
; 勾选=这台电脑插着 USB 热敏机（打印主机）；不勾=通过另一台电脑打印（打印客户端，向导会问主机 IP）
Name: "printerhost"; Description: "Esta PC tiene la impresora térmica USB (servidor de impresión)"; GroupDescription: "Impresión:"

[Files]
Source: "..\dist\NovaPOS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\THIRD_PARTY_LICENSES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "redist\{#PgInstallerName}"; DestDir: "{tmp}"; Flags: dontcopy noencryption
; WebView2 Runtime 引导程序：CI 下载到 deploy\redist 并通过 /DWebView2Bootstrapper=1 打开；本地没有则跳过
#ifdef WebView2Bootstrapper
Source: "redist\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{app}\deploy\redist"; Flags: ignoreversion
#endif
Source: "..\scripts\get_machine_id.ps1"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "post_install.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "backup_pre_upgrade.ps1"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "write_pgpass.ps1"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "get_lan_ip.ps1"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "verify_upgrade.ps1"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "backup_daily.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "install_service.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "uninstall_service.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "nssm_setup.md"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "nssm.exe"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "{#PrintAgentPayload}\*"; DestDir: "{app}\print-agent"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: WantPrintAgent
Source: "client-setup\*"; DestDir: "{app}\client-setup"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; 覆盖升级前清掉旧版程序目录，避免 4.5.x 的 _internal/numpy 残留污染新版。
; 只删程序文件，.env、license.json、.backup_key、logs、backups、uploads 保留。
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\assets"
Type: filesandordirs; Name: "{app}\scripts"
Type: filesandordirs; Name: "{app}\deploy"
Type: filesandordirs; Name: "{app}\print-agent"
Type: filesandordirs; Name: "{app}\client-setup"
Type: files; Name: "{app}\NovaPOS.exe"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{group}\NOVA POS Print Agent (probar)"; Filename: "{app}\print-agent\start-agent.bat"; WorkingDir: "{app}\print-agent"; Check: WantPrintAgent

[Run]
#ifdef WebView2Bootstrapper
; 0) 缺 WebView2 Runtime 时静默安装（已装则跳过）；launcher 启动时还会再查一次兜底
Filename: "{app}\deploy\redist\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Instalando Microsoft Edge WebView2 Runtime..."; Flags: runhidden waituntilterminated; Check: IsWebView2Missing
#endif
; 1) 按角色写配置：主机开中继并探测队列名、放行 9100；客户端建 TCP/IP 端口与 POS-80 队列。
;    这两步需要管理员身份（建端口、改防火墙），所以不加 runasoriginaluser。
;    注意：这些内部步骤不要加 postinstall，否则 Inno 会把它们变成完成页
;    三个“Ejecutar powershell.exe”复选框，用户还可能取消导致安装不完整。
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\print-agent\windows\configure-role.ps1"" -Role host -RelayPort 9100 -QueueName ""POS-80"" -FreshLog -LogPath ""{app}\logs\print-role.log"""; Flags: runhidden waituntilterminated; Check: IsPrintHost
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\print-agent\windows\configure-role.ps1"" -Role client -HostFile ""{tmp}\novapos-print-host.txt"" -RelayPort 9100 -QueueName ""POS-80"" -FreshLog -LogPath ""{app}\logs\print-role.log"""; Flags: runhidden waituntilterminated; Check: IsPrintClient
; 2) print-agent 的登录自启由这里装。过去是 runhidden + nowait + skipifsilent：
; 脚本一失败，安装器照样显示"成功"，用户只会发现打印没反应。
; 现在等它跑完、把过程写进 logs\print-agent-install.log，失败由 [Code] 在
; 安装结束前弹窗点名，静默安装也同样执行。
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\print-agent\windows\install-autostart.ps1"" -StartNow -LogPath ""{app}\logs\print-agent-install.log"""; Flags: runasoriginaluser waituntilterminated; Check: WantPrintAgent
; 3) 装完立刻自检：端口、队列、端口指向、防火墙、主机可达性，全部写进 logs\print-agent-doctor.log。
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\print-agent\windows\doctor.ps1"" -Quiet -FreshLog -LogPath ""{app}\logs\print-agent-doctor.log"""; Flags: runhidden waituntilterminated; Check: WantPrintAgent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\print-agent\windows\uninstall-autostart.ps1"""; Flags: runhidden; RunOnceId: "StopPrintAgent"; Check: HasPrintAgentInstalled
Filename: "{app}\deploy\nssm.exe"; Parameters: "stop NovaPOS-Backend"; Flags: runhidden; RunOnceId: "StopService"
Filename: "{app}\deploy\nssm.exe"; Parameters: "remove NovaPOS-Backend confirm"; Flags: runhidden; RunOnceId: "RemoveService"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""NovaPOS-8000"""; Flags: runhidden; RunOnceId: "RemoveFirewall"
Filename: "schtasks"; Parameters: "/Delete /TN ""NovaPOS-Backup"" /F"; Flags: runhidden; RunOnceId: "RemoveTask"

[Code]
var
  PgPasswordPage: TInputQueryWizardPage;
  PrintHostPage: TInputQueryWizardPage;
  PgWasMissing: Boolean;
  PgBinDir: String;
  PgServiceName: String;
  HadAgentConfig: Boolean;
  AgentConfigBackup: String;
  PgPasswordParam: String;
  RoleParam: String;
  PrintHostParam: String;

{ 静默/无人值守安装参数（向导页在静默模式下不会出现，必须由命令行带入）：
    /PGPASSWORD=<postgres 超级用户密码>     必填（静默安装必填；交互安装可留空由页面输入）
    /ROLE=host|client|none                 打印代理角色：host=本机插热敏机；client=连另一台打印主机；
                                           none=不装打印代理。不传时沿用任务页勾选（交互安装）。
    /PRINTHOST=192.168.0.8                 /ROLE=client 时必填：打印主机（插热敏机那台电脑）的 IP。
  例：NovaPOS_Setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /PGPASSWORD=xxx /ROLE=host }
function InitializeSetup(): Boolean;
var
  I: Integer;
  S: String;
begin
  Result := True;
  PgPasswordParam := '';
  RoleParam := '';
  PrintHostParam := '';
  for I := 1 to ParamCount do begin
    S := ParamStr(I);
    if CompareText(Copy(S, 1, 12), '/PGPASSWORD=') = 0 then
      PgPasswordParam := Copy(S, 13, Length(S))
    else if CompareText(Copy(S, 1, 6), '/ROLE=') = 0 then
      RoleParam := LowerCase(Trim(Copy(S, 7, Length(S))))
    else if CompareText(Copy(S, 1, 11), '/PRINTHOST=') = 0 then
      PrintHostParam := Trim(Copy(S, 12, Length(S)));
  end;

  if (RoleParam <> '') and (RoleParam <> 'host') and (RoleParam <> 'client') and (RoleParam <> 'none') then begin
    Log('Invalid /ROLE=' + RoleParam + ' (expected host, client or none)');
    SuppressibleMsgBox('Valor no válido para /ROLE=. Use /ROLE=host, /ROLE=client o /ROLE=none.', mbError, MB_OK, IDOK);
    Result := False;
    Exit;
  end;
  if WizardSilent and (PgPasswordParam = '') then begin
    Log('Silent install requires /PGPASSWORD=<postgres superuser password>');
    SuppressibleMsgBox('La instalación silenciosa requiere /PGPASSWORD=<contraseña de postgres>.', mbError, MB_OK, IDOK);
    Result := False;
    Exit;
  end;
  if (RoleParam = 'client') and (PrintHostParam = '') then begin
    Log('Client role requires /PRINTHOST=<IP of the PC with the printer>');
    SuppressibleMsgBox('El rol client requiere /PRINTHOST=<IP de la PC con la impresora>. Ejemplo: /PRINTHOST=192.168.0.8', mbError, MB_OK, IDOK);
    Result := False;
    Exit;
  end;
end;

function FindPostgreSQL(var BinDir, ServiceName: String): Boolean;
var
  Roots: TArrayOfString;
  InstallKey: String;
  I: Integer;
  BaseDir: String;
begin
  Result := False;
  BinDir := '';
  ServiceName := '';
  if RegGetSubkeyNames(HKLM, 'SOFTWARE\PostgreSQL\Installations', Roots) then
  begin
    for I := 0 to GetArrayLength(Roots) - 1 do
    begin
      InstallKey := 'SOFTWARE\PostgreSQL\Installations\' + Roots[I];
      if RegQueryStringValue(HKLM, InstallKey, 'Base Directory', BaseDir) then
      begin
        if (BaseDir <> '') and (BaseDir[Length(BaseDir)] <> '\') then
          BaseDir := BaseDir + '\';
        if FileExists(BaseDir + 'bin\psql.exe') then
        begin
          BinDir := BaseDir + 'bin';
          if Pos('postgresql-', Roots[I]) = 1 then
            ServiceName := Roots[I]
          else
            ServiceName := 'postgresql-x64-' + Roots[I];
          Result := True;
          Exit;
        end;
      end;
    end;
  end;
  if (not Result) and FileExists('C:\Program Files\PostgreSQL\16\bin\psql.exe') then
  begin
    BinDir := 'C:\Program Files\PostgreSQL\16\bin';
    ServiceName := 'postgresql-x64-16';
    Result := True;
  end;
end;

function IsPostgreSqlInstalled(): Boolean;
var
  B, S: String;
begin
  Result := FindPostgreSQL(B, S);
end;

function IsWebView2Missing(): Boolean;
var
  Pv: String;
begin
  Pv := '';
  if RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{#WEBVIEW2_GUID}', 'pv', Pv) and (Pv <> '') and (Pv <> '0.0.0.0') then
  begin
    Result := False;
    Exit;
  end;
  Pv := '';
  if RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{#WEBVIEW2_GUID}', 'pv', Pv) and (Pv <> '') and (Pv <> '0.0.0.0') then
  begin
    Result := False;
    Exit;
  end;
  Pv := '';
  if RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{#WEBVIEW2_GUID}', 'pv', Pv) and (Pv <> '') and (Pv <> '0.0.0.0') then
  begin
    Result := False;
    Exit;
  end;
  Result := True;
end;

function GetPgPassword(Param: String): String;
begin
  Result := PgPasswordPage.Values[0];
end;

function PgPassEscape(const Value: String): String;
var
  Count: Integer;
begin
  Result := Value;
  Count := StringChangeEx(Result, '\', '\\', True);
  Count := StringChangeEx(Result, ':', '\:', True);
end;

function TestPostgresPassword(const Password: String; var ErrorMessage: String): Boolean;
var
  BinDir, ServiceName, PassFile, BatchFile, FileText: String;
  ResultCode: Integer;
begin
  Result := False;
  ErrorMessage := '';

  if not FindPostgreSQL(BinDir, ServiceName) then
  begin
    ErrorMessage := 'No se detectó PostgreSQL en esta máquina.' + #13#10 +
                    'Verifique que PostgreSQL 16 esté instalado y que psql.exe exista.';
    Exit;
  end;

  PassFile := ExpandConstant('{tmp}\tos_pgpass_test.conf');
  BatchFile := ExpandConstant('{tmp}\tos_pgpass_test.bat');

  if not SaveStringToFile(PassFile,
      AnsiString('localhost:5432:*:postgres:' + PgPassEscape(Password) + #13#10), False) then
  begin
    ErrorMessage := 'No se pudo crear el archivo temporal de autenticación PostgreSQL.';
    Exit;
  end;

  FileText := '@echo off' + #13#10 +
              'set "PGPASSWORD="' + #13#10 +
              'set "PGPASSFILE=' + PassFile + '"' + #13#10 +
              '"' + BinDir + '\psql.exe" -w -h localhost -p 5432 -U postgres -d postgres -c "SELECT 1" >nul 2>&1' + #13#10 +
              'exit /b %errorlevel%' + #13#10;

  if not SaveStringToFile(BatchFile, AnsiString(FileText), False) then
  begin
    DeleteFile(PassFile);
    ErrorMessage := 'No se pudo crear el archivo temporal de verificación PostgreSQL.';
    Exit;
  end;

  Log('Testing existing PostgreSQL password before copying files.');
  if not Exec(ExpandConstant('{cmd}'), '/c "' + BatchFile + '"', '',
              SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    DeleteFile(PassFile);
    DeleteFile(BatchFile);
    ErrorMessage := 'No se pudo ejecutar psql.exe para verificar la contraseña.';
    Exit;
  end;

  DeleteFile(PassFile);
  DeleteFile(BatchFile);

  Log('PostgreSQL password test exit code: ' + IntToStr(ResultCode));
  if ResultCode <> 0 then
  begin
    ErrorMessage := 'La contraseña de postgres no es válida o PostgreSQL no está en ejecución.' + #13#10 +
                    'Corrija la contraseña en este paso. El instalador no copiará archivos ni modificará la base.';
    Exit;
  end;

  Result := True;
end;

procedure InitializeWizard;
begin
  PgWasMissing := not IsPostgreSqlInstalled;

  PgPasswordPage := CreateInputQueryPage(wpSelectDir,
    'PostgreSQL Superuser Password',
    'Access PostgreSQL to create the NOVA POS database',
    'If PostgreSQL 16 is not installed yet, the installer will install it automatically.' + #13#10 +
    'Set the postgres password that will be used for the new installation.' + #13#10 +
    'If PostgreSQL already exists, enter its existing postgres password.' + #13#10 + #13#10 +
    'NOVA POS will use it to create a dedicated database. The business DB password is generated randomly.');
  PgPasswordPage.Add('postgres password:', True);
  if PgPasswordParam <> '' then
    PgPasswordPage.Values[0] := PgPasswordParam;

  PrintHostPage := CreateInputQueryPage(wpSelectTasks,
    'Impresión de tickets',
    '¿Dónde está conectada la impresora térmica USB?',
    'Si esta PC tiene la impresora térmica conectada por USB, marque en la página anterior' + #13#10 +
    'la casilla "servidor de impresión"; esta página no aparecerá.' + #13#10 + #13#10 +
    'Si esta PC imprime a través de otra PC (la que tiene la impresora),' + #13#10 +
    'escriba aquí la IP de esa PC. Ejemplo: 192.168.0.8' + #13#10 + #13#10 +
    'Este paso configura la impresora y el agente automáticamente.');
  PrintHostPage.Add('IP de la PC con la impresora:', False);
  if PrintHostParam <> '' then
    PrintHostPage.Values[0] := PrintHostParam;
end;

{ 卸载时判断打印代理是否装过：看程序目录里有没有 uninstall-autostart.ps1（比任务状态可靠）。 }
function HasPrintAgentInstalled(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\print-agent\windows\uninstall-autostart.ps1'));
end;

{ 打印代理是否启用：命令行 /ROLE= 优先（静默无人值守），否则沿用任务页勾选。 }
function WantPrintAgent(): Boolean;
begin
  if RoleParam = 'none' then
    Result := False
  else if (RoleParam = 'host') or (RoleParam = 'client') then
    Result := True
  else
    Result := IsTaskSelected('printagent');
end;

function IsPrintHost(): Boolean;
begin
  if RoleParam = 'host' then
    Result := True
  else if RoleParam <> '' then
    Result := False
  else
    Result := IsTaskSelected('printagent') and IsTaskSelected('printerhost');
end;

function IsPrintClient(): Boolean;
begin
  if RoleParam = 'client' then
    Result := True
  else if RoleParam <> '' then
    Result := False
  else
    Result := IsTaskSelected('printagent') and (not IsTaskSelected('printerhost'));
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if PageID = PrintHostPage.ID then
  begin
    if (not WantPrintAgent()) or IsPrintHost() then
      Result := True;
  end;
end;

function IsIPv4(const Value: String): Boolean;
var
  I, Dots, Octet: Integer;
  Part: String;
  Ch: Char;
begin
  Result := False;
  if (Value = '') or (Length(Value) > 15) then
    Exit;
  Dots := 0;
  Part := '';
  for I := 1 to Length(Value) do
  begin
    Ch := Value[I];
    if Ch = '.' then
    begin
      if (Part = '') or (StrToIntDef(Part, -1) < 0) or (StrToIntDef(Part, -1) > 255) then
        Exit;
      Part := '';
      Dots := Dots + 1;
    end
    else if (Ch >= '0') and (Ch <= '9') then
      Part := Part + Ch
    else
      Exit;
  end;
  if (Part = '') or (StrToIntDef(Part, -1) < 0) or (StrToIntDef(Part, -1) > 255) then
    Exit;
  Result := (Dots = 3);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  ErrorMessage: String;
begin
  Result := True;

  if CurPageID = PgPasswordPage.ID then begin
    if Trim(PgPasswordPage.Values[0]) = '' then begin
      MsgBox('Please enter the PostgreSQL superuser password.', mbError, MB_OK);
      Result := False;
    end else if Pos('"', PgPasswordPage.Values[0]) > 0 then begin
      MsgBox('The PostgreSQL password cannot contain double quotes.', mbError, MB_OK);
      Result := False;
    end else if not PgWasMissing then begin
      if not TestPostgresPassword(PgPasswordPage.Values[0], ErrorMessage) then begin
        MsgBox(ErrorMessage, mbError, MB_OK);
        Result := False;
      end;
    end;
  end;

  if CurPageID = PrintHostPage.ID then begin
    if Trim(PrintHostPage.Values[0]) = '' then begin
      MsgBox('Escriba la IP de la PC que tiene la impresora.' + #13#10 +
             'Si la impresora está conectada a esta PC, marque la casilla "servidor de impresión" en la página de tareas.',
             mbError, MB_OK);
      Result := False;
      Exit;
    end;
    if not IsIPv4(Trim(PrintHostPage.Values[0])) then begin
      MsgBox('La IP no es válida. Ejemplo: 192.168.0.8', mbError, MB_OK);
      Result := False;
      Exit;
    end;
    // 交给 [Run] 的脚本读：命令行里传空参数在 PowerShell 里会被当成"缺少参数"，落文件最稳。
    if not SaveStringToFile(ExpandConstant('{tmp}\novapos-print-host.txt'),
                            Trim(PrintHostPage.Values[0]), False) then begin
      MsgBox('No se pudo guardar la IP para configurar la impresora.' + #13#10 +
             'Cierre el instalador y vuelva a intentarlo.', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function RunPostgresInstaller(): Boolean;
var
  ResultCode: Integer;
  Params: String;
begin
  Result := False;
  if not PgWasMissing then begin
    Result := True;
    Exit;
  end;

  Params :=
    '--mode unattended ' +
    '--unattendedmodeui minimal ' +
    '--superpassword "' + PgPasswordPage.Values[0] + '" ' +
    '--servicepassword "' + PgPasswordPage.Values[0] + '" ' +
    '--serverport 5432 ' +
    '--prefix "C:\Program Files\PostgreSQL\16" ' +
    '--datadir "C:\Program Files\PostgreSQL\16\data" ' +
    '--enable-components server,commandlinetools';

  Log('Installing PostgreSQL 16: ' + Params);
  try
    ExtractTemporaryFile('{#PgInstallerName}');
  except
    Log('Failed to extract PostgreSQL installer from the setup package.');
    Exit;
  end;
  if not Exec(ExpandConstant('{tmp}\{#PgInstallerName}'), Params, '', SW_SHOW,
              ewWaitUntilTerminated, ResultCode) then begin
    Log('Failed to start PostgreSQL installer.');
    Exit;
  end;
  Log('PostgreSQL installer exit code: ' + IntToStr(ResultCode));
  Result := (ResultCode = 0);
end;

procedure StopExistingBackend();
var
  ResultCode: Integer;
  StopScript: String;
begin
  Log('Stopping existing NOVA POS backend and print agent before file copy.');
  Exec(ExpandConstant('{sys}\sc.exe'), 'stop NovaPOS-Backend', '',
       SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM NovaPOS.exe', '',
       SW_HIDE, ewWaitUntilTerminated, ResultCode);

  StopScript := ExpandConstant('{app}\print-agent\windows\stop-agent.ps1');
  if FileExists(StopScript) then
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
         '-NoProfile -ExecutionPolicy Bypass -File "' + StopScript + '" -Quiet',
         '', SW_HIDE, ewWaitUntilTerminated, ResultCode);

  Sleep(2500);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  HostFile: String;
begin
  Result := '';
  NeedsRestart := False;

  // 打印客户端需要打印主机的 IP：交互模式由向导页写进 {tmp}\novapos-print-host.txt；
  // 静默模式必须通过 /PRINTHOST= 带入，这里校验并落文件（[Run] 的 configure-role 读它）。
  if IsPrintClient() then
  begin
    HostFile := ExpandConstant('{tmp}\novapos-print-host.txt');
    if PrintHostParam <> '' then
    begin
      if not IsIPv4(PrintHostParam) then
      begin
        Result := 'La IP de /PRINTHOST no es válida. Ejemplo: /PRINTHOST=192.168.0.8';
        Exit;
      end;
      if not SaveStringToFile(HostFile, PrintHostParam, False) then
      begin
        Result := 'No se pudo guardar la IP de la impresora (/PRINTHOST).';
        Exit;
      end;
    end
    else if not FileExists(HostFile) then
    begin
      Result := 'Falta la IP de la PC con la impresora: pase /PRINTHOST=192.168.0.8 (o /ROLE=host si esta PC tiene la impresora).';
      Exit;
    end;
  end;

  // 升级时必须保住 print-agent 的配置：主机开着 relayEnabled，被冲成 false 就全线打不出来。
  // [InstallDelete] 会整目录删除 print-agent，所以先备份到 tmp，装完再还原。
  AgentConfigBackup := ExpandConstant('{tmp}\novapos-agent.config.json');
  HadAgentConfig := FileExists(ExpandConstant('{app}\print-agent\agent.config.json'));
  if HadAgentConfig then
  begin
    if not CopyFile(ExpandConstant('{app}\print-agent\agent.config.json'), AgentConfigBackup, False) then
    begin
      Log('WARN: no se pudo respaldar agent.config.json');
      HadAgentConfig := False;
    end;
  end;

  StopExistingBackend();

  if PgWasMissing then begin
    if not RunPostgresInstaller() then begin
      Result := 'PostgreSQL 16 installation failed. Check the installer log and try again.';
      Exit;
    end;
    Sleep(5000);
    if not FindPostgreSQL(PgBinDir, PgServiceName) then begin
      Result := 'PostgreSQL was installed but could not be detected. Check the service name and installation path.';
      Exit;
    end;
  end else begin
    if PgBinDir = '' then
      FindPostgreSQL(PgBinDir, PgServiceName);
  end;
end;

function RunPostInstall(): Boolean;
var
  ResultCode: Integer;
  Params: String;
begin
  ResultCode := -1;
  { 2nd arg (admin password) is intentionally empty: the customer sets the account in first-run Setup }
  Params := '/c ""' + ExpandConstant('{app}\deploy\post_install.bat') + '"' +
            ' "' + PgPasswordPage.Values[0] + '"' +
            ' ""' +
            ' "' + ExpandConstant('{app}') + '"' +
            ' "' + PgBinDir + '"' +
            ' "' + PgServiceName + '" < nul"';
  Log('Running post_install: ' + Params);
  Result := Exec(ExpandConstant('{cmd}'), Params, ExpandConstant('{app}'),
                 SW_HIDE, ewWaitUntilTerminated, ResultCode)
            and (ResultCode = 0);
  if not Result then
    Log('post_install.bat failed, exit code=' + IntToStr(ResultCode));
end;

function GetPostInstallLogTail(): String;
var
  LogFile: String;
  Content: AnsiString;
begin
  Result := '';
  LogFile := ExpandConstant('{app}\logs\post_install.log');
  if not LoadStringFromFile(LogFile, Content) then
    Exit;
  if Length(Content) > 900 then
    Content := Copy(Content, Length(Content) - 899, 900);
  Result := String(Content);
end;

procedure ShowLanInfo;
var
  Lines: TArrayOfString;
  IpText: String;
begin
  IpText := '';
  if LoadStringsFromFile(ExpandConstant('{app}\instance\lan_info.txt'), Lines) and
     (GetArrayLength(Lines) > 0) then
    IpText := Lines[0];
  if IpText = '' then
    IpText := 'IP-DE-ESTA-PC';
  MsgBox('NOVA POS quedo instalado.' + #13#10 + #13#10 +
         'Esta computadora es el servidor de la tienda:' + #13#10 +
         '  http://' + IpText + ':8000' + #13#10 + #13#10 +
         'Para las demas cajas de la tienda:' + #13#10 +
         '  1. En el router, reserve una IP fija (por MAC) para esta computadora. Es una sola vez.' + #13#10 +
         '  2. En cada caja abra http://' + IpText + ':8000, vaya a Sistema y descargue el icono NOVA POS.' + #13#10 +
         '  3. Sin red: copie por USB la carpeta client-setup que quedo en ' + ExpandConstant('{app}') + '.' + #13#10 + #13#10 +
         'Sin la IP fija, las demas cajas dejan de conectar cuando el router cambia la IP.',
         mbInformation, MB_OK);
end;

function PrintAgentInstallFailed: Boolean;
var
  Lines: TArrayOfString;
  I: Integer;
begin
  Result := False;
  if not LoadStringsFromFile(ExpandConstant('{app}\logs\print-agent-install.log'), Lines) then
    Exit;
  for I := 0 to GetArrayLength(Lines) - 1 do
    if Pos('ERROR:', Lines[I]) > 0 then
    begin
      Result := True;
      Exit;
    end;
end;

function GetDoctorIssues(): String;
var
  Lines: TArrayOfString;
  I: Integer;
  Text: String;
  LogFile: String;
begin
  Text := '';

  LogFile := ExpandConstant('{app}\logs\print-role.log');
  if LoadStringsFromFile(LogFile, Lines) then
    for I := 0 to GetArrayLength(Lines) - 1 do
      if Pos('ERROR', Lines[I]) > 0 then
        Text := Text + Lines[I] + #13#10;

  LogFile := ExpandConstant('{app}\logs\print-agent-doctor.log');
  if LoadStringsFromFile(LogFile, Lines) then
    for I := 0 to GetArrayLength(Lines) - 1 do
      if Pos('ERROR', Lines[I]) > 0 then
        Text := Text + Lines[I] + #13#10;

  Result := Text;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssDone then
  begin
    // [Run] 里那条 PowerShell 装的是登录自启。它失败时安装器本身不会失败，
    // 所以这里必须主动查日志最后说一句，否则用户只会在第二天发现打印没反应。
    if WantPrintAgent() and PrintAgentInstallFailed then
      MsgBox('NOVA POS Print Agent no se pudo activar.' + #13#10 + #13#10 +
             'La impresión directa no funcionará hasta resolverlo.' + #13#10 + #13#10 +
             'Detalle en:' + #13#10 +
             ExpandConstant('{app}') + '\logs\print-agent-install.log' + #13#10 + #13#10 +
             'Para reintentar: menú Inicio -> NOVA POS Print Agent (probar).',
             mbError, MB_OK);

    // 打印链路自检只写日志，不弹窗。
    // 这里原先会弹「La impresión todavía no está lista」，但 doctor 在代理刚启动
    // 两秒内就跑，8899 常常还没监听；没装热敏机的门店也会被当成错误。
    // 结果每次静默安装都卡在一个误报对话框上，反而挡交付。
    if WantPrintAgent() then
      Log('Print doctor: ' + GetDoctorIssues);
    Exit;
  end;

  if CurStep <> ssPostInstall then
    Exit;

  // 文件已复制完毕、[Run] 还没跑：把升级前的 agent 配置放回去，
  // 后面的 configure-role 会在此基础上按角色修正，不会凭空抹掉主机设置。
  if HadAgentConfig and FileExists(AgentConfigBackup) then
  begin
    if CopyFile(AgentConfigBackup, ExpandConstant('{app}\print-agent\agent.config.json'), False) then
    begin
      Log('agent.config.json restaurado tras la actualización');
      DeleteFile(AgentConfigBackup);
    end
    else
      Log('WARN: no se pudo restaurar agent.config.json');
  end;

  if PgBinDir = '' then
    FindPostgreSQL(PgBinDir, PgServiceName);
  if PgBinDir = '' then
  begin
    MsgBox('PostgreSQL was not detected after installation.' + #13#10 +
           'Check the PostgreSQL service and installation path.',
           mbError, MB_OK);
    RaiseException('PostgreSQL not detected');
  end;
  if not RunPostInstall() then
  begin
    MsgBox('La configuracion del sistema fallo.' + #13#10 +
           'Revise los logs en ' + ExpandConstant('{app}') + '\logs' + #13#10 + #13#10 +
           GetPostInstallLogTail() + #13#10 +
           'y vuelva a ejecutar el instalador.',
           mbError, MB_OK);
    RaiseException('post_install.bat failed');
  end;
  // 静默安装（门店批量/远程部署）不能停在一个“安装完成”的信息框上
  if not WizardSilent then
    ShowLanInfo;
end;
