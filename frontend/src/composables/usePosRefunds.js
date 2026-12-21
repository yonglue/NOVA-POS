import { computed, ref } from "vue";
import { apiFetch, formatApiError } from "../utils/api.js";
import { normalizeQty, roundQty } from "../utils/quantity.js";

const REFUND_METHODS_REQUIRING_REFERENCE = [
  "Card_POS",
  "Biopago",
  "Pago_Movil",
  "Transfer_BS",
  "Zelle",
  "USDT",
];

export function usePosRefunds({
  currentUser,
  completedOrders,
  fetchCompletedOrders,
  makeRequestId,
  showToast,
  localize,
  tExt,
}) {
  const pendingReturnId = ref(null);
  const refundApprovalVisible = ref(false);
  const refundApprovalError = ref("");
  const refundLoading = ref(false);
  const refundMethod = ref("Cash_USD");
  const refundReference = ref("");
  const refundLines = ref([]);
  const refundRequestId = ref(null);
  // 退款幂等键与「订单」绑定，重开弹窗不再换新键；
  // 同一订单的退款重试复用同一 request_id，后端不会双退。
  const refundRequestKey = ref(null);

  const refundSelectedCount = computed(
    () => refundLines.value.filter((line) => line.selected && Number(line.qty) > 0).length,
  );
  const allRefundLinesSelected = computed(
    () => refundLines.value.length > 0 && refundSelectedCount.value === refundLines.value.length,
  );
  const refundOrderTotal = computed(() =>
    refundLines.value
      .filter((line) => line.selected && Number(line.qty) > 0)
      .reduce((sum, line) => sum + Number(line.unitAmount || 0) * Number(line.qty || 0), 0),
  );
  const canRefundWithoutPin = computed(() =>
    ["admin", "super_admin"].includes(String(currentUser.value?.role || "").toLowerCase()),
  );
  const refundNeedsReference = computed(() =>
    REFUND_METHODS_REQUIRING_REFERENCE.includes(refundMethod.value),
  );

  const defaultRefundMethod = (order = {}) => {
    const method = String(order.paymentMethod || "").toUpperCase();
    const splits = order.paymentSplits || {};
    const splitKeys = Object.keys(splits).filter((key) => Number(splits[key] || 0) > 0);
    if (splitKeys.length === 1) {
      const key = splitKeys[0].toLowerCase();
      if (key === "cashbs") return "Cash_BS";
      if (key === "cardpos") return "Card_POS";
      if (key === "pagomovil") return "Pago_Movil";
      if (key === "cashusd") return "Cash_USD";
    }
    // 挂账/赊账退款若没有明确后续回款渠道，默认现金 USD，避免误扣电子渠道。
    if (method.includes("FIADO") || method.includes("CREDIT") || method.includes("ABONO")) {
      return "Cash_USD";
    }
    if (method.includes("CASH_BS") || method.includes("EFECTIVO_BS")) return "Cash_BS";
    if (method.includes("CARD") || method.includes("POS")) return "Card_POS";
    if (method.includes("PAGO_MOVIL") || method.includes("PAGO MOVIL")) return "Pago_Movil";
    return "Cash_USD";
  };

  const confirmReturnOrder = (order) => {
    const orderData = order && typeof order === "object" ? order : null;
    pendingReturnId.value = orderData?.dbId ?? order;
    if (!pendingReturnId.value) return;
    const source =
      orderData ||
      completedOrders.value.find((item) => item.dbId === pendingReturnId.value) ||
      {};
    refundLines.value = (source.items || [])
      .map((item) => {
        const maxQty = Math.max(0, Number(item.refundable_quantity ?? item.quantity ?? 0));
        const refundable = Number(item.refundable_amount_usd ?? 0);
        return {
          itemId: item.item_id ?? item.id,
          name: item.name,
          unitLabel: item.unit_label || "",
          maxQty,
          qty: maxQty,
          selected: maxQty > 0,
          unitAmount: maxQty > 0 ? refundable / maxQty : 0,
          allowDecimal:
            (item.unit_code || "base") === "base" &&
            Boolean(item.base_unit_allows_decimal),
        };
      })
      .filter((line) => line.itemId && line.maxQty > 0);
    refundMethod.value = defaultRefundMethod(source);
    refundReference.value = "";
    refundApprovalError.value = "";
    if (refundRequestKey.value !== pendingReturnId.value) {
      refundRequestId.value = makeRequestId();
      refundRequestKey.value = pendingReturnId.value;
    }
    refundApprovalVisible.value = true;
  };

  const normalizeRefundLine = (line) => {
    const max = Math.max(0.001, Number(line.maxQty) || 0.001);
    const min = line.allowDecimal ? 0.001 : 1;
    let qty = normalizeQty(line.qty, {
      allowDecimal: Boolean(line.allowDecimal),
      min,
    });
    if (qty > max) qty = max;
    line.qty = qty;
  };

  const toggleAllRefundLines = () => {
    const next = !allRefundLinesSelected.value;
    refundLines.value.forEach((line) => {
      line.selected = next;
      if (next && (!line.qty || Number(line.qty) <= 0)) line.qty = line.maxQty;
    });
  };

  const updateRefundLine = ({ itemId, selected, qty }) => {
    const line = refundLines.value.find((item) => item.itemId === itemId);
    if (!line) return;
    if (selected !== undefined) line.selected = Boolean(selected);
    if (qty !== undefined) {
      line.qty = qty;
      normalizeRefundLine(line);
    }
  };

  const closeRefundApproval = () => {
    if (refundLoading.value) return;
    refundApprovalVisible.value = false;
    refundApprovalError.value = "";
  };

  const processReturnOrder = async (approvalPin = null) => {
    const dbId = pendingReturnId.value;
    if (!dbId) return;

    const selectedLines = refundLines.value.filter(
      (line) => line.selected && Number(line.qty) > 0,
    );
    if (refundLines.value.length > 0 && selectedLines.length === 0) {
      refundApprovalError.value = localize("Seleccione al menos una línea o cantidad para devolver.");
      refundApprovalVisible.value = true;
      return;
    }

    refundLoading.value = true;
    refundApprovalError.value = "";
    try {
      if (!refundRequestId.value) refundRequestId.value = makeRequestId();
      const res = await apiFetch(`/api/pos/orders/${dbId}/refund`, {
        method: "POST",
        body: JSON.stringify({
          request_id: refundRequestId.value,
          ...(approvalPin ? { approval_pin: approvalPin } : {}),
          refund_method: refundMethod.value,
          ...(refundReference.value.trim()
            ? { refund_reference: refundReference.value.trim() }
            : {}),
          ...(refundLines.value.length > 0
            ? {
                items: selectedLines.map((line) => ({
                  order_item_id: line.itemId,
                  quantity: roundQty(Number(line.qty), 4),
                })),
              }
            : {}),
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        const message = formatApiError(err, res.status);
        // 403 是退款管理员授权线，不是普通失败。
        if (res.status === 403) {
          refundApprovalError.value = message;
          refundApprovalVisible.value = true;
        } else if (res.status === 409) {
          showToast(
            message || localize("No se puede descargar: el producto ya no existe o la orden ya fue procesada."),
            "error",
          );
        } else {
          showToast(message, "error");
        }
        return; // 失败时保留弹窗，不关闭
      }
      refundApprovalVisible.value = false;
      refundApprovalError.value = "";
      refundRequestId.value = null;
      refundLines.value = [];
      showToast("" + tExt.value.toastReturnSuccess, "success");
      fetchCompletedOrders();
    } catch {
      showToast("" + tExt.value.toastReturnError, "error");
    } finally {
      refundLoading.value = false;
    }
  };

  return {
    pendingReturnId,
    refundApprovalVisible,
    refundApprovalError,
    refundLoading,
    refundMethod,
    refundReference,
    refundLines,
    refundRequestId,
    refundRequestKey,
    refundSelectedCount,
    allRefundLinesSelected,
    refundOrderTotal,
    canRefundWithoutPin,
    refundNeedsReference,
    defaultRefundMethod,
    confirmReturnOrder,
    toggleAllRefundLines,
    updateRefundLine,
    closeRefundApproval,
    processReturnOrder,
  };
}
