import { computed, ref } from "vue";
import { apiFetch } from "../utils/api";
import { localize } from "./useI18n";

/** 批发收银台挂单 / 取单：按 sale_mode=mayor 隔离，与 Detal 共用同一套接口。 */
export function useWholesaleHoldOrders({
  canHoldOrders,
  getCartItems,
  getSelectedIndex,
  getClient,
  getClientsSource,
  getPartsList,
  getTotalUsd,
  toastNotify,
}) {
  const holdList = ref([]);
  const recallModalVisible = ref(false);
  const recallConfirmVisible = ref(false);
  const pendingRecall = ref(null);
  const isHolding = ref(false);
  const pendingHeldOrderId = ref(null);

  const holdText = computed(() =>
    localize({
      recallTitle: "Ventas pendientes",
      recallBtn: "Recuperar",
      recallVoid: "Descartar",
      recallTime: "Hora:",
      recallEmpty: "No hay ventas pendientes",
      recallNoMatch: "No hay ventas pendientes con esa búsqueda",
      recallSearch: "Buscar N° o cliente…",
      recallFound: "ventas",
      holdSuccess: "Venta pausada. Puede recuperarla en Pendientes.",
      holdEmpty: "Agregue productos antes de pausar la venta.",
      holdError: "No se pudo pausar la venta. Intente de nuevo.",
      recallSuccess: "Venta recuperada.",
      recallError: "No se pudo recuperar la venta.",
    }),
  );

  const fetchHoldList = async () => {
    if (!canHoldOrders.value) {
      holdList.value = [];
      return;
    }
    try {
      // Mayor 只取回 Mayor 挂单，Detal / Facturación 的挂单不跨模式混用。
      const res = await apiFetch("/api/held-orders?sale_mode=mayor");
      holdList.value = res.ok ? await res.json() : [];
    } catch (e) {
      holdList.value = [];
    }
  };

  const holdCurrentOrder = async () => {
    const cartItems = getCartItems();
    if (!cartItems.value.length) {
      toastNotify(holdText.value.holdEmpty, "error");
      return;
    }
    // 请求未回来前挡掉连按/自动重复，避免同一单被挂两次。
    if (isHolding.value) return;
    isHolding.value = true;
    try {
      const client = getClient();
      const res = await apiFetch("/api/held-orders", {
        method: "POST",
        body: JSON.stringify({
          client_name: client.value?.name || "Cliente general",
          payment_method: "Pago_Mixto",
          sale_mode: "mayor",
          sales_channel: "mayor",
          items: cartItems.value,
          total_amount: getTotalUsd().value,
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
        getSelectedIndex().value = -1;
        client.value = null;
        toastNotify(holdText.value.holdSuccess);
        fetchHoldList();
      } else {
        toastNotify(holdText.value.holdError, "error");
      }
    } catch (e) {
      toastNotify(holdText.value.holdError, "error");
    } finally {
      isHolding.value = false;
    }
  };

  const openRecallModal = async () => {
    await fetchHoldList();
    recallModalVisible.value = true;
  };

  // 跨终端同单互斥：先占用挂单，另一台收银机正在处理时拒绝取回。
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
        (res.status === 409
          ? "El pedido en espera está siendo procesado en otra caja."
          : holdText.value.recallError);
      return { ok: false, message };
    } catch {
      return { ok: false, message: holdText.value.recallError };
    }
  };

  const applyRecall = async (order) => {
    if (!order) return;
    const claim = await claimHeldOrder(order);
    if (!claim.ok) {
      toastNotify(claim.message, "error");
      fetchHoldList();
      return;
    }
    const cartItems = getCartItems();
    const client = getClient();
    try {
      // 审计批次5 W3：挂单行补回单位/换算/税率快照，箱装线不再按主单位少扣库存。
      const partsList = getPartsList() || [];
      const parsed = JSON.parse(order.items_json || "[]").map((row) => {
        const part = partsList.find(
          (p) => p.code === row.code && (p.brand || "GENERAL") === (row.brand || "GENERAL"),
        );
        return {
          ...row,
          tax_rate: row.tax_rate ?? part?.tax_rate ?? 0.16,
          unit_code: row.unit_code || null,
          base_quantity: row.base_quantity || null,
          base_unit_allows_decimal:
            row.base_unit_allows_decimal ?? part?.base_unit_allows_decimal ?? false,
          units: Array.isArray(part?.units) ? part.units : row.units || [],
        };
      });
      cartItems.value.splice(0, cartItems.value.length, ...parsed);
      getSelectedIndex().value = cartItems.value.length ? 0 : -1;
      client.value =
        (getClientsSource().value || []).find((c) => c.name === order.client_name) || null;
      // 挂单改为结账时由后端原子核销（同时把录单人写入 salesperson）
      pendingHeldOrderId.value = order.id;
      recallModalVisible.value = false;
      recallConfirmVisible.value = false;
      pendingRecall.value = null;
      toastNotify(holdText.value.recallSuccess);
    } catch (e) {
      toastNotify(holdText.value.recallError, "error");
    }
  };

  const recallOrder = (order) => {
    if (getCartItems().value.length) {
      pendingRecall.value = order;
      recallConfirmVisible.value = true;
      return;
    }
    applyRecall(order);
  };

  const cancelRecallOrder = () => {
    recallConfirmVisible.value = false;
    pendingRecall.value = null;
  };

  const confirmRecallOrder = () => applyRecall(pendingRecall.value);

  const deleteHeldOrder = async (id) => {
    await apiFetch(`/api/held-orders/${id}`, { method: "DELETE" });
    fetchHoldList();
  };

  return {
    holdList,
    recallModalVisible,
    recallConfirmVisible,
    holdText,
    pendingHeldOrderId,
    fetchHoldList,
    holdCurrentOrder,
    openRecallModal,
    recallOrder,
    cancelRecallOrder,
    confirmRecallOrder,
    deleteHeldOrder,
  };
}
