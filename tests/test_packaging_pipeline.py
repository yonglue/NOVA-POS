"""Windows 打包流水线配置守卫：WebView2 兜底、可选代码签名、验收清单。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_installer_bundles_webview2_bootstrapper_when_available():
    iss = _read("deploy/NovaPOS.iss")
    assert "#ifdef WebView2Bootstrapper" in iss
    assert 'Source: "redist\\MicrosoftEdgeWebview2Setup.exe"' in iss
    assert "IsWebView2Missing" in iss
    assert "{#WEBVIEW2_GUID}" in iss
    # Files 与 Run 两处都要有引导程序
    assert iss.count("#ifdef WebView2Bootstrapper") == 2

    bat = _read("deploy/build_setup.bat")
    assert "MicrosoftEdgeWebview2Setup.exe" in bat
    assert "/DWebView2Bootstrapper=1" in bat


def test_ci_downloads_bootstrapper_and_passes_define():
    ci = _read(".github/workflows/windows-build.yml")
    assert "MicrosoftEdgeWebview2Setup.exe" in ci
    assert "go.microsoft.com/fwlink/p/?LinkId=2124703" in ci
    assert "$env:WV2_BOOTSTRAPPER -eq \"1\"" in ci
    assert '"/DWebView2Bootstrapper=1"' in ci
    assert '"/DMyAppVersion=$env:APP_VERSION"' in ci


def test_ci_has_optional_signing_hook():
    ci = _read(".github/workflows/windows-build.yml")
    assert "WIN_CERT_PFX_BASE64: ${{ secrets.WIN_CERT_PFX_BASE64 }}" in ci
    assert "WIN_CERT_PASSWORD: ${{ secrets.WIN_CERT_PASSWORD }}" in ci
    assert ci.count("if: ${{ env.WIN_CERT_PFX_BASE64 != '' }}") == 2
    assert "deploy/sign_windows.ps1" in ci
    # 签名在 PyInstaller 之后、Inno 打包之前；安装包签名在 Compile 之后、Checksums 之前
    assert ci.index("Sign application binary") < ci.index("Compile installer")
    assert ci.index("Compile installer") < ci.index("Sign installer") < ci.index("Checksums")


def test_sign_script_uses_signtool_sha256_timestamp():
    ps1 = _read("deploy/sign_windows.ps1")
    assert "signtool.exe" in ps1
    assert "/fd sha256" in ps1
    assert "/tr $TimestampUrl" in ps1
    assert "Remove-Item -LiteralPath $tempPfx" in ps1


def test_acceptance_checklist_doc_exists():
    doc = _read("docs/WINDOWS_INSTALL_ACCEPTANCE.md")
    for section in ("全新安装", "打印", "升级", "回滚", "卸载"):
        assert section in doc
    assert "WIN_CERT_PFX_BASE64" in doc
    assert "TK_UPDATE_CHECK_DISABLED" in doc


def test_ci_publishes_on_tag_and_keeps_dispatch_as_draft():
    """打 v4.* tag 推送 → 正式 Release；手动 workflow_dispatch → 只出 Draft。"""
    ci = _read(".github/workflows/windows-build.yml")
    assert "$env:GITHUB_REF_TYPE -eq \"tag\"" in ci
    assert "$tag = $env:GITHUB_REF_NAME" in ci
    assert "gh release create $tag --verify-tag --title $title --generate-notes" in ci
    assert '--notes "Windows x64 installer (draft)." --draft' in ci
    assert "Release published:" in ci
    # 发布步骤在检查和工作流里都在，且 Publish 同时覆盖两条分支
    assert ci.index("if ($isDraft)") < ci.index("--verify-tag")
    assert "workflow_dispatch:" in ci and "tags:" in ci


def test_release_docs_describe_tag_publish_flow():
    readme = _read("packaging/README.md")
    assert "scripts/bump_version.py" in readme
    assert "git push --follow-tags" in readme
    assert "--verify-tag" in readme or "正式" in readme
