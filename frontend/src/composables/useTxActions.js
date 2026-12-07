import { ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "./useNotifications";
import { useI18n, localize } from "./useI18n";
import { useInventory } from "./useInventory";
import { usePosCart } from "./usePosCart";

export function useTxActions({ activeTab }) {
  // 依赖其他 composable
  const { showToast } = useNotifications();
  const { t } = useI18n();
  const { fetchTransactions, fetchParts, fetchDashboardStats } = useInventory();
  const { cartItems, quoteClientName, quoteClientId } = usePosCart();

  // 把 tExt 抽出为局部计算属性（只保留与 Tx 相关的）
  // 注意：App.vue 里原来有个庞大的 tExt，这里为了局部化，提取需要的部分
  // 如果 tExt 后续还有别的组件用到，可以留着，这里我们先简单复用 App.vue 的
  // 为避免重复，我们通过 t 直接翻译，或硬编码（这里用原先的逻辑简化）

  // --- 状态 ---
  const txDialogVisible = ref(false);
  const isSubmittingTx = ref(false);
  const deleteTxModalVisible = ref(false);
  const targetTxForDelete = ref(null);

  const newTx = ref({
    type: "OUT", // IN 或 OUT
    part_oem: "",
    part_name: "",
    quantity: 1,
    unit_price: 0,
    customer_or_supplier: "",
  });

  // --- 动作 ---
  const handleAddTx = async () => {
    isSubmittingTx.value = true;
    try {
      const res = await apiFetch("/api/transactions", {
        method: "POST",
        body: JSON.stringify(newTx.value),
      });
      if (res.ok) {
        txDialogVisible.value = false;
        // 这里的 toast 走原来的 tExt 提示
        const toastTxAdded = localize("Registro guardado");
        showToast("✨ " + toastTxAdded);

        newTx.value = {
          type: "OUT",
          part_oem: "",
          part_name: "",
          quantity: 1,
          unit_price: 0,
          customer_or_supplier: "",
        };
        fetchTransactions();
        fetchParts();
        fetchDashboardStats();
        window.dispatchEvent(new Event("erp:inventory-changed"));
      } else {
        showToast(
          `${t.value.common.error}: ${await readApiError(res)}`,
        );
      }
    } catch (e) {
      console.error(e);
      const toastServerError = localize("¡Error de conexión al servidor!");
      showToast("" + toastServerError);
    } finally {
      isSubmittingTx.value = false;
    }
  };

  const openDeleteTxModal = (tx) => {
    targetTxForDelete.value = tx;
    deleteTxModalVisible.value = true;
  };

  const confirmDeleteTx = async () => {
    if (!targetTxForDelete.value) return;
    try {
      const res = await apiFetch(
        `/api/transactions/${targetTxForDelete.value.id}`,
        { method: "DELETE" },
      );
      if (res.ok) {
        deleteTxModalVisible.value = false;
        targetTxForDelete.value = null;
        fetchTransactions();
        fetchParts();
        fetchDashboardStats();
        window.dispatchEvent(new Event("erp:inventory-changed"));
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleConvertToPos = (data) => {
    if (data.id) {
      localStorage.setItem("pending_quotation_id", String(data.id));
    }
    // 1. 清空当前购物车
    cartItems.value = [];

    // 2. 将报价单的明细映射到购物车格式
    data.items.forEach((item) => {
      // 🌟 容错处理：兼容老报价单里可能缺失的字段 (如 qty 替代 quantity)
      const safePrice = Number(item.price) || 0;
      const safeQty = Number(item.quantity || item.qty) || 1;
      const safeCost = Number(item.cost_price) || 0;

      cartItems.value.push({
        oem: item.oem || "S/N",
        name: item.name || localize("Sin Nombre"),
        brand: item.brand || "GENERAL",
        price: safePrice,
        cost_price: safeCost,
        image_url: item.image_url || "",
        quantity: safeQty,
        tax_rate: item.tax_rate ?? 0.16,
      });
    });

    // 3. 带上客户名字和 ID
    if (data.client_name && !["Cliente general", "Consumidor final"].includes(data.client_name)) {
      quoteClientName.value = data.client_name;
      quoteClientId.value = data.client_id || null;
    } else {
      quoteClientName.value = "";
      quoteClientId.value = null;
    }

    // 4. 跳转到 POS 页面 (加一个极小的延迟，让报价页的 DOM 和插件通信先安全结束)
    setTimeout(() => {
      activeTab.value = "pos";
    }, 50);
  };

  return {
    txDialogVisible,
    isSubmittingTx,
    newTx,
    deleteTxModalVisible,
    targetTxForDelete,
    handleAddTx,
    openDeleteTxModal,
    confirmDeleteTx,
    handleConvertToPos,
  };
}
