// @ts-check
/**
 * 80mm 热敏小票 —— 唯一渲染实现。
 *
 * 规则：
 * - 任何入口（结账、补打、预览）都调用 renderThermalHtml，不得再手写一套小票 DOM。
 * - 数据先过 buildReceiptModel 归一，缺失字段一律不出行，不打印 0.00 占位。
 * - 用户可填文本（商品名、客户名）必须转义，避免破版与脚本注入。
 * - 纸宽 80mm，可打印区 72mm；@page 边距为 0，靠 body 内边距控制。
 */

import JsBarcode from "jsbarcode";
import { formatBsAmount, formatMoney, formatNumber } from "../money";
import { qrSvg } from "./qr";

// 小票面向顾客，一切金额按 Bs 展示；美元渠道按当日 BCV 折算成 Bs。
const PAY_META = {
  cashUsd: { label: "Efectivo", symbol: "Bs.", usd: true },
  cashBs: { label: "Efectivo Bs", symbol: "Bs." },
  cardPos: { label: "Punto de Venta", symbol: "Bs." },
  biopago: { label: "Biopago", symbol: "Bs." },
  pagoMovil: { label: "Pago Móvil", symbol: "Bs." },
  transferBs: { label: "Transferencia Bs", symbol: "Bs." },
  zelle: { label: "Zelle", symbol: "Bs.", usd: true },
  usdt: { label: "USDT", symbol: "Bs.", usd: true },
  mixto: { label: "Pago Mixto", symbol: "Bs.", usd: true },
};

const esc = (value) =>
  String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

const num = (value) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
};

// 金额一律走 utils/money.js（ui:check 的 dup-money-fmt 规则会拦本地重复实现）
const money = (value, symbol = "$") =>
  symbol === "Bs." ? formatBsAmount(num(value)) : formatMoney(num(value));

const qtyText = (value) => {
  const n = num(value);
  return Number.isInteger(n) ? String(n) : formatNumber(n, 2);
};

/** 历史订单只存净渠道金额；补打/预览时把找零加回现金渠道，恢复客户当时实付。 */
export function restoreTenderedPayment(payment, changeUsd, bcvRate) {
  const raw = payment && typeof payment === "object" ? { ...payment } : {};
  const change = num(changeUsd);
  const rate = num(bcvRate);
  if (!(change > 0) || !(rate > 0)) return raw;
  const cashBs = num(raw.cashBs);
  if (cashBs > 0) {
    raw.cashBs = Math.round((cashBs + change * rate) * 100) / 100;
  } else {
    const cashUsd = num(raw.cashUsd);
    if (cashUsd > 0) raw.cashUsd = Math.round((cashUsd + change) * 100) / 100;
  }
  return raw;
}

