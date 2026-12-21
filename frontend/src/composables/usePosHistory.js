import { ref } from "vue";
import { apiFetch, readApiError } from "../utils/api.js";
import { printOrPreviewOrderA4 } from "../utils/print/orderA4.js";
import { isDesktopShell } from "../utils/print/pdf.js";
import { buildReorderRow } from "../utils/pos/reorder.js";

const ORDERS_PAGE_SIZE = 50;

export function usePosHistory({
  canViewSalesHistory,
  canViewOverdue,
  saleMode,
  isMayor,
  isFiscalCheckout,
  productsList,
  cartItems,
  selectedCartIndex,
  wholesaleViewRef,
  emit,
  printPdfViaAgent,
  showToast,
  localize,
  localizeTemplate,
  tExt,
}) {
  const completedOrders = ref([]);
  const historyModalVisible = ref(false);
  const ordersTotal = ref(0);
  const ordersLoadingMore = ref(false);

  const fetchCompletedOrders = async ({ append = false } = {}) => {
    if (!canViewSalesHistory.value) return;
    if (append) {
      if (ordersLoadingMore.value) return;
      if (completedOrders.value.length >= ordersTotal.value) return;
      ordersLoadingMore.value = true;
    }
    try {
      const channel = isFiscalCheckout.value ? "fiscal" : saleMode.value;
      const offset = append ? completedOrders.value.length : 0;
      const params = new URLSearchParams({
        sales_channel: channel,
        limit: String(ORDERS_PAGE_SIZE),
        offset: String(offset),
      });
      if (channel !== "fiscal") params.set("include_fiscal", "true");
      const res = await apiFetch(`/api/pos/orders?${params.toString()}`);
      if (!res.ok) return;
      const totalHeader = Number(res.headers.get("X-Total-Count") || 0);
      ordersTotal.value = Number.isFinite(totalHeader) ? totalHeader : 0;
      const ordersData = await res.json();
      completedOrders.value = append
        ? [...completedOrders.value, ...ordersData]
        : ordersData;
    } catch (e) {
      console.error(e);
    } finally {
      ordersLoadingMore.value = false;
    }
  };

  // 税控收银下 Facturas / F6 统一进税票历史；待处理单据走共享挂单池。
  const handleHistoryClick = async () => {
    if (isFiscalCheckout.value) {
      emit("open-fiscal-queue");
      return;
    }
    await openHistoryModal();
  };

  const openHistoryModal = async () => {
    if (!canViewSalesHistory.value) {
      showToast(localize("Historial de ventas requiere permiso"), "error");
      return;
    }
    await fetchCompletedOrders();
    historyModalVisible.value = true;
  };

  // ── 历史订单重新加入购物车 ────────────────────────────────────
  const reorderConfirmVisible = ref(false);
  const pendingReorderOrder = ref(null);

  const cartCountForReorder = () =>
    isMayor.value
      ? Number(wholesaleViewRef.value?.cartCount?.() || 0)
      : cartItems.value.length;

  const applyReorderOrder = (order) => {
    const items = Array.isArray(order?.items) ? order.items : [];
    if (isMayor.value) {
      const result = wholesaleViewRef.value?.loadHistoryOrder(items) || {
        count: 0,
        skipped: items.length,
      };
      if (!result.count) {
        showToast(localize("No se pudieron cargar los productos de este pedido"), "error");
        return;
      }
      showToast(
        localizeTemplate("Se cargaron {count} productos al carrito", { count: result.count }),
        "success",
      );
      if (result.skipped) {
        showToast(
          localizeTemplate("{count} productos no están disponibles", { count: result.skipped }),
          "error",
        );
      }
    } else {
      const byCode = new Map(
        (productsList.value || []).map((product) => [String(product?.oem || "").trim(), product]),
      );
      const rows = [];
      let skipped = 0;
      for (const item of items) {
        const product = byCode.get(String(item?.oem || "").trim());
        const row = buildReorderRow(product, item, "Normal");
        if (row) rows.push(row);
        else skipped += 1;
      }
      if (!rows.length) {
        showToast(localize("No se pudieron cargar los productos de este pedido"), "error");
        return;
      }
      cartItems.value.splice(0, cartItems.value.length, ...rows);
      selectedCartIndex.value = 0;
      showToast(
        localizeTemplate("Se cargaron {count} productos al carrito", { count: rows.length }),
        "success",
      );
      if (skipped) {
        showToast(
          localizeTemplate("{count} productos no están disponibles", { count: skipped }),
          "error",
        );
      }
    }
    historyModalVisible.value = false;
    reorderConfirmVisible.value = false;
    pendingReorderOrder.value = null;
  };

  const reorderHistoryOrder = (order) => {
    const items = Array.isArray(order?.items) ? order.items : [];
    if (!items.length) {
      showToast(localize("Este pedido no tiene productos para cargar"), "error");
      return;
    }
    if (cartCountForReorder() > 0) {
      pendingReorderOrder.value = order;
      reorderConfirmVisible.value = true;
      return;
    }
    applyReorderOrder(order);
  };

  const cancelReorderHistory = () => {
    reorderConfirmVisible.value = false;
    pendingReorderOrder.value = null;
  };

  const applyReorderHistory = () => {
    const order = pendingReorderOrder.value;
    if (order) applyReorderOrder(order);
  };

  // ── 逾期应收看板 ──────────────────────────────────────────────
  const overdueModalVisible = ref(false);
  const overdueLoading = ref(false);
  const overdueSummary = ref({
    as_of: "",
    clients: [],
    clients_count: 0,
    orders_count: 0,
    total_overdue_usd: 0,
  });

  const fetchOverdue = async ({ silent = false } = {}) => {
    if (!canViewOverdue.value) {
      overdueSummary.value = {
        as_of: "",
        clients: [],
        clients_count: 0,
        orders_count: 0,
        total_overdue_usd: 0,
      };
      overdueLoading.value = false;
      return;
    }
    overdueLoading.value = true;
    try {
      const res = await apiFetch("/api/pos/receivables/overdue");
      if (!res.ok) throw new Error("No se pudo cargar cuentas vencidas");
      overdueSummary.value = await res.json();
    } catch (e) {
      if (!silent) showToast(e.message || tExt.value.toastCheckoutError, "error");
    } finally {
      overdueLoading.value = false;
    }
  };

  const openOverdueModal = () => {
    overdueModalVisible.value = true;
    fetchOverdue();
  };

  // ── A4 PDF 预览 / 打印 ─────────────────────────────────────────
  const isPrintingA4 = ref(false);
  const desktopShell = isDesktopShell();
  const a4PreviewVisible = ref(false);
  const a4PreviewUrl = ref("");
  const a4PreviewTitle = ref("");
  const a4PreviewName = ref("documento.pdf");
  const a4PreviewBlob = ref(null);
  let a4PreviewObjectUrl = "";

  const clearA4Preview = () => {
    if (a4PreviewObjectUrl) {
      URL.revokeObjectURL(a4PreviewObjectUrl);
      a4PreviewObjectUrl = "";
    }
    a4PreviewUrl.value = "";
    a4PreviewBlob.value = null;
  };

  const onA4PreviewVisible = (visible) => {
    a4PreviewVisible.value = visible;
    if (!visible) clearA4Preview();
  };

  const printPreviewA4 = async () => {
    const blob = a4PreviewBlob.value;
    if (!blob) return;
    try {
      await printPdfViaAgent(blob, a4PreviewName.value || "documento.pdf");
    } catch (e) {
      showToast(e?.message || localize("No se pudo imprimir el PDF."), "error");
    }
  };

  const openA4Pdf = async (record, { previewOnly = false } = {}) => {
    const rawId = record?.dbId ?? record?.order_id ?? record?.id;
    const id = Number(rawId);
    if (!Number.isInteger(id) || id <= 0) {
      showToast(localize("No se pudo identificar el documento."), "error");
      return;
    }
    if (isPrintingA4.value) return;

    const isQuotation =
      Boolean(record?.quotation_no) &&
      record?.dbId == null &&
      record?.orderId == null;
    const source = isQuotation ? "quotation" : "order";
    const label = record?.order_no || record?.quotation_no || id;
    const filename = `${source === "quotation" ? "Cotizacion" : "Pedido"}_${label}.pdf`;

    isPrintingA4.value = true;
    try {
      if (previewOnly) {
        const res = await apiFetch(`/api/quotations/download/${id}?source=${source}`);
        if (!res.ok) throw new Error(await readApiError(res));
        const blob = await res.blob();
        clearA4Preview();
        a4PreviewObjectUrl = URL.createObjectURL(blob);
        a4PreviewBlob.value = blob;
        a4PreviewUrl.value = a4PreviewObjectUrl;
        a4PreviewName.value = filename;
        a4PreviewTitle.value = label
          ? `${isQuotation ? localize("Cotización") : localize("Pedido")} ${label}`
          : filename;
        a4PreviewVisible.value = true;
        return;
      }
      await printOrPreviewOrderA4(id, {
        source,
        filename,
        printViaAgent: printPdfViaAgent,
      });
    } catch (e) {
      showToast(e?.message || localize("No se pudo generar el PDF."), "error");
    } finally {
      isPrintingA4.value = false;
    }
  };

  const printA4Pdf = (record) => openA4Pdf(record);
  const previewA4Pdf = (record) => openA4Pdf(record, { previewOnly: true });

  return {
    completedOrders,
    historyModalVisible,
    ordersTotal,
    ordersLoadingMore,
    fetchCompletedOrders,
    handleHistoryClick,
    openHistoryModal,
    reorderConfirmVisible,
    pendingReorderOrder,
    reorderHistoryOrder,
    cancelReorderHistory,
    applyReorderHistory,
    overdueModalVisible,
    overdueLoading,
    overdueSummary,
    fetchOverdue,
    openOverdueModal,
    isPrintingA4,
    desktopShell,
    a4PreviewVisible,
    a4PreviewUrl,
    a4PreviewTitle,
    a4PreviewName,
    a4PreviewBlob,
    clearA4Preview,
    onA4PreviewVisible,
    printPreviewA4,
    printA4Pdf,
    previewA4Pdf,
  };
}
