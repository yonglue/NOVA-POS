/**
 * NOVA POS 本地打印代理
 *
 * 浏览器（POS 页）通过 ws://127.0.0.1:8899 发送结构化小票或 A4 PDF；
 * 本代理负责把 80mm 数据排成 42 列 ESC/POS 文本，或把 PDF 送系统 A4 队列。
 * 浏览器本身无法静默打印，这个常驻小服务就是补这一块。
 *
 * 当前实现：macOS 用 lp -o raw；Windows 用 Winspool RAW 队列
 * （windows/raw-print.ps1），两端共用同一份 ESC/POS 渲染结果。
 */
const { WebSocketServer } = require("ws");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");
const iconv = require("iconv-lite");
const util = require("util");

const LOG_FILE = path.join(__dirname, "agent.log");
const PID_FILE = path.join(__dirname, "agent.pid");

// 自启动后没有控制台，日志同时写文件，便于现场排查。
function appendLog(level, args) {
  const text = `${new Date().toISOString()} [${level}] ${util.format(...args)}\n`;
  try {
    if (fs.existsSync(LOG_FILE) && fs.statSync(LOG_FILE).size > 1024 * 1024) {
      fs.renameSync(LOG_FILE, `${LOG_FILE}.1`);
    }
    fs.appendFileSync(LOG_FILE, text);
  } catch {
    // 日志目录不可写时不能影响打印主流程。
  }
}

const stdoutLog = console.log.bind(console);
const stderrLog = console.error.bind(console);
console.log = (...args) => {
  stdoutLog(...args);
  appendLog("INFO", args);
};
console.error = (...args) => {
  stderrLog(...args);
  appendLog("ERROR", args);
};

const DEFAULT_CONFIG = {
  port: 8899,
  printerName: "", // 留空则自动从系统队列里找 POS-80
  pdfPrinterName: "", // 留空则用系统默认 A4 打印机；不会回退到 POS-80
  lineWidth: 42,
  encoding: "CP850",
};

function loadConfig() {
  const configPath = path.join(__dirname, "agent.config.json");
  if (!fs.existsSync(configPath)) return { ...DEFAULT_CONFIG };
  try {
    return { ...DEFAULT_CONFIG, ...JSON.parse(fs.readFileSync(configPath, "utf8")) };
  } catch (err) {
    console.error(`⚠️  agent.config.json 解析失败，使用默认配置: ${err.message}`);
    return { ...DEFAULT_CONFIG };
  }
}

const CONFIG = loadConfig();
const LINE_WIDTH = Number(CONFIG.lineWidth) || 42;
const LEFT_PAD = "  ";
const PRINTER_ENCODING = CONFIG.encoding || "CP850";

// ───────────────────────── CP850 文本清洗与编码 ─────────────────────────
// 打印机代码页是 CP850（ESC t 2）。小票与标签都必须先清洗、再按同一代码页编码：
// 不能用 latin1 直发（西语重音会变成别的符号），也不能把 CP850 以外的字符
// （— • € emoji 等）原样丢给 iconv，否则会打出 "?"。
const CP850_TEXT_MAP = new Map([
  ["\u2014", "-"], // —
  ["\u2013", "-"], // –
  ["\u2212", "-"], // −
  ["\u2010", "-"],
  ["\u2011", "-"],
  ["\u201c", '"'],
  ["\u201d", '"'],
  ["\u201e", '"'],
  ["\u2018", "'"],
  ["\u2019", "'"],
  ["\u201a", "'"],
  ["\u2026", "..."],
  ["\u2022", "*"], // •
  ["\u20ac", "EUR"], // €
  ["\u2122", "TM"],
  ["\u00a9", "(c)"],
  ["\u00ae", "(R)"],
  ["\u2192", "->"],
  ["\u2190", "<-"],
  ["\u2713", "OK"],
  ["\u2714", "OK"],
  ["\u00a0", " "],
  ["\u200b", ""],
  ["\u200c", ""],
  ["\u200d", ""],
  ["\ufeff", ""],
]);

function isEncodableInPrinter(ch) {
  if (ch === "?") return true;
  const buf = iconv.encode(ch, PRINTER_ENCODING);
  return buf.length === 1 && buf[0] !== 0x3f;
}

/** 把任意文本清洗成打印机代码页可表示的文本；仍无法表示的字符退为 "?"。 */
function toPrinterText(input) {
  const text = String(input ?? "");
  let out = "";
  for (const ch of text) {
    if (ch.codePointAt(0) < 0x80) {
      out += ch;
      continue;
    }
    if (CP850_TEXT_MAP.has(ch)) {
      out += CP850_TEXT_MAP.get(ch);
      continue;
    }
    if (isEncodableInPrinter(ch)) {
      out += ch;
      continue;
    }
    // 尝试去重音（ą→a、ŕ→r 等 CP850 没收录的带音标字母）。
    const stripped = ch.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    if (stripped && stripped !== ch && [...stripped].every(isEncodableInPrinter)) {
      out += stripped;
      continue;
    }
    out += "?";
  }
  return out;
}

/** 所有 ESC/POS 字节流的唯一出口：清洗 + 代码页编码。 */
function encodeEscPos(text) {
  return iconv.encode(toPrinterText(text), PRINTER_ENCODING);
}

// ───────────────────────── 42 / 32 列排版 ─────────────────────────
// 80mm 默认 42 列，58mm 为 32 列；每次渲染按纸宽生成一组排版函数。
function makeLayout(width) {
  const cols = Math.max(20, Number(width) || LINE_WIDTH);
  const divider = (char = "-") => LEFT_PAD + char.repeat(cols) + "\n";

  const row = (left, right) => {
    let l = String(left ?? "");
    let r = String(right ?? "");
    if (r.length >= cols) r = r.slice(0, cols);
    const maxLeft = cols - r.length - 1;
    if (l.length > maxLeft) l = l.slice(0, maxLeft);
    const spaces = " ".repeat(Math.max(0, cols - l.length - r.length));
    return `${LEFT_PAD}${l}${spaces}${r}\n`;
  };

  const center = (text) => {
    let s = String(text ?? "").trim();
    if (!s) return "\n";
    let out = "";
    while (s.length > 0) {
      const chunk = s.slice(0, cols);
      s = s.slice(cols);
      const pad = Math.max(0, Math.floor((cols - chunk.length) / 2));
      out += `${LEFT_PAD}${" ".repeat(pad)}${chunk}\n`;
    }
    return out;
  };

  const line = (text) => `${LEFT_PAD}${String(text ?? "")}\n`;
  return { divider, row, center, line, width: cols };
}