/** 把各入口（结账 / 历史补打 / 预览）的数据统一成一种结构。 */
export function buildReceiptModel(data = {}) {
  const rate = num(data.exchange_rate ?? data.bcv_rate ?? data.bcvRate);
  const totalUsd = num(data.total_usd ?? data.totalUsd ?? data.total);
  const totalBs = num(data.total_bs ?? data.totalBs ?? data.totalAmountBs) || totalUsd * rate;
  // 商品行按 BCV 折成 Bs；如果缺少汇率，保持原始数值避免出现全 0 小票。
  const scale = rate > 0 ? rate : 1;

  const items = (data.items || []).map((item) => {
    const qty = num(item.quantity ?? item.qty);
    const price = num(item.price ?? item.unit_price ?? item.price_usd);
    const amount = num(item.amount ?? item.subtotal_usd ?? price * qty);
    return {
      name: String(item.name || item.code || "Producto"),
      code: String(item.code || ""),
      qty,
      unit: String(item.unit_label || item.unit || ""),
      price,
      amount,
      priceBs: price * scale,
      amountBs: amount * scale,
      taxRate: Number(item.tax_rate ?? item.taxRate ?? 0),
    };
  });

  const rawPayment =
    data.payment || data.payment_splits || data.paymentSplits || {};
  const customLabels =
    data.custom_payment_channels ||
    data.customPaymentChannels ||
    data.custom_payment_labels ||
    data.customPaymentLabels ||
    {};
  const payments = Object.entries(rawPayment)
    .filter(([, value]) => num(value) !== 0)
    .map(([key, value]) => {
      const meta = PAY_META[key] ||
        (/^custom_\d+$/.test(key)
          ? { label: customLabels[key] || "Otro canal", symbol: "Bs." }
          : { label: key, symbol: "Bs." });
      const raw = num(value);
      return {
        key,
        label: meta.label,
        symbol: "Bs.",
        amount: meta.usd ? raw * scale : raw,
      };
    });

  const paid = num(data.paid_amount_usd ?? data.paidAmountUsd ?? data.paid ?? totalUsd);
  const rawRefunded = num(
    data.refunded_amount_usd ??
      data.refundedAmountUsd ??
      data.refunded_amount ??
      data.refundedAmount,
  );
  const refunded = Math.max(0, Math.min(totalUsd, rawRefunded));
  // 与旧移动端口径一致：历史 total_bs 按退款后的净额等比例折算，避免汇率尾差。
  const refundedBs =
    totalUsd > 0 && totalBs > 0
      ? Math.round(((totalBs * refunded) / totalUsd) * 100) / 100
      : Math.round(refunded * scale * 100) / 100;
  const netTotalUsd = Math.max(0, Math.round((totalUsd - refunded) * 100) / 100);
  const netTotalBs = Math.max(0, Math.round((totalBs - refundedBs) * 100) / 100);
  const debt = Math.max(0, Math.round((totalUsd - refunded - paid) * 100) / 100);

  return {
    company: {
      // 与 ESC/POS 实打保持同一兜底：公司名缺省时仍打印店名。
      name: data.company_name || data.companyName || "NOVA POS",
      rif: data.rif || "",
      address: data.address || "",
      phone: data.phone || "",
    },
    doc: {
      // 与 ESC/POS 实打一致：税控发票号优先于内部单号。
      no: data.fiscal_invoice_no || data.order_no || "-",
      noLabel:
        data.document_no_label ||
        (data.document_kind === "FISCAL_INVOICE"
          ? "Factura N°:"
          : data.document_title
            ? "Recibo N°:"
            : "Pedido:"),
      title: data.document_title || "",
      nonFiscal: Boolean(data.non_fiscal),
      isMock: Boolean(data.is_mock || data.mock),
      isTest: Boolean(data.is_test),
      kind: data.document_kind || "",
      date: data.date || "",
      printedAt: data.print_time || "",
      cashier: data.cashier || data.operator || "",
      copyLabel: data.copy_label || "",
      reference: data.reference || "",
      referenceVerified: Boolean(
        data.reference_verified ||
          data.referenceVerified ||
          data.pago_movil_verified ||
          data.pagoMovilVerified,
      ),
      referenceVerifiedBy: String(
        data.reference_verified_by ||
          data.referenceVerifiedBy ||
          data.pago_movil_verified_by ||
          data.pagoMovilVerifiedBy ||
          "",
      ),
      paymentMethod: data.payment_method || data.paymentMethod || "",
      offlinePending: Boolean(data.offline_pending || data.offlinePending),
      offlineNote: String(data.offline_note || data.offlineNote || ""),
      fiscalControl: data.fiscal_control_no || "",
      fiscalSerial: data.fiscal_serial || "",
    },
    client: {
      name: data.client_name || "Cliente general",
      rif: data.client_rif || "",
    },
    items,
    totals: {
      gross: num(data.gross_amount_usd ?? data.grossAmountUsd),
      discount: num(data.discount_amount_usd ?? data.discountAmountUsd),
      discountPct: num(data.client_discount_percent ?? data.clientDiscountPercent),
      base: num(data.base_usd ?? data.baseAmountUsd),
      tax: num(data.tax_usd ?? data.taxAmountUsd),
      igtf: num(data.igtf_amount_usd ?? data.igtfAmountUsd ?? data.igtf_usd),
      totalUsd,
      totalBs,
      refunded,
      refundedBs,
      netTotalUsd,
      netTotalBs,
      rate,
      paid,
      debt,
      change: num(data.change ?? data.change_usd ?? data.changeUsd),
      grossBs: num(data.gross_amount_usd ?? data.grossAmountUsd) * scale,
      discountBs: num(data.discount_amount_usd ?? data.discountAmountUsd) * scale,
      baseBs: num(data.base_usd ?? data.baseAmountUsd) * scale,
      taxBs: num(data.tax_usd ?? data.taxAmountUsd) * scale,
      igtfBs: num(data.igtf_amount_usd ?? data.igtfAmountUsd ?? data.igtf_usd) * scale,
      paidBs: paid * scale,
      debtBs: debt * scale,
      changeBs: num(data.change ?? data.change_usd ?? data.changeUsd) * scale,
      clientDebtBs: num(data.client_debt_after ?? data.clientDebt) * scale,
    },
    payments,
    dueDate: data.due_date || "",
    terms: num(data.payment_terms ?? data.paymentTerms ?? data.payment_terms_days ?? data.paymentTermsDays),
    clientDebt: num(data.client_debt_after ?? data.clientDebt),
  };
}

function itemRows(items) {
  return items
    .map(
      (item) => `
      <div class="item">
        <div class="item-name">${esc(item.name)}</div>
        <div class="row item-calc">
          <span>${qtyText(item.qty)}${item.unit ? " " + esc(item.unit) : ""} × ${money(item.priceBs, "Bs.")}</span>
          <span class="b">${money(item.amountBs, "Bs.")}</span>
        </div>
      </div>`
    )
    .join("");
}

