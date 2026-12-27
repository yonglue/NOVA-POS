import { ref } from "vue";
import { apiUrl, getToken, formatApiError } from "../utils/api";
import { apiDownload } from "../utils/download";

/**
 * 设置页「导出 / 导入」CSV 区块：文件选择、预检与导入进度、报告和模板下载。
 */
export function useBackupCsvImport({ showToast, tExt }) {
const selectedFile = ref(null);
const fileInputRef = ref(null);
const handleFileSelect = (e) => { if (e.target.files[0]) selectedFile.value = e.target.files[0]; };

const isImporting = ref(false);
const importProgress = ref(0);
const showImportReport = ref(false);
const importStats = ref({ imported: 0, skipped: 0 });
const importErrorDetails = ref([]);
const syncStock = ref(false);
const previewResult = ref(null);

const uploadCsv = (preview = false) => {
  if (!selectedFile.value) return;
  isImporting.value = true; importProgress.value = 0;
  if (!preview) previewResult.value = null;
  const formData = new FormData(); formData.append("file", selectedFile.value);
  const xhr = new XMLHttpRequest();
  const params = new URLSearchParams();
  if (syncStock.value) params.append("update_stock", "true");
  if (preview) params.append("dry_run", "true");
  const qs = params.toString();
  xhr.open("POST", apiUrl(`/api/import/parts${qs ? "?" + qs : ""}`), true);
  const token = getToken();
  if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) importProgress.value = Math.round((e.loaded / e.total) * 100); };
  xhr.onload = () => {
    isImporting.value = false;
    if (xhr.status >= 200 && xhr.status < 300) {
      const data = JSON.parse(xhr.responseText);
      if (data.dry_run) {
        previewResult.value = data;
        return;
      }
      importStats.value = { imported: data.imported_count, skipped: data.skipped_count };
      importErrorDetails.value = data.errors || [];
      showImportReport.value = true;
      if (data.imported_count > 0) { selectedFile.value = null; if (fileInputRef.value) fileInputRef.value.value = ""; }
    } else {
      try {
        const payload = JSON.parse(xhr.responseText);
        showToast(`${tExt.value.importFailed}: ${formatApiError(payload, xhr.status)}`, "error");
      }
      catch (e) { showToast(tExt.value.importUnknownError, "error"); }
    }
  };
  xhr.onerror = () => { isImporting.value = false; showToast(tExt.value.networkConnError, "error"); };
  xhr.send(formData);
};

const closeImportReport = () => { showImportReport.value = false; };
const downloadTemplate = () => {
  apiDownload("/api/export/template/parts", "TOS_Parts_Template.csv");
};

  return {
    selectedFile,
    fileInputRef,
    handleFileSelect,
    isImporting,
    importProgress,
    showImportReport,
    importStats,
    importErrorDetails,
    syncStock,
    previewResult,
    uploadCsv,
    closeImportReport,
    downloadTemplate,
  };
}
