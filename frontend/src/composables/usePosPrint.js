import { ref, nextTick } from "vue";
import { apiFetch } from "../utils/api";
import { localeDateTime } from "../utils/date";
import { generateReceiptHtml } from "../utils/pos/receipt";
import { usePrintAgent, PRINT_ENABLED } from "./usePrintAgent";

export function usePosPrint(showToast, systemConfig) {
  const { isConnected, printReceipt } = usePrintAgent();
  const receiptPreviewVisible = ref(false);
  const previewIframe = ref(null);

  const autoPrintReceipt = async (receiptData) => {
    // 🚨 临时放行：打印代理开关（PRINT_ENABLED=false）不再阻断浏览器打印。
    // 保留此行注释，恢复打印代理时只需取消注释即可。
    // if (!PRINT_ENABLED) return;
    if (isConnected.value) {
      printReceipt({
        lang: "es",
        companyName: receiptData.company_name || systemConfig.value?.company_name || "TOS ERP",
        companyRif: receiptData.rif || systemConfig.value?.rif || "",
        companyAddress: receiptData.address || systemConfig.value?.address || "",
        companyPhone: receiptData.phone || systemConfig.value?.phone || "",
        order_no: receiptData.order_no || "-",
        date: receiptData.date || localeDateTime(new Date()),
        client_name: receiptData.client_name || "Contado",
        operator: receiptData.cashier || receiptData.operator || "Admin",
        items: receiptData.items || [],
        subtotal: receiptData.base_usd || receiptData.subtotal || 0,
        iva: receiptData.tax_usd || receiptData.iva || 0,
        total_usd: receiptData.total_usd || 0,
        total_bs: receiptData.total_bs || 0,
        payment: receiptData.payment || {},
      })
        .then(() => console.log("WebSocket 打印成功"))
        .catch((err) => console.warn("WebSocket 打印失败:", err.message));
      return;
    }

    try {
      await apiFetch("/api/printer/receipt", {
        method: "POST",
        body: JSON.stringify({ data: receiptData }),
      }).catch(() => {});
    } catch (e) {}

    const html = generateReceiptHtml(receiptData);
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
      iframe.contentWindow.print();
      setTimeout(() => {
        if (document.body.contains(iframe)) document.body.removeChild(iframe);
      }, 3000);
    }, 500);
  };

  const previewOrderTicket = (order) => {
    const receiptData = {
      company_name: systemConfig.value?.company_name || "TOSTIYK (TK)",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: order.orderId || order.order_no || "REIMPRESION",
      date: order.date || localeDateTime(new Date()),
      print_time: localeDateTime(new Date()),
      client_name: order.clientName || order.client_name || "Cliente General",
      client_rif: order.client_rif || "",
      cashier: order.operator || "Admin",
      exchange_rate: systemConfig.value?.bcv_rate || 0,
      items: order.items || [],
      base_usd: order.base_usd || order.baseAmountUsd || 0,
      tax_usd: order.tax_usd || order.taxAmountUsd || 0,
      total_usd: order.total || order.total_usd || order.totalAmountUsd || 0,
      total_bs: order.total_bs || order.totalAmountBs || 0,
      payment: order.payment || order.paymentSplit || { cashUsd: order.total || 0 },
    };

    const html = generateReceiptHtml(receiptData);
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
      previewIframe.value.contentWindow.focus();
      previewIframe.value.contentWindow.print();
    }
  };

  const reprintOrderTicket = (order) => {
    showToast(`Reimprimir ticket #${order.orderId}`, "success");
    const receiptData = {
      company_name: systemConfig.value?.company_name || "TOSTIYK (TK)",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: order.orderId || order.order_no || "REIMPRESION",
      date: order.date || localeDateTime(new Date()),
      print_time: localeDateTime(new Date()),
      client_name: order.clientName || order.client_name || "Cliente General",
      client_rif: order.client_rif || "",
      cashier: order.operator || "Admin",
      exchange_rate: systemConfig.value?.bcv_rate || 0,
      items: order.items || [],
      base_usd: order.base_usd || order.baseAmountUsd || 0,
      tax_usd: order.tax_usd || order.taxAmountUsd || 0,
      total_usd: order.total || order.total_usd || order.totalAmountUsd || 0,
      total_bs: order.total_bs || order.totalAmountBs || 0,
      payment: order.payment || order.paymentSplit || { cashUsd: order.total || 0 },
    };
    autoPrintReceipt(receiptData);
  };

  return {
    isConnected,
    receiptPreviewVisible,
    previewIframe,
    autoPrintReceipt,
    previewOrderTicket,
    printFromPreview,
    reprintOrderTicket
  };
}
