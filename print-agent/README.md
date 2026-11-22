# TOS print-agent（macOS 开发版）

浏览器不能静默打印；本代理在收银机上常驻，把 POS 小票按 42 列 ESC/POS
写入本机打印队列，前端通过 `ws://127.0.0.1:8899` 调用。

## 运行

```bash
cd print-agent
npm install
npm start          # 启动代理
npm test           # 直接打印一张测试小票
```

## 配置 `agent.config.json`

| 字段 | 说明 |
|---|---|
| `port` | WebSocket 端口，默认 8899（只绑定 127.0.0.1） |
| `printerName` | 打印机队列名；留空则优先匹配含 `POS-80` 的队列，再模糊匹配 `POS` / `thermal` / `80mm` |
| `lineWidth` | 小票列宽，默认 42 |
| `encoding` | 字符编码，默认 `CP850`（西语重音） |

查看本机队列名：`lpstat -p`。

## 前端

`frontend/src/composables/usePrintAgent.js` 的 `PRINT_ENABLED` 控制是否连接代理；
代理未启动或打印失败时，前端会提示并降级为浏览器打印。

## Windows

USB 打印机走 Winspool 的 **RAW** 队列，不发经过驱动重排的文档：

```powershell
# 查看队列名
Get-Printer | Select-Object Name, DriverName, PortName

cd print-agent
npm install
npm start
```

`agent.js` 在 Windows 上调用 `windows/raw-print.ps1`（内置 C# P/Invoke），把同一份
CP850 ESC/POS 字节直接写入队列；队列名同样自动匹配 `POS-80`，可在 `agent.config.json` 覆盖。
需要 PowerShell 5.1+（Windows 10/11 自带）。开机自启/安装包后续再做。
