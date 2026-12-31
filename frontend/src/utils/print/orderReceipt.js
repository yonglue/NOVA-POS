import { localeDateTime } from "../date";
import { toMoney } from "../money";
import { renderThermalHtml, restoreTenderedPayment } from "./receipt";
import { getThermalPaper } from "./thermalPaper";
import { refreshPrintTemplate } from "../../composables/usePrintTemplate";

/** 订单是否属于税控发票（税控发票只能在 Facturas emitidas 补打）。 */
export function isFiscalOrder(order = {}) {
  const current = order || {};
  return (
    current.document_kind === "FISCAL_INVOICE" ||
    current.document_kind === "FISCAL" ||
    ["INVOICED", "INVOICED_LATER"].includes(current.billing_status)
  );
}

export function fiscalDocMeta(order = {}) {
  const kind = order.document_kind || order.documentKind || "INTERNAL_SALE";
  // 内部单不再打印 "RECIBO INTERNO" 标题和 "NON VÁLIDO COMO FACTURA" 横幅；只有税控发票保留标题。
  const title = kind === "FISCAL_INVOICE" ? "FACTURA" : "";
  return {
    document_kind: kind,
    document_title: title,
    non_fiscal: false,
    is_mock: Boolean(order.is_mock || order.mock),
  };
}

/**
 * 订单 → 80mm 小票数据。结账预览、历史补打与移动端订单分享共用，避免多份字段映射漂移。
 * 保留旧字段名兼容（审计批次5 W5）：camelCase 优先，旧 snake_case 兜底。
 */
export function buildOrderReceiptData(order = {}, options = {}, systemConfig = {}) {
  const cfg = systemConfig || {};
  const rate = Number(order.bcvRate ?? order.bcv_rate ?? cfg.bcv_rate ?? 0);
  const changeUsd = Number(order.change_usd ?? order.changeUsd ?? 0);
  const rawPayment =
    order.paymentSplits ?? order.payment_splits ?? order.payment ?? order.paymentSplit ?? {
      cashUsd: order.totalUsd ?? order.total_usd ?? order.total ?? 0,
    };
  const totalUsd = Number(
    order.totalUsd ?? order.total_usd ?? order.totalAmountUsd ?? order.total ?? 0,
  );
  const totalBsInput = Number(order.totalBs ?? order.total_bs ?? order.totalAmountBs ?? 0);
  // total_bs 在历史接口里没有单独字段时，用汇率兜底。
  const totalBs = totalBsInput || (rate > 0 ? toMoney(totalUsd * rate) : 0);
  const rawRefunded = Number(
    order.refundedAmountUsd ??
      order.refunded_amount_usd ??
      order.refundedAmount ??
      order.refunded_amount ??
      0,
  );
  const isFullRefund =
    String(order.status || "").toUpperCase() === "REFUNDED" ||
    String(order.refund_status || order.refundStatus || "").toUpperCase() === "FULL";
  // 旧接口/历史数据可能没有退款金额，但整单已标记 REFUNDED：按原总额兜底为全额退款。
  const refundedUsd = Math.max(
    0,
    Math.min(totalUsd, Number.isFinite(rawRefunded) && rawRefunded > 0 ? rawRefunded : isFullRefund ? totalUsd : 0),
  );
  return {
    ...fiscalDocMeta(order),
    company_name: cfg.company_name || "",
    rif: cfg.rif || "",
    address: cfg.address || "",
    phone: cfg.phone || "",
    order_no: order.fiscal_invoice_no || order.orderId || order.order_no || "-",
    fiscal_invoice_no: order.fiscal_invoice_no || "",
    fiscal_control_no: order.fiscal_control_no || "",
    fiscal_serial: order.fiscal_serial || "",
    date: order.time || order.created_at || order.date || options.defaultDate || "",
    print_time: options.printTime || localeDateTime(new Date()),
    copy_label: options.copyLabel || order.copy_label || "",
    client_name: order.clientName || order.client_name || "Cliente general",
    client_rif: order.client_rif || "",
    cashier: order.operator || order.cashier || "Admin",
    exchange_rate: rate,
    items: order.items || [],
    gross_amount_usd: Number(order.grossAmountUsd ?? order.gross_amount_usd ?? 0),
    discount_amount_usd: Number(order.discountAmountUsd ?? order.discount_amount_usd ?? 0),
    client_discount_percent: Number(
      order.clientDiscountPercent ?? order.client_discount_percent ?? 0,
    ),
    base_usd: order.baseAmountUsd ?? order.base_usd ?? 0,
    tax_usd: order.taxAmountUsd ?? order.tax_usd ?? 0,
    igtf_amount_usd: order.igtfAmountUsd ?? order.igtf_amount_usd ?? 0,
    total_usd: totalUsd,
    total_bs: totalBs,
    refunded_amount_usd: refundedUsd,
    paid_amount_usd: Number(order.paid_amount_usd ?? order.paidAmountUsd ?? 0),
    payment_terms: Number(
      order.paymentTermsDays ?? order.payment_terms_days ?? order.payment_terms ?? order.paymentTerms ?? 0,
    ),
    due_date: order.due_date || "",
    change_usd: changeUsd,
    payment: restoreTenderedPayment(rawPayment, changeUsd, rate),
    custom_payment_channels:
      order.customPaymentChannels ||
      order.custom_payment_channels ||
      order.customPaymentLabels ||
      order.custom_payment_labels ||
      {},
    reference: order.paymentReference || order.reference || "",
    reference_verified: Boolean(
      order.pagoMovilVerified ??
        order.pago_movil_verified ??
        order.payment_verified ??
        false,
    ),
    reference_verified_by:
      order.pagoMovilVerifiedBy || order.pago_movil_verified_by || "",
    // 赊账后的客户累计欠款：预览/补打与结账实时小票同口径。
    client_debt_after: Number(
      order.client_debt_after ?? order.clientDebtAfter ?? order.clientDebt ?? 0,
    ),
  };
}

