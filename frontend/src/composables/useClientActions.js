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

  const clientDialogVisible = ref(false);
  const deleteClientModalVisible = ref(false);
  const targetClient = ref(null);

  const newClient = ref({
    name: "",
    store_name: "",
    phone: "",
    address: "",
    rif_or_cedula: "",
    client_type: "Regular",
    notes: "",
    credit_limit: 500, // 🌟 确保有这个默认值
    discount_percent: 0,
  });

  const getToastMsg = (key) => {
    const msgs = {
      toastClientAdded: "¡Cliente creado con éxito!",
      toastClientDeleted: "¡Cliente eliminado con éxito!",
      toastErrorUnknown: "Error desconocido",
      toastServerError: "¡Error de conexión al servidor!",
    };
    return localize(msgs[key] || key);
  };

  const handleAddClient = async () => {
    if (!newClient.value.name?.trim()) {
      return showToast("" + t.value.clients_extra.enterName);
    }

    try {
      const res = await apiFetch("/api/clients", {
        method: "POST",
        body: JSON.stringify(newClient.value),
      });

      if (res.ok) {
        clientDialogVisible.value = false;
        // 重置表单
        newClient.value = {
          name: "",
          store_name: "",
          phone: "",
          address: "",
          rif_or_cedula: "",
          client_type: "Regular",
          notes: "",
          credit_limit: 500,
          discount_percent: 0,
        };
        fetchClients();

        // 🌟 关键修复：通知 App.vue 刷新全局客户列表
        if (onRefresh) onRefresh();

        showToast("✨ " + getToastMsg("toastClientAdded"));
      } else {
        showToast(`${"Error"}: ${await readApiError(res)}`);
      }
    } catch (e) {
      console.error(e);
      showToast("" + t.value.common_extra.networkError);
    }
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
    clientDialogVisible,
    deleteClientModalVisible,
    targetClient,
    newClient,
    handleAddClient,
    openDeleteClientModal,
    confirmDeleteClient,
  };
}
