# NOVA POS print-agent

浏览器不能静默打印；本代理在收银机上常驻，把 80mm POS 小票按 42 列 ESC/POS、
A4 订单/送货单 PDF 写入本机打印队列，前端通过 `ws://127.0.0.1:8899` 调用。

## 运行

```bash
cd print-agent
npm install
npm start          # 启动代理
npm test           # 直接打印一张测试小票
```

日志同时写到 `agent.log`（超过 1 MB 轮转为 `agent.log.1`），运行中的 PID 写入
`agent.pid`，供停止/卸载脚本使用。

## 配置 `agent.config.json`

| 字段 | 说明 |
|---|---|
| `port` | WebSocket 端口，默认 8899（只绑定 127.0.0.1） |
| `printerName` | 80mm 热敏队列名；留空则优先匹配含 `POS-80` 的队列，再模糊匹配 `POS` / `thermal` / `80mm` |
| `pdfPrinterName` | A4 队列名；留空用系统默认非热敏队列，只有一台非热敏队列时自动选，多台且无默认时必须显式配置；不会回退到 POS-80 |
| `lineWidth` | 小票列宽，默认 42 |
| `encoding` | 字符编码，默认 `CP850`（西语重音） |

查看本机队列名：macOS `lpstat -p`，Windows `Get-Printer | Select-Object Name, PortName`。

## A4 PDF 静默打印

代理 1.2.0 起支持 `type: "print_pdf"`，前端把 A4 PDF 转 base64 后发给本机队列，不再打开浏览器：

```json
{ "type": "print_pdf", "data": { "data": "<base64>", "filename": "pedido.pdf" } }
```

- 成功：`{ "type": "print_result", "success": true, "printer": "EPSON_L3250_Series" }`
- 失败：`{ "type": "print_result", "success": false, "error": "..." }`
- 状态：`hello` / `status` 里带 `pdfPrinter`、`pdfPrinterState`、`pdfPrinterReady`
- macOS 用 `lp -d <queue> -o media=A4`；Windows 用 `pdf-to-printer`（内置 SumatraPDF）
- 最大 25 MB，校验 `%PDF-` 头；A4 队列未配置/离线时前端自动降级为预览或下载
- 多台办公打印机且没有系统默认时，必须在 `agent.config.json` 写 `pdfPrinterName`
- 不会自动选 `Microsoft Print to PDF`、`OneNote`、`Fax` 等虚拟队列；选到它们不会出纸

## 前端

`frontend/src/composables/usePrintAgent.js` 的 `PRINT_ENABLED` 控制是否连接代理；
代理未启动、A4 队列未就绪或打印失败时，前端会提示并降级为浏览器打印。

## Windows

USB 打印机走 Winspool 的 **RAW** 队列，不发经过驱动重排的文档：

```powershell
Get-Printer | Select-Object Name, DriverName, PortName
cd print-agent
npm install
npm start
```

`agent.js` 在 Windows 上调用 `windows/raw-print.ps1`（内置 C# P/Invoke），把同一份
CP850 ESC/POS 字节直接写入队列；队列名同样自动匹配 `POS-80`，可在 `agent.config.json` 覆盖。
需要 PowerShell 5.1+（Windows 10/11 自带）。

自启动（当前用户，不需要管理员）：

```powershell
install-autostart.bat     # 写 Startup 快捷方式并立即启动
uninstall-autostart.bat   # 移除快捷方式并停止代理
```

不装 Windows 服务：服务运行在 Session 0，无法可靠访问登录用户的 USB 打印队列。
Windows 安装器构建会生成包含 Node 运行时的 print-agent payload，并提供可选安装任务；独立手动运行源码仍需本机安装 Node。构建产物位于 `dist/`，不会随源码仓库保存。

## 多台收银机共用一台 USB 热敏机（9100 中继）

前端固定连 `ws://127.0.0.1:8899`，代理只绑 `127.0.0.1`，所以**每台机器都必须各跑一份
agent**，能共享的只有物理打印机。不要走 Windows 共享打印：它依赖 SMB + RPC +
主机账户，容易触发账户锁定，也留不下可预测的故障现场。

