import { computed, ref, watch } from "vue";
import { apiFetch } from "../utils/api";
import { isMobileOnline } from "./offline";
import { localize, localizeTemplate } from "../composables/useI18n";

const BATCH_DELETE_CONFIRM_MESSAGE =
  "¿Eliminar {n} productos seleccionados? No se puede deshacer.";

export function useMobileProductSelection({
  parts,
  canManageProducts,
  showToast,
  onOpenDetail,
  onRefreshAfterDelete,
}) {
  const selectionMode = ref(false);
  const selectedIds = ref([]);
  const batchDeleteConfirmOpen = ref(false);
  const batchDeleting = ref(false);

  const selectedParts = computed(() =>
    parts.value.filter((part) => selectedIds.value.includes(part.id)),
  );
  const allLoadedSelected = computed(
    () =>
      parts.value.length > 0 &&
      parts.value.every((part) => selectedIds.value.includes(part.id)),
  );
  const selectedStockCount = computed(
    () => selectedParts.value.filter((part) => Number(part.stock || 0) > 0).length,
  );
  const batchDeleteMessage = computed(() => {
    let message = localizeTemplate(BATCH_DELETE_CONFIRM_MESSAGE, { n: selectedIds.value.length });
    if (selectedStockCount.value > 0) {
      message += " " + localize("Los productos con stock se omitirán; ajústalos a 0 primero.");
    }
    return message;
  });

  const isPartSelected = (part) => Boolean(part?.id) && selectedIds.value.includes(part.id);

  const enterSelectionMode = () => {
    if (!canManageProducts.value) return;
    selectionMode.value = true;
    selectedIds.value = [];
  };

  const exitSelectionMode = () => {
    if (batchDeleting.value) return;
    selectionMode.value = false;
    selectedIds.value = [];
  };

  const resetSelection = () => {
    selectionMode.value = false;
    selectedIds.value = [];
    batchDeleteConfirmOpen.value = false;
  };

  const togglePartSelection = (part) => {
    if (!selectionMode.value || !part?.id || batchDeleting.value) return;
    if (isPartSelected(part)) {
      selectedIds.value = selectedIds.value.filter((id) => id !== part.id);
    } else {
      selectedIds.value = [...selectedIds.value, part.id];
    }
  };

  const toggleSelectAll = () => {
    if (batchDeleting.value) return;
    if (allLoadedSelected.value) {
      selectedIds.value = [];
    } else {
      selectedIds.value = parts.value.map((part) => part.id);
    }
  };

  const handlePartCardClick = (part) => {
    if (batchDeleting.value) return;
    if (selectionMode.value) {
      togglePartSelection(part);
      return;
    }
    onOpenDetail?.(part);
  };

  const openBatchDeleteConfirm = () => {
    if (!canManageProducts.value || batchDeleting.value || selectedIds.value.length === 0) return;
    if (!isMobileOnline.value) {
      showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
      return;
    }
    batchDeleteConfirmOpen.value = true;
  };

  const confirmBatchDelete = async () => {
    batchDeleteConfirmOpen.value = false;
    if (batchDeleting.value) return;
    if (!isMobileOnline.value) {
      showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
      return;
    }
    const targets = selectedParts.value.slice();
    if (targets.length === 0) {
      exitSelectionMode();
      return;
    }
    batchDeleting.value = true;
    let deleted = 0;
    let archived = 0;
    let failed = 0;
    const removedIds = new Set();
    try {
      for (const part of targets) {
        if (!isMobileOnline.value) {
          failed += 1;
          continue;
        }
        try {
          const res = await apiFetch(`/api/products/${part.id}`, { method: "DELETE", silent: true });
          if (!res.ok) {
            failed += 1;
            continue;
          }
          const data = await res.json().catch(() => ({}));
          if (data.status === "archived") archived += 1;
          else deleted += 1;
          removedIds.add(part.id);
        } catch (error) {
          console.error(error);
          failed += 1;
        }
      }
      if (removedIds.size > 0) {
        parts.value = parts.value.filter((item) => !removedIds.has(item.id));
      }
      selectionMode.value = false;
      selectedIds.value = [];
      if (failed > 0) {
        showToast(
          localizeTemplate(
            "Eliminación completa: {deleted} eliminados, {archived} archivados, {failed} fallidos",
            { deleted, archived, failed },
          ),
          "error",
        );
      } else if (archived > 0) {
        showToast(
          localizeTemplate(
            "Eliminación completa: {deleted} eliminados, {archived} archivados (con historial)",
            { deleted, archived },
          ),
          "success",
        );
      } else if (deleted > 1) {
        showToast(localizeTemplate("Productos eliminados: {n}", { n: deleted }), "success");
      } else {
        showToast(localize("Producto eliminado"), "success");
      }
      await onRefreshAfterDelete?.();
    } finally {
      batchDeleting.value = false;
    }
  };

  watch(parts, (list) => {
    if (!selectionMode.value || selectedIds.value.length === 0) return;
    const loadedIds = new Set(list.map((part) => part.id));
    const next = selectedIds.value.filter((id) => loadedIds.has(id));
    if (next.length !== selectedIds.value.length) selectedIds.value = next;
  });

  return {
    selectionMode,
    selectedIds,
    batchDeleteConfirmOpen,
    batchDeleting,
    selectedParts,
    allLoadedSelected,
    selectedStockCount,
    batchDeleteMessage,
    isPartSelected,
    enterSelectionMode,
    exitSelectionMode,
    resetSelection,
    togglePartSelection,
    toggleSelectAll,
    handlePartCardClick,
    openBatchDeleteConfirm,
    confirmBatchDelete,
  };
}
