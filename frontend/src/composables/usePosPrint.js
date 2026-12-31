import { ref, nextTick } from "vue";
import { getThermalPaper } from "../utils/print/thermalPaper";
import {
  buildOrderReceiptData as buildOrderReceiptDataShared,
  renderOrderReceiptHtml,
} from "../utils/print/orderReceipt";
import { refreshPrintTemplate } from "./usePrintTemplate";
import { usePrintAgent } from "./usePrintAgent";
import { localize } from "./useI18n";

const isDesktopShell = () =>
  typeof window !== "undefined" &&
  (Boolean(window.pywebview) ||
    Boolean(window.chrome && window.chrome.webview) ||
    /WebView2/i.test(navigator.userAgent || ""));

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

  /**
   * 结账/补打统一入口。
   * options.copyLabel：补打时传「COPIA」等标记，让热敏票能和原件区分。
   */
  const autoPrintReceipt = async (receiptData, options = {}) => {
    const payload = {
      ...receiptData,
      copy_label: options.copyLabel || receiptData.copy_label || "",
    };

    // 热敏纸宽（80/58）与实打模板；缓存 30 秒内直接命中，接口失败回退内置版式。
    const paper = getThermalPaper();
    const escposTemplate = await refreshPrintTemplate("sales_receipt", paper, "escpos", {
      maxAgeMs: 30000,
    });

    // 只走本地代理：ESC/POS 静默直打，不弹系统打印框。
    // 不先看 isConnected：页面刚加载时还没连过代理，必须先让 printReceipt 尝试连接。
    try {
      // 直接透传完整小票数据，代理与浏览器预览共用同一套字段，避免两边漂移。
      await printReceipt({
        ...payload,
        lang: "es",
        paper,
        ...(escposTemplate ? { template: escposTemplate } : {}),
      });
    } catch (err) {
      // 不再回退浏览器打印：热敏队列是 RAW 口（Generic / Text Only 一类驱动），
      // 浏览器排版经驱动重排必然乱码（一字符一行 + CJK 乱码）。宁可明确报错，
      // 让收银员修代理或到 Facturas 补打，也不输出一张废纸。
      console.warn("WebSocket 打印失败:", err.message);
      showToast(
        localize(
          isDesktopShell()
            ? "Agente de impresión no disponible. Inicie NOVA POS Print Agent o reimprima desde Facturas."
            : "No se pudo imprimir en la impresora térmica. Revise el agente de impresión.",
        ),
        "error",
      );
    }
  };

  const buildOrderReceiptData = (order = {}, options = {}) =>
    buildOrderReceiptDataShared(order, options, systemConfig?.value || {});

  const previewOrderTicket = async (order) => {
    const html = await renderOrderReceiptHtml(order, {
      systemConfig: systemConfig?.value || {},
    });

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