function paymentRows(payments) {
  return payments
    .map(
      (payment) => `<div class="row"><span>${esc(payment.label)}</span><span class="b">${money(payment.amount, payment.symbol)}</span></div>`
    )
    .join("");
}

/** Pago Móvil 参考号行 + 人工核验标记（旧单无标记时不增加任何行）。 */
function referenceRows(doc) {
  if (!doc.reference) return "";
  const rows = [
    `<div class="row"><span>${esc("Referencia:")}</span><span>${esc(doc.reference)}</span></div>`,
  ];
  if (doc.referenceVerified) {
    const by = doc.referenceVerifiedBy ? ` · ${esc(doc.referenceVerifiedBy)}` : "";
    rows.push(
      `<div class="row"><span>${esc("Verificación:")}</span><span>${esc("Verificado por caja")}${by}</span></div>`,
    );
  }
  return rows.join("\n    ");
}

const THERMAL_BLOCKS = ["header", "meta", "items", "totals", "payments", "footer"];

/** 从模板 body 取「启用的热敏区块」；没有模板（或全关）→ null（走原版渲染）。 */
export function thermalTemplateBlocks(template) {
  if (!template || !Array.isArray(template.blocks)) return null;
  const blocks = template.blocks.filter((b) => b && b.enabled && THERMAL_BLOCKS.includes(b.type));
  return blocks.length ? blocks : null;
}

function thermalStyle(is58, fontScale = "normal") {
  const page = is58 ? "58mm" : "80mm";
  const body = is58 ? "54mm" : "72mm";
  const font = is58 ? "9.5px" : "10.5px";
  // large 与 ESC/POS 实打（双打印）同口径：只加粗、不放大字号，保持 80mm 42 / 58mm 32 列不折行。
  const scale = fontScale === "small" ? 0.88 : 1;
  const extraCss =
    fontScale === "large"
      ? `
  body { font-weight: 700; }`
      : scale === 1
        ? ""
        : `
  body { font-size: ${((is58 ? 9.5 : 10.5) * scale).toFixed(1)}px; }
  .company { font-size: ${(14 * scale).toFixed(1)}px; }
  .doc-title { font-size: ${(12 * scale).toFixed(1)}px; }
  .meta, .copy, .nofiscal, .item-calc, .thanks { font-size: ${(9.5 * scale).toFixed(1)}px; }
  .item-code { font-size: ${(9 * scale).toFixed(1)}px; }
  .offline { font-size: ${(10.5 * scale).toFixed(1)}px; }
  .total { font-size: ${(13 * scale).toFixed(1)}px; }`;
  return `
  @page { size: ${page} auto; margin: 0; }
  * { box-sizing: border-box; }
  body {
    width: ${body}; margin: 0 auto; padding: 2mm 1mm 4mm;
    font-family: "Courier New", Courier, monospace; font-size: ${font}; line-height: 1.35;
    color: #000; background: #fff; -webkit-print-color-adjust: exact;
  }
  .center { text-align: center; }
  .b { font-weight: 700; }
  .row { display: flex; justify-content: space-between; gap: 6px; }
  .row > span:first-child { word-break: break-word; }
  .divider { border-top: 1px dashed #000; margin: 5px 0; }
  .company { font-size: 14px; font-weight: 700; letter-spacing: .5px; word-break: break-word; }
  .meta { font-size: 9.5px; }
  .copy { border: 1px solid #000; padding: 2px 4px; margin: 4px 0; font-size: 9.5px; font-weight: 700; }
  .doc-title { font-size: 12px; font-weight: 700; margin: 3px 0; letter-spacing: .5px; }
  .nofiscal { border: 1px solid #000; padding: 3px 5px; margin: 4px 0; font-size: 9.5px; font-weight: 700; letter-spacing: .3px; }
  .offline { border: 2px solid #000; padding: 4px 5px; margin: 5px 0; font-size: 10.5px; font-weight: 800; letter-spacing: .2px; word-break: break-word; }
  .item { padding: 2px 0; page-break-inside: avoid; }
  .item-name { word-break: break-word; overflow-wrap: anywhere; }
  .item-code { font-size: 9px; word-break: break-word; }
  .item-calc { font-size: 9.5px; }
  .item-calc > span:first-child { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .item-calc > span:last-child { white-space: nowrap; flex-shrink: 0; }
  .total { font-size: 13px; font-weight: 700; margin-top: 4px; }
  .thanks { margin-top: 8px; font-size: 9.5px; }
  table { width: 100%; border-collapse: collapse; }
  .divider.solid { border-top-style: solid; }
  .divider.none { display: none; }
  .qr-code { margin: 6px auto 2px; display: block; }
  .qr-code svg { width: 100%; height: auto; display: block; }
  .barcode-code { width: 86%; margin: 4px auto; display: flex; align-items: center; justify-content: center; overflow: hidden; }
  .barcode-code svg { max-width: 100%; max-height: 100%; width: auto; height: auto; display: block; }
${extraCss}
`;
}

