import { computed, ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "./useI18n";

/** 工资页付款登记、付款历史/作废、工资条下载、汇总导出与工资条历史。 */
export function usePayrollPayments({
  selectedPeriod,
  isLegalPeriod,
  fetchPeriods,
  loadDetail,
  selectedId,
  showToast,
}) {
  const paymentVisible = ref(false);
  const paymentRow = ref(null);
  const paymentReference = ref("");
  const paymentAmount = ref(0);
  const paymentCurrency = ref("VES");
  const paymentMethod = ref("");
  const paymentBusy = ref(false);
  const paymentRequestId = ref("");
  const historyVisible = ref(false);
  const historyRow = ref(null);
  const payslipHistoryVisible = ref(false);
  const payslipHistoryRow = ref(null);
  const payslipIssues = ref([]);
  const payslipHistoryBusy = ref(false);
  const reverseVisible = ref(false);
  const reverseTarget = ref(null);
  const reverseReason = ref("");
  const reverseBusy = ref(false);

const remainingOf = (row, currency = null) => {
  if (!row) return 0;
  if (isLegalPeriod.value) {
    const cur = String(currency || paymentCurrency.value || "VES").toUpperCase();
    if (cur === "USD") {
      return Math.max(Number(row.remaining_usd ?? (Number(row.net_usd || 0) - Number(row.paid_usd || 0))), 0);
    }
    return Math.max(Number(row.remaining_ves ?? (Number(row.net_ves || 0) - Number(row.paid_ves || 0))), 0);
  }
  if (row.remaining_amount !== undefined && row.remaining_amount !== null) return Number(row.remaining_amount);
  return Math.max(Number(row.net_salary || 0) - Number(row.paid_amount || 0), 0);
};
const hasRemaining = (row) =>
  isLegalPeriod.value
    ? remainingOf(row, "VES") > 0 || remainingOf(row, "USD") > 0
    : remainingOf(row) > 0;
const normalizePaymentMethod = (value, currency) => {
  const method = String(value || "").trim().toUpperCase();
  if (["EFECTIVO", "CASH", "CASH_USD", "CASH_BS"].includes(method)) {
    return String(currency || "USD").toUpperCase() === "VES" ? "CASH_BS" : "CASH_USD";
  }
  if (["TRANSFERENCIA", "TRANSFER"].includes(method)) return "TRANSFER";
  if (["PAGO MOVIL", "PAGO_MOVIL", "PAGOMOVIL"].includes(method)) return "PAGO_MOVIL";
  if (["TARJETA", "CARD", "PUNTO"].includes(method)) return "CARD";
  return method;
};
const paymentOptionsFor = (row, currency = null) => {
  const cur = String(currency || paymentCurrency.value || row?.currency || "USD").toUpperCase();
  const cash = cur === "VES" ? "CASH_BS" : "CASH_USD";
  return [
    { value: cash, label: localize("Efectivo") },
    { value: "TRANSFER", label: localize("Transferencia") },
    { value: "PAGO_MOVIL", label: localize("Pago Móvil") },
    { value: "CARD", label: localize("Tarjeta / Punto") },
    { value: "ZELLE", label: "Zelle" },
    { value: "USDT", label: "USDT" },
  ];
};
const paymentCurrencyOptions = computed(() => {
  const options = [];
  if (remainingOf(paymentRow.value, "VES") > 0) options.push({ value: "VES", label: "VES" });
  if (remainingOf(paymentRow.value, "USD") > 0) options.push({ value: "USD", label: "USD" });
  return options.length ? options : [{ value: "VES", label: "VES" }];
});
const paymentNet = computed(() => {
  const row = paymentRow.value;
  if (!row) return 0;
  return isLegalPeriod.value
    ? Number((paymentCurrency.value === "USD" ? row.net_usd : row.net_ves) || 0)
    : Number(row.net_salary || 0);
});
const paymentPaid = computed(() => {
  const row = paymentRow.value;
  if (!row) return 0;
  return isLegalPeriod.value
    ? Number((paymentCurrency.value === "USD" ? row.paid_usd : row.paid_ves) || 0)
    : Number(row.paid_amount || 0);
});
const paymentRemaining = computed(() => remainingOf(paymentRow.value, paymentCurrency.value));
const paymentMethodOptions = computed(() => paymentOptionsFor(paymentRow.value, paymentCurrency.value));
const paymentMethodIsCash = computed(() => ["CASH_USD", "CASH_BS"].includes(String(paymentMethod.value || "")));
const onPaymentCurrencyChange = () => {
  paymentAmount.value = remainingOf(paymentRow.value, paymentCurrency.value);
  paymentMethod.value =
    normalizePaymentMethod(paymentMethod.value, paymentCurrency.value) ||
    paymentOptionsFor(paymentRow.value, paymentCurrency.value)[0].value;
};
const makePaymentRequestId = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `payroll-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
};
const openPayment = (row) => {
  paymentRow.value = row;
  paymentReference.value = "";
  paymentRequestId.value = makePaymentRequestId();
  if (isLegalPeriod.value) {
    paymentCurrency.value = remainingOf(row, "VES") > 0 ? "VES" : "USD";
  } else {
    paymentCurrency.value = String(row.currency || "USD").toUpperCase();
  }
  paymentAmount.value = remainingOf(row, paymentCurrency.value);
  paymentMethod.value = normalizePaymentMethod(row.payment_method, paymentCurrency.value) || paymentMethodOptions.value[0].value;
  paymentVisible.value = true;
};

const submitPayment = async () => {
  if (!selectedPeriod.value || !paymentRow.value || paymentBusy.value) return;
  const amount = Number(paymentAmount.value) || 0;
  if (amount <= 0) {
    showToast(localize("El monto del pago debe ser mayor que cero"), "error");
    return;
  }
  if (amount > remainingOf(paymentRow.value, paymentCurrency.value) + 0.009) {
    showToast(`${localize("El monto supera el saldo pendiente")} (${paymentCurrency.value})`, "error");
    return;
  }
  if (!String(paymentMethod.value || "").trim()) {
    showToast(localize("Indica la forma de pago"), "error");
    return;
  }
  paymentBusy.value = true;
  try {
    const periodId = selectedPeriod.value.id;
    const res = await apiFetch(
      `/api/payroll/periods/${periodId}/items/${paymentRow.value.id}/payment`,
      {
        method: "POST",
        body: JSON.stringify({
          reference: paymentReference.value.trim() || null,
          amount: Number(paymentAmount.value) || 0,
          currency: isLegalPeriod.value ? paymentCurrency.value : null,
          payment_method: paymentMethod.value.trim() || null,
          request_id: paymentRequestId.value,
        }),
      },
    );
    if (!res.ok) throw new Error(await readApiError(res));
    paymentVisible.value = false;
    await fetchPeriods();
    selectedId.value = periodId;
    await loadDetail(periodId);
    showToast(localize("Pago registrado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    paymentBusy.value = false;
  }
};

const paymentMethodLabel = (method) => ({
  TRANSFER: localize("Transferencia"),
  CASH_USD: localize("Efectivo USD"),
  CASH_BS: localize("Efectivo Bs"),
  PAGO_MOVIL: localize("Pago móvil"),
  CARD: localize("Punto de venta"),
  ZELLE: "Zelle",
  USDT: "USDT",
})[method] || method || "—";

const openPaymentHistory = (row) => {
  historyRow.value = row;
  historyVisible.value = true;
};

const openPaymentReversal = (payment) => {
  reverseTarget.value = payment;
  reverseReason.value = "";
  reverseVisible.value = true;
};

const submitPaymentReversal = async () => {
  if (!selectedPeriod.value || !historyRow.value || !reverseTarget.value || reverseBusy.value) return;
  if (!reverseReason.value.trim()) {
    showToast(localize("Indica el motivo de reversión"), "error");
    return;
  }
  reverseBusy.value = true;
  try {
    const periodId = selectedPeriod.value.id;
    const rowId = historyRow.value.id;
    const paymentId = reverseTarget.value.id;
    const res = await apiFetch(
      `/api/payroll/periods/${periodId}/items/${rowId}/payments/${paymentId}/reverse`,
      {
        method: "POST",
        body: JSON.stringify({ reason: reverseReason.value.trim() }),
      },
    );
    if (!res.ok) throw new Error(await readApiError(res));
    reverseVisible.value = false;
    historyVisible.value = false;
    await fetchPeriods();
    selectedId.value = periodId;
    await loadDetail(periodId);
    showToast(localize("Pago reversado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    reverseBusy.value = false;
  }
};

const downloadPayslip = async (row) => {
  if (!selectedPeriod.value || !row) return;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/items/${row.id}/payslip`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `recibo_${row.employee_code || row.staff_username || row.id}_${selectedPeriod.value.period_start}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    const copyNo = res.headers.get("x-payslip-copy");
    showToast(copyNo ? localize("Recibo A4 generado") + ` #${copyNo}` : localize("Recibo A4 generado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const downloadPayslip80 = async (row) => {
  if (!selectedPeriod.value || !row) return;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/items/${row.id}/payslip80`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `recibo80_${row.employee_code || row.staff_username || row.id}_${selectedPeriod.value.period_start}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    const copyNo = res.headers.get("x-payslip-copy");
    showToast(copyNo ? localize("Recibo 80mm generado") + ` #${copyNo}` : localize("Recibo 80mm generado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const downloadSummaryCsv = async () => {
  if (!selectedPeriod.value) return;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/summary-csv`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nomina_${selectedPeriod.value.period_start}_${selectedPeriod.value.period_end}_resumen.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    showToast(localize("Resumen CSV generado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const downloadBankTxt = async (currency) => {
  if (!selectedPeriod.value) return;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/bank-txt?currency=${currency}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nomina_${selectedPeriod.value.period_start}_${selectedPeriod.value.period_end}_${currency.toLowerCase()}.txt`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    const count = res.headers.get("x-bank-txt-count") || "0";
    const skipped = Number(res.headers.get("x-bank-txt-skipped") || 0);
    showToast(
      skipped > 0
        ? `${localize("TXT bancario generado")}: ${count} · ${localize("omitidos sin banco")}: ${skipped}`
        : `${localize("TXT bancario generado")}: ${count}`,
      skipped > 0 ? "warning" : "success",
    );
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const openPayslipHistory = async (row) => {
  if (!selectedPeriod.value || !row) return;
  payslipHistoryRow.value = row;
  payslipHistoryVisible.value = true;
  payslipHistoryBusy.value = true;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/items/${row.id}/payslip/issues?template=A4_2UP_V2`);
    if (!res.ok) throw new Error(await readApiError(res));
    payslipIssues.value = await res.json();
  } catch (e) {
    payslipIssues.value = [];
    showToast(String(e.message || e), "error");
  } finally {
    payslipHistoryBusy.value = false;
  }
};

const downloadPdf = async () => {
  if (!selectedPeriod.value) return;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nomina_${selectedPeriod.value.period_start}_${selectedPeriod.value.period_end}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};


  return {
    paymentVisible,
    paymentRow,
    paymentReference,
    paymentAmount,
    paymentCurrency,
    paymentMethod,
    paymentBusy,
    paymentCurrencyOptions,
    paymentMethodOptions,
    paymentMethodIsCash,
    paymentNet,
    paymentPaid,
    paymentRemaining,
    paymentMethodLabel,
    onPaymentCurrencyChange,
    openPayment,
    submitPayment,
    historyVisible,
    historyRow,
    openPaymentHistory,
    payslipHistoryVisible,
    payslipHistoryRow,
    payslipIssues,
    payslipHistoryBusy,
    openPayslipHistory,
    reverseVisible,
    reverseTarget,
    reverseReason,
    reverseBusy,
    openPaymentReversal,
    submitPaymentReversal,
    downloadPayslip,
    downloadPayslip80,
    downloadSummaryCsv,
    downloadBankTxt,
    downloadPdf,
    normalizePaymentMethod,
    paymentOptionsFor,
    remainingOf,
    hasRemaining,
  };
}
