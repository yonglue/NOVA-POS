import { useI18n } from "../composables/useI18n";
import { ref } from "vue";

// 本地打印代理开关（print-agent/，默认 ws://127.0.0.1:8899）
// false 时前端只走浏览器打印；代理未启动/打印失败会自动降级。
export const PRINT_ENABLED = true;

// 全局单例状态
const isConnected = ref(false);
const isPrinting = ref(false);
const agentStatus = ref(null); // 代理最近一次上报的原始状态
const printerReady = ref(false); // 队列真的能出纸，才为 true
const printerName = ref(null);
const printerState = ref("unknown");
const pdfPrinterName = ref(null);
const pdfPrinterReady = ref(false);
const pdfPrinterState = ref("unknown");
const statusCheckedAt = ref(0);
const STATUS_TTL_MS = 60000;
let ws = null;
let reconnectTimer = null;
let heartTimer = null;
let currentResolve = null;
let currentReject = null;
let currentTimeoutId = null;
let jobQueue = Promise.resolve();
let statusWaiters = [];

const WS_URL = "ws://127.0.0.1:8899";

const { t } = useI18n();

const clearJobTimeout = () => {
  if (currentTimeoutId) {
    clearTimeout(currentTimeoutId);
    currentTimeoutId = null;
  }
};

const applyStatus = (msg) => {
  agentStatus.value = msg;
  printerName.value = msg.printer || null;
  printerState.value = msg.printerState || (msg.printer ? "unknown" : "no_printer");
  printerReady.value = Boolean(msg.printerReady);
  pdfPrinterName.value = msg.pdfPrinter || null;
  pdfPrinterState.value = msg.pdfPrinterState || (msg.pdfPrinter ? "unknown" : "no_printer");
  pdfPrinterReady.value = Boolean(msg.pdfPrinterReady);
  statusCheckedAt.value = Date.now();
  const waiters = statusWaiters;
  statusWaiters = [];
  waiters.forEach((resolve) => resolve(msg));
};

const resetStatus = () => {
  agentStatus.value = null;
  printerReady.value = false;
  printerName.value = null;
  printerState.value = "unknown";
  pdfPrinterReady.value = false;
  pdfPrinterName.value = null;
  pdfPrinterState.value = "unknown";
  statusCheckedAt.value = 0;
};

const connect = ({ reconnect = false } = {}) => {
  if (!PRINT_ENABLED) return; // 🚫 停用时不连 ws，避免每 5 秒重连噪音
  if (
    ws &&
    (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)
  )
    return;

  ws = new WebSocket(WS_URL);

  ws.onopen = () => {
    isConnected.value = true;
    if (reconnectTimer) clearTimeout(reconnectTimer);
    if (heartTimer) clearInterval(heartTimer);
    // 握手后主动要一次真实队列状态，不能把 open 当成可打印。
    ws.send(JSON.stringify({ type: "status" }));
    heartTimer = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "ping" }));
      }
    }, 5000);
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === "hello" || msg.type === "status") {
        applyStatus(msg);
        return;
      }
      if (msg.type === "print_result") {
        isPrinting.value = false;
        clearJobTimeout();
        if (currentResolve && currentReject) {
          // 成功必须回传 true：调用方用 `if (printed)` 判断是否已出纸，
          // 返回 undefined 会让它误判失败并再走一次 iframe 打印（同一单出两张）。
          if (msg.success) currentResolve(true);
          else currentReject(new Error(msg.error || t.value.common_ext.printFailed));
          currentResolve = null;
          currentReject = null;
        }
      }
    } catch (err) {}
  };

  ws.onerror = () => {
    // 本地打印代理没启动时，浏览器本身会记录一次连接失败；
    // 这里不再额外 console.error，避免控制台出现红色 JS 报错。
  };

  ws.onclose = () => {
    isConnected.value = false;
    resetStatus();
    if (heartTimer) clearInterval(heartTimer);
    clearJobTimeout();
    if (currentReject) {
      const reject = currentReject;
      currentResolve = null;
      currentReject = null;
      isPrinting.value = false;
      reject(new Error(t.value.common_ext.printAgentOffline));
    }
    if (reconnect) reconnectTimer = setTimeout(() => connect({ reconnect: true }), 5000);
  };
};

const reconnectNow = () => {
  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;
  connect({ reconnect: false });
};

const ensureConnection = (timeout = 2500) =>
  new Promise((resolve) => {
    if (isConnected.value) return resolve(true);
    connect({ reconnect: false });
    if (!ws) return resolve(false);
    let settled = false;
    let timer = null;
    const finish = (ok) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(ok);
    };
    timer = setTimeout(() => finish(false), timeout);
    ws.addEventListener("open", () => finish(true), { once: true });
    ws.addEventListener("close", () => finish(false), { once: true });
    ws.addEventListener("error", () => finish(false), { once: true });
  });

// 向代理要一次最新队列状态；超时则返回当前缓存，不清空旧值。
const requestStatus = (timeout = 1500) =>
  new Promise((resolve) => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return resolve(null);
    let timer = null;
    const done = (msg) => {
      clearTimeout(timer);
      resolve(msg);
    };
    timer = setTimeout(() => {
      statusWaiters = statusWaiters.filter((fn) => fn !== done);
      resolve(agentStatus.value);
    }, timeout);
    statusWaiters.push(done);
    ws.send(JSON.stringify({ type: "status" }));
  });