function thermalBarcodeSvg(value, { height = 60, fontSize = 9, format = "code128", width = 1.3 } = {}) {
  const text = String(value ?? "").trim();
  if (!text || typeof document === "undefined") return "";
  const render = (fmt) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    JsBarcode(svg, text, {
      format: fmt,
      height,
      width,
      fontSize,
      displayValue: true,
      margin: 0,
      background: "#ffffff",
      lineColor: "#000000",
    });
    return svg.outerHTML;
  };
  try {
    return render(format === "ean13" ? "EAN13" : "CODE128");
  } catch {
    if (format === "ean13") {
      try {
        return render("CODE128");
      } catch {
        return "";
      }
    }
    return "";
  }
}

/** 商品名按纸宽列数分行（80mm 42 列 / 58mm 32 列），与 ESC/POS 实打同口径截断。 */
function thermalItemNameLines(name, cols, nameLines) {
  const chunks = [];
  let rest = String(name ?? "").trim();
  while (rest.length && chunks.length < nameLines) {
    const size = chunks.length === 0 ? cols : cols - 2;
    const prefix = chunks.length === 0 ? "" : "  ";
    chunks.push(prefix + rest.slice(0, size));
    rest = rest.slice(size);
  }
  if (rest.length && chunks.length) {
    const lastIdx = chunks.length - 1;
    chunks[lastIdx] = `${chunks[lastIdx].slice(0, cols - 3)}...`;
  }
  return chunks;
}

function thermalTemplateItemRows(items, { nameLines, cols = 42, showCode, showQty, showUnit = true, showUnitPrice, showLineTotal = true }) {
  const clampStyle = `display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:${nameLines};overflow:hidden`;
  return items
    .map((item) => {
      const qtyPart = showQty ? `${qtyText(item.qty)}${showUnit && item.unit ? " " + esc(item.unit) : ""}` : "";
      const pricePart = showUnitPrice ? money(item.priceBs, "Bs.") : "";
      const left = [qtyPart, pricePart].filter(Boolean).join(" × ");
      const nameHtml = thermalItemNameLines(item.name, cols, nameLines)
        .map((chunk) => esc(chunk).replace(/^ +/, (spaces) => "&nbsp;".repeat(spaces.length)))
        .join("<br>");
      return `
      <div class="item">
        <div class="item-name" style="${clampStyle}">${nameHtml}</div>
        ${showCode && item.code ? `<div class="item-code">${esc(item.code)}</div>` : ""}
        <div class="row item-calc">
          <span>${left}</span>
          <span class="b">${showLineTotal ? money(item.amountBs, "Bs.") : ""}</span>
        </div>
      </div>`;
    })
    .join("");
}