function money(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "0,00";
  return n.toLocaleString("es-VE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

// ───────────────────────── 打印机发现 ─────────────────────────
function listPrintQueues() {
  if (process.platform === "win32") {
    try {
      const raw = execFileSync(
        "powershell.exe",
        ["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "Get-Printer | Select-Object -ExpandProperty Name"],
        { encoding: "utf8", timeout: 8000 }
      );
      return raw
        .split(/\r?\n/)
        .map((name) => name.replace(/\uFEFF/g, "").trim())
        .filter(Boolean);
    } catch (err) {
      console.error(`⚠️  无法读取 Windows 打印队列: ${err.message}`);
      return [];
    }
  }
  if (process.platform !== "darwin") return [];
  try {
    const raw = execFileSync("/usr/bin/lpstat", ["-p"], { encoding: "utf8", timeout: 5000 });
    return raw
      .split("\n")
      .map((rawLine) => rawLine.trim())
      .filter(Boolean)
      .map((rawLine) => {
        // 英文：printer POS-80 is idle...  西语：impresora ...  中文：打印机Printer_POS_80闲置...
        const cleaned = rawLine
          .replace(/^\s*(?:printer|impresora)\s+/i, "")
          .replace(/^\s*\S*?打印机/, "");
        const match = cleaned.match(/^[A-Za-z0-9][A-Za-z0-9._-]*/);
        return match ? match[0] : null;
      })
      .filter(Boolean);
  } catch (err) {
    console.error(`⚠️  无法读取打印队列: ${err.message}`);
    return [];
  }
}

function resolvePrinter() {
  const queues = listPrintQueues();
  if (CONFIG.printerName) {
    const exact = queues.find((q) => q === CONFIG.printerName);
    if (exact) return exact;
    console.warn(`⚠️  配置的打印机 "${CONFIG.printerName}" 不在系统队列里，改为自动匹配`);
  }
  const candidates = queues.filter((q) => /pos[-_]?80/i.test(q));
  if (candidates.length) return candidates[0];
  const fuzzy = queues.find((q) => /pos|thermal|80mm/i.test(q));
  if (fuzzy) return fuzzy;
  return null;
}

function defaultPrintQueue() {
  if (process.platform === "win32") {
    try {
      const raw = execFileSync(
        "powershell.exe",
        [
          "-NoProfile",
          "-ExecutionPolicy",
          "Bypass",
          "-Command",
          "$p = Get-CimInstance Win32_Printer | Where-Object { $_.Default -eq $true } | Select-Object -First 1; if ($p) { $p.Name }",
        ],
        { encoding: "utf8", timeout: 8000 }
      );
      return raw.replace(/\uFEFF/g, "").trim() || null;
    } catch (err) {
      console.error(`⚠️  无法读取 Windows 默认打印机: ${err.message}`);
      return null;
    }
  }
  if (process.platform === "darwin") {
    try {
      const raw = execFileSync("/usr/bin/lpstat", ["-d"], { encoding: "utf8", timeout: 5000 });
      // macOS 会按系统语言本地化这行（中文：系统默认目的位置：...），不能只匹英文。
      const line = raw.split(/\r?\n/).find((item) => /[:：]/.test(item));
      if (!line) return null;
      return line.split(/[:：]/).pop().trim() || null;
    } catch (err) {
      console.error(`⚠️  无法读取 macOS 默认打印机: ${err.message}`);
      return null;
    }
  }
  return null;
}

// A4 必须走真正的 A4/办公打印机，绝不能回退到 POS-80 热敏机。
function resolvePdfPrinter() {
  const queues = listPrintQueues();
  const isThermal = (name) => /pos[-_]?80|thermal|80mm/i.test(name);
  // Windows 的“打印到 PDF / OneNote / Fax”也会出现在队列里；它们不会出纸，不能当 A4 打印机。
  const isVirtual = (name) =>
    /microsoft print to pdf|onenote|fax|xps|adobe pdf|pdf creator|cutepdf/i.test(name);

  if (CONFIG.pdfPrinterName) {
    const exact = queues.find((q) => q === CONFIG.pdfPrinterName);
    if (exact) return exact;
    console.warn(`⚠️  配置的 A4 打印机 "${CONFIG.pdfPrinterName}" 不在系统队列里`);
    return null;
  }

  const defaultName = defaultPrintQueue();
  if (
    defaultName &&
    queues.includes(defaultName) &&
    !isThermal(defaultName) &&
    !isVirtual(defaultName)
  ) {
    return defaultName;
  }

  // 只有一台非热敏、非虚拟队列时才自动选它；多台办公打印机必须显式配置，避免打错机器。
  const candidates = queues.filter((q) => !isThermal(q) && !isVirtual(q));
  if (candidates.length === 1) return candidates[0];
  if (candidates.length > 1) {
    console.warn(
      `⚠️  发现多台 A4 候选打印机 (${candidates.join(", ")})，请在 agent.config.json 设置 pdfPrinterName`
    );
  }
  return null;
}

// 队列真实状态：lp 接受任务不等于能出纸，offline / disabled 必须提前暴露。
function readQueueState(name) {
  if (!name) return { state: "no_printer", ready: false, detail: "" };
  if (process.platform !== "darwin") {
    // Windows 由 Winspool 直接报错，这里不假装 ready，也不误判 offline。
    return { state: "unknown", ready: true, detail: "" };
  }
  try {
    // -l 才会输出 "警报/alert"；只看 lpstat -p 会把 offline 误判成 printing。
    const raw = execFileSync("/usr/bin/lpstat", ["-l", "-p", name], {
      encoding: "utf8",
      timeout: 5000,
    }).trim();
    // 先看警报/停用，再看 printing/idle，否则 "正在打印 + offline-report" 会误报成功。
    if (
      /offline|离线|desconectad|no conectad|offline-report|connecting-to-device/i.test(raw)
    )
      return { state: "offline", ready: false, detail: raw };
    if (/paused|暂停|已停用|disabled|禁用|停用|deshabilitad/i.test(raw))
      return { state: "disabled", ready: false, detail: raw };
    if (/printing|正在打印|imprimiendo/i.test(raw))
      return { state: "printing", ready: true, detail: raw };
    if (/idle|闲置|inactiv/i.test(raw))
      return { state: "idle", ready: true, detail: raw };
    return { state: "unknown", ready: false, detail: raw };
  } catch (err) {
    return { state: "error", ready: false, detail: err.message };
  }
}

function buildAgentStatus() {
  const name = resolvePrinter();
  const queue = readQueueState(name);
  const pdfPrinter = resolvePdfPrinter();
  const pdfQueue = readQueueState(pdfPrinter);
  return {
    printer: name || null,
    printerState: queue.state,
    printerReady: queue.ready,
    pdfPrinter: pdfPrinter || null,
    pdfPrinterState: pdfQueue.state,
    pdfPrinterReady: Boolean(pdfPrinter) && pdfQueue.ready,
    detail: queue.detail || "",
    platform: process.platform,
    version: "1.2.0",
    checkedAt: new Date().toISOString(),
  };
}

function assertPrinterReady(printer) {
  const queue = readQueueState(printer);
  if (!queue.ready) {
    throw new Error(`Impresora no disponible (${queue.state})`);
  }
}

// ───────────────────────── ESC/POS 渲染 ─────────────────────────
const THERMAL_TEMPLATE_BLOCKS = ["header", "meta", "items", "totals", "payments", "footer"];

/** 从 data.template 取启用的热敏区块（保持模板顺序）；无模板/全关 → null（走旧版式）。 */
function terminalTemplateBlocks(data) {
  const template = data && data.template;
  if (!template || !Array.isArray(template.blocks)) return null;
  const blocks = template.blocks.filter(
    (b) => b && b.enabled && THERMAL_TEMPLATE_BLOCKS.includes(b.type)
  );
  return blocks.length ? blocks : null;
}

/** 退款金额与净额口径：与前端 utils/print/receipt.js 保持一致。 */
function receiptRefundFigures(data, totalUsd, totalBs, scale) {
  const toNum = (value) => {
    const x = Number(value);
    return Number.isFinite(x) ? x : 0;
  };
  const firstValue = (...values) =>
    values.find((v) => v !== undefined && v !== null && v !== "");
  const d = data || {};
  const rawRefunded = toNum(
    firstValue(
      d.refunded_amount_usd,
      d.refundedAmountUsd,
      d.refunded_amount,
      d.refundedAmount,
      0,
    ),
  );
  const isFullRefund =
    String(d.status || "").toUpperCase() === "REFUNDED" ||
    String(d.refund_status || d.refundStatus || "").toUpperCase() === "FULL";
  const refundedUsd = Math.max(
    0,
    Math.min(totalUsd, rawRefunded > 0 ? rawRefunded : isFullRefund ? totalUsd : 0),
  );
  // 历史 total_bs 按退款后的净额等比例折算，避免汇率尾差。
  const refundedBs =
    totalUsd > 0 && totalBs > 0
      ? Math.round(((totalBs * refundedUsd) / totalUsd) * 100) / 100
      : Math.round(refundedUsd * scale * 100) / 100;
  const netTotalUsd = Math.max(0, Math.round((totalUsd - refundedUsd) * 100) / 100);
  const netTotalBs = Math.max(0, Math.round((totalBs - refundedBs) * 100) / 100);
  return {
    refundedUsd,
    refundedBs,
    netTotalUsd,
    netTotalBs,
    hasRefund: refundedUsd > 0.009,
  };
}

function renderReceipt(data) {
  const templateBlocks = terminalTemplateBlocks(data);
  if (templateBlocks) {
    return renderReceiptTemplate(data, templateBlocks, (data.template && data.template.settings) || {});
  }

  const width = data && data.paper === "thermal58" ? 32 : LINE_WIDTH;
  const { divider, row, center, line } = makeLayout(width);
  const n = (value) => {
    const x = Number(value);
    return Number.isFinite(x) ? x : 0;
  };
  const pick = (...values) => values.find((v) => v !== undefined && v !== null && v !== "");
  let s = "";
  s += "\x1B\x40"; // init
  s += "\x1B\x74\x02"; // CP850
  s += "\x1B\x4D\x00"; // Font A
  s += "\x1B\x33\x30"; // line spacing
  s += "\x1B\x4A\x20"; // feed before print
  s += "\x1B\x61\x00"; // left align

  const companyName = pick(data.company_name, data.companyName, "NOVA POS");
  const companyRif = pick(data.rif, data.companyRif, "");
  const companyAddress = pick(data.address, data.companyAddress, "");
  const companyPhone = pick(data.phone, data.companyPhone, "");

  s += center(companyName);
  if (companyRif) s += center(`RIF: ${companyRif}`);
  if (companyAddress) s += center(companyAddress);
  if (companyPhone) s += center(`Tel: ${companyPhone}`);

  const copyLabel = pick(data.copy_label, "");
  if (copyLabel) s += center(copyLabel);

  const docTitle = pick(data.document_title, "");
  if (docTitle) s += center(docTitle);

  // 与浏览器预览保持一致：只保留演练/测试票据的作废提示，内部单不再打 NON-fiscal 横幅。
  const isMock = Boolean(data.is_mock || data.mock);
  const isTest = Boolean(data.is_test);
  const fiscalWarning = isMock
    ? "MOCK · NO VÁLIDO COMO FACTURA"
    : isTest
      ? "PRUEBA · NO VÁLIDO COMO FACTURA"
      : "";
  if (fiscalWarning) s += center(fiscalWarning);

  // 离线排队的小票：必须和浏览器预览一样醒目提示“待同步”。
  const offlinePending = Boolean(data.offline_pending || data.offlinePending);
  const offlineNote = String(pick(data.offline_note, data.offlineNote, "") || "").trim();
  if (offlinePending || offlineNote) {
    s += "\x1B\x45\x01"; // bold
    s += center(offlineNote || "PENDIENTE DE SINCRONIZAR");
    s += "\x1B\x45\x00"; // bold off
  }
  s += divider("=");

  const noLabel = pick(
    data.document_no_label,
    data.document_kind === "FISCAL_INVOICE"
      ? "Factura N°:"
      : docTitle
        ? "Recibo N°:"
        : "Pedido:",
  );
  const docNo = pick(data.fiscal_invoice_no, data.order_no, "-");

  s += row(noLabel, docNo);
  if (data.fiscal_control_no) s += row("Control N°:", data.fiscal_control_no);
  if (data.fiscal_serial) s += row("Máquina:", data.fiscal_serial);
  if (data.date) s += row("Fecha:", data.date);
  if (data.print_time) s += row("Impreso:", data.print_time);
  s += row("Cliente:", pick(data.client_name, "Cliente general"));
  if (data.client_rif) s += row("RIF:", data.client_rif);
  if (data.cashier || data.operator) s += row("Cajero:", pick(data.cashier, data.operator));
  s += divider("-");

  const rate = n(pick(data.exchange_rate, data.bcv_rate, 0));
  const scale = rate > 0 ? rate : 1;
  const items = Array.isArray(data.items) ? data.items : [];

  for (const item of items) {
    const qty = n(pick(item.quantity, item.qty, 1));
    const priceUsd = n(pick(item.price, item.unit_price, item.price_usd, 0));
    const lineTotalUsd = n(
      pick(item.amount, item.subtotal_usd, item.total, priceUsd * qty),
    );
    const priceBs = priceUsd * scale;
    const lineTotalBs = lineTotalUsd * scale;
    const qtyLabel = Number.isInteger(qty) ? String(qty) : money(qty);
    const unit = pick(item.unit_label, item.unit, "");
    const calcLeft = `  ${qtyLabel}${unit ? " " + unit : ""} × Bs. ${money(priceBs)}`;

    let name = String(item.name || item.code || "Producto").trim();
    if (name.length <= width) s += line(name);
    else {
      s += line(name.slice(0, width));
      name = name.slice(width);
      while (name.length) {
        s += line("  " + name.slice(0, width - 2));
        name = name.slice(width - 2);
      }
    }
    s += row(calcLeft, `Bs. ${money(lineTotalBs)}`);
  }
  if (!items.length) s += center("Sin artículos");

  s += divider("-");

  const grossUsd = n(pick(data.gross_amount_usd, data.grossAmountUsd, 0));
  const discountUsd = n(pick(data.discount_amount_usd, data.discountAmountUsd, 0));
  const discountPct = n(pick(data.client_discount_percent, data.clientDiscountPercent, 0));
  const baseUsd = n(pick(data.base_usd, data.baseAmountUsd, 0));
  const taxUsd = n(pick(data.tax_usd, data.taxAmountUsd, 0));
  const igtfUsd = n(pick(data.igtf_amount_usd, data.igtfAmountUsd, data.igtf_usd, 0));
  const totalUsd = n(pick(data.total_usd, data.totalUsd, data.total, 0));
  const totalBs = n(pick(data.total_bs, data.totalBs, totalUsd * (rate || 0)));
  const paidUsd = n(pick(data.paid_amount_usd, data.paidAmountUsd, data.paid, totalUsd));
  const refund = receiptRefundFigures(data, totalUsd, totalBs, scale);
  const debtUsd = Math.max(0, Math.round((totalUsd - refund.refundedUsd - paidUsd) * 100) / 100);
  const changeUsd = n(pick(data.change, data.change_usd, 0));
  const terms = Math.trunc(n(pick(data.payment_terms, data.paymentTerms, 0)));
  const dueDate = pick(data.due_date, "");
  const clientDebtUsd = n(pick(data.client_debt_after, data.clientDebt, 0));

  const grossBs = grossUsd * scale;
  const discountBs = discountUsd * scale;
  const baseBs = baseUsd * scale;
  const taxBs = taxUsd * scale;
  const igtfBs = igtfUsd * scale;

  if (grossBs > 0 && discountBs > 0) s += row("Importe bruto:", `Bs. ${money(grossBs)}`);
  if (discountBs > 0) {
    s += row(`Descuento cliente (${money(discountPct)}%):`, `-Bs. ${money(discountBs)}`);
  }
  if (baseBs > 0) s += row("Subtotal:", `Bs. ${money(baseBs)}`);
  if (taxBs > 0) s += row("IVA:", `Bs. ${money(taxBs)}`);
  if (igtfBs > 0) s += row("IGTF:", `Bs. ${money(igtfBs)}`);

  s += "\x1B\x45\x01"; // bold
  s += row("TOTAL BS:", `Bs. ${money(totalBs)}`);
  if (refund.hasRefund) {
    s += row("Devuelto:", `-Bs. ${money(refund.refundedBs)}`);
    s += row("TOTAL NETO BS:", `Bs. ${money(refund.netTotalBs)}`);
  }
  s += "\x1B\x45\x00"; // bold off
  if (rate > 0) s += row("Tasa BCV:", `${money(rate)} Bs/$`);

  if (debtUsd > 0.01) {
    s += row("Abonado:", `Bs. ${money(paidUsd * scale)}`);
    s += "\x1B\x45\x01";
    s += row("Saldo:", `Bs. ${money(debtUsd * scale)}`);
    s += "\x1B\x45\x00";
    if (terms > 0) s += row("Plazo:", `${terms} días`);
    if (dueDate) s += row("Vence:", dueDate);
    if (clientDebtUsd > 0.001) {
      s += "\x1B\x45\x01";
      s += row("Deuda total:", `Bs. ${money(clientDebtUsd * scale)}`);
      s += "\x1B\x45\x00";
    }
  }

  // 支付拆分：与前端 PAY_META 保持同一套渠道、标签和折算口径。
  const payment = (data.payment && typeof data.payment === "object" && data.payment)
    || (data.payment_splits && typeof data.payment_splits === "object" && data.payment_splits)
    || (data.paymentSplits && typeof data.paymentSplits === "object" && data.paymentSplits)
    || null;
  const paymentMeta = {
    cashUsd: { label: "Efectivo", usd: true },
    cashBs: { label: "Efectivo Bs" },
    cardPos: { label: "Punto de Venta" },
    biopago: { label: "Biopago" },
    pagoMovil: { label: "Pago Móvil" },
    transferBs: { label: "Transferencia Bs" },
    zelle: { label: "Zelle", usd: true },
    usdt: { label: "USDT", usd: true },
    mixto: { label: "Pago Mixto", usd: true },
  };
  const paymentRows = [];
  if (payment) {
    // 已知渠道按固定顺序输出；未知渠道保留 key 作为标签，绝不静默吞掉。
    const paymentKeys = [
      ...Object.keys(paymentMeta),
      ...Object.keys(payment).filter((key) => !(key in paymentMeta)),
    ];
    for (const key of paymentKeys) {
      const raw = n(payment[key]);
      if (raw === 0) continue;
      const meta = paymentMeta[key] || { label: key };
      paymentRows.push({
        label: meta.label,
        amountBs: (meta.usd ? raw * scale : raw),
      });
    }
  }
  const reference = pick(data.reference, "");

  if (paymentRows.length) {
    s += divider("-");
    s += line("Métodos de Pago:");
    for (const pay of paymentRows) {
      s += row(pay.label, `Bs. ${money(pay.amountBs)}`);
    }
    if (reference) s += row("Referencia:", reference);
    if (changeUsd > 0.01) s += row("Vuelto:", `Bs. ${money(changeUsd * scale)}`);
  } else if (data.payment_method) {
    s += divider("-");
    s += line("Métodos de Pago:");
    s += row(String(data.payment_method), "");
    if (reference) s += row("Referencia:", reference);
  }

  s += divider("=");
  s += center("¡Gracias por su compra!");
  s += "\n\n\n\n";
  s += "\x1D\x56\x41\x00"; // cut
  return s;
}

// ESC/POS 原生二维码 / CODE128 条码（不依赖位图）
function escposQr(value, sizeMm = 24, ecLevel = "M") {
  const text = String(value || "").trim();
  if (!text) return "";
  const data = Buffer.from(text, "utf8");
  if (data.length > 250) return "";
  const moduleSize = Math.max(2, Math.min(10, Math.round((Number(sizeMm) || 24) / 4)));
  const payloadLen = data.length + 3;
  const ecCode = { L: "0", M: "1", Q: "2", H: "3" }[String(ecLevel).toUpperCase()] || "1";
  return (
    "\x1D\x28\x6B\x04\x00\x31\x41\x32\x00" +
    "\x1D\x28\x6B\x03\x00\x31\x43" + String.fromCharCode(moduleSize) +
    "\x1D\x28\x6B\x03\x00\x31\x45" + ecCode +
    "\x1D\x28\x6B" + String.fromCharCode(payloadLen & 0xff, (payloadLen >> 8) & 0xff) +
    "\x31\x50\x30" + data.toString("latin1") +
    "\x1D\x28\x6B\x03\x00\x31\x51\x30\n"
  );
}

function escposBarcode(value, { format = "code128", heightMm = 14, widthStep = 1, showText = true } = {}) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const height = Math.max(40, Math.min(200, Math.round((Number(heightMm) || 14) * 8)));
  const width = Math.max(2, Math.min(6, 2 + (Math.max(1, Math.min(3, Number(widthStep) || 1)) - 1)));
  const head =
    "\x1D\x68" + String.fromCharCode(height) +
    "\x1D\x77" + String.fromCharCode(width) +
    "\x1D\x48" + (showText ? "\x02" : "\x00");
  const digits = raw.replace(/\D/g, "");
  if (format === "ean13" && (digits.length === 12 || digits.length === 13)) {
    return head + "\x1D\x6B\x43" + String.fromCharCode(12) + digits.slice(0, 12) + "\n";
  }
  const text = raw.replace(/[^\x20-\x7E]/g, "");
  if (!text || text.length > 255) return "";
  return head + "\x1D\x6B\x49" + String.fromCharCode(text.length) + text + "\n";
}

// ───────────────────────── 80mm 价格标签（ESC/POS 文本 + 原生码） ─────────────────────────
// 标签不再走位图（GS v 0）：大块位图会被部分打印机中途截断。
// 这里按「品牌 / 名称 / 二维码或条码 / 价格 / 类型 / 编码」逐行发文本指令，
// 和小票共用同一条 RAW 通道。
function wrapLabelText(text, cols, maxLines) {
  const words = String(text || "").trim().split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = "";
  for (const w of words) {
    if (!cur) cur = w;
    else if ((cur + " " + w).length <= cols) cur += " " + w;
    else {
      lines.push(cur);
      cur = w;
    }
  }
  if (cur) lines.push(cur);
  const out = [];
  for (const l of lines) {
    for (let i = 0; i < l.length; i += cols) out.push(l.slice(i, i + cols));
  }
  const limit = Math.max(1, Number(maxLines) || 4);
  return out.slice(0, limit);
}

function renderLabelEscpos(job) {
  const j = job || {};
  const brand = String(j.brand || "").trim();
  const name = String(j.name || "").trim();
  const price = String(j.price || "").trim();
  const priceSub = String(j.price_secondary || "").trim();
  const typeLabel = String(j.type_label || "").trim();
  const codeLine = String(j.code_line || "").trim();
  const bc = j.barcode && String(j.barcode.value || "").trim() ? j.barcode : null;

  let s = "\x1B\x40"; // init
  s += "\x1B\x74\x02"; // CP850
  s += "\x1B\x4D\x00"; // Font A
  s += "\x1B\x33\x1E"; // line spacing 30 dots
  s += "\x1B\x61\x01"; // center

  if (brand) s += "\x1B\x4D\x01" + brand.toUpperCase() + "\n" + "\x1B\x4D\x00";
  if (name) {
    s += "\x1D\x21\x01"; // double height (keeps 42 columns)
    for (const l of wrapLabelText(name, LINE_WIDTH - 2, j.name_lines)) s += l + "\n";
    s += "\x1D\x21\x00";
  }
  if (bc) {
    if (String(bc.kind).toLowerCase() === "qr") {
      // sizeMm → module = sizeMm / 4（12mm → 6 点/模块）
      s += escposQr(bc.value, Math.max(16, (Number(bc.height_mm) || 12) * 2), "M");
    } else {
      s += escposBarcode(bc.value, {
        format: String(bc.kind).toLowerCase() === "ean13" ? "ean13" : "code128",
        heightMm: Number(bc.height_mm) || 12,
        widthStep: 1,
        showText: bc.show_text !== false,
      });
    }
  }
  if (price) {
    s += "\x1D\x21\x11"; // double width + double height
    s += price + "\n";
    s += "\x1D\x21\x00";
  }
  const sub = [typeLabel, priceSub].filter(Boolean).join("  ");
  if (sub) s += sub + "\n";
  if (codeLine) s += codeLine + "\n";

  s += "\x1B\x4A\x40"; // feed
  s += "\n\n\n";
  s += "\x1D\x56\x41\x00"; // cut
  const copies = Math.max(1, Math.min(5, Math.trunc(Number(j.copies) || 1)));
  return copies > 1 ? s.repeat(copies) : s;
}

// ───────────────────────── 模板化 ESC/POS 渲染（sales_receipt） ─────────────────────────
// 与前端 renderThermalTemplateHtml / 后端 thermal 区块定义共用同一套选项名：
// header(show_company/show_rif/show_address)、meta(show_doc_no/show_date/show_cashier)、
// items(name_lines/show_code/show_unit_price/show_qty)、totals(show_discount/show_tax/show_rate)、
// payments(show_change/show_reference)、footer(show_thanks/text)。
function renderReceiptTemplate(data, blocks, settings = {}) {
  const hideEmpty = Boolean(settings && settings.hide_empty_blocks);
  const n = (value) => {
    const x = Number(value);
    return Number.isFinite(x) ? x : 0;
  };
  const pick = (...values) => values.find((v) => v !== undefined && v !== null && v !== "");
  const width = data && data.paper === "thermal58" ? 32 : LINE_WIDTH;
  const { divider, row, center, line } = makeLayout(width);

  const opts = {};
  for (const block of blocks) opts[block.type] = block.options || {};
  const has = (type) => Object.prototype.hasOwnProperty.call(opts, type);
  const o = (type, key, fallback) =>
    has(type) && opts[type] && opts[type][key] !== undefined ? opts[type][key] : fallback;
  const codePayload = (kind) => {
    if (kind === "custom") return String(o("footer", "qr_text", "") || "").trim();
    if (kind === "total") return String(Math.round(totalBs * 100) / 100);
    return String(docNo || "").trim();
  };

  const companyName = pick(data.company_name, data.companyName, "NOVA POS");
  const companyRif = pick(data.rif, data.companyRif, "");
  const companyAddress = pick(data.address, data.companyAddress, "");
  const companyPhone = pick(data.phone, data.companyPhone, "");
  const copyLabel = pick(data.copy_label, "");
  const docTitle = pick(data.document_title, "");

  const isMock = Boolean(data.is_mock || data.mock);
  const isTest = Boolean(data.is_test);
  const fiscalWarning = isMock
    ? "MOCK · NO VÁLIDO COMO FACTURA"
    : isTest
      ? "PRUEBA · NO VÁLIDO COMO FACTURA"
      : "";
  const offlinePending = Boolean(data.offline_pending || data.offlinePending);
  const offlineNote = String(pick(data.offline_note, data.offlineNote, "") || "").trim();

  const noLabel = pick(
    data.document_no_label,
    data.document_kind === "FISCAL_INVOICE"
      ? "Factura N°:"
      : docTitle
        ? "Recibo N°:"
        : "Pedido:",
  );
  const docNo = pick(data.fiscal_invoice_no, data.order_no, "-");

  const rate = n(pick(data.exchange_rate, data.bcv_rate, 0));
  const scale = rate > 0 ? rate : 1;
  const items = Array.isArray(data.items) ? data.items : [];

  const grossUsd = n(pick(data.gross_amount_usd, data.grossAmountUsd, 0));
  const discountUsd = n(pick(data.discount_amount_usd, data.discountAmountUsd, 0));
  const discountPct = n(pick(data.client_discount_percent, data.clientDiscountPercent, 0));
  const baseUsd = n(pick(data.base_usd, data.baseAmountUsd, 0));
  const taxUsd = n(pick(data.tax_usd, data.taxAmountUsd, 0));
  const igtfUsd = n(pick(data.igtf_amount_usd, data.igtfAmountUsd, data.igtf_usd, 0));
  const totalUsd = n(pick(data.total_usd, data.totalUsd, data.total, 0));
  const totalBs = n(pick(data.total_bs, data.totalBs, totalUsd * (rate || 0)));
  const paidUsd = n(pick(data.paid_amount_usd, data.paidAmountUsd, data.paid, totalUsd));
  const refund = receiptRefundFigures(data, totalUsd, totalBs, scale);
  const debtUsd = Math.max(0, Math.round((totalUsd - refund.refundedUsd - paidUsd) * 100) / 100);
  const changeUsd = n(pick(data.change, data.change_usd, 0));
  const terms = Math.trunc(n(pick(data.payment_terms, data.paymentTerms, 0)));
  const dueDate = pick(data.due_date, "");
  const clientDebtUsd = n(pick(data.client_debt_after, data.clientDebt, 0));

  const grossBs = grossUsd * scale;
  const discountBs = discountUsd * scale;
  const baseBs = baseUsd * scale;
  const taxBs = taxUsd * scale;
  const igtfBs = igtfUsd * scale;

  const payment = (data.payment && typeof data.payment === "object" && data.payment)
    || (data.payment_splits && typeof data.payment_splits === "object" && data.payment_splits)
    || (data.paymentSplits && typeof data.paymentSplits === "object" && data.paymentSplits)
    || null;
  const paymentMeta = {
    cashUsd: { label: "Efectivo", usd: true },
    cashBs: { label: "Efectivo Bs" },
    cardPos: { label: "Punto de Venta" },
    biopago: { label: "Biopago" },
    pagoMovil: { label: "Pago Móvil" },
    transferBs: { label: "Transferencia Bs" },
    zelle: { label: "Zelle", usd: true },
    usdt: { label: "USDT", usd: true },
    mixto: { label: "Pago Mixto", usd: true },
  };
  const paymentRows = [];
  if (payment) {
    const paymentKeys = [
      ...Object.keys(paymentMeta),
      ...Object.keys(payment).filter((key) => !(key in paymentMeta)),
    ];
    for (const key of paymentKeys) {
      const raw = n(payment[key]);
      if (raw === 0) continue;
      const meta = paymentMeta[key] || { label: key };
      paymentRows.push({ label: meta.label, amountBs: meta.usd ? raw * scale : raw });
    }
  }
  const reference = pick(data.reference, "");

  const sectionByType = {};
  let footerSection = "";

  if (has("header")) {
    let h = "";
    if (o("header", "show_company", true)) h += center(companyName);
    if (o("header", "show_rif", true) && companyRif) h += center(`RIF: ${companyRif}`);
    if (o("header", "show_address", true) && companyAddress) h += center(companyAddress);
    if (o("header", "show_phone", true) && companyPhone) h += center(`Tel: ${companyPhone}`);
    const extraHeader = String(o("header", "text", "") || "").trim();
    if (extraHeader) h += center(extraHeader);
    if (o("header", "show_copy_label", true) && copyLabel) h += center(copyLabel);
    if (o("header", "show_doc_title", true) && docTitle) h += center(docTitle);
    if (fiscalWarning) h += center(fiscalWarning);
    if (offlinePending || offlineNote) {
      h += "\x1B\x45\x01"; // bold
      h += center(offlineNote || "PENDIENTE DE SINCRONIZAR");
      h += "\x1B\x45\x00";
    }
    if (h) sectionByType.header = h;
  }

  if (has("meta")) {
    let m = "";
    if (o("meta", "show_doc_no", true)) {
      m += row(noLabel, docNo);
      if (o("meta", "show_fiscal_control", true) && data.fiscal_control_no) {
        m += row("Control N°:", data.fiscal_control_no);
      }
      if (o("meta", "show_fiscal_machine", true) && data.fiscal_serial) {
        m += row("Máquina:", data.fiscal_serial);
      }
    }
    if (o("meta", "show_date", true)) {
      if (data.date) m += row("Fecha:", data.date);
      if (data.print_time) m += row("Impreso:", data.print_time);
    }
    if (o("meta", "show_client", true)) {
      m += row("Cliente:", pick(data.client_name, "Cliente general"));
      if (o("meta", "show_client_rif", true) && data.client_rif) m += row("RIF:", data.client_rif);
    }
    if (o("meta", "show_cashier", true) && (data.cashier || data.operator)) {
      m += row("Cajero:", pick(data.cashier, data.operator));
    }
    if (m) sectionByType.meta = m;
  }

  if (has("items")) {
    const nameLines = Math.max(1, Math.min(3, Number(o("items", "name_lines", 2)) || 2));
    const showCode = Boolean(o("items", "show_code", false));
    const showQty = Boolean(o("items", "show_qty", true));
    const showUnit = Boolean(o("items", "show_unit", true));
    const showUnitPrice = Boolean(o("items", "show_unit_price", true));
    const showLineTotal = Boolean(o("items", "show_line_total", true));
    let it = "";
    for (const item of items) {
      const qty = n(pick(item.quantity, item.qty, 1));
      const priceUsd = n(pick(item.price, item.unit_price, item.price_usd, 0));
      const lineTotalUsd = n(pick(item.amount, item.subtotal_usd, item.total, priceUsd * qty));
      const priceBs = priceUsd * scale;
      const lineTotalBs = lineTotalUsd * scale;
      const qtyLabel = Number.isInteger(qty) ? String(qty) : money(qty);
      const unit = pick(item.unit_label, item.unit, "");
      const qtyPart = showQty ? `${qtyLabel}${showUnit && unit ? " " + unit : ""}` : "";
      const pricePart = showUnitPrice ? `Bs. ${money(priceBs)}` : "";
      const calcLeft = [qtyPart, pricePart].filter(Boolean).join(" × ");

      const fullName = String(item.name || item.code || "Producto").trim();
      const chunks = [];
      let rest = fullName;
      while (rest.length && chunks.length < nameLines) {
        const size = chunks.length === 0 ? width : width - 2;
        const prefix = chunks.length === 0 ? "" : "  ";
        chunks.push(prefix + rest.slice(0, size));
        rest = rest.slice(size);
      }
      if (rest.length && chunks.length) {
        const lastIdx = chunks.length - 1;
        chunks[lastIdx] = `${chunks[lastIdx].slice(0, width - 3)}...`;
      }
      for (const chunk of chunks) it += line(chunk);
      if (showCode && item.code) it += line(`  ${String(item.code)}`);
      it += row(`  ${calcLeft}`, showLineTotal ? `Bs. ${money(lineTotalBs)}` : "");
    }
    if (!items.length) it += center("Sin artículos");
    sectionByType.items = it;
  }

  if (has("totals")) {
    const showDiscount = Boolean(o("totals", "show_discount", true));
    const showTax = Boolean(o("totals", "show_tax", true));
    const igtfMode = String(o("totals", "show_igtf", "auto"));
    const showIgtf = igtfMode === "show" ? true : igtfMode === "hide" ? false : showTax;
    let t = "";
    if (showDiscount && grossBs > 0 && discountBs > 0) {
      t += row("Importe bruto:", `Bs. ${money(grossBs)}`);
    }
    if (showDiscount && discountBs > 0) {
      t += row(`Descuento cliente (${money(discountPct)}%):`, `-Bs. ${money(discountBs)}`);
    }
    if (o("totals", "show_subtotal", true) && baseBs > 0) t += row("Subtotal:", `Bs. ${money(baseBs)}`);
    if (showTax && taxBs > 0) t += row("IVA:", `Bs. ${money(taxBs)}`);
    if (showIgtf && igtfBs > 0) t += row("IGTF:", `Bs. ${money(igtfBs)}`);
    t += "\x1B\x45\x01"; // bold
    t += row("TOTAL BS:", `Bs. ${money(totalBs)}`);
    if (refund.hasRefund) {
      t += row("Devuelto:", `-Bs. ${money(refund.refundedBs)}`);
      t += row("TOTAL NETO BS:", `Bs. ${money(refund.netTotalBs)}`);
    }
    t += "\x1B\x45\x00";
    if (o("totals", "show_rate", true) && rate > 0) {
      t += row("Tasa BCV:", `${money(rate)} Bs/$`);
    }
    if (debtUsd > 0.01) {
      t += row("Abonado:", `Bs. ${money(paidUsd * scale)}`);
      t += "\x1B\x45\x01";
      t += row("Saldo:", `Bs. ${money(debtUsd * scale)}`);
      t += "\x1B\x45\x00";
      if (terms > 0) t += row("Plazo:", `${terms} días`);
      if (dueDate) t += row("Vence:", dueDate);
      if (clientDebtUsd > 0.001) {
        t += "\x1B\x45\x01";
        t += row("Deuda total:", `Bs. ${money(clientDebtUsd * scale)}`);
        t += "\x1B\x45\x00";
      }
    }
    sectionByType.totals = t;
  }

  if (has("payments") && (paymentRows.length || (!hideEmpty && data.payment_method))) {
    const showPayTitle = Boolean(o("payments", "show_title", true));
    const payTitle =
      String(o("payments", "title", "") || "").trim() || "Métodos de Pago:";
    let p = showPayTitle ? line(payTitle) : "";
    if (paymentRows.length) {
      for (const pay of paymentRows) p += row(pay.label, `Bs. ${money(pay.amountBs)}`);
      if (reference && o("payments", "show_reference", true)) p += row("Referencia:", reference);
      if (o("payments", "show_change", true) && changeUsd > 0.01) {
        p += row("Vuelto:", `Bs. ${money(changeUsd * scale)}`);
      }
    } else {
      p += row(String(data.payment_method), "");
      if (reference && o("payments", "show_reference", true)) p += row("Referencia:", reference);
    }
    sectionByType.payments = p;
  }

  if (has("footer")) {
    let f = "";
    if (o("footer", "show_thanks", true)) {
      const thanks = String(o("footer", "thanks_text", "¡Gracias por su compra!") ?? "").trim();
      if (thanks) f += center(thanks);
    }
    const footerText = String(o("footer", "text", "") || "").trim();
    if (footerText) f += center(footerText);
    if (o("footer", "show_qr", false)) {
      f += escposQr(
        codePayload(String(o("footer", "qr_content", "doc_no"))),
        o("footer", "qr_size_mm", 24),
        o("footer", "qr_ec", "M"),
      );
    }
    if (o("footer", "show_barcode", false)) {
      f += escposBarcode(codePayload(String(o("footer", "barcode_content", "doc_no"))), {
        format: String(o("footer", "barcode_format", "code128")),
        heightMm: o("footer", "barcode_height_mm", 14),
        widthStep: o("footer", "barcode_width", 1),
      });
    }
    footerSection = f;
  }

  // 按模板 blocks 顺序组装（footer 单独分隔符放最后）。
  const sections = [];
  for (const block of blocks) {
    if (block.type === "footer") continue;
    const sec = sectionByType[block.type];
    if (sec) sections.push(sec);
  }

  const fontScale = String(o("header", "font_scale", "normal"));
  let s = "\x1B\x40"; // init
  s += "\x1B\x74\x02"; // CP850
  s += "\x1B\x4D\x00"; // Font A
  if (fontScale === "small") s += "\x1B\x4D\x01"; // Font B (compact)
  // HTML 预览的 large 只是略放大字号；ESC/POS 若倍高会让整张票长度翻倍，
  // 因此这里用双打印（略加粗）保持行数与版式跟预览一致。
  if (fontScale === "large") s += "\x1B\x47\x01"; // double-strike, same height
  s += "\x1B\x33\x30"; // line spacing
  s += "\x1B\x4A\x20"; // feed before print
  s += "\x1B\x61\x00"; // left align
  const sepStyle = String(o("header", "separator_style", "dashed"));
  const sep = (ch) => {
    if (sepStyle === "none") return "";
    if (sepStyle === "solid") return divider("=");
    return divider(ch);
  };
  s += sections.join(sep("-"));
  if (footerSection) s += (sections.length ? sep("=") : "") + footerSection;
  s += "\n\n\n\n";
  if (fontScale === "large") s += "\x1B\x47\x00";
  s += "\x1D\x56\x41\x00"; // cut
  const footerCopies = Math.max(1, Math.min(5, Math.trunc(Number(o("footer", "copies", 1)) || 1)));
  const rootCopies = Math.max(1, Math.min(5, Math.trunc(Number(settings && settings.copies) || 1)));
  const copies = footerCopies > 1 ? footerCopies : rootCopies;
  return copies > 1 ? s.repeat(copies) : s;
}

// ───────────────────────── 送打印机 ─────────────────────────
function writeTempTicket(payload) {
  const tmpFile = path.join(os.tmpdir(), `tos-print-${process.pid}-${Date.now()}.bin`);
  const buffer = encodeEscPos(renderReceipt(payload));
  fs.writeFileSync(tmpFile, buffer);
  return tmpFile;
}

function printViaMac(printerName, payload) {
  const tmpFile = writeTempTicket(payload);
  try {
    // -o raw：绕开 CUPS 过滤器，把 ESC/POS 原样送打印机。
    execFileSync("/usr/bin/lp", ["-d", printerName, "-o", "raw", tmpFile], {
      timeout: 8000,
    });
  } finally {
    if (fs.existsSync(tmpFile)) fs.unlinkSync(tmpFile);
  }
}

function printViaWindows(printerName, payload) {
  const tmpFile = writeTempTicket(payload);
  try {
    // 走 Winspool RAW 队列，不经过驱动排版，保持与 macOS 相同的字节流。
    execFileSync(
      "powershell.exe",
      [
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        path.join(__dirname, "windows", "raw-print.ps1"),
        "-PrinterName",
        printerName,
        "-FilePath",
        tmpFile,
      ],
      { timeout: 12000, windowsHide: true }
    );
  } finally {
    if (fs.existsSync(tmpFile)) fs.unlinkSync(tmpFile);
  }
}

function sendToPrinter(printerName, payload) {
  if (process.platform === "darwin") return printViaMac(printerName, payload);
  if (process.platform === "win32") return printViaWindows(printerName, payload);
  throw new Error(`Plataforma ${process.platform} aún no soportada por este agente`);
}

// ───────────────────────── 位图（标签）直打 ─────────────────────────
// 前端把 1bpp 位图发过来，这里只加 GS v 0 头，按 RAW 送队列，
// 避免标签走浏览器打印框。
function spoolRawBuffer(printerName, buffer) {
  const tmpFile = path.join(os.tmpdir(), `tos-print-${process.pid}-${Date.now()}.bin`);
  fs.writeFileSync(tmpFile, buffer);
  try {
    if (process.platform === "darwin") {
      execFileSync("/usr/bin/lp", ["-d", printerName, "-o", "raw", tmpFile], { timeout: 8000 });
    } else if (process.platform === "win32") {
      execFileSync(
        "powershell.exe",
        [
          "-NoProfile",
          "-ExecutionPolicy",
          "Bypass",
          "-File",
          path.join(__dirname, "windows", "raw-print.ps1"),
          "-PrinterName",
          printerName,
          "-FilePath",
          tmpFile,
        ],
        { timeout: 12000, windowsHide: true }
      );
    } else {
      throw new Error(`Plataforma ${process.platform} aún no soportada por este agente`);
    }
  } finally {
    if (fs.existsSync(tmpFile)) fs.unlinkSync(tmpFile);
  }
}

function handlePrintBitmap(job) {
  const printer = resolvePrinter();
  if (!printer) throw new Error("No se encontró una impresora POS-80 en el sistema");
  assertPrinterReady(printer);
  const widthBytes = Math.max(1, Math.min(255, Number(job.width_bytes) || 0));
  const height = Math.max(1, Number(job.height) || 0);
  if (!widthBytes || !height) throw new Error("Bitácora de impresión inválida");
  const raster = Buffer.from(String(job.data || ""), "base64");
  if (raster.length < widthBytes * height) throw new Error("Bitácora de impresión incompleta");
  const header = Buffer.from([
    0x1b, 0x40, // init
    0x1d, 0x56, 0x30, 0x00, // GS v 0
    widthBytes & 0xff, (widthBytes >> 8) & 0xff,
    height & 0xff, (height >> 8) & 0xff,
  ]);
  const footer = Buffer.from([0x1b, 0x4a, 0x40, 0x0a, 0x0a, 0x0a, 0x0a]);
  spoolRawBuffer(printer, Buffer.concat([header, raster.subarray(0, widthBytes * height), footer]));
  return printer;
}

function handlePrintLabel(job) {
  const printer = resolvePrinter();
  if (!printer) throw new Error("No se encontró una impresora POS-80 en el sistema");
  assertPrinterReady(printer);
  // 与热敏小票同一出口：先清洗再按 CP850 编码，不能用 latin1 直发（重音会错位）。
  const bytes = encodeEscPos(renderLabelEscpos(job));
  spoolRawBuffer(printer, bytes);
  return printer;
}

// ───────────────────────── 开钱箱 ─────────────────────────
// ESC p 0 25 250：标准 ESC/POS 钱箱脉冲（引脚 2，开 250ms）。
// 走同一个 raw 通道，Windows 侧由 raw-print.ps1 原样送打印队列。
function handleOpenDrawer() {
  const printer = resolvePrinter();
  if (!printer) throw new Error("No se encontró una impresora POS-80 en el sistema");
  assertPrinterReady(printer);
  const pulse = Buffer.from([0x1b, 0x70, 0x00, 0x19, 0xfa, 0x1b, 0x40]);
  spoolRawBuffer(printer, pulse);
  return printer;
}

function handlePrint(data) {
  const printer = resolvePrinter();
  if (!printer) {
    throw new Error("No se encontró una impresora POS-80 en el sistema");
  }
  assertPrinterReady(printer);
  sendToPrinter(printer, data);
  return printer;
}

// ───────────────────────── A4 PDF 静默打印 ─────────────────────────
// Windows 用 pdf-to-printer（内置 SumatraPDF），macOS 直接用 CUPS。
// PDF 由前端从认证接口拉取后经 WebSocket 发来，代理只负责落盘和送队列。
async function printPdfBuffer(buffer, filename) {
  if (!buffer.length) throw new Error("PDF vacío");
  if (buffer.subarray(0, 5).toString() !== "%PDF-") {
    throw new Error("El archivo recibido no es un PDF válido");
  }

  const printer = resolvePdfPrinter();
  if (!printer) {
    throw new Error(
      "No se encontró una impresora A4. Configure pdfPrinterName en agent.config.json"
    );
  }
  assertPrinterReady(printer);

  const safeName = String(filename || "documento.pdf").replace(/[^a-zA-Z0-9._-]/g, "_");
  const tmp = path.join(os.tmpdir(), `nova-a4-${process.pid}-${Date.now()}-${safeName}`);
  fs.writeFileSync(tmp, buffer);
  try {
    if (process.platform === "darwin") {
      execFileSync("/usr/bin/lp", ["-d", printer, "-o", "media=A4", tmp], {
        timeout: 30000,
      });
    } else if (process.platform === "win32") {
      // 延迟加载：Windows-only 依赖不应影响 macOS 代理启动。
      const { print } = require("pdf-to-printer");
      // 显式锁定 A4 并按可打印区缩放：不依赖驱动默认纸型/边距，
      // 否则纸型是 Letter 或驱动边距偏大时，单据底部会被切掉。
      await print(tmp, {
        printer,
        silent: true,
        printDialog: false,
        paperSize: "A4",
        scale: "fit",
        // 强制单份、单面：避免驱动/队列默认的份数或“手动双面”残留
        // 导致一次打印多出空白页。
        copies: 1,
        side: "simplex",
      });
    } else {
      throw new Error(`Plataforma ${process.platform} aún no soportada para PDF`);
    }
  } finally {
    if (fs.existsSync(tmp)) fs.unlinkSync(tmp);
  }
  return printer;
}

async function handlePrintPdf(job) {
  const raw = String(job?.data || "");
  if (!raw) throw new Error("PDF vacío");
  const buffer = Buffer.from(raw, "base64");
  if (buffer.length > 25 * 1024 * 1024) {
    throw new Error("PDF demasiado grande (máximo 25 MB)");
  }
  return printPdfBuffer(buffer, job?.filename);
}

// ───────────────────────── 测试页 ─────────────────────────
function printTestPage() {
  return handlePrint({
    company_name: "NOVA POS",
    rif: "J-00000000-0",
    address: "Prueba de impresión",
    phone: "000-0000000",
    order_no: "TEST-001",
    date: new Date().toLocaleString("es-VE"),
    client_name: "Consumidor final",
    cashier: "Agente",
    exchange_rate: 36.5,
    items: [
      { name: "Producto de prueba A", quantity: 1, price: 10, tax_rate: 0.16 },
      { name: "Producto de prueba B", quantity: 2, price: 5, tax_rate: 0 },
    ],
    total_usd: 20,
    total_bs: 730,
    payment: { cashUsd: 20 },
  });
}

// ───────────────────────── WebSocket 服务 ─────────────────────────
if (require.main !== module) {
  // 作为模块加载（单测 renderReceipt）时不启动 WebSocket 服务。
} else if (process.argv.includes("--print-test")) {
  try {
    const printer = printTestPage();
    console.log(`✅ Test enviado a: ${printer}`);
  } catch (err) {
    console.error(`❌ Test falló: ${err.message}`);
    process.exit(1);
  }
} else {
  try {
    fs.writeFileSync(PID_FILE, String(process.pid));
  } catch (err) {
    console.error(`⚠️  无法写入 agent.pid: ${err.message}`);
  }
  const removePidFile = () => {
    try {
      if (fs.readFileSync(PID_FILE, "utf8").trim() === String(process.pid)) fs.unlinkSync(PID_FILE);
    } catch {}
  };
  process.on("exit", removePidFile);
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => {
      removePidFile();
      process.exit(0);
    });
  }

  const printer = resolvePrinter();
  const pdfPrinter = resolvePdfPrinter();
  const wss = new WebSocketServer({ host: "127.0.0.1", port: Number(CONFIG.port) });
  console.log(`🚀 NOVA POS print-agent ws://127.0.0.1:${CONFIG.port}`);
  console.log(printer ? `🖨️  80mm: ${printer}` : "⚠️  未找到 POS-80，队列可用后请重启代理");
  console.log(pdfPrinter ? `📄 A4: ${pdfPrinter}` : "⚠️  未找到 A4 队列，请设置 pdfPrinterName");

  wss.on("connection", (ws) => {
    ws.send(JSON.stringify({ type: "hello", ...buildAgentStatus() }));

    ws.on("message", (raw) => {
      let msg;
      try {
        msg = JSON.parse(raw);
      } catch {
        return;
      }
      if (msg.type === "ping") {
        ws.send(JSON.stringify({ type: "pong" }));
        return;
      }
      if (msg.type === "status") {
        ws.send(JSON.stringify({ type: "status", ...buildAgentStatus() }));
        return;
      }
      if (msg.type === "print_pdf" && msg.data) {
        handlePrintPdf(msg.data)
          .then((used) => {
            console.log(`✅ PDF ${msg.data.filename || ""} → ${used}`);
            ws.send(JSON.stringify({ type: "print_result", success: true, printer: used }));
          })
          .catch((err) => {
            console.error(`❌ PDF falló: ${err.message}`);
            ws.send(JSON.stringify({ type: "print_result", success: false, error: err.message }));
          });
        return;
      }
      if (msg.type === "print_label" && msg.data) {
        try {
          const used = handlePrintLabel(msg.data);
          console.log(`✅ etiqueta ${msg.data.name || ""} → ${used}`);
          ws.send(JSON.stringify({ type: "print_result", success: true, printer: used }));
        } catch (err) {
          console.error(`❌ Etiqueta falló: ${err.message}`);
          ws.send(JSON.stringify({ type: "print_result", success: false, error: err.message }));
        }
        return;
      }
      if (msg.type === "print_bitmap" && msg.data) {
        try {
          const used = handlePrintBitmap(msg.data);
          console.log(`✅ etiqueta ${msg.data.height}px → ${used}`);
          ws.send(JSON.stringify({ type: "print_result", success: true, printer: used }));
        } catch (err) {
          console.error(`❌ Etiqueta falló: ${err.message}`);
          ws.send(JSON.stringify({ type: "print_result", success: false, error: err.message }));
        }
        return;
      }
      if (msg.type === "drawer") {
        try {
          const used = handleOpenDrawer();
          console.log(`✅ gaveta → ${used}`);
          ws.send(JSON.stringify({ type: "print_result", success: true, printer: used }));
        } catch (err) {
          console.error(`❌ Gaveta falló: ${err.message}`);
          ws.send(JSON.stringify({ type: "print_result", success: false, error: err.message }));
        }
        return;
      }
      if (msg.type !== "print" || !msg.data) return;

      try {
        const used = handlePrint(msg.data);
        console.log(`✅ ${msg.data.order_no || "ticket"} → ${used}`);
        ws.send(JSON.stringify({ type: "print_result", success: true, printer: used }));
      } catch (err) {
        console.error(`❌ 打印失败: ${err.message}`);
        ws.send(JSON.stringify({ type: "print_result", success: false, error: err.message }));
      }
    });
  });

  wss.on("error", (err) => {
    console.error(`❌ WebSocket 启动失败: ${err.message}`);
    if (err.code === "EADDRINUSE") {
      console.error(`端口 ${CONFIG.port} 已被占用，可能已有一个代理在运行。`);
      process.exit(1);
    }
  });
}

module.exports = { renderReceipt, renderLabelEscpos, toPrinterText, encodeEscPos };
