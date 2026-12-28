import { ref, computed } from "vue";
import { apiFetch, readApiError } from "../utils/api";

/** 供应商付款弹窗：付款表单、挂账订单分配、凭证上传、提交付款与作废付款。 */
export function useSupplierPayments({
  currentSupplier,
  modalMode,
  bcvRate,
  tExt,
  showToast,
  fetchSuppliers,
  fetchAgingRows,
}) {
  const payForm = ref({
    amount_paid: 0,
    payment_method: "Cash_USD",
    reference_no: "",
    exchange_rate: 0,
    exchange_rate_note: "",
    allocation_mode: "AUTO",
    attachment_url: "",
    attachment_name: "",
    request_id: "",
  });
  const paySnapshot = ref("");
  const manualSnapshot = ref("");
  const openOrders = ref([]);
  const manualAllocations = ref({});
  const proofInput = ref(null);
  const proofUploading = ref(false);
  const paymentHistory = ref(null);
  const isSubmittingPay = ref(false);

  const markPayClean = () => {
    paySnapshot.value = JSON.stringify(payForm.value);
    manualSnapshot.value = JSON.stringify(manualAllocations.value);
  };

  const paymentMethods = computed(() => [
    { label: tExt.value.pmCashUsd, value: "Cash_USD", currency: "USD" },
    { label: tExt.value.pmCashBs, value: "Cash_BS", currency: "BS" },
    { label: tExt.value.pmTransfer, value: "Bank_Transfer", currency: "BS" },
    { label: tExt.value.pmZelle, value: "Zelle", currency: "USD" },
    { label: tExt.value.pmUsdt, value: "USDT", currency: "USDT" },
    { label: tExt.value.pmCny, value: "CNY", currency: "CNY" },
  ]);
  const paymentMethodOptions = computed(() =>
    paymentMethods.value.map(({ label, value }) => ({ label, value })),
  );
  const payCurrency = computed(
    () =>
      paymentMethods.value.find((row) => row.value === payForm.value.payment_method)
        ?.currency || "USD",
  );
  const manualAllocatedTotal = computed(() =>
    Object.values(manualAllocations.value).reduce(
      (sum, value) => sum + (Number(value) || 0),
      0,
    ),
  );

  const loadOpenOrders = async () => {
    if (!currentSupplier.value?.id) return;
    openOrders.value = [];
    try {
      const res = await apiFetch(
        `/api/suppliers/${currentSupplier.value.id}/open-purchase-orders`,
      );
      if (res.ok) openOrders.value = await res.json();
      else showToast(`${tExt.value.openOrdersFailed}: ${await readApiError(res)}`);
    } catch (e) {
      showToast(tExt.value.openOrdersFailed);
    }
  };

  const loadPaymentHistory = async () => {
    if (!currentSupplier.value?.id) return;
    paymentHistory.value = null;
    try {
      const res = await apiFetch(
        `/api/suppliers/${currentSupplier.value.id}/payments`,
      );
      if (res.ok) paymentHistory.value = await res.json();
    } catch (e) {
      console.error(e);
    }
  };

  const paySuccessVisible = ref(false);
  const paySuccessData = ref(null);
  const paySuccessSupplier = ref(null);

  const voidPaymentVisible = ref(false);
  const voidPaymentTarget = ref(null);
  const voidPaymentReason = ref("");
  const isVoidingPayment = ref(false);

  const openVoidPaymentModal = (payment) => {
    voidPaymentTarget.value = payment;
    voidPaymentReason.value = "";
    voidPaymentVisible.value = true;
  };

  const closeVoidPaymentModal = () => {
    if (isVoidingPayment.value) return;
    voidPaymentVisible.value = false;
    voidPaymentTarget.value = null;
    voidPaymentReason.value = "";
  };

  const executeVoidPayment = async () => {
    const target = voidPaymentTarget.value;
    const reason = voidPaymentReason.value.trim();
    if (!target?.id || reason.length < 3 || isVoidingPayment.value) return;
    isVoidingPayment.value = true;
    try {
      const res = await apiFetch(`/api/suppliers/payments/${target.id}/void`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      });
      if (!res.ok) {
        showToast(`${tExt.value.voidFailed}: ${await readApiError(res)}`, "error");
        return;
      }
      const data = await res.json();
      if (currentSupplier.value) {
        currentSupplier.value.debt_usd = data.remaining_debt ?? currentSupplier.value.debt_usd;
      }
      showToast(tExt.value.voidSuccess, "success");
      voidPaymentVisible.value = false;
      voidPaymentTarget.value = null;
      voidPaymentReason.value = "";
      await Promise.all([fetchSuppliers(), fetchAgingRows(), loadPaymentHistory()]);
    } catch (e) {
      showToast(tExt.value.voidFailed, "error");
    } finally {
      isVoidingPayment.value = false;
    }
  };

  const switchToPay = () => {
    payForm.value = {
      amount_paid: currentSupplier.value?.debt_usd || 0,
      payment_method: "Cash_USD",
      reference_no: "",
      exchange_rate: 0,
      exchange_rate_note: "",
      allocation_mode: "AUTO",
      attachment_url: "",
      attachment_name: "",
      request_id:
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : Date.now().toString(36),
    };
    manualAllocations.value = {};
    modalMode.value = "pay";
    markPayClean();
    loadOpenOrders();
  };

  const setAllocationMode = (mode) => {
    payForm.value.allocation_mode = mode;
    if (mode === "MANUAL") {
      manualAllocations.value = Object.fromEntries(
        openOrders.value.map((po) => [po.id, 0]),
      );
    }
  };

  const uploadProof = async (event) => {
    const file = event?.target?.files?.[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      showToast(tExt.value.proofTooLarge || "El comprobante supera 10MB");
      event.target.value = "";
      return;
    }
    proofUploading.value = true;
    try {
      const body = new FormData();
      body.append("file", file);
      const res = await apiFetch("/api/suppliers/payment-attachment", {
        method: "POST",
        body,
      });
      if (res.ok) {
        const data = await res.json();
        payForm.value.attachment_url = data.url;
        payForm.value.attachment_name = data.name;
        showToast(tExt.value.proofUploaded || "Comprobante cargado");
      } else {
        showToast(`${tExt.value.proofUploadFailed || "Error al subir"}: ${await readApiError(res)}`);
      }
    } catch (e) {
      showToast(tExt.value.toastNetworkError);
    } finally {
      proofUploading.value = false;
      if (event?.target) event.target.value = "";
    }
  };

  const payAmountUsd = computed(() => {
    const amount = Number(payForm.value.amount_paid) || 0;
    if (payCurrency.value === "USD" || payCurrency.value === "USDT") return amount;
    const rate =
      Number(payForm.value.exchange_rate) ||
      (payCurrency.value === "BS" ? Number(bcvRate.value) || 0 : 0);
    if (rate <= 0) return 0;
    return Math.round((amount / rate) * 100) / 100;
  });

  const submitPay = async () => {
    if (payForm.value.amount_paid <= 0)
      return showToast(tExt.value.toastInvalidAmount);
    if (!payForm.value.attachment_url)
      return showToast(tExt.value.proofRequired);
    if (payCurrency.value === "CNY" && !(Number(payForm.value.exchange_rate) > 0))
      return showToast(tExt.value.rateRequired || "La tasa CNY/USD es obligatoria");

    let allocations = [];
    if (payForm.value.allocation_mode === "MANUAL") {
      allocations = openOrders.value
        .map((po) => ({
          purchase_order_id: po.id,
          amount_usd: Number(manualAllocations.value[po.id]) || 0,
        }))
        .filter((row) => row.amount_usd > 0);
      if (allocations.length === 0)
        return showToast(tExt.value.manualMismatch);
      const over = allocations.find((row) => {
        const po = openOrders.value.find((item) => item.id === row.purchase_order_id);
        return po && row.amount_usd > Number(po.unpaid_usd) + 0.001;
      });
      if (over)
        return showToast(tExt.value.manualOver || "El monto asignado supera el saldo de la orden");
      if (Math.abs(manualAllocatedTotal.value - payAmountUsd.value) > 0.005)
        return showToast(tExt.value.manualMismatch);
    }

    isSubmittingPay.value = true;
    try {
      const payload = {
        amount_paid: payForm.value.amount_paid,
        currency: payCurrency.value,
        payment_method: payForm.value.payment_method,
        reference_no: payForm.value.reference_no,
        exchange_rate_note: payForm.value.exchange_rate_note,
        allocation_mode: payForm.value.allocation_mode,
        attachment_url: payForm.value.attachment_url,
        attachment_name: payForm.value.attachment_name,
        request_id: payForm.value.request_id,
      };
      if (payCurrency.value === "BS" || payCurrency.value === "CNY") {
        payload.exchange_rate = Number(payForm.value.exchange_rate) || 0;
      }
      if (payForm.value.allocation_mode === "MANUAL") {
        payload.allocations = allocations;
      }
      const res = await apiFetch(
        `/api/suppliers/${currentSupplier.value.id}/pay`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        },
      );
      if (res.ok) {
        const data = await res.json();
        paySuccessData.value = data;
        paySuccessSupplier.value = currentSupplier.value;
        paySuccessVisible.value = true;
        if (currentSupplier.value)
          currentSupplier.value.debt_usd = data.remaining_debt || 0;
        modalMode.value = "read";
        fetchSuppliers();
        loadPaymentHistory();
      } else if (res.status !== 403) {
        showToast(`${tExt.value.toastPayFailed}: ${await readApiError(res)}`);
      }
    } catch (e) {
      showToast(tExt.value.toastNetworkError);
    } finally {
      isSubmittingPay.value = false;
    }
  };

  return {
    payForm,
    paySnapshot,
    manualSnapshot,
    markPayClean,
    openOrders,
    manualAllocations,
    proofInput,
    proofUploading,
    paymentHistory,
    paymentMethods,
    paymentMethodOptions,
    payCurrency,
    manualAllocatedTotal,
    payAmountUsd,
    isSubmittingPay,
    loadOpenOrders,
    loadPaymentHistory,
    switchToPay,
    setAllocationMode,
    uploadProof,
    submitPay,
    paySuccessVisible,
    paySuccessData,
    paySuccessSupplier,
    voidPaymentVisible,
    voidPaymentTarget,
    voidPaymentReason,
    isVoidingPayment,
    openVoidPaymentModal,
    closeVoidPaymentModal,
    executeVoidPayment,
  };
}
