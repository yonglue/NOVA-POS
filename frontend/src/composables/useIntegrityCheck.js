import { ref, computed } from "vue";
import { systemApi } from "../api/system";
import { readApiError } from "../utils/api";
import { apiDownload } from "../utils/download";
import { localize, localizeTemplate } from "./useI18n";
import { formatNumber } from "../utils/money";

/**
 * 设置页「数据完整性检查」区块：运行检查、分页加载明细、导出 CSV。
 */
export function useIntegrityCheck({
  canIntegrityCheck,
  currentLang,
  showToast,
}) {
const integrityResult = ref(null);
const integrityExpanded = ref(true);
const isCheckingIntegrity = ref(false);
const integrityExtraData = ref({});
const integrityLoadingMore = ref({});
const integrityExporting = ref("");

const exportIntegrityCheck = async (category = "all") => {
  if (!canIntegrityCheck || integrityExporting.value) return;
  integrityExporting.value = category;
  try {
    const lang = String(currentLang.value || "es").toLowerCase().slice(0, 2);
    const query = new URLSearchParams({ category, lang });
    const fallback = `TOS_IntegrityCheck_${category === "all" ? "ALL" : category}_${lang.toUpperCase()}.csv`;
    const ok = await apiDownload(`/api/export/integrity-check?${query.toString()}`, fallback);
    if (!ok) showToast(localize("No se pudo exportar"), "error");
  } finally {
    integrityExporting.value = "";
  }
};

const runIntegrityCheck = async () => {
  if (!canIntegrityCheck || isCheckingIntegrity.value) return;
  isCheckingIntegrity.value = true;
  try {
    const res = await systemApi.integrityCheck(20);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    integrityExtraData.value = {};
    integrityLoadingMore.value = {};
    integrityResult.value = await res.json();
    integrityExpanded.value = true;
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isCheckingIntegrity.value = false;
  }
};

const integrityCards = computed(() => {
  const checks = integrityResult.value?.checks || {};
  const defs = [
    { key: "client_debt", label: "Cuentas por cobrar" },
    { key: "supplier_debt", label: "Cuentas por pagar" },
    { key: "inventory", label: "Inventario" },
    { key: "order_total", label: "Total de órdenes" },
    { key: "order_paid", label: "Pagado en órdenes" },
  ];
  return defs.map(({ key, label }) => {
    const check = checks[key] || {};
    const drift = Number(check.ledger_drift_count || 0);
    const negative = Number(check.negative_stock_count || 0);
    const extra = key === "inventory" && (drift > 0 || negative > 0)
      ? localizeTemplate("{d} de flujo · {n} en negativo", { d: drift, n: negative })
      : "";
    return {
      key,
      label: localize(label),
      anomaly_count: Number(check.anomaly_count || 0),
      checkedLabel: localizeTemplate("Revisados: {n}", { n: Number(check.checked_count || 0) }),
      extraLabel: extra,
    };
  });
});

const integrityAnomalyLabel = (count) =>
  localizeTemplate("{n} anomalía(s)", { n: count });

const integrityDetailGroups = computed(() => {
  const checks = integrityResult.value?.checks;
  if (!checks) return [];
  const money = (value) => `$${formatNumber(Number(value) || 0, 2)}`;
  const qtyText = (value) => formatNumber(Number(value) || 0, 4);
  const groups = [];
  const addGroup = (key, category, title, items, total, mapRow, tone = "danger") => {
    if (!items?.length) return;
    const extraState = integrityExtraData.value[key];
    const extraItems = extraState?.items || [];
    const combined = [...items, ...extraItems];
    const totalCount = Math.max(Number(extraState?.total ?? total ?? combined.length), combined.length);
    groups.push({
      key,
      category,
      title: localize(title),
      count: totalCount,
      tone,
      displayed: combined.length,
      total: totalCount,
      hasMore: combined.length < totalCount,
      loading: Boolean(integrityLoadingMore.value[key]),
      rows: combined.map((row, index) => ({ key: `${key}-${index}`, ...mapRow(row) })),
    });
  };

  addGroup(
    "client_debt",
    "client_debt",
    "Diferencias en cuentas por cobrar",
    checks.client_debt?.items,
    checks.client_debt?.anomaly_count,
    (row) => ({
      primary: row.client_name,
      meta: `${localize("Registrado")} ${money(row.stored_debt_usd)} · ${localize("Calculado")} ${money(row.open_orders_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  addGroup(
    "supplier_debt",
    "supplier_debt",
    "Diferencias en cuentas por pagar",
    checks.supplier_debt?.items,
    checks.supplier_debt?.anomaly_count,
    (row) => ({
      primary: row.supplier_name,
      meta: `${localize("Registrado")} ${money(row.stored_debt_usd)} · ${localize("Calculado")} ${money(row.open_payables_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  addGroup(
    "inventory_drift",
    "inventory_drift",
    "Diferencias de inventario",
    checks.inventory?.items,
    checks.inventory?.ledger_drift_count,
    (row) => ({
      primary: `${row.code} · ${row.name}`,
      meta: `${localize("Registrado")} ${qtyText(row.stored_stock)} · ${localize("Flujo")} ${qtyText(row.ledger_stock)}`,
      value: qtyText(row.difference),
    }),
  );
  addGroup(
    "inventory_negative",
    "inventory_negative",
    "Productos con stock negativo",
    checks.inventory?.negative_stock_items,
    checks.inventory?.negative_stock_count,
    (row) => ({
      primary: `${row.code} · ${row.name}`,
      meta: row.brand || "",
      value: qtyText(row.stock),
    }),
    "warning",
  );
  addGroup(
    "order_total",
    "order_total",
    "Diferencias en el total de órdenes",
    checks.order_total?.items,
    checks.order_total?.anomaly_count,
    (row) => ({
      primary: row.order_no,
      meta: `${localize("Registrado")} ${money(row.stored_total_usd)} · ${localize("Calculado")} ${money(row.derived_total_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  addGroup(
    "order_paid",
    "order_paid",
    "Diferencias en pagos de órdenes",
    checks.order_paid?.items,
    checks.order_paid?.anomaly_count,
    (row) => ({
      primary: row.order_no,
      meta: `${localize("Registrado")} ${money(row.stored_paid_usd)} · ${localize("Calculado")} ${money(row.expected_paid_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  return groups;
});

const loadIntegrityMore = async (group, loadAll = false) => {
  if (!group?.hasMore || group.loading || !group.category || isCheckingIntegrity.value) return;
  const key = group.key;
  integrityLoadingMore.value = { ...integrityLoadingMore.value, [key]: true };
  try {
    let extra = [...(integrityExtraData.value[key]?.items || [])];
    let displayed = group.displayed;
    let total = group.total;
    let hasMore = group.hasMore;
    while (hasMore) {
      const res = await systemApi.integrityCheckDetail(group.category, {
        skip: displayed,
        limit: 200,
      });
      if (!res.ok) {
        showToast(await readApiError(res), "error");
        break;
      }
      const data = await res.json();
      const incoming = Array.isArray(data.items) ? data.items : [];
      total = Number(data.total ?? total);
      if (incoming.length) {
        extra = [...extra, ...incoming];
        displayed += incoming.length;
      }
      integrityExtraData.value = {
        ...integrityExtraData.value,
        [key]: { items: extra, total },
      };
      hasMore = Boolean(data.has_more) && incoming.length > 0 && displayed < total;
      if (!incoming.length || !loadAll) break;
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    integrityLoadingMore.value = { ...integrityLoadingMore.value, [key]: false };
  }
};

const integrityInventoryUnlinked = computed(() =>
  Number(integrityResult.value?.checks?.inventory?.unlinked_transactions_count || 0),
);
const integrityUnlinkedLabel = computed(() =>
  localizeTemplate(
    "Hay {n} movimiento(s) antiguo(s) sin producto asociado; excluidos del cotejo.",
    { n: integrityInventoryUnlinked.value },
  ),
);

  return {
    integrityResult,
    integrityExpanded,
    isCheckingIntegrity,
    integrityExtraData,
    integrityLoadingMore,
    integrityExporting,
    exportIntegrityCheck,
    runIntegrityCheck,
    integrityCards,
    integrityAnomalyLabel,
    integrityDetailGroups,
    loadIntegrityMore,
    integrityInventoryUnlinked,
    integrityUnlinkedLabel,
  };
}
