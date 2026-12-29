import { computed, reactive, ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { apiDownload } from "../utils/download";
import { localize } from "./useI18n";

/** 会计页税籍、锁账、重发、导出与 Z 报表登记/导入动作。 */
export function useAccountingActions({
  selectedPeriod,
  profile,
  selectedStoreId,
  terminals,
  run,
  activeBook,
  actionLoading,
  canManage,
  requiresZException,
  showToast,
  requestJson,
  applyDetail,
  loadPeriods,
  loadPeriodData,
}) {
  const profileDialogVisible = ref(false);
  const lockDialogVisible = ref(false);
  const reissueDialogVisible = ref(false);
  const exportDialogVisible = ref(false);
  const zDialogVisible = ref(false);
  const zImportDialogVisible = ref(false);
  const zImportErrors = ref([]);
  const zFile = ref(null);
  const zImportTerminalId = ref(null);
  const reissueReason = ref("");
  const templateVersion = "PROVISIONAL-2026-12-08";

  const profileForm = reactive({
    legal_name: "",
    rif: "",
    taxpayer_type: "UNKNOWN",
    period_frequency: "",
    tax_start_date: "",
    spe_valid_until: "",
    default_aliquot: 16,
    status: "ACTIVE",
  });

  const lockForm = reactive({
    allow_z_exception: false,
    z_exception_reason: "",
  });

  const zForm = reactive({
    terminal_id: null,
    z_no: "",
    date: "",
    time: "23:59",
    invoice_from: "",
    invoice_to: "",
    invoice_count: 0,
    base_bs: 0,
    exempt_bs: 0,
    tax_bs: 0,
    igtf_bs: 0,
    total_bs: 0,
    status: "CLOSED",
  });

  const taxpayerOptions = computed(() => [
    { value: "UNKNOWN", label: localize("No definido") },
    { value: "ORDINARY", label: localize("Ordinario") },
    { value: "SPE", label: localize("Especial (SPE)") },
    { value: "STATE", label: localize("Ente público") },
    { value: "PRECIOUS_METALS", label: localize("Metales preciosos") },
  ]);

  const frequencyOptions = computed(() => [
    { value: "MONTHLY", label: localize("Mensual") },
    { value: "BIWEEKLY", label: localize("Quincenal") },
  ]);

  const zStatusOptions = computed(() => [
    { value: "CLOSED", label: "CERRADO" },
    { value: "ISSUED", label: "EMITIDO" },
    { value: "RECONCILED", label: "CONCILIADO" },
  ]);

  const exportFormats = computed(() => [
    { value: "pdf", label: localize("Exportar PDF") },
    { value: "txt", label: localize("Exportar TXT") },
    { value: "xml", label: localize("Exportar XML") },
  ]);

  const terminalOptions = computed(() =>
    terminals.value.map((terminal) => ({
      value: terminal.id,
      label: `${terminal.code} · ${terminal.name}`,
    })),
  );

  const canConfirmLock = computed(
    () =>
      !requiresZException.value ||
      (lockForm.allow_z_exception && lockForm.z_exception_reason.trim().length > 0),
  );

  function openProfile() {
    profileForm.legal_name = profile.value?.legal_name || "";
    profileForm.rif = profile.value?.rif || "";
    profileForm.taxpayer_type = profile.value?.taxpayer_type || "UNKNOWN";
    profileForm.period_frequency = profile.value?.period_frequency || "";
    profileForm.tax_start_date = profile.value?.tax_start_date || "";
    profileForm.spe_valid_until = profile.value?.spe_valid_until || "";
    profileForm.default_aliquot = profile.value?.default_aliquot ?? 16;
    profileForm.status = profile.value?.status || "ACTIVE";
    profileDialogVisible.value = true;
  }

  async function saveProfile() {
    if (!canManage.value) return;
    actionLoading.value = "profile";
    try {
      const payload = {
        legal_name: profileForm.legal_name.trim(),
        rif: profileForm.rif.trim(),
        taxpayer_type: profileForm.taxpayer_type,
        period_frequency: profileForm.taxpayer_type === "SPE"
          ? "BIWEEKLY"
          : profileForm.period_frequency || null,
        tax_start_date: profileForm.tax_start_date || null,
        spe_valid_until: profileForm.spe_valid_until || null,
        default_aliquot: Number(profileForm.default_aliquot || 16),
        status: profileForm.status,
      };
      const query = selectedStoreId?.value ? `?store_id=${encodeURIComponent(selectedStoreId.value)}` : "";
      const data = await requestJson(`/api/accounting/tax-profile${query}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      profile.value = data.profile;
      profileDialogVisible.value = false;
      showToast(localize("Identidad fiscal guardada"));
      await loadPeriods();
      await loadPeriodData();
    } catch (err) {
      showToast(err.message || localize("No se pudo guardar"), "error");
    } finally {
      actionLoading.value = "";
    }
  }

  function openLock() {
    lockForm.allow_z_exception = false;
    lockForm.z_exception_reason = "";
    lockDialogVisible.value = true;
  }

  async function confirmLock() {
    if (!run.value || !canConfirmLock.value) return;
    actionLoading.value = "lock";
    try {
      const data = await requestJson(`/api/accounting/tax-books/${run.value.id}/lock`, {
        method: "POST",
        body: JSON.stringify({
          allow_z_exception: lockForm.allow_z_exception,
          z_exception_reason: lockForm.z_exception_reason.trim() || null,
        }),
      });
      applyDetail(data);
      lockDialogVisible.value = false;
      showToast(localize("Libro bloqueado"));
    } catch (err) {
      showToast(err.message || localize("No se pudo bloquear"), "error");
      if (run.value) {
        try {
          const detail = await requestJson(`/api/accounting/tax-books/${run.value.id}`);
          applyDetail(detail);
        } catch (_) {}
      }
    } finally {
      actionLoading.value = "";
    }
  }

  function openReissue() {
    reissueReason.value = "";
    reissueDialogVisible.value = true;
  }

  async function confirmReissue() {
    if (!run.value || !reissueReason.value.trim()) return;
    actionLoading.value = "reissue";
    try {
      const data = await requestJson(`/api/accounting/tax-books/${run.value.id}/reissue`, {
        method: "POST",
        body: JSON.stringify({ reason: reissueReason.value.trim() }),
      });
      applyDetail(data);
      reissueDialogVisible.value = false;
      showToast(localize("Libro reemitido"));
    } catch (err) {
      showToast(err.message || localize("No se pudo reemitir"), "error");
    } finally {
      actionLoading.value = "";
    }
  }

  async function downloadExport(format) {
    if (!run.value) return;
    actionLoading.value = `export-${format}`;
    try {
      const ok = await apiDownload(
        `/api/accounting/tax-books/${run.value.id}/export?format=${format}`,
        `Libro_${run.value.book}_${format}.${format}`,
      );
      if (ok) {
        exportDialogVisible.value = false;
        showToast(localize("Exportación generada"));
      }
    } finally {
      actionLoading.value = "";
    }
  }

  function resetZForm() {
    const period = selectedPeriod.value;
    zForm.terminal_id = terminals.value.find((t) => t.is_default)?.id || terminals.value[0]?.id || null;
    zForm.z_no = "";
    zForm.date = period?.period_end || new Date().toISOString().slice(0, 10);
    zForm.time = "23:59";
    zForm.invoice_from = "";
    zForm.invoice_to = "";
    zForm.invoice_count = 0;
    zForm.base_bs = 0;
    zForm.exempt_bs = 0;
    zForm.tax_bs = 0;
    zForm.igtf_bs = 0;
    zForm.total_bs = 0;
    zForm.status = "CLOSED";
  }

  function openZForm() {
    resetZForm();
    zDialogVisible.value = true;
  }

  async function saveZ() {
    if (!zForm.z_no.trim()) {
      showToast(localize("Indique el número Z"), "error");
      return;
    }
    if (!zForm.date) {
      showToast(localize("Indique la fecha"), "error");
      return;
    }
    actionLoading.value = "z-save";
    try {
      const data = await requestJson("/api/accounting/z-reports", {
        method: "POST",
        body: JSON.stringify({
          terminal_id: zForm.terminal_id || null,
          z_no: zForm.z_no.trim(),
          business_date: `${zForm.date}T${zForm.time || "23:59"}:00`,
          invoice_from: zForm.invoice_from.trim() || null,
          invoice_to: zForm.invoice_to.trim() || null,
          invoice_count: Number(zForm.invoice_count || 0),
          base_bs: Number(zForm.base_bs || 0),
          exempt_bs: Number(zForm.exempt_bs || 0),
          tax_bs: Number(zForm.tax_bs || 0),
          igtf_bs: Number(zForm.igtf_bs || 0),
          total_bs: Number(zForm.total_bs || 0),
          status: zForm.status,
        }),
      });
      zDialogVisible.value = false;
      showToast(data.created ? localize("Z registrado") : localize("Z ya existía"));
      await loadPeriodData();
    } catch (err) {
      showToast(err.message || localize("No se pudo registrar el Z"), "error");
    } finally {
      actionLoading.value = "";
    }
  }

  function openZImport() {
    zImportErrors.value = [];
    zFile.value = null;
    zImportTerminalId.value = terminals.value.find((t) => t.is_default)?.id || null;
    zImportDialogVisible.value = true;
  }

  function onZFile(event) {
    zFile.value = event.target.files?.[0] || null;
  }

  async function importZ() {
    if (!zFile.value) return;
    actionLoading.value = "z-import";
    zImportErrors.value = [];
    try {
      const form = new FormData();
      form.append("file", zFile.value);
      if (zImportTerminalId.value) {
        form.append("terminal_id", String(zImportTerminalId.value));
      }
      const response = await apiFetch("/api/accounting/z-reports/import", {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        throw new Error(await readApiError(response));
      }
      const data = await response.json();
      if (data.status === "error") {
        zImportErrors.value = data.errors || [];
        showToast(localize("No se pudo importar el Z"), "error");
        return;
      }
      zImportDialogVisible.value = false;
      showToast(localize("Z importado"));
      await loadPeriodData();
    } catch (err) {
      showToast(err.message || localize("No se pudo importar el Z"), "error");
    } finally {
      actionLoading.value = "";
    }
  }

  return {
    profileDialogVisible,
    lockDialogVisible,
    reissueDialogVisible,
    exportDialogVisible,
    zDialogVisible,
    zImportDialogVisible,
    zImportErrors,
    zFile,
    zImportTerminalId,
    reissueReason,
    profileForm,
    lockForm,
    zForm,
    templateVersion,
    taxpayerOptions,
    frequencyOptions,
    zStatusOptions,
    exportFormats,
    terminalOptions,
    canConfirmLock,
    openProfile,
    saveProfile,
    openLock,
    confirmLock,
    openReissue,
    confirmReissue,
    downloadExport,
    openZForm,
    saveZ,
    openZImport,
    onZFile,
    importZ,
  };
}
