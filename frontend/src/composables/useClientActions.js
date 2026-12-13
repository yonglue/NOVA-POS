import { ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "./useNotifications";
import { useInventory } from "./useInventory";
import { useI18n, localize } from "./useI18n";

// 接收一个回调函数
export function useClientActions(onRefresh) {
  const { showToast } = useNotifications();
  const { fetchClients } = useInventory();
  const { t } = useI18n();

  const deleteClientModalVisible = ref(false);
  const targetClient = ref(null);

  const getToastMsg = (key) => {
    const msgs = {
      toastClientDeleted: "¡Cliente eliminado con éxito!",
      toastErrorUnknown: "Error desconocido",
      toastServerError: "¡Error de conexión al servidor!",
    };
    return localize(msgs[key] || key);
  };

  const openDeleteClientModal = (c) => {
    targetClient.value = c;
    deleteClientModalVisible.value = true;
  };

  const confirmDeleteClient = async () => {
    if (!targetClient.value) return;
    try {
      const res = await apiFetch(`/api/clients/${targetClient.value.id}`, {
        method: "DELETE",
      });
      if (res.ok) {
        deleteClientModalVisible.value = false;
        targetClient.value = null;
        fetchClients();

        // 🌟 同样通知外层刷新
        if (onRefresh) onRefresh();

        showToast("🗑️ " + getToastMsg("toastClientDeleted"));
      } else {
        deleteClientModalVisible.value = false;
        showToast(
          `${t.value.common.error}: ${await readApiError(res)}`,
        );
      }
    } catch (e) {
      console.error(e);
      deleteClientModalVisible.value = false;
      showToast("" + t.value.common_extra.networkError);
    }
  };

  return {
    deleteClientModalVisible,
    targetClient,
    openDeleteClientModal,
    confirmDeleteClient,
  };
}
