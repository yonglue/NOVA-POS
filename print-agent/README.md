# NOVA POS print-agent

浏览器不能静默打印；本代理在收银机上常驻，把 POS 小票按 42 列 ESC/POS
写入本机打印队列，前端通过 `ws://127.0.0.1:8899` 调用。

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
| `printerName` | 打印机队列名；留空则优先匹配含 `POS-80` 的队列，再模糊匹配 `POS` / `thermal` / `80mm` |
| `lineWidth` | 小票列宽，默认 42 |
| `encoding` | 字符编码，默认 `CP850`（西语重音） |

查看本机队列名：macOS `lpstat -p`，Windows `Get-Printer | Select-Object Name, PortName`。

## 前端

`frontend/src/composables/usePrintAgent.js` 的 `PRINT_ENABLED` 控制是否连接代理；
代理未启动或打印失败时，前端会提示并降级为浏览器打印。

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

## macOS 自启动

```bash
macos/install-autostart.sh
macos/uninstall-autostart.sh
```

安装为 `~/Library/LaunchAgents/com.tos.printagent.plist`，日志在
`~/Library/Logs/tos-print-agent.out.log` 和代理目录的 `agent.log`。
