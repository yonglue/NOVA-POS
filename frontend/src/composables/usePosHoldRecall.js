import { ref } from "vue";
import { apiFetch } from "../utils/api.js";

export function usePosHoldRecall({
  cartItems,
  productsList,
  clientsList,
  saleMode,
  isFiscalCheckout,
  canHoldOrders,
  selectedClientDetails,
  quoteClientName,
  quoteClientId,
  totalUsd,
  repriceCartForClient,
  showToast,
  tExt,
}) {
  const heldOrders = ref([]);
  const recallModalVisible = ref(false);
  const recallConfirmVisible = ref(false);
  const pendingRecallOrder = ref(null);
  const pendingHeldOrderId = ref(null);
  const isHoldingOrder = ref(false);

  const fetchHeldOrders = async () => {
    if (!canHoldOrders.value) {
      heldOrders.value = [];
      return;
    }
    try {
      // Detal / Mayor 各自独立挂单池，避免把另一模式的挂单取回后按错价格结算。
      const mode = saleMode.value === "mayor" ? "mayor" : "detal";
      const res = await apiFetch(`/api/held-orders?sale_mode=${mode}`);
      if (res.ok) heldOrders.value = await res.json();
    } catch (e) {
      console.error(e);
    }
  };

  const holdCurrentOrder = async () => {
    if (cartItems.value.length === 0) {
      showToast(tExt.value.toastHoldEmpty, "error");
      return;
    }
    // 长按/连按 F8 时挡住并发第二次提交，避免生成两张相同的挂单。
    if (isHoldingOrder.value) return;
    isHoldingOrder.value = true;
    try {
      const res = await apiFetch("/api/held-orders", {
        method: "POST",
        body: JSON.stringify({
          client_name: selectedClientDetails.value?.name || "Cliente general",
          payment_method: "Pago_Mixto",
          sale_mode: saleMode.value,
          sales_channel: isFiscalCheckout.value ? "fiscal" : saleMode.value,
          items: cartItems.value,
          total_amount: totalUsd.value,
        }),
      });
      if (res.ok) {
        const previousHeldId = pendingHeldOrderId.value;
        pendingHeldOrderId.value = null;
        if (previousHeldId != null) {
          try {
            await apiFetch(`/api/held-orders/${previousHeldId}`, { method: "DELETE" });
          } catch {
            // 跨账号重挂时若旧单无权删除，不阻断本次新挂单成功流程
          }
        }
        cartItems.value.splice(0, cartItems.value.length);
        quoteClientName.value = "";
        quoteClientId.value = null;
        showToast(tExt.value.toastHoldSuccess, "success");
        fetchHeldOrders();
      } else {
        showToast(tExt.value.toastHoldError, "error");
      }
    } catch {
      showToast(tExt.value.toastHoldError, "error");
    } finally {
      isHoldingOrder.value = false;
    }
  };

  const openRecallModal = async () => {
    await fetchHeldOrders();
    // 空池也打开窗口：组件内部有空态，避免提示关掉后按 Esc 被当成“退出收银台”。
    recallModalVisible.value = true;
  };

  // 跨终端同单互斥：先向后端占用该挂单，另一台收银机正在处理时拒绝取回。
  const claimHeldOrder = async (order) => {
    try {
      const res = await apiFetch(`/api/held-orders/${order.id}/claim`, { method: "POST" });
      if (res.ok) return { ok: true };
      let detail = null;
      try {
        detail = (await res.json()).detail;
      } catch {
        detail = null;
      }
      const message =
        (typeof detail === "string" ? detail : detail?.message) ||
        (res.status === 409 ? "El pedido en espera está siendo procesado en otra caja." : tExt.value.toastRecallError);
      return { ok: false, message };
    } catch {
      return { ok: false, message: tExt.value.toastRecallError };
    }
  };

  const executeRecallOrder = async (order) => {
    if (!order) return;
    const claim = await claimHeldOrder(order);
    if (!claim.ok) {
      showToast(claim.message, "error");
      fetchHeldOrders();
      return;
    }
    try {
      // 挂单行补回单位/换算/税率快照，箱装商品不再按主单位少扣库存。
      const parsedItems = JSON.parse(order.items_json).map((row) => {
        const product = (productsList.value || []).find(
          (p) => p.code === row.code && (p.brand || "GENERAL") === (row.brand || "GENERAL"),
        );
        return {
          ...row,
          tax_rate: row.tax_rate ?? product?.tax_rate ?? 0.16,
          unit_code: row.unit_code || null,
          base_quantity: row.base_quantity || null,
          base_unit_allows_decimal:
            row.base_unit_allows_decimal ??
            product?.base_unit_allows_decimal ??
            false,
          units: Array.isArray(product?.units) ? product.units : row.units || [],
        };
      });
      cartItems.value.splice(0, cartItems.value.length, ...parsedItems);
      // 旧挂单可能保存了 Mayor 档位的 price_tier；Detal / Facturación 取回后必须按 Normal 重算。
      repriceCartForClient();
      const matchedClient = clientsList.value?.find(
        (c) => c.name === order.client_name,
      );
      quoteClientName.value = order.client_name || "Cliente general";
      quoteClientId.value = matchedClient?.id ?? null;
      // 挂单改为结账时由后端原子核销，避免普通收银员删除失败或中途取消丢单。
      pendingHeldOrderId.value = order.id;
      recallModalVisible.value = false;
      recallConfirmVisible.value = false;
      pendingRecallOrder.value = null;
      showToast("" + tExt.value.toastRecallSuccess, "success");
    } catch {
      showToast("" + tExt.value.toastRecallError, "error");
    }
  };

  const recallOrder = (order) => {
    if (cartItems.value.length > 0) {
      pendingRecallOrder.value = order;
      recallConfirmVisible.value = true;
      return;
    }
    executeRecallOrder(order);
  };

  const confirmRecallOrder = () => {
    const order = pendingRecallOrder.value;
    recallConfirmVisible.value = false;
    pendingRecallOrder.value = null;
    executeRecallOrder(order);
  };

  const cancelRecallOrder = () => {
    recallConfirmVisible.value = false;
    pendingRecallOrder.value = null;
  };

  const deleteHeldOrder = async (id) => {
    await apiFetch(`/api/held-orders/${id}`, { method: "DELETE" });
    fetchHeldOrders();
  };

  return {
    heldOrders,
    recallModalVisible,
    recallConfirmVisible,
    pendingRecallOrder,
    pendingHeldOrderId,
    isHoldingOrder,
    fetchHeldOrders,
    holdCurrentOrder,
    openRecallModal,
    recallOrder,
    executeRecallOrder,
    confirmRecallOrder,
    cancelRecallOrder,
    deleteHeldOrder,
  };
}
