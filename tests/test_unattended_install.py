"""无人值守安装（静默安装）参数守卫：/ROLE=、/PRINTHOST=、/PGPASSWORD=。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _iss() -> str:
    return (ROOT / "deploy/NovaPOS.iss").read_text(encoding="utf-8")


def _docs() -> str:
    return (ROOT / "docs/UNATTENDED_INSTALL.md").read_text(encoding="utf-8")


def test_installer_parses_unattended_parameters():
    iss = _iss()
    assert "RoleParam" in iss and "PrintHostParam" in iss
    assert "'/ROLE='" in iss
    assert "'/PRINTHOST='" in iss
    assert "'/PGPASSWORD='" in iss
    # 静默安装必填校验
    assert "WizardSilent and (PgPasswordParam = '')" in iss
    assert "(RoleParam = 'client') and (PrintHostParam = '')" in iss
    assert "RoleParam <> 'host'" in iss and "RoleParam <> 'client'" in iss and "RoleParam <> 'none'" in iss
    for msg in ("/PGPASSWORD=", "/PRINTHOST=", "/ROLE="):
        assert msg in iss


def test_print_agent_gating_uses_want_print_agent_instead_of_tasks():
    iss = _iss()
    # 任务页勾选只作为交互安装的后备；/ROLE= 通过函数接管所有打印代理入口
    assert "Tasks: printagent" not in iss
    for marker in (
        '; Check: WantPrintAgent',
        '; Check: IsPrintHost',
        '; Check: IsPrintClient',
        '; Check: HasPrintAgentInstalled',
    ):
        assert marker in iss
    assert iss.count("Check: WantPrintAgent") == 4  # Files / Icons / Run(自启) / Run(doctor)
    assert "function WantPrintAgent(): Boolean;" in iss
    assert "function HasPrintAgentInstalled(): Boolean;" in iss
    # 卸载时不再依赖 IsTaskSelected
    assert 'RunOnceId: "StopPrintAgent"; Check: HasPrintAgentInstalled' in iss
    # /ROLE= 优先逻辑
    assert "if RoleParam = 'none' then" in iss
    assert "else if (RoleParam = 'host') or (RoleParam = 'client') then" in iss
    assert "if RoleParam = 'host' then" in iss
    assert "if RoleParam = 'client' then" in iss


def test_client_role_writes_host_file_in_silent_install():
    iss = _iss()
    prep = iss[iss.index("function PrepareToInstall"):iss.index("function RunPostInstall")]
    assert "novapos-print-host.txt" in prep
    assert "IsIPv4(PrintHostParam)" in prep
    assert "SaveStringToFile(HostFile, PrintHostParam, False)" in prep
    assert "Falta la IP de la PC con la impresora" in prep
    # 交互安装的输入页支持预填 /PRINTHOST=
    assert "PrintHostPage.Values[0] := PrintHostParam" in iss


def test_unattended_install_docs_cover_all_roles_and_requirements():
    doc = _docs()
    for needle in (
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/PGPASSWORD=",
        "/ROLE=host",
        "/ROLE=client",
        "/ROLE=none",
        "/PRINTHOST=192.168.0.8",
        "NovaPOS-Backend",
        "post_install.log",
        "superadmin.txt",
        "lan_info.txt",
        "Start-Process",
    ):
        assert needle in doc, f"UNATTENDED_INSTALL.md 缺少 {needle}"
    acceptance = (ROOT / "docs/WINDOWS_INSTALL_ACCEPTANCE.md").read_text(encoding="utf-8")
    assert "docs/UNATTENDED_INSTALL.md" in acceptance


def test_rescue_password_is_preserved_on_upgrade_in_both_install_scripts():
    """升级时 .env 与 superadmin.txt 必须沿用旧救场密码，避免文件与账号密码不一致。"""
    for rel in ("deploy/post_install.bat", "deploy/install_all.bat"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "TK_SUPERADMIN_PASSWORD=" in text, rel
        assert r'if exist "%INSTALL_DIR%\.env"' in text, rel
        assert 'if defined OLD_SUPER set "SUPER_PASS=!OLD_SUPER!"' in text, rel


def test_print_agent_start_waits_for_ports_before_doctor():
    """代理刚拉起时端口尚未监听，必须等就绪后再让安装器跑 doctor，避免误报。"""
    text = (ROOT / "print-agent/windows/install-autostart.ps1").read_text(encoding="utf-8-sig")
    assert "Wait-PortListening 8899 15" in text
    assert "Wait-PortListening $relayPort 15" in text


def test_printhost_parameter_prefix_is_parsed_with_full_length():
    """'/PRINTHOST=' 是 11 个字符；少算一位会导致 /ROLE=client 永远说缺少主机 IP。"""
    iss = _iss()
    assert "CompareText(Copy(S, 1, 11), '/PRINTHOST=') = 0" in iss
    assert "PrintHostParam := Trim(Copy(S, 12, Length(S)))" in iss


def test_installer_resets_doctor_log_for_fresh_summary():
    iss = _iss()
    doctor = (ROOT / "print-agent/windows/doctor.ps1").read_text(encoding="utf-8-sig")
    assert "-Quiet -FreshLog -LogPath" in iss
    assert "[switch]$FreshLog" in doctor
    assert "if ($FreshLog)" in doctor


def test_windows_print_agent_ps1_files_use_utf8_bom():
    """Windows PowerShell 5.1 不带 BOM 会按 ANSI 解析含中文的脚本，可能直接语法报错。"""
    for ps1 in sorted((ROOT / "print-agent/windows").glob("*.ps1")):
        assert ps1.read_bytes()[:3] == b"\xef\xbb\xbf", ps1.name


def test_installer_resets_print_role_log_before_each_run():
    iss = _iss()
    role = (ROOT / "print-agent/windows/configure-role.ps1").read_text(encoding="utf-8-sig")
    lines = [line for line in iss.splitlines() if "configure-role.ps1" in line and line.lstrip().startswith("Filename:")]
    assert len(lines) == 2
    for line in lines:
        assert "-FreshLog -LogPath" in line
        assert "print-role.log" in line
    assert any("-Role host" in line and "-FreshLog" in line for line in lines)
    assert any("-Role client" in line and "-FreshLog" in line for line in lines)
    assert "[switch]$FreshLog" in role
    assert "if ($FreshLog -and $LogPath" in role


def test_internal_run_steps_are_not_postinstall_checkboxes():
    """内部 PowerShell 步骤加 postinstall 会变成完成页可选复选框，甚至被用户取消跳过。"""
    iss = _iss()
    run_sec = iss.split("[Run]", 1)[1].split("[UninstallRun]", 1)[0]
    for line in run_sec.splitlines():
        if "powershell.exe" in line or "Webview2Setup.exe" in line:
            assert "postinstall" not in line
