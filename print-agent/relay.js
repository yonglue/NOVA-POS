/**
 * NOVA POS RAW 打印中继（仅 Windows）
 *
 * 用途：一台机器用 USB 直连热敏机（主机），其余收银机不再通过 Windows 共享
 * 打印（SMB / RPC / 账户锁定），而是建一个 TCP/IP 打印端口指向主机的 9100，
 * 由本中继收到 ESC/POS 原始字节后写入主机自己的打印队列。
 *
 * 开关：agent.config.json 里 "relayEnabled": true 才启动。
 * 在客户端机器上装着也没关系——开关关闭时本进程立即静默退出。
 */
const net = require("net");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFile } = require("child_process");
const util = require("util");

const LOG_FILE = path.join(__dirname, "relay.log");
const ROTATE_BYTES = 1024 * 1024;
const RAW_PRINT_PS1 = path.join(__dirname, "windows", "raw-print.ps1");

function appendLog(level, args) {
  const text = `${new Date().toISOString()} [${level}] ${util.format(...args)}\n`;
  try {
    if (fs.existsSync(LOG_FILE) && fs.statSync(LOG_FILE).size > ROTATE_BYTES) {
      fs.renameSync(LOG_FILE, `${LOG_FILE}.1`);
    }
    fs.appendFileSync(LOG_FILE, text);
  } catch {
    // 日志写不进去不能影响打印主流程。
  }
}

function log(...args) {
  console.log(...args);
  appendLog("INFO", args);
}

function logError(...args) {
  console.error(...args);
  appendLog("ERROR", args);
}

const DEFAULT_CONFIG = {
  relayEnabled: false,
  relayPort: 9100,
  relayPrinter: "PrinterPOS-80",
  relayIdleTimeoutMs: 3000,
};

function loadConfig() {
  const configPath = path.join(__dirname, "agent.config.json");
  if (!fs.existsSync(configPath)) return { ...DEFAULT_CONFIG };
  try {
    return { ...DEFAULT_CONFIG, ...JSON.parse(fs.readFileSync(configPath, "utf8")) };
  } catch (err) {
    logError(`⚠️  agent.config.json 解析失败，使用默认配置: ${err.message}`);
    return { ...DEFAULT_CONFIG };
  }
}

const CONFIG = loadConfig();

// 客户端机器上 relay 是关闭的：静默退出，不写日志、不占端口。
if (!CONFIG.relayEnabled) process.exit(0);

if (process.platform !== "win32") {
  logError("⚠️  打印中继目前只支持 Windows");
  process.exit(1);
}

const PORT = Number(CONFIG.relayPort) || 9100;
const PRINTER = String(CONFIG.relayPrinter || "PrinterPOS-80");
const IDLE_TIMEOUT_MS = Number(CONFIG.relayIdleTimeoutMs) || 3000;

function printRaw(buffer) {
  const tmp = path.join(
    os.tmpdir(),
    `nova-relay-${Date.now()}-${Math.random().toString(16).slice(2)}.bin`
  );
  fs.writeFileSync(tmp, buffer);
  execFile(
    "powershell.exe",
    [
      "-NoProfile",
      "-ExecutionPolicy",
      "Bypass",
      "-File",
      RAW_PRINT_PS1,
      "-PrinterName",
      PRINTER,
      "-FilePath",
      tmp,
    ],
    { timeout: 30000, windowsHide: true },
    (err, stdout, stderr) => {
      fs.unlink(tmp, () => {});
      const detail = (stderr || "").trim();
      if (err) {
        logError(`❌ 中继打印失败: ${detail || err.message}`);
      } else {
        log(`✅ 中继打印 ${buffer.length} 字节 → ${PRINTER}`);
      }
    }
  );
}

const server = net.createServer((socket) => {
  const chunks = [];
  let flushed = false;

  const flush = () => {
    if (flushed) return;
    flushed = true;
    const buffer = Buffer.concat(chunks);
    if (!buffer.length) return;
    printRaw(buffer);
  };

  socket.on("data", (chunk) => chunks.push(chunk));
  socket.on("end", flush);
  socket.on("close", flush);
  // 有的打印端口不主动断开：空闲超时后按当前收到的内容结算一次。
  socket.setTimeout(IDLE_TIMEOUT_MS, () => {
    flush();
    socket.destroy();
  });
  socket.on("error", () => {});
});

server.on("error", (err) => {
  logError(`❌ 中继监听失败: ${err.message}`);
  process.exit(1);
});

server.listen(PORT, "0.0.0.0", () => {
  log(`🔌 NOVA print relay listening on 0.0.0.0:${PORT} → ${PRINTER}`);
});
