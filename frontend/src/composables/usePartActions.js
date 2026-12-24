import { useI18n, localize } from "../composables/useI18n";
import { ref } from "vue";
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
    code: "",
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

  const handleAddPart = async (tExt, t) => {
    if (!newPart.value.code || !newPart.value.name) {
      showToast(t.value.common_ext.partFillRequired);
      return;
    }

    const formData = new FormData();
    formData.append("code", newPart.value.code || "");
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
      const res = await apiFetch("/api/products", {
        method: "POST",
        body: formData,
      });
      if (res.ok) {
        dialogVisible.value = false;
        newPart.value = {
          code: "",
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
      const res = await apiFetch(`/api/products/${targetPartForDelete.value.id}`, {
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
    selectedFiles,
    handleFileChange,
    handleAddPart,
    openDeletePartModal,
    confirmDeletePart,
  };
}
