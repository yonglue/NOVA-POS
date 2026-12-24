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
  const { setMayorQuoteDraft } = usePosCart();

  // 把 tExt 抽出为局部计算属性（只保留与 Tx 相关的）
  // 注意：App.vue 里原来有个庞大的 tExt，这里为了局部化，提取需要的部分
  // 如果 tExt 后续还有别的组件用到，可以留着，这里我们先简单复用 App.vue 的
  // 为避免重复，我们通过 t 直接翻译，或硬编码（这里用原先的逻辑简化）

  // --- 状态 ---
  const txDialogVisible = ref(false);
  const isSubmittingTx = ref(false);
  const isDeletingTx = ref(false);
  const deleteTxModalVisible = ref(false);
  const targetTxForDelete = ref(null);

  const makeRequestId = () => {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      return crypto.randomUUID();
    }
    return `tx-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  };

  const newTx = ref({
    type: "OUT", // IN 或 OUT
    part_code: "",
    part_name: "",
    quantity: 1,
    unit_price: 0,
    customer_or_supplier: "",
  });

  // --- 动作 ---
  const handleAddTx = async () => {
    if (isSubmittingTx.value) return;
    isSubmittingTx.value = true;
    const requestId = makeRequestId();
    try {
      const res = await apiFetch("/api/transactions", {
        method: "POST",
        headers: { "X-Request-Id": requestId },
        body: JSON.stringify({ ...newTx.value, request_id: requestId }),
      });
      if (res.ok) {
        txDialogVisible.value = false;
        // 这里的 toast 走原来的 tExt 提示
        const toastTxAdded = localize("Registro guardado");
        showToast("✨ " + toastTxAdded);

        newTx.value = {
          type: "OUT",
          part_code: "",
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
    if (!targetTxForDelete.value || isDeletingTx.value) return;
    isDeletingTx.value = true;
    const requestId = makeRequestId();
    try {
      const res = await apiFetch(
        `/api/transactions/${targetTxForDelete.value.id}`,
        {
          method: "DELETE",
          headers: { "X-Request-Id": requestId },
        },
      );
      if (res.ok) {
        deleteTxModalVisible.value = false;
        targetTxForDelete.value = null;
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
      showToast(localize("¡Error de conexión al servidor!"));
    } finally {
      isDeletingTx.value = false;
    }
  };

  const handleConvertToPos = (data) => {
    // 兼容旧入口：报价单只交给 Mayor，不再写入 Detal 的共享购物车。
    const items = (data.items || []).map((item) => {
      const safePrice = Number(item.price) || 0;
      const safeQty = Number(item.quantity || item.qty) || 1;
      return {
        code: item.code || "S/N",
        name: item.name || localize("Sin Nombre"),
        brand: item.brand || "GENERAL",
        price: safePrice,
        base_price: Number(item.base_price) || safePrice,
        cost_price: Number(item.cost_price) || 0,
        image_url: item.image_url || "",
        quantity: safeQty,
        unit_code: item.unit_code || "base",
        base_quantity: Number(item.base_quantity) || safeQty,
        tax_rate: item.tax_rate ?? 0.16,
        price_tier: item.price_tier || null,
        tier_manual: Boolean(item.tier_manual),
      };
    });
    setMayorQuoteDraft({
      quotationId: data.id ?? null,
      quotationNo: data.quotation_no || "",
      clientId: data.client_id ?? null,
      clientName: data.client_name || "",
      items,
    });
    // 报价页的 DOM 和插件通信先安全结束，再切到 Mayor。
    setTimeout(() => {
      activeTab.value = "pos_mayor";
    }, 50);
  };

  return {
    txDialogVisible,
    isSubmittingTx,
    isDeletingTx,
    newTx,
    deleteTxModalVisible,
    targetTxForDelete,
    handleAddTx,
    openDeleteTxModal,
    confirmDeleteTx,
    handleConvertToPos,
  };
}
