import { useI18n } from "../composables/useI18n";
import { ref } from "vue";

// 本地打印代理开关（print-agent/，默认 ws://127.0.0.1:8899）
// false 时前端只走浏览器打印；代理未启动/打印失败会自动降级。
export const PRINT_ENABLED = true;

// 全局单例状态
const isConnected = ref(false);
const isPrinting = ref(false);
let ws = null;
let reconnectTimer = null;
let heartTimer = null;
let currentResolve = null;
let currentReject = null;

const WS_URL = "ws://127.0.0.1:8899";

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
    heartTimer = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "ping" }));
      }
    }, 5000);
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === "print_result") {
        isPrinting.value = false;
        if (currentResolve && currentReject) {
          if (msg.success) currentResolve();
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
    if (heartTimer) clearInterval(heartTimer);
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
    const finish = (ok) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(ok);
    };
    const timer = setTimeout(() => finish(false), timeout);
    ws.addEventListener("open", () => finish(true), { once: true });
    ws.addEventListener("close", () => finish(false), { once: true });
    ws.addEventListener("error", () => finish(false), { once: true });
  });

// 状态灯用的健康检查：进 POS 就跑一次，之后按间隔重探，
// 这样换账号登录或代理被重启后，灯不会一直停在灰色。
let monitorTimer = null;
let monitorUsers = 0;
const PROBE_INTERVAL_MS = 30000;

const probeOnce = async () => {
  if (!PRINT_ENABLED) return;
  if (document.visibilityState === "hidden") return;
  if (isConnected.value || isPrinting.value) return;
  await ensureConnection(2000);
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

const { t } = useI18n();
export function usePrintAgent() {
  // 不在页面加载时主动连 127.0.0.1:8899：代理没启动会持续产生红色
  // WebSocket 连接失败记录。改成第一次真正打印时再按需连接。
  const sendJob = async (type, data, timeout = 10000) => {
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
      ws.send(JSON.stringify({ type, data }));
      setTimeout(() => {
        if (isPrinting.value) {
          isPrinting.value = false;
          reject(new Error(t.value.common_ext.printTimeout));
          currentResolve = null;
          currentReject = null;
        }
      }, timeout);
    });
  };

  const printReceipt = (orderData) => sendJob("print", orderData);

  /** 开钱箱：让打印代理发 ESC/POS 脉冲，不打印任何内容。 */
  const openDrawer = () => sendJob("drawer", {}, 6000);

  /** 80mm 位图（标签等）静默直打；data: { width_bytes, height, data: base64 } */
  const printBitmap = (bitmap) => sendJob("print_bitmap", bitmap, 15000);

  const checkConnection = async () => await ensureConnection();

  return { isConnected, isPrinting, printReceipt, printBitmap, openDrawer, checkConnection };
}

export { startPrintAgentMonitor, stopPrintAgentMonitor };