推荐拓扑：

```
收银机 A ─┐
收银机 B ─┼─ TCP 9100（RAW）─→ 主机 relay.js ─→ 主机本机队列 ─→ USB 热敏机
主机(USB) ┘
```

**主机（USB 直连那台）**

1. `agent.config.json` 打开中继：

```json
{
  "relayEnabled": true,
  "relayPort": 9100,
  "relayPrinter": "PrinterPOS-80"
}
```

2. 主机本机队列必须能在 `Get-Printer` 里看到（示例：`PrinterPOS-80`，驱动
   `Generic / Text Only`，端口 `USB001`）。中继就是往它写 RAW 数据。
3. 放行入站端口（管理员）：`New-NetFirewallRule -DisplayName "NOVA Print Relay 9100" -Direction Inbound -Protocol TCP -LocalPort 9100 -Action Allow`
4. 自启与代理同一套：`install-autostart.bat` 生成的快捷方式执行 `start-agent.vbs`，
   该脚本会同时拉起 `agent.js` 和 `relay.js`。

**客户端（其余收银机）**

保持 `relayEnabled: false`（默认），跑一次：

```powershell
setup-network-printer.bat 192.168.0.8
```

脚本会注册 `Generic / Text Only` 驱动、建 TCP/IP RAW 端口 `NOVA_RELAY_9100`、
建队列 `POS-80`，并打一张自检页。队列名与 `agent.js` 的自动匹配规则一致，
代理启动后会解析到 `POS-80`，无需改代码。

**验收与常见坑**

- `Test-NetConnection <主机IP> -Port 9100` 必须 `TcpTestSucceeded: True`
- `netstat -ano | findstr "8899 9100"` 在主机上应同时看到两个 LISTENING
- 队列端口必须是 `NOVA_RELAY_9100`，若是 `USB001` 或带反斜杠的共享路径，说明队列建错了，
  任务会被静默丢弃
- 中继日志在 `relay.log`，每次打印一行 `✅ 中继打印 N 字节`
- 主机关机 / 休眠则客户端打不了；打印失败不挡结单，单据照常入账
- 彻底摆脱主机依赖的硬件方案：USB 打印服务器或带网口的热敏机，各机直接用 TCP/IP

**安装器集成（推荐路径，别再手敲命令）**

`deploy/NovaPOS.iss` 已经把上面的手工步骤全部内置，安装员在向导里只需做一个选择：

- 任务页勾选 `Impresión de tickets` 后：
  - 这台机器插着 USB 热敏机 → 再勾 `Esta PC tiene la impresora térmica USB (servidor de impresión)`，
    向导里的 IP 页会自动跳过；
  - 其余收银机 → 在 `IP de la PC con la impresora` 填主机 IP（如 `192.168.0.8`）。
- 安装结束前自动依次执行（日志在 `{app}\logs\`）：

| 脚本 | 作用 | 日志 |
|---|---|---|
| `windows\configure-role.ps1` | 按角色写 `agent.config.json`、探测主机队列、放行 9100、建客户端端口与队列 | `print-role.log` |
| `windows\install-autostart.ps1` | 装登录自启快捷方式并立刻拉起 | `print-agent-install.log` |
| `windows\doctor.ps1` | 9 项自检，失败时由安装器弹窗点名 | `print-agent-doctor.log` |

- 升级时 `agent.config.json` 会被备份并还原，主机上的 `relayEnabled: true` 不会被冲掉。
- 自检结论同时写入 `{app}\instance\print_diag.json` 的 `doctor` 字段，后续可由前端读取。
- 现场排查只需一句：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\NovaPOS\print-agent\windows\doctor.ps1
```

## macOS 自启动

```bash
macos/install-autostart.sh
macos/uninstall-autostart.sh
```

安装为 `~/Library/LaunchAgents/com.tos.printagent.plist`，日志在
`~/Library/Logs/tos-print-agent.out.log` 和代理目录的 `agent.log`。
