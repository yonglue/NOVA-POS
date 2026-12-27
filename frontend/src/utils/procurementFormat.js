// @ts-check
export function parsePurchaseItems(order) {
  if (!order?.items_json) return [];
  try {
    const parsed = JSON.parse(order.items_json);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function purchaseItemKey(code, brand) {
  return `${String(code || "").trim().toUpperCase()}::${String(brand || "GENERAL").trim().toUpperCase() || "GENERAL"}`;
}

export function parsePurchaseReceivedMap(order) {
  if (!order?.received_items_json) return {};
  try {
    return JSON.parse(order.received_items_json).reduce((map, item) => {
      if (item.received_quantity === undefined || item.received_quantity === null) {
        return map;
      }
      map[purchaseItemKey(item.code, item.brand)] = Number(item.received_quantity || 0);
      return map;
    }, {});
  } catch {
    return {};
  }
}

export function receivedPurchaseQty(order, item) {
  const map = parsePurchaseReceivedMap(order);
  const key = purchaseItemKey(item?.code, item?.brand);
  if (key in map) return map[key];
  if (order?.status === "RECEIVED") return Number(item?.quantity || 0);
  return 0;
}

export function pendingPurchaseQty(order, item) {
  return Math.max(
    0,
    Number(item?.quantity || 0) - receivedPurchaseQty(order, item),
  );
}

export function purchaseReceivedAmount(order) {
  if (Number(order?.received_amount_usd) > 0) {
    return Number(order.received_amount_usd);
  }
  if (order?.status === "RECEIVED") return Number(order.total_amount_usd || 0);
  return 0;
}

export function purchasePendingAmount(order) {
  return Math.max(
    0,
    Number(order?.total_amount_usd || 0) - purchaseReceivedAmount(order),
  );
}

export function purchaseUnpaidAmount(order) {
  return Math.max(
    0,
    purchaseReceivedAmount(order) - Number(order?.paid_amount_usd || 0),
  );
}

export function purchaseProgressPercent(order) {
  const items = parsePurchaseItems(order);
  const total = items.reduce(
    (sum, item) => sum + Number(item.quantity || 0),
    0,
  );
  if (total <= 0) return order?.status === "RECEIVED" ? 100 : 0;
  const received = items.reduce(
    (sum, item) => sum + Number(receivedPurchaseQty(order, item) || 0),
    0,
  );
  return Math.min(100, Math.round((received / total) * 100));
}

export function purchaseItemsCount(json) {
  try {
    const parsed = JSON.parse(json);
    return Array.isArray(parsed) ? parsed.length : 0;
  } catch {
    return 0;
  }
}

export function formatProcurementDate(value) {
  if (!value) return "-";
  return String(value).replace("T", " ").substring(0, 16);
}
