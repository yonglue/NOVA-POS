; TOS ERP - Inno Setup Script
; Compatible with Inno Setup 6.x and 7.x

#define MyAppName "TOS ERP"
#define MyAppVersion "4.5.0"
#define MyAppPublisher "TOS Tech"
#define MyAppExeName "TOSERP.exe"

[Setup]
AppId={{8B9D5F2C-4A3E-4B7D-9F1C-2E8A7D5F3B1C}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName=C:\TOS-ERP
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\build_setup
OutputBaseFilename=TOSERP_Setup_{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
DisableWelcomePage=no
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Tareas adicionales:"; Flags: checkedonce

[Files]
Source: "..\dist\TOSERP\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\scripts\get_machine_id.ps1"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "post_install.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "backup_daily.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "install_service.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "uninstall_service.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "nssm_setup.md"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "nssm.exe"; DestDir: "{app}\deploy"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; post_install.bat is executed from [Code] CurStepChanged(ssPostInstall)

[UninstallRun]
Filename: "{app}\deploy\nssm.exe"; Parameters: "stop TOS-ERP-Backend"; Flags: runhidden; RunOnceId: "StopService"
Filename: "{app}\deploy\nssm.exe"; Parameters: "remove TOS-ERP-Backend confirm"; Flags: runhidden; RunOnceId: "RemoveService"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""TOS-ERP-8000"""; Flags: runhidden; RunOnceId: "RemoveFirewall"
Filename: "schtasks"; Parameters: "/Delete /TN ""TOS-ERP-Backup"" /F"; Flags: runhidden; RunOnceId: "RemoveTask"

[Code]
var
  PgPasswordPage: TInputQueryWizardPage;
  AdminPasswordPage: TInputQueryWizardPage;
  PgNotInstalledPage: TOutputMsgWizardPage;
  PgWasMissing: Boolean;
  PgBinDir: String;
  PgServiceName: String;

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

function GetPgPassword(Param: String): String;
begin
  Result := PgPasswordPage.Values[0];
end;

function GetAdminPassword(Param: String): String;
begin
  Result := AdminPasswordPage.Values[0];
end;

procedure InitializeWizard;
begin
  PgWasMissing := not IsPostgreSqlInstalled;
  
  if PgWasMissing then begin
    PgNotInstalledPage := CreateOutputMsgPage(wpWelcome,
      'PostgreSQL 16 is required',
      'TOS ERP needs PostgreSQL 16 database',
      'PostgreSQL 16 was NOT detected on this machine.' + #13#10 + #13#10 +
      'Please follow these steps:' + #13#10 +
      '  1. Exit this installer' + #13#10 +
      '  2. Download PostgreSQL 16 from https://www.postgresql.org/download/windows/' + #13#10 +
      '  3. Install it (remember the superuser password)' + #13#10 +
      '  4. Run TOSERP_Setup.exe again' + #13#10 + #13#10 +
      'If PostgreSQL 16 is installed but in a non-default path, contact support.');
  end;

  PgPasswordPage := CreateInputQueryPage(wpSelectDir,
    'PostgreSQL Superuser Password',
    'Access PostgreSQL to create the TOS ERP database',
    'Enter the superuser (postgres) password you set when installing PostgreSQL 16.' + #13#10 +
    'TOS ERP will use it to create a dedicated database (the business DB password is randomly generated).');
  PgPasswordPage.Add('postgres password:', True);

  AdminPasswordPage := CreateInputQueryPage(PgPasswordPage.ID,
    'TOS ERP Administrator Password',
    'Set admin login password',
    'Set the administrator (admin) login password. Minimum 8 characters, recommend letters + digits.');
  AdminPasswordPage.Add('Admin password:', True);
  AdminPasswordPage.Add('Confirm password:', True);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;

  if PgWasMissing and (CurPageID = PgNotInstalledPage.ID) then begin
    MsgBox('Please install PostgreSQL 16 first, then run this installer again.', mbError, MB_OK);
    Result := False;
    Exit;
  end;

  if CurPageID = PgPasswordPage.ID then begin
    if Trim(PgPasswordPage.Values[0]) = '' then begin
      MsgBox('Please enter the PostgreSQL superuser password.', mbError, MB_OK);
      Result := False;
    end;
  end else if CurPageID = AdminPasswordPage.ID then begin
    if Length(AdminPasswordPage.Values[0]) < 8 then begin
      MsgBox('Admin password must be at least 8 characters.', mbError, MB_OK);
      Result := False;
    end else if AdminPasswordPage.Values[0] <> AdminPasswordPage.Values[1] then begin
      MsgBox('The two passwords do not match.', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function RunPostInstall(): Boolean;
var
  ResultCode: Integer;
  Params: String;
begin
  ResultCode := -1;
  Params := '/c ""' + ExpandConstant('{app}\deploy\post_install.bat') + '"' +
            ' "' + PgPasswordPage.Values[0] + '"' +
            ' "' + AdminPasswordPage.Values[0] + '"' +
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

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep <> ssPostInstall then
    Exit;
  if PgBinDir = '' then
    FindPostgreSQL(PgBinDir, PgServiceName);
  if not RunPostInstall() then
  begin
    MsgBox('La configuracion del sistema fallo.' + #13#10 +
           'Revise los logs en ' + ExpandConstant('{app}') + '\logs' + #13#10 +
           'y vuelva a ejecutar el instalador.',
           mbError, MB_OK);
    RaiseException('post_install.bat failed');
  end;
end;
