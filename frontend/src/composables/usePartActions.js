import { useI18n, localize } from "../composables/useI18n";
import { ref, watch } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "./useNotifications";
import { useInventory } from "./useInventory";

const { t } = useI18n();
export function usePartActions() {
  const { showToast } = useNotifications();
  const { fetchParts, fetchDashboardStats } = useInventory();

  const dialogVisible = ref(false);
  const deletePartModalVisible = ref(false);
  const targetPartForDelete = ref(null);
  const selectedFiles = ref([]);

  const newPart = ref({
    oem: "",
    name: "",
    brand: "",
    category: "",
    stock: 10,
    price: 15.0,
    cost_price: 10.0,
    tax_rate: 0.16,
    bin_location: "Estante A-1",
    cross_references: "",
  });

  const handleFileChange = (e) => {
    selectedFiles.value = Array.from(e.target.files).slice(0, 5);
  };

  const newPartMargin = ref(null);
  let _newMarginLock = false;

  watch(
    () => [newPart.value.price, newPart.value.cost_price],
    ([p, c]) => {
      if (_newMarginLock) return;
      const price = Number(p) || 0;
      const cost = Number(c) || 0;
      if (price > 0 && cost > 0) {
        newPartMargin.value = +(((price - cost) / price) * 100).toFixed(2);
      } else {
        newPartMargin.value = null;
      }
    },
    { immediate: true },
  );

  function onNewPartMarginInput(raw) {
    const m = parseFloat(raw);
    if (isNaN(m)) {
      newPartMargin.value = null;
      return;
    }
    newPartMargin.value = m;
    const c = Number(newPart.value.cost_price) || 0;
    if (m < 0 || m >= 100 || c <= 0) return;
    _newMarginLock = true;
    newPart.value.price = +(c / (1 - m / 100)).toFixed(2);
    setTimeout(() => {
      _newMarginLock = false;
    }, 0);
  }

  const handleAddPart = async (tExt, t) => {
    if (!newPart.value.oem || !newPart.value.name) {
      showToast(t.value.common_ext.partFillRequired);
      return;
    }

    const formData = new FormData();
    formData.append("oem", newPart.value.oem || "");
    formData.append("name", newPart.value.name || "");
    formData.append("brand", newPart.value.brand || "GENERAL");
    formData.append("category", newPart.value.category || "Uncategorized");
    formData.append("stock", newPart.value.stock ?? 0);
    formData.append("price", newPart.value.price ?? 0.0);
    formData.append("cost_price", newPart.value.cost_price ?? 0.0);
    formData.append("tax_rate", newPart.value.tax_rate ?? 0.16);
    formData.append(
      "bin_location",
      newPart.value.bin_location || "Estante A-1",
    );
    formData.append("cross_references", newPart.value.cross_references || "");
    selectedFiles.value.forEach((f) => formData.append("files", f));

    try {
      const res = await apiFetch("/api/parts", {
        method: "POST",
        body: formData,
      });
      if (res.ok) {
        dialogVisible.value = false;
        newPart.value = {
          oem: "",
          name: "",
          brand: "",
          category: "",
          stock: 10,
          price: 15.0,
          cost_price: 10.0,
          tax_rate: 0.16,
          bin_location: "Estante A-1",
          cross_references: "",
        };
        selectedFiles.value = [];
        fetchParts();
        fetchDashboardStats();
        showToast(t.value.common_ext.partCreateSuccess);
      } else {
        showToast(t.value.common_ext.partSaveFailed + await readApiError(res));
      }
    } catch (e) {
      console.error(e);
      showToast(t.value.common_ext.partNetworkError);
    }
  };

  const openDeletePartModal = (part) => {
    targetPartForDelete.value = part;
    deletePartModalVisible.value = true;
  };

  const confirmDeletePart = async () => {
    if (!targetPartForDelete.value) return;
    try {
      const res = await apiFetch(`/api/parts/${targetPartForDelete.value.id}`, {
        method: "DELETE",
      });
      if (res.ok) {
        const data = await res.json().catch(() => ({}));
        deletePartModalVisible.value = false;
        targetPartForDelete.value = null;
        fetchParts();
        fetchDashboardStats();
        if (data.status === "archived") {
          // 绿色成功提示：商品有历史流水，已改为归档隐藏
          showToast(localize("El producto tiene historial; se archivó y ocultó"), "success");
        } else {
          showToast(localize("Producto eliminado"), "success");
        }
      } else {
        showToast(await readApiError(res));
      }
    } catch (e) {
      console.error(e);
      showToast(t.value.common_ext?.partNetworkError || localize("Error de red"));
    }
  };

  return {
    dialogVisible,
    deletePartModalVisible,
    targetPartForDelete,
    newPart,
    newPartMargin,
    onNewPartMarginInput,
    selectedFiles,
    handleFileChange,
    handleAddPart,
    openDeletePartModal,
    confirmDeletePart,
  };
}
