import { ref } from "vue";
import { apiFetch } from "../utils/api";

/** 采购中心弹窗状态：确认弹窗、订单/补货详情、ESC 关闭与作废订单。 */
export function useProcurementDialogs({
  showSupplierDropdown,
  isReturnModalVisible,
  isSupplierModalVisible,
  isCreateModalVisible,
  isOrderModalVisible,
  currentOrderDetail,
  isSuggestionModalVisible,
  currentSuggestion,
  selectedSuggestionIds,
  fetchOrders,
  showToast,
  t,
  tExt,
}) {
  const isConfirmVisible = ref(false);
  const confirmTitle = ref("");
  const confirmMessage = ref("");
  let confirmCallback = null;

  const showConfirm = (title, message, action) => {
    confirmTitle.value = title;
    confirmMessage.value = message;
    confirmCallback = action;
    isConfirmVisible.value = true;
  };

  const executeConfirm = async () => {
    if (confirmCallback) await confirmCallback();
    isConfirmVisible.value = false;
  };

  const handleKeydown = (e) => {
    if (e.key === "Escape") {
      if (showSupplierDropdown.value) {
        showSupplierDropdown.value = false;
        return;
      }
      if (isConfirmVisible.value) isConfirmVisible.value = false;
      else if (isReturnModalVisible.value) isReturnModalVisible.value = false;
      else if (isSupplierModalVisible.value) isSupplierModalVisible.value = false;
      else if (isCreateModalVisible.value) isCreateModalVisible.value = false;
    }
  };

  const openOrderModal = (order) => {
    currentOrderDetail.value = order;
    isOrderModalVisible.value = true;
  };

  const openSuggestionModal = (item) => {
    currentSuggestion.value = item;
    isSuggestionModalVisible.value = true;
  };

  const addSuggestionToCart = () => {
    if (!currentSuggestion.value) return;
    if (!selectedSuggestionIds.value.includes(currentSuggestion.value.code)) {
      selectedSuggestionIds.value.push(currentSuggestion.value.code);
    }
    isSuggestionModalVisible.value = false;
    showToast("" + tExt.value.addToPo);
  };

  const cancelOrder = (id) => {
    showConfirm(
      tExt.value.confirmVoidTitle,
      tExt.value.confirmVoidMsg,
      async () => {
        try {
          const res = await apiFetch(`/api/purchase-orders/${id}/cancel`, {
            method: "PUT",
          });
          if (res.ok) {
            showToast("" + tExt.value.toastOrderVoided);
            fetchOrders();
            if (currentOrderDetail.value?.id === id)
              isOrderModalVisible.value = false;
          }
        } catch (e) {
          showToast(t.value?.common_extra?.updateError || "Error al actualizar");
        }
      },
    );
  };

  return {
    isConfirmVisible,
    confirmTitle,
    confirmMessage,
    showConfirm,
    executeConfirm,
    handleKeydown,
    openOrderModal,
    openSuggestionModal,
    addSuggestionToCart,
    cancelOrder,
  };
}
