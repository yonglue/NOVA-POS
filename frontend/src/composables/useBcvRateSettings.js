import { ref, computed, watch } from "vue";
import { formatNumber } from "../utils/money";
import { veDateKey } from "../utils/veDate";

/** 设置页 BCV 汇率展示、来源说明与历史列表状态。 */
export function useBcvRateSettings({ bcvRate, bcvRateMeta, localize }) {
  const rateInput = ref(0);
  const isFetchingRate = ref(false);
  const rateColumns = computed(() => [
    { key: "date", label: localize("Fecha"), headerClass: "px-2", cellClass: "px-2" },
    { key: "rate", label: localize("Tasa"), align: "right", headerClass: "px-2", cellClass: "px-2" },
    { key: "source", label: localize("Origen"), headerClass: "px-2", cellClass: "px-2" },
    { key: "operator", label: localize("Registrado por"), headerClass: "px-2", cellClass: "px-2" },
  ]);
  const rateHistory = ref([]);
  const isLoadingRateHistory = ref(false);
  const formattedRate = computed(() => formatNumber(Number(bcvRate.value) || 0, 4));
  const rateMeta = computed(() => bcvRateMeta.value || {
    source: "",
    stale: true,
    locked: false,
    lock_date: null,
    reference_rate: null,
    reference_at: null,
  });
  const showBillingRate = computed(
    () =>
      Number(bcvRate.value) > 0 &&
      !rateMeta.value.stale &&
      rateMeta.value.locked &&
      (rateMeta.value.lock_date
        ? rateMeta.value.lock_date === veDateKey()
        : rateMeta.value.source === "manual_override"),
  );
  const referenceRateLabel = computed(() => {
    const rate = Number(rateMeta.value.reference_rate) || 0;
    if (rate <= 0 || !rateMeta.value.reference_at) return "";
    if (showBillingRate.value && Math.abs(rate - (Number(bcvRate.value) || 0)) <= 1e-9) return "";
    const at = rateMeta.value.reference_at;
    const when = at ? new Date(at).toLocaleString("es-VE", { dateStyle: "short", timeStyle: "short" }) : "";
    return `${localize("Última consulta BCV")}: ${formatNumber(rate, 4)}${when ? " · " + when : ""}`;
  });
  const rateUpdatedLabel = computed(() => {
    const raw = rateMeta.value.updated_at;
    if (!raw) return localize("Sin datos");
    const d = new Date(raw);
    if (Number.isNaN(d.getTime())) return localize("Sin datos");
    return d.toLocaleString("es-VE", { dateStyle: "short", timeStyle: "short" });
  });
  const rateSourceLabel = computed(() => {
    const source = String(rateMeta.value.source || "");
    if (source === "manual_override" || source === "manual") return localize("Manual");
    if (source === "official" || source === "auto" || source.startsWith("cache:official")) {
      return localize("Oficial (BCV)");
    }
    if (source === "fallback" || source.startsWith("cache:")) return localize("Respaldo");
    return localize("Sin datos");
  });

  watch(bcvRate, (newVal) => { rateInput.value = newVal || 0; }, { immediate: true });

  return {
    rateInput,
    isFetchingRate,
    rateColumns,
    rateHistory,
    isLoadingRateHistory,
    formattedRate,
    rateMeta,
    showBillingRate,
    referenceRateLabel,
    rateUpdatedLabel,
    rateSourceLabel,
  };
}
