import { nextTick, onMounted, onUnmounted, watch } from "vue";

/**
 * 收银台生命周期：设备领号后补拉现场数据、注册/回收键盘与弹窗监听、
 * 销售模式切换时刷新历史/欠款列表。
 */
export function usePosLifecycle({
  deviceBound,
  isSimpleMode,
  loadCashControlMode,
  startPrintAgentMonitor,
  stopPrintAgentMonitor,
  handleScannerKeydown,
  handleGlobalKeydown,
  markModalClosed,
  captureEscState,
  scanBarRef,
  fetchSystemSettings,
  fetchCompletedOrders,
  fetchHeldOrders,
  refreshShiftStatus,
  fetchOverdue,
  emit,
  historyModalVisible,
  overdueModalVisible,
  isMayor,
  clearA4Preview,
  clearToastTimer,
}) {
  let posDataLoaded = false;

  const loadPosData = () => {
    // 极简模式不要求设备绑定，未绑定的设备也直接拉取现场数据。
    if (posDataLoaded || !(deviceBound.value || isSimpleMode.value)) return;
    posDataLoaded = true;
    fetchCompletedOrders();
    fetchHeldOrders();
    refreshShiftStatus();
    // Detal 也要在顶栏显示逾期角标，进收银台就静默拉一次
    fetchOverdue({ silent: true });
  };

  const handleDeviceClaimed = () => {
    // 设备未绑定时 /api/pos/* 会被闸门拦住，领号成功后补拉一次现场数据。
    posDataLoaded = false;
    loadPosData();
    nextTick(() => scanBarRef.value?.focus?.());
    emit("device-ready");
  };

  onMounted(() => {
    loadCashControlMode();
    // 登录进来就探测一次打印代理，换账号后状态灯也能反映真实连接。
    startPrintAgentMonitor();
    window.addEventListener("keydown", handleScannerKeydown, true);
    window.addEventListener("keydown", handleGlobalKeydown);
    document.addEventListener("erp:modal-closed", markModalClosed);
    document.addEventListener("keydown", captureEscState, true);

    nextTick(() => scanBarRef.value?.focus?.());
    // 即使设备还没领号，抬头配置也是所有登录账号可读的；
    // 先拉一次，避免 Gate 背后的品牌信息停留在前端默认值。
    fetchSystemSettings();
    // 设备未登记或未领号时，/api/pos/* 会被设备闸门统一拦成 403。
    // 等 deviceBound 变 true（首次领号成功 / 已有设备启动）后再拉现场数据。
    loadPosData();
  });

  watch([deviceBound, isSimpleMode], ([bound, simple]) => {
    if (bound || simple) loadPosData();
  });

  watch(isMayor, (mayor) => {
    historyModalVisible.value = false;
    overdueModalVisible.value = false;
    if (!posDataLoaded) return;
    fetchCompletedOrders();
    fetchHeldOrders();
    if (mayor) fetchOverdue();
  });

  onUnmounted(() => {
    clearA4Preview();
    stopPrintAgentMonitor();
    window.removeEventListener("keydown", handleScannerKeydown, true);
    window.removeEventListener("keydown", handleGlobalKeydown);
    document.removeEventListener("erp:modal-closed", markModalClosed);
    document.removeEventListener("keydown", captureEscState, true);
    clearToastTimer();

    // 额外清理，防止异步请求回调到已销毁的组件上
    if (window._posFetchTimer) clearTimeout(window._posFetchTimer);
  });

  return { loadPosData, handleDeviceClaimed };
}