/**
 * 渲染与打印模板一致的 80/58mm 小票 HTML。
 * PC 预览/补打与移动端分享 PNG 共用同一份数据映射、模板读取和渲染器。
 */
export async function renderOrderReceiptHtml(order = {}, options = {}) {
  const {
    systemConfig = {},
    copyLabel = "",
    paper = getThermalPaper(),
    template,
    maxAgeMs = 30000,
  } = options;
  const docPaper = paper || getThermalPaper();
  const resolvedTemplate =
    template !== undefined
      ? template
      : await refreshPrintTemplate("sales_receipt", docPaper, "html", { maxAgeMs });
  const data = buildOrderReceiptData(
    order,
    { defaultDate: localeDateTime(new Date()), copyLabel },
    systemConfig,
  );
  return renderThermalHtml(data, { paper: docPaper, template: resolvedTemplate });
}

function scopeThermalCss(css, scopeSelector) {
  return String(css || "")
    .replace(/@page\b[^{]*\{[^}]*\}/gi, "")
    .replace(/(^|})\s*([^{}@][^{}]*?)\s*\{/g, (_match, boundary, selectorText) => {
      const selectors = selectorText
        .split(",")
        .map((raw) => raw.trim())
        .filter(Boolean)
        .map((selector) => {
          if (selector === "body" || selector === "html" || selector === ":root") {
            return scopeSelector;
          }
          if (selector.startsWith("body ")) {
            return `${scopeSelector} ${selector.slice(5).trim()}`;
          }
          if (selector.startsWith("body.") || selector.startsWith("body:")) {
            return `${scopeSelector}${selector.slice(4)}`;
          }
          return `${scopeSelector} ${selector}`;
        });
      return `${boundary}\n${selectors.join(", ")} {`;
    });
}

/**
 * 把 renderOrderReceiptHtml 生成的完整 HTML 文档拆成可挂到普通 DOM 的片段，
 * 并把小票 CSS 选择器限定在 scopeSelector 内。
 * 移动端分享 PNG 需要离屏 DOM 截图：html-to-image 对含 iframe 的父节点会重复克隆
 * iframe 内容，不能直接把屏幕预览的 iframe 包进截图目标。
 */
export function buildReceiptCaptureFragment(html, scopeClass) {
  const source = String(html || "");
  const styleMatch = source.match(/<style[^>]*>([\s\S]*?)<\/style>/i);
  const bodyMatch = source.match(/<body[^>]*>([\s\S]*?)<\/body>/i);
  const scopeSelector = `.${String(scopeClass || "").replace(/^\./, "")}`;
  return {
    css: scopeThermalCss(styleMatch?.[1] || "", scopeSelector),
    bodyHtml: bodyMatch?.[1] || "",
  };
}