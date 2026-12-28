import { ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "./useI18n";
import { printOrPreviewOrderA4 } from "../utils/print/orderA4";
import { isDesktopShell } from "../utils/print/pdf";

/** 批发收银台报价生成、PDF 打印与失败重打。 */
export function useWholesaleQuotation({
  canCreateQuotations,
  cartItems,
  client,
  clientPriceTier,
  pendingQuoteId,
  selectedIndex,
  submitting,
  toastNotify,
  pdfPrinterReady,
  printPdfViaAgent,
  resetPayment,
  emit,
}) {
  const isGeneratingQuote = ref(false);
  const quoteResultVisible = ref(false);
  const quoteResult = ref(null);
  const quoteReprinting = ref(false);
  const notify = (msg) => toastNotify(msg, "error");

// 报价是付款前的动作：只生成快照并打印 A4，不扣库存、不产生订单/应收。
const generateQuotation = async () => {
  if (isGeneratingQuote.value || submitting.value) return;
  if (!canCreateQuotations.value) {
    notify(localize('No tiene permiso para crear cotizaciones.'));
    return;
  }
  if (!cartItems.value.length) {
    notify(localize('El pedido está vacío.'));
    return;
  }

  let pdfWindow = null;
  if (!isDesktopShell() && !pdfPrinterReady.value) {
    // 先占住用户手势，避免 await 后新窗口被浏览器拦截。
    pdfWindow = window.open('about:blank', '_blank');
    if (pdfWindow) {
      try {
        pdfWindow.document.title = 'Cargando PDF...';
        pdfWindow.document.body.textContent = 'Cargando PDF...';
      } catch (_) {
        /* about:blank 在部分壳内不可写，交给 A4 helper 兜底 */
      }
    }
  }

  isGeneratingQuote.value = true;
  let quotation = null;
  try {
    const response = await apiFetch('/api/quotations/generate', {
      method: 'POST',
      body: JSON.stringify({
        client_id: client.value?.id ?? null,
        client_name: client.value?.name || 'Cliente General',
        lang: 'es',
        payment_method: 'quotation',
        sale_mode: 'mayor',
        items: cartItems.value.map((item) => ({
          code: item.code,
          name: item.name,
          brand: item.brand || 'GENERAL',
          quantity: item.quantity,
          price: item.price,
          unit_code: item.unit_code || 'base',
          base_quantity: item.base_quantity ?? null,
          base_price: item.base_price ?? null,
          packaging_price: item.packaging_price ?? null,
          packaging_qty: item.packaging_qty ?? null,
          price_tier: item.price_tier || (client.value ? clientPriceTier.value : null),
          tier_manual: Boolean(item.tier_manual),
        })),
      }),
    });
    if (!response.ok) throw new Error(await readApiError(response));
    quotation = await response.json();

    const recordId = Number(quotation.quotation_id);
    if (!Number.isInteger(recordId) || recordId <= 0) {
      throw new Error(localize('No se pudo identificar la cotización generada.'));
    }

    let printHandled = false;
    let printError = '';
    try {
      printHandled = await printOrPreviewOrderA4(recordId, {
        win: pdfWindow,
        source: 'quotation',
        filename: `Cotizacion_${quotation.quotation_no || recordId}.pdf`,
        printViaAgent: printPdfViaAgent,
      });
    } catch (printErr) {
      if (pdfWindow && !pdfWindow.closed) pdfWindow.close();
      printError = printErr?.message || localize('No se pudo imprimir el PDF.');
    }
    pdfWindow = null;

    cartItems.value = [];
    selectedIndex.value = -1;
    pendingQuoteId.value = null;
    resetPayment();
    emit('refresh');
    quoteResult.value = {
      id: recordId,
      no: quotation.quotation_no || String(recordId),
      state: printError ? 'error' : (printHandled ? 'ready' : 'downloaded'),
      message: printError
        ? `${localize('La cotización se guardó, pero el PDF no se pudo imprimir.')} ${printError}`
        : (printHandled
          ? localize('PDF abierto o enviado a la impresora.')
          : localize('PDF descargado')),
    };
    quoteResultVisible.value = true;
  } catch (err) {
    if (pdfWindow && !pdfWindow.closed) pdfWindow.close();
    // 报价单已经落库时也清空，避免用户重试生成重复报价。
    if (quotation) {
      cartItems.value = [];
      selectedIndex.value = -1;
      pendingQuoteId.value = null;
      resetPayment();
      emit('refresh');
      quoteResult.value = {
        id: Number(quotation.quotation_id),
        no: quotation.quotation_no || String(quotation.quotation_id),
        state: 'error',
        message: `${localize('La cotización se guardó, pero el PDF no se pudo imprimir.')} ${err?.message || ''}`.trim(),
      };
      quoteResultVisible.value = true;
    } else {
      notify(err?.message || localize('No se pudo generar la cotización.'));
    }
  } finally {
    isGeneratingQuote.value = false;
  }
};

const reprintQuote = async () => {
  const quote = quoteResult.value;
  if (!quote?.id || quoteReprinting.value) return;
  quoteReprinting.value = true;
  let pdfWindow = null;
  if (!isDesktopShell() && !pdfPrinterReady.value) {
    pdfWindow = window.open('about:blank', '_blank');
  }
  try {
    const handled = await printOrPreviewOrderA4(quote.id, {
      win: pdfWindow,
      source: 'quotation',
      filename: `Cotizacion_${quote.no || quote.id}.pdf`,
      printViaAgent: printPdfViaAgent,
    });
    quote.state = handled ? 'ready' : 'downloaded';
    quote.message = handled
      ? localize('PDF abierto o enviado a la impresora.')
      : localize('PDF descargado');
  } catch (err) {
    if (pdfWindow && !pdfWindow.closed) pdfWindow.close();
    quote.state = 'error';
    quote.message = `${localize('No se pudo imprimir el PDF.')} ${err?.message || ''}`.trim();
  } finally {
    pdfWindow = null;
    quoteReprinting.value = false;
  }
};


  return {
    isGeneratingQuote,
    quoteResultVisible,
    quoteResult,
    quoteReprinting,
    generateQuotation,
    reprintQuote,
  };
}
