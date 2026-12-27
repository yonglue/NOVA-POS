import { settingsApi, systemApi } from "../api/system";
import { readApiError } from "../utils/api";

/**
 * 设置页「公司信息 / BCV 汇率 / 清理」区块：加载保存公司资料、Logo 上传移除、
 * 手动或抓取 BCV 汇率、汇率历史与旧数据清理。
 */
export function useGeneralSettings({
  settings,
  showToast,
  tExt,
  localize,
  setFiscalMode,
  setCashControlMode,
  setClientCreditControl,
  isUploadingLogo,
  showLogoRemoveModal,
  rateInput,
  updateBcvRate,
  fetchBcvRate,
  formatNumber,
  isFetchingRate,
  rateHistory,
  isLoadingRateHistory,
  showCleanupModal,
}) {
const fetchSettings = async () => {
  try {
    const res = await settingsApi.load();
    if (res.ok) settings.value = await res.json();
  } catch (e) {}
};

const saveSettings = async () => {
  try {
    const res = await settingsApi.save(settings.value);
    if (res.ok) {
      setFiscalMode(settings.value.fiscal_mode_enabled);
      setCashControlMode(settings.value.cash_control_mode);
      setClientCreditControl(settings.value.client_credit_control_enabled);
      showToast(tExt.value.toastSettingsSaved, "success");
    } else showToast(tExt.value.toastSettingsFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); }
};

const uploadLogo = async (event) => {
  const file = event?.target?.files?.[0];
  if (!file) return;
  if (file.size > 2 * 1024 * 1024) {
    showToast(localize("El logo supera 2MB"), "error");
    event.target.value = "";
    return;
  }
  const form = new FormData();
  form.append("file", file);
  isUploadingLogo.value = true;
  try {
    const res = await settingsApi.uploadLogo(file);
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    settings.value.logo_url = data.logo_url || "";
    showToast(localize("Logo actualizado"), "success");
  } catch (e) {
    showToast(e.message || localize("No se pudo subir el logo"), "error");
  } finally {
    isUploadingLogo.value = false;
    if (event?.target) event.target.value = "";
  }
};

const executeRemoveLogo = async () => {
  showLogoRemoveModal.value = false;
  try {
    const res = await settingsApi.removeLogo();
    if (!res.ok) throw new Error(await readApiError(res));
    settings.value.logo_url = "";
    showToast(localize("Logo eliminado"), "success");
  } catch (e) {
    showToast(e.message || localize("No se pudo eliminar el logo"), "error");
  }
};

const saveRate = async () => {
  const val = parseFloat(rateInput.value);
  if (isNaN(val) || val <= 0) return showToast(tExt.value.toastRateInvalid, "error");
  const ok = await updateBcvRate(val);
  if (ok) showToast(tExt.value.toastRateSaved, "success");
  else showToast(tExt.value.toastRateFail, "error");
};

const autoFetchRate = async () => {
  isFetchingRate.value = true;
  try {
    // 切回官方自动模式并立即抓一次；不再把在线价写死成手工汇率。
    const res = await systemApi.bcvAuto();
    if (!res.ok) {
      showToast(tExt.value.toastFetchFail, "error");
      return;
    }
    const data = await res.json();
    if (!Number(data.rate) || data.stale) {
      showToast(tExt.value.toastFetchFail, "error");
      return;
    }
    rateInput.value = formatNumber(data.rate, 4);
    await fetchBcvRate();
    showToast(tExt.value.toastFetchSuccess, "success");
  } catch (e) {
    showToast(tExt.value.toastNetworkError, "error");
  } finally {
    isFetchingRate.value = false;
  }
};

const loadRateHistory = async () => {
  isLoadingRateHistory.value = true;
  try {
    const res = await systemApi.bcvHistory(60);
    if (res.ok) {
      const data = await res.json();
      rateHistory.value = Array.isArray(data.items) ? data.items : [];
    }
  } catch (e) {
    // 历史读失败不阻塞汇率设置
  } finally {
    isLoadingRateHistory.value = false;
  }
};

const runCleanup = async () => {
  showCleanupModal.value = false;
  try {
    const res = await systemApi.cleanup();
    if (res.ok) {
      const data = await res.json();
      showToast(data.message || tExt.value.toastCleanupSuccess, "success");
    } else showToast(tExt.value.toastCleanupFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); }
};

  return {
    fetchSettings,
    saveSettings,
    uploadLogo,
    executeRemoveLogo,
    saveRate,
    autoFetchRate,
    loadRateHistory,
    runCleanup,
  };
}