const isStatusFresh = () =>
  Boolean(printerReady.value) && Date.now() - statusCheckedAt.value < STATUS_TTL_MS;

// 状态灯用的健康检查：进 POS 就跑一次，之后按间隔重探，
// 这样换账号登录或代理被重启后，灯不会一直停在灰色。
let monitorTimer = null;
let monitorUsers = 0;
const PROBE_INTERVAL_MS = 30000;

const probeOnce = async () => {
  if (!PRINT_ENABLED) return;
  if (document.visibilityState === "hidden") return;
  if (isConnected.value && isStatusFresh()) return;
  if (isPrinting.value) return;
  await ensureConnection(2000);
  if (isConnected.value) await requestStatus(1200);
};

const startPrintAgentMonitor = () => {
  monitorUsers += 1;
  if (monitorTimer) return;
  probeOnce();
  monitorTimer = setInterval(probeOnce, PROBE_INTERVAL_MS);
};

const stopPrintAgentMonitor = () => {
  monitorUsers = Math.max(0, monitorUsers - 1);
  if (monitorUsers > 0) return;
  if (monitorTimer) clearInterval(monitorTimer);
  monitorTimer = null;
};

export function usePrintAgent() {
  // 不在页面加载时主动连 127.0.0.1:8899：代理没启动会持续产生红色
  // WebSocket 连接失败记录。改成第一次真正打印时再按需连接。
  const runSendJob = async (type, data, timeout = 10000) => {
    if (!PRINT_ENABLED) {
      return { success: false, disabled: true }; // resolve 避免 unhandled rejection
    }
    // 掉线后先重连一次，避免每次打印都直接降级到浏览器弹框。
    if (!isConnected.value) {
      reconnectNow();
      if (!(await ensureConnection())) {
        throw new Error(t.value.common_ext.printAgentOffline);
      }
    }
    return new Promise((resolve, reject) => {
      if (!isConnected.value) return reject(new Error(t.value.common_ext.printAgentOffline));
      isPrinting.value = true;
      currentResolve = resolve;
      currentReject = reject;
      try {
        ws.send(JSON.stringify({ type, data }));
      } catch (err) {
        isPrinting.value = false;
        currentResolve = null;
        currentReject = null;
        reject(err);
        return;
      }
      currentTimeoutId = setTimeout(() => {
        currentTimeoutId = null;
        if (isPrinting.value) {
          isPrinting.value = false;
          reject(new Error(t.value.common_ext.printTimeout));
          currentResolve = null;
          currentReject = null;
        }
      }, timeout);
    });
  };

  // 串行化任务：上一单没有结果/超时前，新任务不会覆盖 currentResolve/currentReject。
  const sendJob = (type, data, timeout = 10000) => {
    const job = jobQueue.then(() => runSendJob(type, data, timeout));
    jobQueue = job.catch(() => {});
    return job;
  };

  const printReceipt = (orderData) => sendJob("print", orderData);

  /** A4 PDF 静默打印：data: { data: base64, filename }，由本地代理送系统 PDF 队列。 */
  const printPdf = (pdf) => sendJob("print_pdf", pdf, 120000);

  /** PDF blob → base64 → 打印代理；报价单/报表等所有 A4 共用这一条路。 */
  const printPdfBlob = (blob, filename = "documento.pdf") =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error("No se pudo leer el PDF."));
      reader.onload = async () => {
        try {
          const data = String(reader.result || "").split(",")[1] || "";
          if (!data) throw new Error("PDF vacío.");
          const result = await printPdf({ data, filename });
          if (result?.disabled) throw new Error("PRINT_ENABLED=false");
          resolve(true);
        } catch (err) {
          reject(err);
        }
      };
      reader.readAsDataURL(blob);
    });

  /** 开钱箱：让打印代理发 ESC/POS 脉冲，不打印任何内容。 */
  const openDrawer = () => sendJob("drawer", {}, 6000);

  /** 80mm 位图（已废弃，仅保留旧客户端兼容）；data: { width_bytes, height, data: base64 } */
  const printBitmap = (bitmap) => sendJob("print_bitmap", bitmap, 15000);

  /** 80mm 价格标签：ESC/POS 文本 + 原生二维码/条码（不做位图）。 */
  const printLabel = (job) => sendJob("print_label", job, 15000);

  const checkConnection = async () => {
    const ok = await ensureConnection();
    if (!ok) {
      resetStatus();
      return false;
    }
    await requestStatus();
    return true;
  };

  const refreshStatus = async () => {
    const ok = await ensureConnection(2000);
    if (!ok) {
      resetStatus();
      return null;
    }
    return await requestStatus();
  };

  return {
    isConnected,
    isPrinting,
    agentStatus,
    printerReady,
    printerName,
    printerState,
    pdfPrinterReady,
    pdfPrinterName,
    pdfPrinterState,
    checkConnection,
    refreshStatus,
    printReceipt,
    printPdf,
    printPdfBlob,
    printBitmap,
    printLabel,
    openDrawer,
  };
}

export { startPrintAgentMonitor, stopPrintAgentMonitor };