/** 按模板 body 的区块顺序与开关渲染热敏小票（80 / 58 mm 共用）。 */
function renderThermalTemplateHtml(model, blocks, is58, settings = {}) {
  const { company, doc, client, items, totals, payments } = model;
  const hideEmpty = Boolean(settings && settings.hide_empty_blocks);
  const opts = {};
  for (const block of blocks) opts[block.type] = block.options || {};
  const has = (type) => Object.prototype.hasOwnProperty.call(opts, type);
  const opt = (type, key, fallback) =>
    has(type) && opts[type] && opts[type][key] !== undefined ? opts[type][key] : fallback;

  const hasDebt = totals.debt > 0.01;
  const hasRefund = totals.refunded > 0.009;
  // 内部单不再打印 "NO VÁLIDO COMO FACTURA" 横幅；只保留演练/测试票据的作废提示。
  const fiscalWarning = doc.isMock
    ? "MOCK · NO VÁLIDO COMO FACTURA"
    : doc.isTest
      ? "PRUEBA · NO VÁLIDO COMO FACTURA"
      : "";
  const render_header = () => {
    const head = [];
    if (opt("header", "show_company", true) && company.name) {
      head.push(`<div class="company">${esc(company.name)}</div>`);
    }
    if (opt("header", "show_rif", true) && company.rif) {
      head.push(`<div class="meta">RIF: ${esc(company.rif)}</div>`);
    }
    if (opt("header", "show_address", true) && company.address) {
      head.push(`<div class="meta">${esc(company.address)}</div>`);
    }
    if (opt("header", "show_phone", true) && company.phone) {
      head.push(`<div class="meta">Tel: ${esc(company.phone)}</div>`);
    }
    const headerText = String(opt("header", "text", "") || "").trim();
    if (headerText) head.push(`<div class="meta">${esc(headerText)}</div>`);
    let html = head.length ? `<div class="center">
    ${head.join("\n    ")}
  </div>` : "";
    if (opt("header", "show_copy_label", true) && doc.copyLabel) html += `
  <div class="copy center">${esc(doc.copyLabel)}</div>`;
    if (opt("header", "show_doc_title", true) && doc.title) html += `
  <div class="doc-title center">${esc(doc.title)}</div>`;
    if (fiscalWarning) html += `
  <div class="nofiscal center">${esc(fiscalWarning)}</div>`;
    if (doc.offlinePending || doc.offlineNote) {
      html += `
  <div class="offline center">${esc(doc.offlineNote || "PENDIENTE DE SINCRONIZAR")}</div>`;
    }
    return html.trim();
  };

  const render_meta = () => {
    const rows = [];
    if (opt("meta", "show_doc_no", true)) {
      rows.push(`<div class="row"><span>${esc(doc.noLabel)}</span><span class="b">${esc(doc.no)}</span></div>`);
      if (opt("meta", "show_fiscal_control", true) && doc.fiscalControl) {
        rows.push(`<div class="row"><span>${esc("Control N°:")}</span><span class="b">${esc(doc.fiscalControl)}</span></div>`);
      }
      if (opt("meta", "show_fiscal_machine", true) && doc.fiscalSerial) {
        rows.push(`<div class="row"><span>${esc("Máquina:")}</span><span>${esc(doc.fiscalSerial)}</span></div>`);
      }
    }
    if (opt("meta", "show_date", true)) {
      if (doc.date) rows.push(`<div class="row"><span>${esc("Fecha:")}</span><span>${esc(doc.date)}</span></div>`);
      if (doc.printedAt) {
        rows.push(`<div class="row"><span>${esc("Impreso:")}</span><span>${esc(doc.printedAt)}</span></div>`);
      }
    }
    if (opt("meta", "show_client", true)) {
      rows.push(`<div class="row"><span>${esc("Cliente:")}</span><span class="b">${esc(client.name)}</span></div>`);
      if (opt("meta", "show_client_rif", true) && client.rif) {
        rows.push(`<div class="row"><span>RIF:</span><span>${esc(client.rif)}</span></div>`);
      }
    }
    if (opt("meta", "show_cashier", true) && doc.cashier) {
      rows.push(`<div class="row"><span>${esc("Cajero:")}</span><span>${esc(doc.cashier)}</span></div>`);
    }
    // 与 ESC/POS 一致：没有可打印的行就不出空区块（避免预览多一条分隔线 / 空行）。
    if (!rows.length) return "";
    return `<div class="meta">
    ${rows.join("\n    ")}
  </div>`;
  };

  const render_items = () => {
    const nameLines = Math.max(1, Math.min(3, Number(opt("items", "name_lines", 2)) || 2));
    const html = items.length
      ? thermalTemplateItemRows(items, {
          nameLines,
          cols: is58 ? 32 : 42,
          showCode: Boolean(opt("items", "show_code", false)),
          showQty: Boolean(opt("items", "show_qty", true)),
          showUnit: Boolean(opt("items", "show_unit", true)),
          showUnitPrice: Boolean(opt("items", "show_unit_price", true)),
          showLineTotal: Boolean(opt("items", "show_line_total", true)),
        })
      : `<div class="center meta">${esc("Sin artículos")}</div>`;
    return html.trim();
  };

  const render_totals = () => {
    const rows = [];
    const showDiscount = Boolean(opt("totals", "show_discount", true));
    const showTax = Boolean(opt("totals", "show_tax", true));
    const igtfMode = String(opt("totals", "show_igtf", "auto"));
    const showIgtf = igtfMode === "show" ? true : igtfMode === "hide" ? false : showTax;
    if (showDiscount && totals.grossBs > 0 && totals.discountBs > 0) {
      rows.push(`<div class="row"><span>${esc("Importe bruto:")}</span><span>${money(totals.grossBs, "Bs.")}</span></div>`);
    }
    if (showDiscount && totals.discountBs > 0) {
      rows.push(`<div class="row"><span>${esc(`Descuento cliente (${formatNumber(totals.discountPct, 2)}%):`)}</span><span>-${money(totals.discountBs, "Bs.")}</span></div>`);
    }
    if (opt("totals", "show_subtotal", true) && totals.baseBs > 0) {
      rows.push(`<div class="row"><span>${esc("Subtotal:")}</span><span>${money(totals.baseBs, "Bs.")}</span></div>`);
    }
    if (showTax && totals.taxBs > 0) {
      rows.push(`<div class="row"><span>${esc("IVA:")}</span><span>${money(totals.taxBs, "Bs.")}</span></div>`);
    }
    if (showIgtf && totals.igtfBs > 0) {
      rows.push(`<div class="row"><span>IGTF:</span><span>${money(totals.igtfBs, "Bs.")}</span></div>`);
    }
    rows.push(`<div class="row total"><span>${esc("TOTAL BS:")}</span><span>${money(totals.totalBs, "Bs.")}</span></div>`);
    if (hasRefund) {
      rows.push(`<div class="row b"><span>${esc("Devuelto:")}</span><span>-${money(totals.refundedBs, "Bs.")}</span></div>`);
      rows.push(`<div class="row total"><span>${esc("TOTAL NETO BS:")}</span><span>${money(totals.netTotalBs, "Bs.")}</span></div>`);
    }
    if (opt("totals", "show_rate", true) && totals.rate > 0) {
      rows.push(`<div class="row"><span>${esc("Tasa BCV:")}</span><span>${formatNumber(totals.rate)} Bs/$</span></div>`);
    }
    if (hasDebt) {
      rows.push(`<div class="row"><span>${esc("Abonado:")}</span><span>${money(totals.paidBs, "Bs.")}</span></div>`);
      rows.push(`<div class="row b"><span>${esc("Saldo:")}</span><span>${money(totals.debtBs, "Bs.")}</span></div>`);
      if (model.terms > 0) {
        rows.push(`<div class="row"><span>${esc("Plazo:")}</span><span>${model.terms} ${esc("días")}</span></div>`);
      }
      if (model.dueDate) {
        rows.push(`<div class="row"><span>${esc("Vence:")}</span><span>${esc(model.dueDate)}</span></div>`);
      }
      if (totals.clientDebtBs > 0.001) {
        rows.push(`<div class="row b"><span>${esc("Deuda total:")}</span><span>${money(totals.clientDebtBs, "Bs.")}</span></div>`);
      }
    }
    return `<div class="meta">
    ${rows.join("\n    ")}
  </div>`;
  };

  const render_payments = () => {
    // 与 ESC/POS 实打同口径：既没有渠道金额也没有 payment_method 就整块不出；
    // hide_empty_blocks 时缺失渠道也不出空壳区块。
    const hasPayments = payments.length > 0;
    if (!hasPayments && (hideEmpty || !doc.paymentMethod)) return "";
    const rows = [];
    if (hasPayments) {
      rows.push(...payments.map((p) => `<div class="row"><span>${esc(p.label)}</span><span class="b">${money(p.amount, p.symbol)}</span></div>`));
      if (opt("payments", "show_reference", true)) {
        const refHtml = referenceRows(doc);
        if (refHtml) rows.push(refHtml);
      }
      if (opt("payments", "show_change", true) && totals.change > 0.01) {
        rows.push(`<div class="row b"><span>${esc("Vuelto:")}</span><span>${money(totals.changeBs, "Bs.")}</span></div>`);
      }
    } else {
      rows.push(`<div class="row"><span>${esc(doc.paymentMethod)}</span><span></span></div>`);
      if (opt("payments", "show_reference", true)) {
        const refHtml = referenceRows(doc);
        if (refHtml) rows.push(refHtml);
      }
    }
    const showTitle = Boolean(opt("payments", "show_title", true));
    const payTitle = String(opt("payments", "title", "") || "").trim() || "Métodos de Pago:";
    const titleHtml = showTitle
      ? `\n    <div class="b" style="margin-bottom:2px">${esc(payTitle)}</div>`
      : "";
    return `<div class="meta">${titleHtml}
    ${rows.join("\n    ")}
  </div>`;
  };

  const codePayload = (kind) => {
    if (kind === "custom") return String(opt("footer", "qr_text", "") || "").trim();
    if (kind === "total") return String(Math.round(totals.totalBs * 100) / 100);
    return String(doc.no || "").trim();
  };

  const render_footer = () => {
    const parts = [];
    if (opt("footer", "show_thanks", true)) {
      const thanks = String(opt("footer", "thanks_text", "¡Gracias por su compra!") ?? "").trim();
      if (thanks) parts.push(`<div class="b">${esc(thanks)}</div>`);
    }
    const footerText = String(opt("footer", "text", "") || "").trim();
    if (footerText) parts.push(`<div class="meta">${esc(footerText)}</div>`);
    if (opt("footer", "show_qr", false)) {
      const sizeMm = Math.max(14, Math.min(40, Number(opt("footer", "qr_size_mm", 24)) || 24));
      const ecRaw = String(opt("footer", "qr_ec", "M"));
      const ecLevel = ["L", "M", "Q", "H"].includes(ecRaw) ? ecRaw : "M";
      const svg = qrSvg(codePayload(String(opt("footer", "qr_content", "doc_no"))), { label: "QR", ecLevel });
      if (svg) {
        parts.push(`<div class="qr-code" style="width:${sizeMm}mm;height:${sizeMm}mm">${svg}</div>`);
      }
    }
    if (opt("footer", "show_barcode", false)) {
      const heightMm = Math.max(8, Math.min(30, Number(opt("footer", "barcode_height_mm", 14)) || 14));
      const formatRaw = String(opt("footer", "barcode_format", "code128"));
      const widthStep = Math.max(1, Math.min(3, Math.trunc(Number(opt("footer", "barcode_width", 1)) || 1)));
      const svg = thermalBarcodeSvg(
        codePayload(String(opt("footer", "barcode_content", "doc_no"))),
        {
          height: Math.round(heightMm * 8),
          fontSize: 9,
          format: formatRaw === "ean13" ? "ean13" : "code128",
          width: widthStep === 1 ? 1.3 : widthStep === 2 ? 1.8 : 2.3,
        },
      );
      if (svg) {
        parts.push(`<div class="barcode-code" style="height:${heightMm}mm">${svg}</div>`);
      }
    }
    return parts.length
      ? `<div class="center thanks">
    ${parts.join("\n    ")}
  </div>`
      : "";
  };

  const builders = {
    header: render_header,
    meta: render_meta,
    items: render_items,
    totals: render_totals,
    payments: render_payments,
    footer: render_footer,
  };
  const sections = [];
  for (const block of blocks) {
    const build = builders[block.type];
    if (!build) continue;
    const html = build();
    if (html) {
      sections.push(`<div class="print-block" data-block-type="${esc(block.type)}">${String(html).trim()}</div>`);
    }
  }

  const fontScaleRaw = String(opt("header", "font_scale", "normal"));
  const fontScale = ["small", "normal", "large"].includes(fontScaleRaw) ? fontScaleRaw : "normal";
  const sepRaw = String(opt("header", "separator_style", "dashed"));
  const sepStyle = ["dashed", "solid", "none"].includes(sepRaw) ? sepRaw : "dashed";
  const separator = sepStyle === "dashed" ? `<div class="divider"></div>` : `<div class="divider ${sepStyle}"></div>`;
  const content = `\n  ${sections.join(`\n\n  ${separator}\n\n  `)}`;
  const footerCopies = Math.max(1, Math.min(5, Math.trunc(Number(opt("footer", "copies", 1)) || 1)));
  const rootCopies = Math.max(1, Math.min(5, Math.trunc(Number(settings && settings.copies) || 1)));
  const copies = footerCopies > 1 ? footerCopies : rootCopies;
  const bodyHtml =
    copies > 1
      ? Array.from({ length: copies }, () => content).join(
          '\n  <div style="page-break-after: always; break-after: page;"></div>',
        )
      : content;

  return `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>${esc(doc.no)}</title>
<style>${thermalStyle(is58, fontScale)}</style>
</head>
<body>${bodyHtml}
</body>
</html>`;
}

