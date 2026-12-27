# Print agent packaging

The agent is a small local WebSocket service (`ws://127.0.0.1:8899`) that turns
POS receipt payloads into 42-column ESC/POS bytes. It runs in the logged-in
user's session, not as a Windows service; services in Session 0 cannot reliably
reach the user's USB printer queue.

## Windows x64 portable build

```bash
packaging/build-windows-portable.sh
```

On a Windows build machine, use the PowerShell equivalent:

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\build-print-agent.ps1
```

Result:

- `dist/win/novapos-print-agent-win64/` — folder with `agent.js`, `windows/`,
  `node_modules/` and a portable `node/node.exe`
- `dist/novapos-print-agent-win64.zip` — same folder zipped for a quick field test

The bundle embeds Node, so the shop PC does not need Node installed. Dependencies
are pure JS (`ws`, `iconv-lite`); no native rebuild is required.

## Main NOVA POS installer integration

`deploy/NovaPOS.iss` includes the payload as an optional, default-checked
`printagent` task. `deploy/build_setup.bat` calls
`packaging/build-print-agent.ps1` automatically before ISCC. The main installer
copies `print-agent` to `{app}\print-agent`, then runs
`windows/install-autostart.ps1 -StartNow` as the original user to create a
Startup shortcut in that user's profile. No Windows service is installed.

## Windows installer skeleton

`packaging/tos-print-agent.iss` is an Inno Setup 6 script:

```bash
# On macOS/Linux or Git Bash:
packaging/build-windows-portable.sh

# Then on Windows with Inno Setup 6:
iscc packaging\tos-print-agent.iss
```

It installs per-user into `%LOCALAPPDATA%\NOVA POS\PrintAgent` (no admin prompt),
creates an optional Startup shortcut, launches the agent after install, and
stops it on uninstall. Compilation and install must still be tested on a real
Windows machine before release.

Code signing: `.github/workflows/windows-build.yml` runs `deploy/sign_windows.ps1`
automatically when repository secrets `WIN_CERT_PFX_BASE64` / `WIN_CERT_PASSWORD`
are configured; unsigned installers will trigger SmartScreen until a certificate is
added. Not done yet: silent auto-update (only the update check + download link in
Settings → Sistema), crash reporting, and real-hardware acceptance — see
`docs/WINDOWS_INSTALL_ACCEPTANCE.md`.

## macOS LaunchAgent

```bash
print-agent/macos/install-autostart.sh
print-agent/macos/uninstall-autostart.sh
```

The LaunchAgent is `~/Library/LaunchAgents/com.tos.printagent.plist`, logs go to
`~/Library/Logs/tos-print-agent.out.log` and `agent.log` in the agent folder.
For a packaged `.app`/`.pkg`, `NODE_BIN` must point at the bundled Node binary.

## Runtime files

- `agent.log` — rotating log (1 MB + `.1`)
- `agent.pid` — PID of the running agent, used by stop/uninstall scripts

## Verification status

- macOS: real POS-80 queue, silent print verified
- Windows: Winspool RAW path verified to the spooler in a VM; the VM's
  PDF/virtual queue consumed RAW bytes, so a real USB printer on a real Windows
  PC is still required for the final paper test
- Windows autostart/installer scripts: written but not yet executed on Windows

## Release flow（版本号与正式发布）

版本号的唯一来源是 `app/__init__.py` 的 `__version__`（`frontend/package.json`、
`package-lock.json`、`sw.js` 的 `CACHE_VERSION`、`manifest.json` 与 `index.html` 的 `?v=`、
`deploy/backup_pre_upgrade.ps1` 都必须跟它一致，`tests/test_version_consistency.py` 会检查）。

发版只需一条命令（同步所有位置 + 提交 + 打 tag）：

```bash
python scripts/bump_version.py patch --commit-tag   # 也支持 minor / major / 4.13.0
git push --follow-tags
```

- **推送 `v4.*` tag**：触发 `windows-build.yml`，构建成功后自动创建**正式** GitHub Release
  （`gh release create $tag --verify-tag --title ... --generate-notes`，tag 即版本号如 `v4.12.9`）。
  客户端「设置 → Sistema → Buscar Actualizaciones」默认读取 `/releases/latest`，会立刻看到新版本。
- **手动 workflow_dispatch**：只生成 Draft Release（`v<version>-build.<run>`），不影响客户端更新提示，
  适合出候选包和验证流水线。
- 正式发布前按 `docs/WINDOWS_INSTALL_ACCEPTANCE.md` 在真机验收；正式发布后再升级版本号。
- 客户端比较的是主版本号（`X.Y.Z`），只 rebuild 同一个版本不会触发更新提示。
- 4.12.9+ 客户端支持应用内自动更新：设置页会直接下载正式 Release 的 `NovaPOS_Setup_<版本>.exe` 并按
  `SHA256SUMS.txt` 校验后静默升级（只认正式 Release，Draft 不触发；两者缺一只回退为外链下载）。
  实现与安全说明见 `docs/IN_APP_UPDATE.md`，真机验收项见 `docs/WINDOWS_INSTALL_ACCEPTANCE.md` 第 11 节。
