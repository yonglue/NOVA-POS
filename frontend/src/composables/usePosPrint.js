import { ref, nextTick } from "vue";
import { localeDateTime } from "../utils/date";
import { toMoney } from "../utils/money";
import { renderThermalHtml, restoreTenderedPayment } from "../utils/print/receipt";
import { getThermalPaper } from "../utils/print/thermalPaper";
import { refreshPrintTemplate } from "./usePrintTemplate";
import { usePrintAgent } from "./usePrintAgent";
import { localize } from "./useI18n";

const isDesktopShell = () =>
  typeof window !== "undefined" &&
  (Boolean(window.pywebview) || /WebView2/i.test(navigator.userAgent || ""));

export function usePosPrint(showToast, systemConfig) {
  const {
    isConnected,
    printerReady,
    pdfPrinterReady,
    pdfPrinterName,
    printReceipt,
    printPdf,
    openDrawer,
  } = usePrintAgent();
  const receiptPreviewVisible = ref(false);
  const previewIframe = ref(null);

  /**
   * window.print 需要文档焦点，所以隐藏 iframe 会抢走 activeElement。
   * 打印完必须把焦点还回页面：否则收银台所有快捷键（F1/F2/F3…）都会打进 iframe，
   * 必须先用鼠标点一下页面才恢复——没装打印代理的店每次结账都会踩。
   */
  const restorePageFocus = (previous) => {
    if (previous && typeof previous.focus === "function" && document.contains(previous)) {
      previous.focus({ preventScroll: true });
      return;
    }
    if (typeof window !== "undefined" && typeof window.focus === "function") window.focus();
  };

  /** 统一用 iframe 渲染 + 浏览器打印；离线下线也能出票。 */
  const printHtml = (html) => {
    const previousFocus = document.activeElement;
    const iframe = document.createElement("iframe");
    iframe.style.position = "fixed";
    iframe.style.width = "0";
    iframe.style.height = "0";
    iframe.style.border = "none";
    document.body.appendChild(iframe);

    const doc = iframe.contentWindow.document;
    doc.open();
    doc.write(html);
    doc.close();

    setTimeout(() => {
      iframe.contentWindow.focus();
      try {
        iframe.contentWindow.print();
      } finally {
        restorePageFocus(previousFocus);
      }
      setTimeout(() => {
        if (document.body.contains(iframe)) document.body.removeChild(iframe);
      }, 3000);
    }, 500);
  };

  /**
   * 结账/补打统一入口。
   * options.copyLabel：补打时传「COPIA」等标记，让热敏票能和原件区分。
   */
  const autoPrintReceipt = async (receiptData, options = {}) => {
    const payload = {
      ...receiptData,
      copy_label: options.copyLabel || receiptData.copy_label || "",
    };

    // 热敏纸宽（80/58）与「实打(escpos) / 浏览器(html)」两份生效模板；
    // 缓存 30 秒内直接命中，离线或接口失败回退内置版式，不阻塞出票。
    const paper = getThermalPaper();
    const [escposTemplate, htmlTemplate] = await Promise.all([
      refreshPrintTemplate("sales_receipt", paper, "escpos", { maxAgeMs: 30000 }),
      refreshPrintTemplate("sales_receipt", paper, "html", { maxAgeMs: 30000 }),
    ]);

    // 优先走本地代理：ESC/POS 静默直打，不弹系统打印框。
    // 不先看 isConnected：页面刚加载时还没连过代理，必须先让 printReceipt 尝试连接。
    try {
      // 直接透传完整小票数据，代理与浏览器预览共用同一套字段，避免两边漂移。
      await printReceipt({
        ...payload,
        lang: "es",
        paper,
        ...(escposTemplate ? { template: escposTemplate } : {}),
      });
      return;
    } catch (err) {
      console.warn("WebSocket 打印失败:", err.message);
      // 桌面安装包（pywebview/WebView2）里再弹浏览器打印框只会多一道无用对话框：
      // 直接提示代理异常，让收银员修代理或到 Facturas 补打。
      if (isDesktopShell()) {
        showToast(
          localize(
            "Agente de impresión no disponible. Inicie NOVA POS Print Agent o reimprima desde Facturas.",
          ),
          "error",
        );
        return;
      }
      // 纯浏览器调试环境仍保留降级，方便没装代理时出票。
      showToast(localize("Impresora local falló, usando impresión del navegador"), "error");
    }

    printHtml(renderThermalHtml(payload, { paper, template: htmlTemplate }));
  };

  const fiscalDocMeta = (order = {}) => {
    const kind = order.document_kind || order.documentKind || "INTERNAL_SALE";
    const title =
      kind === "FISCAL_INVOICE"
        ? "FACTURA"
        : systemConfig.value?.fiscal_mode_enabled
          ? "RECIBO INTERNO"
          : "";
    return {
      document_kind: kind,
      document_title: title,
      non_fiscal: Boolean(
        systemConfig.value?.fiscal_mode_enabled && kind === "INTERNAL_SALE",
      ),
      is_mock: Boolean(order.is_mock || order.mock),
    };
  };

  /**
   * 订单 → 80mm 小票数据。结账预览与历史补打共用，避免两份字段映射漂移。
   * 保留旧字段名兼容（审计批次5 W5）：camelCase 优先，旧 snake_case 兜底。
   */
  const buildOrderReceiptData = (order = {}, options = {}) => {
    const rate = Number(order.bcvRate ?? order.bcv_rate ?? systemConfig.value?.bcv_rate ?? 0);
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
    return {
      ...fiscalDocMeta(order),
      company_name: systemConfig.value?.company_name || "",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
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
      paid_amount_usd: Number(order.paid_amount_usd ?? order.paidAmountUsd ?? 0),
      payment_terms: Number(
        order.paymentTermsDays ?? order.payment_terms_days ?? order.payment_terms ?? order.paymentTerms ?? 0,
      ),
      due_date: order.due_date || "",
      change_usd: changeUsd,
      payment: restoreTenderedPayment(rawPayment, changeUsd, rate),
      reference: order.paymentReference || order.reference || "",
      // 赊账后的客户累计欠款：预览/补打与结账实时小票同口径。
      client_debt_after: Number(
        order.client_debt_after ?? order.clientDebtAfter ?? order.clientDebt ?? 0,
      ),
    };
  };

  const previewOrderTicket = async (order) => {
    const paper = getThermalPaper();
    const template = await refreshPrintTemplate("sales_receipt", paper, "html", {
      maxAgeMs: 30000,
    });
    const html = renderThermalHtml(
      buildOrderReceiptData(order, { defaultDate: localeDateTime(new Date()) }),
      { paper, template },
    );

    receiptPreviewVisible.value = true;

    nextTick(() => {
      if (previewIframe.value) {
        const doc = previewIframe.value.contentWindow.document;
        doc.open();
        doc.write(html);
        doc.close();
      }
    });
  };

  const printFromPreview = () => {
    if (previewIframe.value) {
      const previousFocus = document.activeElement;
      previewIframe.value.contentWindow.focus();
      try {
        previewIframe.value.contentWindow.print();
      } finally {
        restorePageFocus(previousFocus);
      }
    }
  };

  /** A4 PDF 静默打印：PDF blob → base64 → print-agent → 系统 PDF 队列。 */
  const printPdfViaAgent = (blob, filename) =>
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

  /** 历史订单补打：走同一 80mm 渲染器，并打上 COPIA 标记。 */
  const reprintOrderTicket = (order) => {
    const receiptData = buildOrderReceiptData(order, {
      copyLabel: "COPIA / REIMPRESION",
    });
    showToast(`COPIA · ${receiptData.order_no}`, "success");
    autoPrintReceipt(receiptData);
  };

  /** 开钱箱：只发 ESC/POS 脉冲，不打印。失败时给一句提示，不影响继续收银。 */
  const openCashDrawer = async () => {
    try {
      await openDrawer();
      return true;
    } catch (err) {
      console.warn("Abrir gaveta falló:", err.message);
      showToast(
        localize("No se pudo abrir la gaveta. Verifique el agente de impresión."),
        "error",
      );
      return false;
    }
  };

  return {
    isConnected,
    printerReady,
    pdfPrinterReady,
    pdfPrinterName,
    printPdfViaAgent,
    receiptPreviewVisible,
    previewIframe,
    buildOrderReceiptData,
    autoPrintReceipt,
    previewOrderTicket,
    printFromPreview,
    reprintOrderTicket,
    openCashDrawer,
  };
}