/** 生成热敏小票 HTML；data 可以是原始结账数据或已归一的数据。
 *  options.template：打印模板 body（GET /api/print-templates/sales_receipt/{paper}/{renderer}）；
 *  options.paper：thermal80（默认）或 thermal58。没有 template → 与改造前输出一致。 */
export function renderThermalHtml(data = {}, options = {}) {
  const model = data.items && data.totals ? data : buildReceiptModel(data);
  const template = options.template || data.template || null;
  const paper = options.paper || data.paper || "thermal80";
  const blocks = thermalTemplateBlocks(template);
  if (blocks) return renderThermalTemplateHtml(model, blocks, paper === "thermal58", template.settings || {});
  const { company, doc, client, items, totals, payments } = model;
  const hasDebt = totals.debt > 0.01;
  const hasRefund = totals.refunded > 0.009;
  // 内部单不再打印 "NO VÁLIDO COMO FACTURA" 横幅；只保留演练/测试票据的作废提示。
  const fiscalWarning = doc.isMock
    ? "MOCK · NO VÁLIDO COMO FACTURA"
    : doc.isTest
      ? "PRUEBA · NO VÁLIDO COMO FACTURA"
      : "";

  return `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>${esc(doc.no)}</title>
<style>${thermalStyle(paper === "thermal58")}</style>
</head>
<body>
  <div class="center">
    ${company.name ? `<div class="company">${esc(company.name)}</div>` : ""}
    ${company.rif ? `<div class="meta">RIF: ${esc(company.rif)}</div>` : ""}
    ${company.address ? `<div class="meta">${esc(company.address)}</div>` : ""}
    ${company.phone ? `<div class="meta">Tel: ${esc(company.phone)}</div>` : ""}
  </div>

  ${doc.copyLabel ? `<div class="copy center">${esc(doc.copyLabel)}</div>` : ""}
  ${doc.title ? `<div class="doc-title center">${esc(doc.title)}</div>` : ""}
  ${fiscalWarning ? `<div class="nofiscal center">${esc(fiscalWarning)}</div>` : ""}
  ${doc.offlinePending || doc.offlineNote ? `<div class="offline center">${esc(doc.offlineNote || "PENDIENTE DE SINCRONIZAR")}</div>` : ""}

  <div class="divider"></div>

  <div class="meta">
    <div class="row"><span>${esc(doc.noLabel)}</span><span class="b">${esc(doc.no)}</span></div>
    ${doc.fiscalControl ? `<div class="row"><span>${esc("Control N°:")}</span><span class="b">${esc(doc.fiscalControl)}</span></div>` : ""}
    ${doc.fiscalSerial ? `<div class="row"><span>${esc("Máquina:")}</span><span>${esc(doc.fiscalSerial)}</span></div>` : ""}
    ${doc.date ? `<div class="row"><span>${esc("Fecha:")}</span><span>${esc(doc.date)}</span></div>` : ""}
    ${doc.printedAt ? `<div class="row"><span>${esc("Impreso:")}</span><span>${esc(doc.printedAt)}</span></div>` : ""}
    <div class="row"><span>${esc("Cliente:")}</span><span class="b">${esc(client.name)}</span></div>
    ${client.rif ? `<div class="row"><span>RIF:</span><span>${esc(client.rif)}</span></div>` : ""}
    ${doc.cashier ? `<div class="row"><span>${esc("Cajero:")}</span><span>${esc(doc.cashier)}</span></div>` : ""}
  </div>

  <div class="divider"></div>

  ${items.length ? itemRows(items) : `<div class="center meta">${esc("Sin artículos")}</div>`}

  <div class="divider"></div>

  <div class="meta">
    ${totals.grossBs > 0 && totals.discountBs > 0 ? `<div class="row"><span>${esc("Importe bruto:")}</span><span>${money(totals.grossBs, "Bs.")}</span></div>` : ""}
    ${totals.discountBs > 0 ? `<div class="row"><span>${esc(`Descuento cliente (${formatNumber(totals.discountPct, 2)}%):`)}</span><span>-${money(totals.discountBs, "Bs.")}</span></div>` : ""}
    ${totals.baseBs > 0 ? `<div class="row"><span>${esc("Subtotal:")}</span><span>${money(totals.baseBs, "Bs.")}</span></div>` : ""}
    ${totals.taxBs > 0 ? `<div class="row"><span>${esc("IVA:")}</span><span>${money(totals.taxBs, "Bs.")}</span></div>` : ""}
    ${totals.igtfBs > 0 ? `<div class="row"><span>IGTF:</span><span>${money(totals.igtfBs, "Bs.")}</span></div>` : ""}
    <div class="row total"><span>${esc("TOTAL BS:")}</span><span>${money(totals.totalBs, "Bs.")}</span></div>
    ${hasRefund ? `
      <div class="row b"><span>${esc("Devuelto:")}</span><span>-${money(totals.refundedBs, "Bs.")}</span></div>
      <div class="row total"><span>${esc("TOTAL NETO BS:")}</span><span>${money(totals.netTotalBs, "Bs.")}</span></div>
    ` : ""}
    ${totals.rate > 0 ? `<div class="row"><span>${esc("Tasa BCV:")}</span><span>${formatNumber(totals.rate)} Bs/$</span></div>` : ""}
    ${hasDebt ? `
      <div class="row"><span>${esc("Abonado:")}</span><span>${money(totals.paidBs, "Bs.")}</span></div>
      <div class="row b"><span>${esc("Saldo:")}</span><span>${money(totals.debtBs, "Bs.")}</span></div>
      ${model.terms > 0 ? `<div class="row"><span>${esc("Plazo:")}</span><span>${model.terms} ${esc("días")}</span></div>` : ""}
      ${model.dueDate ? `<div class="row"><span>${esc("Vence:")}</span><span>${esc(model.dueDate)}</span></div>` : ""}
      ${totals.clientDebtBs > 0.001 ? `<div class="row b"><span>${esc("Deuda total:")}</span><span>${money(totals.clientDebtBs, "Bs.")}</span></div>` : ""}
    ` : ""}
  </div>

  ${payments.length ? `<div class="divider"></div>
  <div class="meta">
    <div class="b" style="margin-bottom:2px">${esc("Métodos de Pago:")}</div>
    ${paymentRows(payments)}
    ${referenceRows(doc)}
    ${totals.change > 0.01 ? `<div class="row b"><span>${esc("Vuelto:")}</span><span>${money(totals.changeBs, "Bs.")}</span></div>` : ""}
  </div>` : doc.paymentMethod ? `<div class="divider"></div>
  <div class="meta">
    <div class="b" style="margin-bottom:2px">${esc("Métodos de Pago:")}</div>
    <div class="row"><span>${esc(doc.paymentMethod)}</span><span></span></div>
    ${referenceRows(doc)}
  </div>` : ""}

  <div class="divider"></div>
  <div class="center thanks">
    <div class="b">${esc("¡Gracias por su compra!")}</div>
  </div>
</body>
</html>`;
}

