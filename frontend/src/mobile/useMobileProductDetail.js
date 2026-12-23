import { computed, ref, watch } from "vue";
import { apiFetch, apiUrl, readApiError } from "../utils/api";
import { formatStockBreakdown } from "../utils/packaging";
import { formatQty } from "../utils/quantity";
import { grossMarginPct } from "../utils/margin";
import { isMobileOnline } from "./offline";
import { localize, localizeTemplate } from "../composables/useI18n";
import { notifyInventoryChanged } from "../composables/useInventorySync";
import { useMobileBack } from "./ui/overlay";

const DELETE_CONFIRM_MESSAGE =
  '¿Eliminar el producto "{name}"? Si tiene historial de ventas o movimientos, se archivará y ocultará sin borrar su historial. Esta acción no se puede deshacer.';

export function parseProductImages(value) {
  if (!value) return [];
  try {
    const parsed = JSON.parse(value);
    if (Array.isArray(parsed)) return parsed.filter(Boolean);
  } catch {
    /* 纯路径 */
  }
  return value.startsWith("http") || value.startsWith("/uploads/") ? [value] : [];
}

export function useMobileProductDetail({
  parts,
  labels,
  canManageProducts,
  hasPermission,
  showToast,
  onRefreshAfterDelete,
}) {
  const selectedPart = ref(null);
  const showImageZoom = ref(false);
  const deleteTarget = ref(null);
  const deleteBusy = ref(false);
  const initialStockOpen = ref(false);

  const selectedPartTotalValue = computed(() => {
    const part = selectedPart.value;
    if (!part) return 0;
    return Number(part.stock || 0) * Number(part.price || 0);
  });
  const canViewCostPrice = computed(() => hasPermission("data:cost_view"));
  const canViewProfit = computed(() => hasPermission("data:profit_view"));
  const selectedPartProfit = computed(() => {
    const value = selectedPart.value?.profit_usd;
    return value == null || !Number.isFinite(Number(value)) ? null : Number(value);
  });
  const profitSectionTitle = computed(() => {
    if (canViewCostPrice.value && canViewProfit.value) return labels.profitSection;
    return canViewProfit.value ? labels.profit : labels.cost;
  });
  const selectedPartMarginPct = computed(() => {
    const value = selectedPart.value?.profit_margin_pct;
    return value == null || !Number.isFinite(Number(value)) ? null : Number(value);
  });
  function priceMargin(price) {
    const cost = Number(selectedPart.value?.cost_price);
    if (!canViewProfit.value || !canViewCostPrice.value || !Number.isFinite(cost) || cost <= 0) return null;
    return grossMarginPct(price, cost);
  }

  const firstImage = computed(() => {
    const list = parseProductImages(selectedPart.value?.image_url || "");
    return list.length ? apiUrl(list[0]) : null;
  });

  const openDetail = (part) => {
    showImageZoom.value = false;
    selectedPart.value = part;
  };

  const closeDetail = () => {
    showImageZoom.value = false;
    initialStockOpen.value = false;
    selectedPart.value = null;
  };

  const openInitialStockCorrection = () => {
    const part = selectedPart.value;
    if (!part?.id || !hasPermission("parts:stock_adjust")) return;
    if (!isMobileOnline.value) {
      showToast(localize("Sin conexión: corregir la carga inicial requiere conexión."), "error");
      return;
    }
    initialStockOpen.value = true;
  };

  const handleInitialStockSaved = (data) => {
    if (!data?.part_id) return;
    const nextStock = Number(data.new_stock);
    showToast(
      localizeTemplate("Carga inicial corregida: {old} → {new}", {
        old: formatQty(data.original_quantity),
        new: formatQty(data.new_quantity),
      }),
      "success",
    );
    notifyInventoryChanged({
      source: "mobile-initial-stock",
      partIds: [data.part_id],
      stockUpdates: [{ partId: data.part_id, newStock: nextStock }],
    });
  };

  const deleteMessage = computed(() =>
    localizeTemplate(DELETE_CONFIRM_MESSAGE, { name: deleteTarget.value?.name || "" }),
  );

  const askDeleteProduct = () => {
    const part = selectedPart.value;
    if (!part || !canManageProducts.value || deleteBusy.value) return;
    if (!isMobileOnline.value) {
      showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
      return;
    }
    if (Number(part.stock || 0) > 0) {
      showToast(
        localizeTemplate(
          "No se puede eliminar: tiene stock ({stock}). Ajusta el inventario a 0 con una salida o conteo primero.",
          { stock: formatStockBreakdown(part) },
        ),
        "error",
      );
      return;
    }
    deleteTarget.value = part;
  };

  const confirmDeleteProduct = async () => {
    const part = deleteTarget.value;
    deleteTarget.value = null;
    if (!part?.id || deleteBusy.value) return;
    if (!isMobileOnline.value) {
      showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
      return;
    }
    deleteBusy.value = true;
    try {
      const res = await apiFetch(`/api/products/${part.id}`, { method: "DELETE", silent: true });
      if (!res.ok) {
        showToast(await readApiError(res), "error");
        return;
      }
      const data = await res.json().catch(() => ({}));
      selectedPart.value = null;
      parts.value = parts.value.filter((item) => item.id !== part.id);
      if (data.status === "archived") {
        showToast(localize("El producto tiene historial; se archivó y ocultó"), "success");
      } else {
        showToast(localize("Producto eliminado"), "success");
      }
      await onRefreshAfterDelete?.();
    } catch (error) {
      console.error(error);
      showToast(localize("No se pudo eliminar el producto"), "error");
    } finally {
      deleteBusy.value = false;
    }
  };

  watch(selectedPart, () => {
    showImageZoom.value = false;
  });

  useMobileBack(
    () => showImageZoom.value,
    () => {
      showImageZoom.value = false;
    },
  );

  return {
    selectedPart,
    showImageZoom,
    deleteTarget,
    deleteBusy,
    initialStockOpen,
    selectedPartTotalValue,
    canViewCostPrice,
    canViewProfit,
    selectedPartProfit,
    profitSectionTitle,
    selectedPartMarginPct,
    priceMargin,
    firstImage,
    deleteMessage,
    openDetail,
    closeDetail,
    openInitialStockCorrection,
    handleInitialStockSaved,
    askDeleteProduct,
    confirmDeleteProduct,
  };
}
