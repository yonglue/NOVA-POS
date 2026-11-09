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
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"; Flags: checkedonce

[Files]
Source: "..\dist\TOSERP\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\scripts\*"; DestDir: "{app}\scripts"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "post_install.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "backup_daily.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "install_service.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "uninstall_service.bat"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "nssm_setup.md"; DestDir: "{app}\deploy"; Flags: ignoreversion
Source: "nssm.exe"; DestDir: "{app}\nssm"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\deploy\post_install.bat"; Parameters: """{code:GetPgPassword}"" ""{code:GetAdminPassword}"" ""{app}"""; StatusMsg: "Configuring system (~30s)..."; Flags: runhidden waituntilterminated; Check: IsPostgreSqlInstalled

[UninstallRun]
Filename: "{app}\nssm\nssm.exe"; Parameters: "stop TOS-ERP-Backend"; Flags: runhidden; RunOnceId: "StopService"
Filename: "{app}\nssm\nssm.exe"; Parameters: "remove TOS-ERP-Backend confirm"; Flags: runhidden; RunOnceId: "RemoveService"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""TOS-ERP-8000"""; Flags: runhidden; RunOnceId: "RemoveFirewall"
Filename: "schtasks"; Parameters: "/Delete /TN ""TOS-ERP-Backup"" /F"; Flags: runhidden; RunOnceId: "RemoveTask"

[Code]
var
  PgPasswordPage: TInputQueryWizardPage;
  AdminPasswordPage: TInputQueryWizardPage;
  PgNotInstalledPage: TOutputMsgWizardPage;
  PgWasMissing: Boolean;

function IsPostgreSqlInstalled(): Boolean;
begin
  Result := FileExists('C:\Program Files\PostgreSQL\16\bin\psql.exe');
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
