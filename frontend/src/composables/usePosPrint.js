import { ref, nextTick } from "vue";
import { localeDateTime } from "../utils/date";
import { renderThermalHtml } from "../utils/print/receipt";
import { usePrintAgent } from "./usePrintAgent";

export function usePosPrint(showToast, systemConfig) {
  const { isConnected, printReceipt } = usePrintAgent();
  const receiptPreviewVisible = ref(false);
  const previewIframe = ref(null);

  /** 统一用 iframe 渲染 + 浏览器打印；离线下线也能出票。 */
  const printHtml = (html) => {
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

  /**
   * 结账/补打统一入口。
   * options.copyLabel：补打时传「COPIA」等标记，让热敏票能和原件区分。
   */
  const autoPrintReceipt = async (receiptData, options = {}) => {
    const payload = {
      ...receiptData,
      copy_label: options.copyLabel || receiptData.copy_label || "",
    };

    // 打印代理（ESC/POS 静默直打）恢复后走这里；当前 PRINT_ENABLED=false
    if (isConnected.value) {
      printReceipt({
        lang: "es",
        companyName: payload.company_name || systemConfig.value?.company_name || "TOS ERP",
        companyRif: payload.rif || systemConfig.value?.rif || "",
        companyAddress: payload.address || systemConfig.value?.address || "",
        companyPhone: payload.phone || systemConfig.value?.phone || "",
        order_no: payload.order_no || "-",
        date: payload.date || localeDateTime(new Date()),
        client_name: payload.client_name || "Contado",
        operator: payload.cashier || payload.operator || "Admin",
        items: payload.items || [],
        subtotal: payload.base_usd || payload.subtotal || 0,
        iva: payload.tax_usd || payload.iva || 0,
        total_usd: payload.total_usd || 0,
        total_bs: payload.total_bs || 0,
        payment: payload.payment || {},
      })
        .then(() => console.log("WebSocket 打印成功"))
        .catch((err) => console.warn("WebSocket 打印失败:", err.message));
      return;
    }

    printHtml(renderThermalHtml(payload));
  };

  const previewOrderTicket = (order) => {
    const html = renderThermalHtml({
      company_name: systemConfig.value?.company_name || "TOS ERP",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: order.orderId || order.order_no || "-",
      date: order.date || localeDateTime(new Date()),
      print_time: localeDateTime(new Date()),
      client_name: order.clientName || order.client_name || "Consumidor final",
      client_rif: order.client_rif || "",
      cashier: order.operator || "Admin",
      exchange_rate: systemConfig.value?.bcv_rate || 0,
      items: order.items || [],
      base_usd: order.base_usd || order.baseAmountUsd || 0,
      tax_usd: order.tax_usd || order.taxAmountUsd || 0,
      total_usd: order.total || order.total_usd || order.totalAmountUsd || 0,
      total_bs: order.total_bs || order.totalAmountBs || 0,
      payment: order.payment || order.paymentSplit || { cashUsd: order.total || 0 },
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
      previewIframe.value.contentWindow.focus();
      previewIframe.value.contentWindow.print();
    }
  };

  /** 历史订单补打：走同一 80mm 渲染器，并打上 COPIA 标记。 */
  const reprintOrderTicket = (order) => {
    const receiptData = {
      company_name: systemConfig.value?.company_name || "TOS ERP",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: order.orderId || order.order_no || "-",
      date: order.time || order.created_at || order.date || "",
      print_time: localeDateTime(new Date()),
      copy_label: "COPIA / REIMPRESIÓN",
      client_name: order.clientName || order.client_name || "Consumidor final",
      cashier: order.operator || order.cashier || "Admin",
      exchange_rate: order.bcvRate || systemConfig.value?.bcv_rate || 0,
      items: order.items || [],
      base_usd: order.baseAmountUsd ?? order.base_usd ?? 0,
      tax_usd: order.taxAmountUsd ?? order.tax_usd ?? 0,
      igtf_amount_usd: order.igtfAmountUsd ?? 0,
      total_usd: order.totalUsd ?? order.total_usd ?? 0,
      total_bs: order.totalBs ?? order.total_bs ?? 0,
      paid_amount_usd: order.paid_amount_usd ?? 0,
      due_date: order.due_date || "",
      change_usd: order.change_usd ?? 0,
      payment: order.paymentSplits || order.payment || {},
      reference: order.paymentReference || "",
    };
    // total_bs 在历史接口里没有单独字段时，用汇率兜底
    if (!receiptData.total_bs && receiptData.exchange_rate) {
      receiptData.total_bs = Number(
        (Number(receiptData.total_usd) * Number(receiptData.exchange_rate)).toFixed(2)
      );
    }
    showToast(`COPIA · ${receiptData.order_no}`, "success");
    autoPrintReceipt(receiptData);
  };

  return {
    isConnected,
    receiptPreviewVisible,
    previewIframe,
    autoPrintReceipt,
    previewOrderTicket,
    printFromPreview,
    reprintOrderTicket,
  };
}
