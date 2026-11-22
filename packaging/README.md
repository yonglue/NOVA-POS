# Print agent packaging

The agent is a small local WebSocket service (`ws://127.0.0.1:8899`) that turns
POS receipt payloads into 42-column ESC/POS bytes. It runs in the logged-in
user's session, not as a Windows service; services in Session 0 cannot reliably
reach the user's USB printer queue.

## Windows x64 portable build

```bash
packaging/build-windows-portable.sh
```

Result:

- `dist/win/tos-print-agent-win64/` — folder with `agent.js`, `windows/`,
  `node_modules/` and a portable `node/node.exe`
- `dist/tos-print-agent-win64.zip` — same folder zipped for a quick field test

The bundle embeds Node, so the shop PC does not need Node installed. Dependencies
are pure JS (`ws`, `iconv-lite`); no native rebuild is required.

## Windows installer skeleton

`packaging/tos-print-agent.iss` is an Inno Setup 6 script:

```bash
# On macOS/Linux or Git Bash:
packaging/build-windows-portable.sh

# Then on Windows with Inno Setup 6:
iscc packaging\tos-print-agent.iss
```

It installs per-user into `%LOCALAPPDATA%\TOS ERP\PrintAgent` (no admin prompt),
creates an optional Startup shortcut, launches the agent after install, and
stops it on uninstall. Compilation and install must still be tested on a real
Windows machine before release.

Not done yet: code signing, auto-update, crash reporting. Unsigned installers
will trigger SmartScreen until a certificate is added.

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
