import { computed } from "vue";
import { apiUrl } from "../utils/api";
import { apiDownload } from "../utils/download";
import { systemApi } from "../api/system";
import { localize, localizeTemplate } from "./useI18n";

/**
 * 设置页「版本与更新」区块：系统版本 / 局域网访问信息、检查更新、
 * 自动更新下载安装与诊断包导出。
 */
export function useSystemUpdates({
  autoUpdateErrorCode,
  autoUpdateLoading,
  autoUpdatePgSaved,
  autoUpdateStatus,
  autoUpdateSupported,
  canDb,
  fetchAutoUpdateStatus,
  isDownloadingDiagnostics,
  isInstallingUpdate,
  lanInfo,
  runUpdateCheck,
  showToast,
  showUpdateInstallModal,
  startAutoUpdateDownload,
  startAutoUpdateInstall,
  sysVersion,
  updatePgPassword,
  updateResult,
}) {
// Sistema
const fetchSystemVersion = async () => {
  try {
    const res = await systemApi.version();
    if (res.ok) sysVersion.value = await res.json();
  } catch (e) {}
};

const fetchLanInfo = async () => {
  try {
    const res = await systemApi.lanInfo();
    if (res.ok) lanInfo.value = await res.json();
  } catch (e) {}
};

const downloadClientShortcut = () => {
  apiDownload("/api/system/client-shortcut", "NOVA-POS-acceso-directo.bat");
};

const updateResultLabel = computed(() => {
  const r = updateResult.value;
  if (!r) return "";
  if (r.enabled === false) return localize("La verificación de actualizaciones está desactivada");
  if (r.error) return localize("No se pudo verificar la actualización");
  if (r.has_update) {
    return localizeTemplate("Nueva versión disponible: v{version}", {
      version: r.latest_version || "",
    });
  }
  return localizeTemplate("Ya está en la última versión (v{version})", {
    version: r.latest_version || r.current_version || "",
  });
});

const checkUpdates = async () => {
  const data = await runUpdateCheck({ force: true });
  if (!data || data.error) {
    showToast(localize("No se pudo verificar la actualización"), "error");
  } else if (data.enabled === false) {
    showToast(localize("La verificación de actualizaciones está desactivada"), "error");
  } else if (data.has_update) {
    showToast(
      localizeTemplate("Nueva versión disponible: v{version}", {
        version: data.latest_version || "",
      }),
      "success",
    );
    if (canDb && data.installer_available) fetchAutoUpdateStatus();
  } else {
    showToast(localize("Ya está en la última versión"), "success");
  }
};

const AUTO_UPDATE_ERROR_KEYS = {
  auto_update_unsupported: "Esta función solo está disponible en la versión instalada de Windows",
  update_check_unavailable: "No se pudo verificar la actualización",
  no_update_available: "No hay actualización disponible",
  installer_unavailable: "El instalador de esta versión no está disponible; descárguelo desde la página de descarga",
  checksums_unavailable: "El instalador de esta versión no está disponible; descárguelo desde la página de descarga",
  checksum_failed: "No se pudo obtener la suma de verificación SHA256",
  checksum_missing: "No se pudo obtener la suma de verificación SHA256",
  checksum_mismatch: "El archivo descargado no coincide con la suma SHA256",
  download_failed: "No se pudo descargar la actualización",
  busy: "Ya hay una descarga o instalación en curso",
  not_ready: "No se pudo instalar la actualización",
  pg_password_missing: "Falta la contraseña de PostgreSQL para actualizar",
  pg_password_invalid: "Falta la contraseña de PostgreSQL para actualizar",
  print_role_unknown: "No se pudo determinar la configuración de impresión de esta PC",
  print_host_invalid: "No se pudo determinar la configuración de impresión de esta PC",
  installer_missing: "El instalador no está en esta PC; descárguelo de nuevo",
  schedule_failed: "No se pudo instalar la actualización",
  schedule_run_failed: "No se pudo instalar la actualización",
  command_too_long: "No se pudo instalar la actualización",
  forbidden: "No tiene permiso para esta acción",
  unavailable: "No se pudo instalar la actualización",
};

const showAutoUpdate = computed(() =>
  Boolean(
    canDb &&
      updateResult.value?.has_update &&
      updateResult.value?.installer_available &&
      autoUpdateSupported.value,
  ),
);

const autoUpdateErrorLabel = computed(() => {
  const code = autoUpdateErrorCode.value || autoUpdateStatus.value?.error || "";
  if (!code) return "";
  const key = AUTO_UPDATE_ERROR_KEYS[code];
  return key ? localize(key) : localize("No se pudo instalar la actualización");
});

const downloadUpdate = async () => {
  const data = await startAutoUpdateDownload();
  if (!data) {
    showToast(autoUpdateErrorLabel.value || localize("No se pudo descargar la actualización"), "error");
  }
};

const askInstallUpdate = () => {
  if (autoUpdateLoading.value) return;
  if (!autoUpdatePgSaved.value && !updatePgPassword.value.trim()) {
    showToast(localize("Falta la contraseña de PostgreSQL para actualizar"), "error");
    return;
  }
  showUpdateInstallModal.value = true;
};

const waitForUpdateRestart = async (oldVersion) => {
  isInstallingUpdate.value = true;
  const startedAt = Date.now();
  let serviceDown = false;
  while (Date.now() - startedAt < 8 * 60 * 1000) {
    await new Promise((resolve) => setTimeout(resolve, 3000));
    try {
      const res = await fetch(apiUrl("/api/health"), { cache: "no-store" });
      if (!res.ok) throw new Error("down");
      const data = await res.json();
      const newVersion = data?.version || "";
      if (serviceDown || (newVersion && newVersion !== oldVersion)) {
        window.location.reload();
        return;
      }
    } catch (e) {
      serviceDown = true;
    }
  }
  isInstallingUpdate.value = false;
  showToast(localize("La actualización está tardando más de lo esperado. Recargue la página en unos minutos."), "error");
};

const executeInstallUpdate = async () => {
  showUpdateInstallModal.value = false;
  const oldVersion = sysVersion.value?.version || "";
  const data = await startAutoUpdateInstall({ postgresPassword: updatePgPassword.value.trim() });
  if (!data) {
    showToast(autoUpdateErrorLabel.value || localize("No se pudo instalar la actualización"), "error");
    return;
  }
  updatePgPassword.value = "";
  waitForUpdateRestart(oldVersion);
};

const downloadDiagnostics = async () => {
  if (isDownloadingDiagnostics.value) return;
  isDownloadingDiagnostics.value = true;
  try {
    const ok = await apiDownload("/api/system/diagnostics", "NOVA-diagnostics.zip");
    if (ok) showToast(localize("Paquete de diagnóstico descargado"), "success");
  } finally {
    isDownloadingDiagnostics.value = false;
  }
};

  return {
    fetchSystemVersion,
    fetchLanInfo,
    downloadClientShortcut,
    updateResultLabel,
    checkUpdates,
    AUTO_UPDATE_ERROR_KEYS,
    showAutoUpdate,
    autoUpdateErrorLabel,
    downloadUpdate,
    askInstallUpdate,
    waitForUpdateRestart,
    executeInstallUpdate,
    downloadDiagnostics,
  };
}
