import { ref } from "vue";
import { apiFetch } from "../utils/api";

/**
 * 收银台弹窗/浮层状态与挂单、退货共用请求号、班次状态刷新。
 */
export function usePosOverlays({ emit, isFiscalCheckout }) {
  const exitConfirmVisible = ref(false);
  const quotationHistoryModalVisible = ref(false);
  const dailyFlowModalVisible = ref(false);
  const shiftReportModalVisible = ref(false);
  const wholesaleViewRef = ref(null);
  const shiftPendingFloat = ref(false);

  const pendingRequestId = ref(null);
  const pendingRequestIdSignature = ref(null);
  const makeRequestId = () => {
    try {
      return crypto.randomUUID();
    } catch (e) {
      return `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    }
  };
  const helpModalVisible = ref(false);
  const checkoutSuccessVisible = ref(false);

  const openQuotationHistoryModal = () => {
    quotationHistoryModalVisible.value = true;
  };
  const openShiftReportModal = () => {
    if (!isFiscalCheckout.value) {
      dailyFlowModalVisible.value = true;
      return;
    }
    shiftReportModalVisible.value = true;
  };
  const openShiftCloseFromFlow = () => {
    dailyFlowModalVisible.value = false;
    shiftReportModalVisible.value = true;
  };
  const refreshShiftStatus = async () => {
    try {
      const res = await apiFetch("/api/pos/shifts/current");
      if (!res.ok) {
        shiftPendingFloat.value = false;
        return;
      }
      const data = await res.json();
      shiftPendingFloat.value = Boolean(data?.shift?.opening_float_pending);
    } catch {
      shiftPendingFloat.value = false;
    }
  };
  const confirmExitPos = () => {
    exitConfirmVisible.value = true;
  };
  const executeExitPos = () => {
    exitConfirmVisible.value = false;
    emit("exit-pos");
  };

  return {
    exitConfirmVisible,
    quotationHistoryModalVisible,
    dailyFlowModalVisible,
    shiftReportModalVisible,
    wholesaleViewRef,
    shiftPendingFloat,
    pendingRequestId,
    pendingRequestIdSignature,
    makeRequestId,
    helpModalVisible,
    checkoutSuccessVisible,
    openQuotationHistoryModal,
    openShiftReportModal,
    openShiftCloseFromFlow,
    refreshShiftStatus,
    confirmExitPos,
    executeExitPos,
  };
}
