import { computed, reactive, ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "./useI18n";
import { money } from "../components/accounting/contabilidadConfig";

/** 会计页 IVA 代扣台账：筛选、加载、手工登记与文件导入。 */
export function useAccountingWithholdings({
  selectedPeriod,
  profile,
  actionLoading,
  showToast,
  requestJson,
}) {
  const withholdings = ref([]);
  const withholdingTotalsData = ref(null);
  const withholdingLoading = ref(false);
  const withholdingFilter = ref("ALL");
  const withholdingDialogVisible = ref(false);
  const withholdingImportVisible = ref(false);
  const withholdingImportKey = ref(0);
  const withholdingFile = ref(null);
  const withholdingImportDirection = ref("ALL");
  const withholdingImportErrors = ref([]);

  const withholdingForm = reactive({
    direction: "PURCHASES",
    status: "RECEIVED",
    agent_rif: "",
    agent_name: "",
    subject_rif: "",
    subject_name: "",
    certificate_no: "",
    certificate_date: "",
    base_bs: 0,
    iva_bs: 0,
    retencion_pct: 75,
    retencion_bs: "",
    period_start: "",
    period_end: "",
  });

  const withholdingFilterItems = computed(() => [
    { value: "ALL", label: localize("Todas"), testId: "withholdings-filter-all" },
    { value: "PURCHASES", label: localize("Compras"), testId: "withholdings-filter-purchases" },
    { value: "SALES", label: localize("Ventas"), testId: "withholdings-filter-sales" },
  ]);

  const withholdingDirectionOptions = computed(() => [
    { value: "PURCHASES", label: localize("Compra") },
    { value: "SALES", label: localize("Venta") },
  ]);

  const withholdingStatusOptions = computed(() => [
    { value: "PENDING", label: localize("Pendiente") },
    { value: "RECEIVED", label: localize("Recibido") },
    { value: "ISSUED", label: localize("Emitido") },
    { value: "VOID", label: localize("Anulado") },
  ]);

  const withholdingImportDirectionOptions = computed(() => [
    { value: "ALL", label: localize("Según el archivo") },
    ...withholdingDirectionOptions.value,
  ]);

  const withholdingTotals = computed(() => {
    if (withholdingTotalsData.value) return withholdingTotalsData.value;
    const active = withholdings.value.filter((row) => row.status !== "VOID");
    const purchases = active
      .filter((row) => row.direction === "PURCHASES")
      .reduce((sum, row) => sum + Number(row.retencion_bs || 0), 0);
    const sales = active
      .filter((row) => row.direction === "SALES")
      .reduce((sum, row) => sum + Number(row.retencion_bs || 0), 0);
    return { purchases, sales, net: purchases - sales };
  });

  const withholdingAutoAmount = computed(() => {
    const iva = Number(withholdingForm.iva_bs || 0);
    const pct = Number(withholdingForm.retencion_pct || 0);
    if (!iva || !pct) return localize("Calculado automáticamente");
    return money((iva * pct) / 100, false);
  });

  async function loadWithholdings() {
    const period = selectedPeriod.value;
    if (!period) {
      withholdings.value = [];
      withholdingTotalsData.value = null;
      return;
    }
    withholdingLoading.value = true;
    try {
      const direction = withholdingFilter.value === "ALL" ? "" : `&direction=${withholdingFilter.value}`;
      const data = await requestJson(
        `/api/accounting/withholdings?period_start=${period.period_start}&period_end=${period.period_end}${direction}&limit=200`,
      );
      withholdings.value = data.items || [];
      withholdingTotalsData.value = data.totals || null;
    } catch (_) {
      withholdings.value = [];
      withholdingTotalsData.value = null;
    } finally {
      withholdingLoading.value = false;
    }
  }

  function selectWithholdingFilter(value) {
    withholdingFilter.value = value;
    loadWithholdings();
  }

  function optionalNumber(value) {
    if (value === "" || value === null || value === undefined) return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function resetWithholdingForm() {
    const period = selectedPeriod.value;
    withholdingForm.direction = "PURCHASES";
    withholdingForm.status = "RECEIVED";
    withholdingForm.agent_rif = profile.value?.rif || "";
    withholdingForm.agent_name = profile.value?.legal_name || "";
    withholdingForm.subject_rif = "";
    withholdingForm.subject_name = "";
    withholdingForm.certificate_no = "";
    withholdingForm.certificate_date = period?.period_end || new Date().toISOString().slice(0, 10);
    withholdingForm.base_bs = 0;
    withholdingForm.iva_bs = 0;
    withholdingForm.retencion_pct = 75;
    withholdingForm.retencion_bs = "";
    withholdingForm.period_start = period?.period_start || "";
    withholdingForm.period_end = period?.period_end || "";
  }

  function openWithholdingForm() {
    resetWithholdingForm();
    withholdingDialogVisible.value = true;
  }

  async function saveWithholding() {
    if (!withholdingForm.certificate_no.trim()) {
      showToast(localize("Indique el número del comprobante"), "error");
      return;
    }
    if (!withholdingForm.subject_rif.trim()) {
      showToast(localize("Indique el RIF del sujeto"), "error");
      return;
    }
    if (!withholdingForm.period_start || !withholdingForm.period_end) {
      showToast(localize("Indique el período"), "error");
      return;
    }
    actionLoading.value = "withholding-save";
    try {
      const data = await requestJson("/api/accounting/withholdings", {
        method: "POST",
        body: JSON.stringify({
          direction: withholdingForm.direction,
          status: withholdingForm.status,
          agent_rif: withholdingForm.agent_rif.trim(),
          agent_name: withholdingForm.agent_name.trim() || null,
          subject_rif: withholdingForm.subject_rif.trim(),
          subject_name: withholdingForm.subject_name.trim() || null,
          certificate_no: withholdingForm.certificate_no.trim(),
          certificate_date: withholdingForm.certificate_date || null,
          base_bs: Number(withholdingForm.base_bs || 0),
          iva_bs: Number(withholdingForm.iva_bs || 0),
          retencion_pct: Number(withholdingForm.retencion_pct || 0),
          retencion_bs: optionalNumber(withholdingForm.retencion_bs),
          period_start: withholdingForm.period_start,
          period_end: withholdingForm.period_end,
        }),
      });
      withholdingDialogVisible.value = false;
      showToast(data.created ? localize("Retención registrada") : localize("La retención ya existía"));
      await loadWithholdings();
    } catch (err) {
      showToast(err.message || localize("No se pudo registrar la retención"), "error");
    } finally {
      actionLoading.value = "";
    }
  }

  function openWithholdingImport() {
    withholdingImportErrors.value = [];
    withholdingFile.value = null;
    withholdingImportKey.value += 1;
    withholdingImportDirection.value = "ALL";
    withholdingImportVisible.value = true;
  }

  function onWithholdingFile(event) {
    withholdingFile.value = event.target.files?.[0] || null;
  }

  async function importWithholdingsFile() {
    if (!withholdingFile.value) return;
    actionLoading.value = "withholding-import";
    withholdingImportErrors.value = [];
    try {
      const form = new FormData();
      form.append("file", withholdingFile.value);
      if (withholdingImportDirection.value !== "ALL") {
        form.append("direction", withholdingImportDirection.value);
      }
      const response = await apiFetch("/api/accounting/withholdings/import", {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        throw new Error(await readApiError(response));
      }
      const data = await response.json();
      if (data.status === "error") {
        withholdingImportErrors.value = data.errors || [];
        showToast(localize("No se pudo importar las retenciones"), "error");
        return;
      }
      withholdingImportVisible.value = false;
      showToast(
        localize("Retenciones importadas")
          .replace("{created}", String(data.created || 0))
          .replace("{skipped}", String(data.skipped || 0)),
      );
      await loadWithholdings();
    } catch (err) {
      showToast(err.message || localize("No se pudo importar las retenciones"), "error");
    } finally {
      actionLoading.value = "";
    }
  }

  return {
    withholdings,
    withholdingLoading,
    withholdingFilter,
    withholdingFilterItems,
    withholdingDialogVisible,
    withholdingImportVisible,
    withholdingImportKey,
    withholdingFile,
    withholdingImportDirection,
    withholdingImportErrors,
    withholdingImportDirectionOptions,
    withholdingDirectionOptions,
    withholdingStatusOptions,
    withholdingForm,
    withholdingTotals,
    withholdingAutoAmount,
    loadWithholdings,
    selectWithholdingFilter,
    openWithholdingForm,
    saveWithholding,
    openWithholdingImport,
    onWithholdingFile,
    importWithholdingsFile,
  };
}
