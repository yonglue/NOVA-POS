import { ref, computed, nextTick } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "./useI18n";
import { formatMoney, formatPercent } from "../utils/money";
import { normalizeQty } from "../utils/quantity";
import { notifyInventoryChanged } from "./useInventorySync";
/* eslint-disable no-use-before-define -- 详情列/收货校验等 computed 与回调互相引用，均在 setup 完成后求值 */
import {
  parsePurchaseItems,
  purchaseItemKey,
  receivedPurchaseQty,
  pendingPurchaseQty,
  purchaseReceivedAmount,
  purchasePendingAmount,
  purchaseUnpaidAmount,
  purchaseProgressPercent,
} from "../utils/procurementFormat";

/**
 * 采购中心「订单详情」列定义、收货 / 退货 / 行内登记付款流程，
 * 以及采购单状态与进度展示辅助函数。
 */
export function usePurchaseOrderActions({
  canViewCost,
  currentOrderDetail,
  fetchOrders,
  fetchParts,
  fetchSuppliers,
  getSupplierName,
  isOrderModalVisible,
  ordersList,
  partsList,
  showToast,
  t,
  tExt,
}) {
const parsedDetailItems = computed(() => parseItems(currentOrderDetail.value));

const detailLineColumns = computed(() => {
  const cols = [
    { key: "name", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3" },
    { key: "quantity", label: tExt.value.orderedQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
    { key: "received", label: tExt.value.detailReceived, align: "center", headerClass: "px-3", cellClass: "px-3" },
    { key: "pending", label: tExt.value.detailPending, align: "center", headerClass: "px-3", cellClass: "px-3" },
  ];
  if (canViewCost) {
    cols.push({ key: "subtotal", label: localize("Subtotal"), align: "right", headerClass: "px-3", cellClass: "px-3" });
  }
  return cols;
});

const detailLineRows = computed(() =>
  parsedDetailItems.value.map((item, index) => ({ ...item, __key: `line-${index}` })),
);

const receiveColumns = computed(() => [
  { key: "product", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "quantity", label: tExt.value.orderedQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "received", label: tExt.value.detailReceived, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "pending", label: tExt.value.detailPending, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "receive_now", label: tExt.value.receiveNow, align: "center", headerClass: "px-3", cellClass: "px-3" },
]);

const returnColumns = computed(() => [
  { key: "product", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "quantity", label: tExt.value.orderedQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "received", label: tExt.value.detailReceived, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "return_qty", label: tExt.value.returnQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
]);

const parseItems = (order) => parsePurchaseItems(order);

const isReceiveModalVisible = ref(false);
const receiveOrderRef = ref(null);
const receiveLines = ref([]);
const receiveWarehouses = ref([]);
const receiveWarehouseId = ref("");
const priceAnomalyVisible = ref(false);
const priceAnomalyItems = ref([]);
const priceAnomalyRequiresAdmin = ref(false);
const priceAnomalyError = ref("");
const priceAnomalyHeader = ref("");
const isReceiving = ref(false);
const receiveRequestId = ref("");
const makeReceiveRequestId = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `receive-${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

const receivedQtyForItem = (order, item) =>
  receivedPurchaseQty(order, item);

const pendingQtyForItem = (order, item) =>
  pendingPurchaseQty(order, item);

const orderReceivedAmount = (order) => purchaseReceivedAmount(order);

const orderPendingAmount = (order) => purchasePendingAmount(order);

const orderUnpaidAmount = (order) => purchaseUnpaidAmount(order);

const orderPaymentStatusLabel = (status) => {
  if (status === "PAID") return tExt.value.payPaid;
  if (status === "PARTIAL") return tExt.value.payPartial;
  return tExt.value.payUnpaid;
};

const orderProgressPercent = (order) => purchaseProgressPercent(order);

const canReceiveOrder = (order) =>
  order && ["PENDING", "PARTIALLY_RECEIVED"].includes(order.status);

const canReturnOrder = (order) =>
  order && ["PARTIALLY_RECEIVED", "RECEIVED"].includes(order.status);

const isReturnModalVisible = ref(false);
const returnOrderRef = ref(null);
const returnLines = ref([]);
const returnReason = ref("");
const isReturning = ref(false);
const returnRequestId = ref("");
const makeReturnRequestId = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `return-${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

const returnAvailableTotal = computed(() =>
  returnLines.value.reduce((sum, line) => sum + Number(line.received || 0), 0),
);

const returnQtyTotal = computed(() =>
  returnLines.value.reduce((sum, line) => sum + Number(line.return_qty || 0), 0),
);

const returnAmount = computed(() => {
  const order = returnOrderRef.value;
  const base = Number(order?.base_amount_usd || 0);
  const tax = Number(order?.iva_amount_usd || 0) + Number(order?.igtf_amount_usd || 0);
  const taxRatio = base > 0 ? tax / base : 0;
  return returnLines.value.reduce(
    (sum, line) => sum + Number(line.return_qty || 0) * Number(line.unit_price || 0) * (1 + taxRatio),
    0,
  );
});

const returnPayloadValid = computed(() => {
  if (!returnLines.value.some((line) => Number(line.return_qty || 0) > 0)) {
    return false;
  }
  return returnLines.value.every((line) => {
    const qty = Number(line.return_qty || 0);
    return (
      (lineAllowsDecimal(line) || Number.isInteger(qty)) &&
      qty >= 0 &&
      qty <= Number(line.received || 0)
    );
  });
});

const openReturnModal = (order) => {
  if (!canReturnOrder(order)) return;
  returnOrderRef.value = order;
  returnReason.value = "";
  returnRequestId.value = makeReturnRequestId();
  returnLines.value = parsedItemsFromOrder(order).map((item) => {
    const received = receivedQtyForItem(order, item);
    return {
      key: purchaseItemKey(item.code, item.brand),
      code: item.code,
      name: item.name,
      brand: item.brand || "GENERAL",
      unit_price: Number(item.unit_price || 0),
      quantity: Number(item.quantity || 0),
      received,
      return_qty: 0,
      base_unit_allows_decimal: Boolean(partForLine(item)?.base_unit_allows_decimal),
    };
  });
  isReturnModalVisible.value = true;
  nextTick(() => {
    const el = document.querySelector("[data-return-qty] input:not([disabled])");
    el?.focus({ preventScroll: true });
    el?.select?.();
  });
};

const fillReturnAll = () => {
  returnLines.value.forEach((line) => {
    line.return_qty = line.received;
  });
};

const submitReturn = async () => {
  if (!returnPayloadValid.value || !returnOrderRef.value) return;
  const order = returnOrderRef.value;
  isReturning.value = true;
  try {
    if (!returnRequestId.value) returnRequestId.value = makeReturnRequestId();
    const payload = {
      items: returnLines.value
        .filter((line) => Number(line.return_qty) > 0)
        .map((line) => ({
          code: line.code,
          brand: line.brand,
          quantity: normalizeQty(line.return_qty, {
            allowDecimal: lineAllowsDecimal(line),
            min: 0.001,
          }),
        })),
      reason: returnReason.value.trim() || null,
      request_id: returnRequestId.value,
    };
    const res = await apiFetch(`/api/purchase-orders/${order.id}/return`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    notifyInventoryChanged({ source: "purchase-return" });
    showToast(tExt.value.returnSuccess, "success");
    isReturnModalVisible.value = false;
    returnRequestId.value = "";
    await fetchOrders();
    await fetchParts();
    await fetchSuppliers();
    const refreshed = ordersList.value.find((item) => item.id === order.id);
    if (refreshed) {
      currentOrderDetail.value = refreshed;
      returnOrderRef.value = refreshed;
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar", "error");
  } finally {
    isReturning.value = false;
  }
};

// P2：行内登记付款。只对「这一张单」定向核销，金额上限 = 已收货未付部分。
const paymentModalVisible = ref(false);
const paymentTargetOrder = ref(null);
const paymentSupplierName = computed(() =>
  paymentTargetOrder.value ? getSupplierName(paymentTargetOrder.value.supplier_id) : "",
);

const openPaymentForOrder = (order) => {
  if (!order) return;
  paymentTargetOrder.value = order;
  paymentModalVisible.value = true;
};

const onOrderPaid = async () => {
  fetchOrders();
  fetchSuppliers();
  // 详情抽屉开着时，单独刷新这一单，避免看到的还是付款前的余额
  const id = currentOrderDetail.value?.id;
  if (!id || id !== paymentTargetOrder.value?.id) return;
  try {
    const res = await apiFetch(`/api/purchase-orders/${id}`);
    if (res.ok) currentOrderDetail.value = await res.json();
  } catch (_) {
    /* 拉不到就保留旧值，下次打开会刷新 */
  }
};

const todayVe = () =>
  new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });

const isOrderOverdue = (order) =>
  Boolean(
    order?.expected_date &&
      ["PENDING", "PARTIALLY_RECEIVED"].includes(order.status) &&
      order.expected_date < todayVe()
  );

const orderStatusLabel = (order) => {
  if (!order) return "";
  if (order.status === "RECEIVED") return tExt.value.stReceived;
  if (order.status === "PARTIALLY_RECEIVED") return tExt.value.stPartial;
  if (order.status === "PENDING") return tExt.value.stPending;
  return tExt.value.stCancelled;
};

/** 与 StatusBadge 的五档色板对齐：部分收货是"还有没到"的待办，用 warning */
const orderStatusTone = (order) => {
  if (order?.status === "RECEIVED") return "success";
  if (order?.status === "PARTIALLY_RECEIVED") return "warning";
  if (order?.status === "PENDING") return "warning";
  return "gray";
};

const orderStatusTextClass = (order) => {
  if (order?.status === "RECEIVED") return "text-success";
  if (order?.status === "PARTIALLY_RECEIVED") return "text-accent";
  if (order?.status === "PENDING") return "text-warning";
  return "text-muted";
};

const receiveAmount = computed(() =>
  receiveLines.value.reduce(
    (sum, line) =>
      sum + Number(line.receive_qty || 0) * Number(line.unit_price || 0),
    0,
  ),
);

const partForLine = (line) =>
  (partsList.value || []).find(
    (part) =>
      String(part.code || "").trim() === String(line?.code || "").trim() &&
      String(part.brand || "GENERAL").trim() ===
        String(line?.brand || "GENERAL").trim(),
  );

const lineAllowsDecimal = (line) =>
  Boolean(
    line?.base_unit_allows_decimal ??
      partForLine(line)?.base_unit_allows_decimal,
  );

const receivePendingTotal = computed(() =>
  receiveLines.value.reduce((sum, line) => sum + Number(line.pending || 0), 0),
);

const receiveQtyTotal = computed(() =>
  receiveLines.value.reduce((sum, line) => sum + Number(line.receive_qty || 0), 0),
);

const priceAnomalyMessage = computed(() => {
  if (!canViewCost) {
    return `${priceAnomalyHeader.value}\n${tExt.value.receiveSubtitle}`;
  }
  const lines = priceAnomalyItems.value.map((item) => {
    const direction = Number(item.deviation_pct || 0) > 0 ? "+" : "";
    const tierNote = Array.isArray(item.above_tiers) && item.above_tiers.length
      ? ` · ${item.above_tiers.join(" / ")}`
      : "";
    return `${item.code}: ${formatMoney(item.unit_price)} vs costo ${formatMoney(item.baseline_cost)} (${direction}${formatPercent(Number(item.deviation_pct || 0), 2)})${tierNote}`;
  });
  return [priceAnomalyHeader.value, ...lines].filter(Boolean).join("\n");
});

const receiveHasPending = computed(() =>
  receiveLines.value.some((line) => Number(line.pending || 0) > 0),
);

const receivePayloadValid = computed(() => {
  if (!receiveLines.value.some((line) => Number(line.receive_qty || 0) > 0)) {
    return false;
  }
  return receiveLines.value.every((line) => {
    const qty = Number(line.receive_qty || 0);
    return (
      (lineAllowsDecimal(line) || Number.isInteger(qty)) &&
      qty >= 0 &&
      qty <= Number(line.pending || 0)
    );
  });
});

const closePriceAnomaly = () => {
  if (isReceiving.value) return;
  priceAnomalyVisible.value = false;
  priceAnomalyError.value = "";
  priceAnomalyItems.value = [];
};

const handlePriceAnomalyConfirm = (pin = null) => {
  if (priceAnomalyRequiresAdmin.value && !pin) {
    priceAnomalyError.value = "Ingrese la contraseña de administrador.";
    return;
  }
  priceAnomalyVisible.value = false;
  priceAnomalyError.value = "";
  submitReceive(true, pin);
};

const openReceiveModal = (order) => {
  if (!canReceiveOrder(order)) return;
  receiveOrderRef.value = order;
  receiveWarehouseId.value = order.warehouse_id || "";
  receiveRequestId.value = makeReceiveRequestId();
  apiFetch("/api/warehouses?include_inactive=true", { silent: true })
    .then((res) => (res.ok ? res.json() : null))
    .then((data) => {
      receiveWarehouses.value = (data?.items || []).filter(
        (w) => w.is_active && String(w.kind || "").toUpperCase() !== "TRANSIT",
      );
    })
    .catch(() => {
      receiveWarehouses.value = [];
    });
  receiveLines.value = parsedItemsFromOrder(order).map((item) => {
    const received = receivedQtyForItem(order, item);
    const pending = Math.max(0, Number(item.quantity || 0) - received);
    return {
      key: purchaseItemKey(item.code, item.brand),
      code: item.code,
      name: item.name,
      brand: item.brand || "GENERAL",
      unit_price: Number(item.unit_price || 0),
      quantity: Number(item.quantity || 0),
      received,
      pending,
      receive_qty: pending,
      base_unit_allows_decimal: Boolean(
        partForLine(item)?.base_unit_allows_decimal,
      ),
    };
  });
  isReceiveModalVisible.value = true;
  nextTick(() => {
    const el = document.querySelector("[data-receive-qty] input:not([disabled])");
    el?.focus({ preventScroll: true });
    el?.select?.();
  });
};

const parsedItemsFromOrder = (order) => {
  if (!order?.items_json) return [];
  try {
    return JSON.parse(order.items_json);
  } catch {
    return [];
  }
};

const fillReceiveAll = () => {
  receiveLines.value.forEach((line) => {
    line.receive_qty = line.pending;
  });
};

const submitReceive = async (confirmAnomaly = false, approvalPin = null) => {
  if (!receivePayloadValid.value || !receiveOrderRef.value) return;
  const order = receiveOrderRef.value;
  isReceiving.value = true;
  try {
    if (!receiveRequestId.value) receiveRequestId.value = makeReceiveRequestId();
    const payload = {
      items: receiveLines.value
        .filter((line) => Number(line.receive_qty) > 0)
        .map((line) => ({
          code: line.code,
          brand: line.brand,
          quantity: normalizeQty(line.receive_qty, {
            allowDecimal: lineAllowsDecimal(line),
            min: 0.001,
          }),
        })),
      ...(receiveWarehouseId.value ? { warehouse_id: Number(receiveWarehouseId.value) } : {}),
      ...(confirmAnomaly ? { confirm_price_anomaly: true } : {}),
      ...(approvalPin ? { approval_pin: approvalPin } : {}),
      request_id: receiveRequestId.value || makeReceiveRequestId(),
    };
    const res = await apiFetch(`/api/purchase-orders/${order.id}/receive`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let errorPayload = null;
      try { errorPayload = await res.json(); } catch (e) {}
      const detail = errorPayload?.detail;
      if (res.status === 409 && detail?.code === "PURCHASE_PRICE_ANOMALY") {
        priceAnomalyItems.value = detail.items || [];
        priceAnomalyRequiresAdmin.value = !!detail.requires_admin;
        priceAnomalyHeader.value = detail.message || "";
        priceAnomalyError.value = "";
        priceAnomalyVisible.value = true;
        return;
      }
      if (res.status === 409 && detail?.code === "PURCHASE_PRICE_REQUIRES_ADMIN") {
        priceAnomalyItems.value = detail.items || [];
        priceAnomalyRequiresAdmin.value = true;
        priceAnomalyHeader.value = detail.message || "";
        priceAnomalyError.value = detail.message || "";
        priceAnomalyVisible.value = true;
        return;
      }
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    const receivedPartIds = receiveLines.value
      .filter((line) => Number(line.receive_qty) > 0 && line.part_id != null)
      .map((line) => line.part_id);
    notifyInventoryChanged({ source: "purchase-receive", partIds: receivedPartIds });
    showToast(
      data.po_status === "RECEIVED"
        ? tExt.value.receiveSuccess
        : tExt.value.receivePartialSuccess,
      "success",
    );
    isReceiveModalVisible.value = false;
    receiveRequestId.value = "";
    await fetchOrders();
    await fetchParts();
    await fetchSuppliers();
    const refreshed = ordersList.value.find((item) => item.id === order.id);
    if (refreshed) {
      currentOrderDetail.value = refreshed;
      receiveOrderRef.value = refreshed;
    }
    if (refreshed?.status === "RECEIVED") {
      isOrderModalVisible.value = false;
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar", "error");
  } finally {
    isReceiving.value = false;
  }
};

  return {
    parsedDetailItems,
    detailLineColumns,
    detailLineRows,
    receiveColumns,
    returnColumns,
    parseItems,
    isReceiveModalVisible,
    receiveOrderRef,
    receiveLines,
    receiveWarehouses,
    receiveWarehouseId,
    priceAnomalyVisible,
    priceAnomalyItems,
    priceAnomalyRequiresAdmin,
    priceAnomalyError,
    priceAnomalyHeader,
    isReceiving,
    receiveRequestId,
    makeReceiveRequestId,
    receivedQtyForItem,
    pendingQtyForItem,
    orderReceivedAmount,
    orderPendingAmount,
    orderUnpaidAmount,
    orderPaymentStatusLabel,
    orderProgressPercent,
    canReceiveOrder,
    canReturnOrder,
    isReturnModalVisible,
    returnOrderRef,
    returnLines,
    returnReason,
    isReturning,
    returnRequestId,
    makeReturnRequestId,
    returnAvailableTotal,
    returnQtyTotal,
    returnAmount,
    returnPayloadValid,
    openReturnModal,
    fillReturnAll,
    submitReturn,
    paymentModalVisible,
    paymentTargetOrder,
    paymentSupplierName,
    openPaymentForOrder,
    onOrderPaid,
    todayVe,
    isOrderOverdue,
    orderStatusLabel,
    orderStatusTone,
    orderStatusTextClass,
    receiveAmount,
    partForLine,
    lineAllowsDecimal,
    receivePendingTotal,
    receiveQtyTotal,
    priceAnomalyMessage,
    receiveHasPending,
    receivePayloadValid,
    closePriceAnomaly,
    handlePriceAnomalyConfirm,
    openReceiveModal,
    parsedItemsFromOrder,
    fillReceiveAll,
    submitReceive,
  };
}
