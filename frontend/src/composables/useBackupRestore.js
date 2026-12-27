import { backupApi } from "../api/backup";
import { readApiError } from "../utils/api";
import { apiDownload } from "../utils/download";

/**
 * 设置页「备份与恢复」区块：备份列表/触发/下载、数据库上传恢复与恢复状态轮询。
 */
export function useBackupRestore({
  showToast,
  tExt,
  localize,
  backupList,
  isBackingUp,
  uploadFile,
  showUploadModal,
  isUploading,
  showRestoreModal,
  targetRestoreFile,
  restoreStage,
  isRestoring,
  autoStatus,
}) {
const fetchBackupStatus = async () => {
  try {
    const res = await backupApi.status();
    if (res.ok) autoStatus.value = await res.json();
  } catch (e) { console.error(e); }
};

const formatDateTime = (iso) => {
  if (!iso) return "-";
  return String(iso).replace("T", " ").slice(0, 16);
};

const fetchBackups = async () => {
  try {
    const res = await backupApi.list();
    if (res.ok) backupList.value = await res.json();
  } catch (e) { console.error(e); }
};

const triggerBackup = async () => {
  isBackingUp.value = true;
  try {
    const res = await backupApi.trigger();
    if (res.ok) {
      showToast(tExt.value.backupSuccess, "success");
      await Promise.all([fetchBackups(), fetchBackupStatus()]);
    } else {
      showToast(tExt.value.backupFailed, "error");
    }
  } catch (e) { showToast(tExt.value.networkError, "error"); } finally { isBackingUp.value = false; }
};

const downloadBackup = (filename) => {
  apiDownload(`/api/backup/download/${filename}`, filename);
};

const handleDbFileSelect = (e) => {
  const file = e.target.files[0];
  if (file) {
    uploadFile.value = file;
    showUploadModal.value = true;
  }
  e.target.value = ""; // 允许重复选择同一个文件
};

const pollRestore = async () => {
  try {
    const res = await backupApi.restoreStatus();
    if (!res.ok) {
      restoreStage.value = tExt.value.restoreWaiting;
      setTimeout(pollRestore, 3000);
      return;
    }
    const st = await res.json();
    if (st.running) {
      restoreStage.value = tExt.value.restoreRunning;
      setTimeout(pollRestore, 2000);
      return;
    }
    isRestoring.value = false;
    restoreStage.value = "";
    if (st.success && st.partial) {
      showToast(tExt.value.restorePartial, "error");
    } else if (st.success) {
      showToast(tExt.value.restoreDone, "success");
    } else {
      showToast(`${tExt.value.restoreFailed}: ${(st.message || "").split("\n").slice(-2).join(" ")}`, "error");
    }
    setTimeout(() => window.location.reload(), 1500);
  } catch (e) {
    setTimeout(pollRestore, 3000);
  }
};

const beginRestorePolling = () => {
  isUploading.value = false;
  isRestoring.value = true;
  restoreStage.value = tExt.value.restoreRunning;
  setTimeout(pollRestore, 1500);
};

const executeUploadRestore = async () => {
  if (!uploadFile.value) return;
  showUploadModal.value = false;
  isUploading.value = true;
  try {
    const res = await backupApi.uploadRestore(uploadFile.value);
    if (res.ok) {
      beginRestorePolling();
    } else {
      showToast(await readApiError(res), "error");
      isUploading.value = false;
      uploadFile.value = null;
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
    isUploading.value = false;
    uploadFile.value = null;
  }
};

const promptRestore = (filename) => {
  targetRestoreFile.value = filename;
  showRestoreModal.value = true;
};

const executeRestore = async () => {
  showRestoreModal.value = false;
  try {
    const res = await backupApi.restore(targetRestoreFile.value);
    if (res.ok) {
      beginRestorePolling();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) { showToast(localize("Error de red"), "error"); }
};

  return {
    fetchBackupStatus,
    formatDateTime,
    fetchBackups,
    triggerBackup,
    downloadBackup,
    handleDbFileSelect,
    executeUploadRestore,
    promptRestore,
    executeRestore,
  };
}
