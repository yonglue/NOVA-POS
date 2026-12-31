<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Centro de reportes')"
    body-class="pb-4"
    @close="emit('close')"
  >
    <template #actions>
      <MobileIconButton
        tone="outline"
        v-if="canExportCurrent"
        :aria-label="$tv('Exportar vista')"
        :title="$tv('Exportar vista')"
        :disabled="isInitialLoading || isRefreshing"
        data-testid="btn-mobile-report-center-export"
        @click="exportSheetOpen = true"
      >
        <Download :size="18" />
      </MobileIconButton>
    </template>

    <div class="space-y-2 px-4 pt-4">
      <MobilePeriodPicker
        :preset="sheetPreset"
        :start-date="sheetStart"
        :end-date="sheetEnd"
        :show-range-label="false"
        @change="onPeriodChange"
      />

      <div
        v-if="availableSections.length > 1"
        class="flex min-w-0 gap-1.5 overflow-x-auto pb-0.5"
        data-testid="report-center-sections"
      >
        <MobileChip
          v-for="section in availableSections"
          :key="section.key"
          :active="currentSection === section.key"
          :data-testid="`report-section-${section.key}`"
          @click="selectSection(section.key)"
        >
          {{ section.label }}
        </MobileChip>
      </div>

      <div
        v-if="subreportItems.length > 1"
        class="flex min-w-0 gap-1.5 overflow-x-auto pb-0.5"
        data-testid="report-center-subreports"
      >
        <MobileChip
          v-for="report in subreportItems"
          :key="report.key"
          :active="currentReport === report.key"
          :data-testid="`report-subreport-${report.key}`"
          @click="selectSubreport(report.key)"
        >
          {{ report.label }}
        </MobileChip>
      </div>

      <div v-if="modeItems.length" class="flex items-center gap-1.5">
        <span class="shrink-0 text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ text.modeLabel }}
        </span>
        <MobileChip
          v-for="mode in modeItems"
          :key="mode.key"
          :active="currentMode === mode.key"
          @click="selectMode(mode.key)"
        >
          {{ mode.label }}
        </MobileChip>
      </div>

      <MobileSearchInput
        v-model="search"
        :placeholder="text.searchPlaceholder"
        :clear-label="$tv('Limpiar')"
        @input="handleSearchInput"
        @clear="applySearchNow"
      />

      <div
        v-if="filterDefs.length"
        class="flex min-w-0 gap-1.5 overflow-x-auto pb-0.5"
        data-testid="report-center-filters"
      >
        <label v-for="filter in filterDefs" :key="filter.key" class="shrink-0">
          <span class="sr-only">{{ filterText(filter.label) }}</span>
          <select
            :value="activeFilters[filter.key] || ''"
            :data-testid="`report-filter-${filter.key}`"
            class="h-10 max-w-[16rem] rounded-xl border border-line bg-surface px-2 text-[11px] font-semibold text-secondary outline-none focus:border-accent"
            @change="onFilterChange(filter.key, $event.target.value)"
          >
            <option value="">{{ filterText(filter.all_label) }}</option>
            <option v-for="option in filterSelectOptions(filter)" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </label>
      </div>
    </div>

    <div
      v-if="loadError && rows.length === 0"
      class="mx-4 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center"
      data-testid="report-center-error"
    >
      <p class="text-xs font-semibold text-danger">{{ loadError }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="reportQuery.refetch()">
        {{ text.retry }}
      </MobileButton>
    </div>

    <div v-else-if="isInitialLoading" class="space-y-2 px-4 pt-3">
      <div v-for="i in 4" :key="i" class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
    </div>

    <div v-else class="px-4 pt-3">
      <div
        v-if="staleError"
        class="mb-2 flex items-center justify-between gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-[11px] font-semibold text-danger"
      >
        <span class="min-w-0 flex-1">{{ staleError }}</span>
        <button type="button" class="shrink-0 underline underline-offset-2" @click="reportQuery.refetch()">
          {{ text.retry }}
        </button>
      </div>

      <p v-if="scopeNote" class="mb-2 rounded-lg bg-surface-muted px-2.5 py-1.5 text-[10px] leading-relaxed text-muted">
        {{ scopeNote }}
      </p>

      <div
        v-if="hasMissingMargin && !isOverviewReport"
        class="mb-2 flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] leading-relaxed text-warning-dark"
        data-testid="report-margin-missing"
      >
        <Info :size="13" class="mt-0.5 shrink-0" />
        <span>{{ text.marginMissing }}</span>
      </div>

      <template v-if="isOverviewReport">
        <div
          v-if="summary.cost_incomplete === true || Number(summary.cost_missing_count || 0) > 0"
          class="mb-2 flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] leading-relaxed text-warning-dark"
          data-testid="report-cost-incomplete"
        >
          <Info :size="13" class="mt-0.5 shrink-0" />
          <span>{{ text.costIncomplete.replace("{n}", String(summary.cost_missing_count || 0)) }}</span>
        </div>
        <p class="mb-2 text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ text.topProducts }}
        </p>
        <div v-if="topProducts.length" class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
          <div
            v-for="(product, index) in topProducts"
            :key="product.code || product.name || index"
            class="flex items-center gap-2.5 border-b border-line/60 px-3 py-2.5 last:border-0"
            data-testid="report-top-product"
          >
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 font-mono text-[11px] font-black text-accent">
              {{ index + 1 }}
            </span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary">{{ product.name || product.code || "—" }}</p>
              <p class="mt-0.5 truncate text-[10px] text-muted">
                {{ product.code || "—" }} · {{ formatQty(product.qty) }} {{ text.qty }}
              </p>
            </div>
            <span class="shrink-0 font-mono text-xs font-black tabular-nums text-primary">
              {{ formatMoneyCell(product.amount) }}
            </span>
          </div>
        </div>
        <MobileEmpty v-else :text="text.noTopProducts" />
      </template>

      <template v-else>
        <div v-if="!rows.length && !reportQuery.isFetching.value">
          <MobileEmpty :text="text.noData" />
        </div>
        <div v-else class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
          <button
            v-for="(row, index) in rows"
            :key="rowKey(row, index)"
            type="button"
            class="block w-full border-b border-line/60 px-3 py-2.5 text-left transition-colors last:border-0 active:bg-surface-muted"
            data-testid="report-row-card"
            @click="onRowClick(row)"
          >
            <div class="flex items-start justify-between gap-2.5">
              <div class="min-w-0 flex-1">
                <p class="truncate text-xs font-bold leading-tight text-primary">{{ rowHeadline(row) }}</p>
                <div class="mt-1 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
                  <MobileBadge
                    v-if="rowStatus(row)"
                    :tone="badgeTone(rowStatus(row).col, rowStatus(row).value)"
                  >
                    {{ formatCell(rowStatus(row).col, rowStatus(row).value) }}
                  </MobileBadge>
                  <span
                    v-for="part in rowSubtitle(row)"
                    :key="part"
                    class="max-w-full truncate text-[10px] text-muted"
                  >
                    {{ part }}
                  </span>
                </div>
              </div>
              <div class="flex shrink-0 items-center gap-1">
                <div class="min-w-0 max-w-[42vw] text-right">
                  <p
                    v-if="primaryMoneyColumn"
                    class="truncate font-mono text-[13px] font-black leading-tight tabular-nums text-primary"
                  >
                    {{ formatCell(primaryMoneyColumn, row[primaryMoneyColumn.key]) }}
                  </p>
                  <p v-else-if="primaryQtyColumn" class="truncate font-mono text-xs font-bold tabular-nums text-secondary">
                    {{ formatCell(primaryQtyColumn, row[primaryQtyColumn.key]) }}
                  </p>
                </div>
                <ChevronRight :size="14" class="shrink-0 text-muted/60" />
              </div>
            </div>
          </button>
        </div>

        <div v-if="isLoadingMore" class="py-4 text-center">
          <div class="inline-block h-6 w-6 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></div>
        </div>
        <MobileButton
          v-if="reportQuery.hasNextPage.value && !isLoadingMore"
          variant="secondary"
          size="sm"
          block
          class="mt-2"
          data-testid="report-center-load-more"
          @click="reportQuery.fetchNextPage()"
        >
          {{ $tv("Cargar más") }}
        </MobileButton>

        <div v-if="totalItems.length" class="mt-3 rounded-xl border border-line bg-surface p-3">
          <p class="mb-2 text-[10px] font-bold uppercase tracking-wider text-muted">{{ text.total }}</p>
          <div class="grid grid-cols-2 gap-x-3 gap-y-1.5">
            <div v-for="item in totalItems" :key="item.key" class="min-w-0">
              <p class="truncate text-[10px] text-muted">{{ item.label }}</p>
              <p class="truncate font-mono text-xs font-bold tabular-nums text-primary">{{ item.value }}</p>
            </div>
          </div>
        </div>
      </template>
    </div>

    <MobileDetailSheet
      :open="Boolean(selectedRow)"
      :title="$tv('Detalle del registro')"
      body-class="p-4"
      @close="selectedRow = null"
    >
      <div v-if="selectedRow" class="overflow-hidden rounded-xl border border-line bg-surface">
        <div
          v-for="col in detailColumns"
          :key="col.key"
          class="flex items-start justify-between gap-3 border-b border-line/60 px-3 py-2.5 last:border-0"
        >
          <span class="w-[42%] shrink-0 text-[11px] font-semibold text-muted">{{ col.label }}</span>
          <span class="min-w-0 flex-1 text-right text-xs font-semibold text-primary">
            <MobileBadge
              v-if="isReportStatusColumn(col) && selectedRow[col.key] !== undefined && selectedRow[col.key] !== null"
              :tone="badgeTone(col, selectedRow[col.key])"
            >
              {{ formatCell(col, selectedRow[col.key]) }}
            </MobileBadge>
            <span v-else class="break-words">{{ formatCell(col, selectedRow[col.key]) }}</span>
          </span>
        </div>
      </div>
    </MobileDetailSheet>

    <MobileClientStatementSheet
      :open="statementOpen"
      :client="statementClient"
      @close="statementOpen = false"
    />

    <MobileSupplierUnpaidDocsSheet
      v-if="supplierDocsOpen"
      :open="supplierDocsOpen"
      :supplier="supplierDocsSupplier"
      :as-of="sheetEnd"
      @close="supplierDocsOpen = false"
    />

    <MobilePurchaseOrderSheet
      v-if="purchaseOpen"
      :open="purchaseOpen"
      :order-id="purchaseOrderId"
      @close="purchaseOpen = false"
    />

    <MobileExportSheet
      v-if="exportSheetOpen"
      :open="exportSheetOpen"
      :title="$tv('Exportar vista')"
      :default-lang="currentLang"
      :allowed-formats="exportFormats"
      @cancel="exportSheetOpen = false"
      @confirm="handleExportConfirm"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useInfiniteQuery, useQuery } from "@tanstack/vue-query";
import { ChevronRight, Download, Info } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { formatReportInt, formatReportMoney, formatReportPct, formatReportText, isReportStatusColumn, reportBadgeType } from "../utils/reportFormat";
import { formatQty } from "../utils/quantity";
import { useI18n, localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileExportSheet from "./ui/MobileExportSheet.vue";
import MobileClientStatementSheet from "./MobileClientStatementSheet.vue";
import MobileSupplierUnpaidDocsSheet from "./MobileSupplierUnpaidDocsSheet.vue";
import MobilePurchaseOrderSheet from "./MobilePurchaseOrderSheet.vue";
import { SECTION_REPORTS, TEXT } from "../components/reports/reportsCatalog";

const PAGE_SIZE = 20;
const SALES_DETAIL_REPORTS = new Set(["orders", "sessions"]);

const props = defineProps({
  open: { type: Boolean, default: false },
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
  activePreset: { type: String, default: "today" },
});
const emit = defineEmits(["close"]);

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const { exportReportes } = useExports();

const text = computed(() => TEXT[currentLang.value] || TEXT.es);
const availableSections = computed(() =>
  [
    { key: "sales", label: text.value.tabs.sales, perms: ["financial:view"] },
    { key: "purchases", label: text.value.tabs.purchases, perms: ["procurement:view"] },
    { key: "cartera", label: text.value.tabs.cartera, perms: ["clients:view", "procurement:view"] },
  ]
    .filter((section) => section.perms.some((permission) => hasPermission(permission)))
    .map((section) => ({ ...section, label: localize(section.label) })),
);

const currentSection = ref("sales");
const currentReport = ref("overview");
const currentMode = ref("");
const sheetPreset = ref(props.activePreset || "today");
const sheetStart = ref(props.startDate || "");
const sheetEnd = ref(props.endDate || "");
const search = ref("");
const appliedSearch = ref("");
const activeFilters = ref({});
const remoteCatalog = ref({});
const selectedRow = ref(null);
const exportSheetOpen = ref(false);
const statementOpen = ref(false);
const statementClient = ref(null);
const supplierDocsOpen = ref(false);
const supplierDocsSupplier = ref(null);
const purchaseOpen = ref(false);
const purchaseOrderId = ref(null);

const dataSection = computed(() => {
  if (currentSection.value !== "cartera") return currentSection.value;
  return currentReport.value === "suppliers" ? "suppliers" : "clients";
});
const canViewSection = (section) => {
  if (section === "sales") return hasPermission("financial:view");
  if (section === "purchases" || section === "suppliers") return hasPermission("procurement:view");
  if (section === "clients") return hasPermission("clients:view");
  return false;
};
const isAnalysisSection = computed(() => currentSection.value === "sales");
const isDetailReport = computed(() => SALES_DETAIL_REPORTS.has(currentReport.value));
const sendAnalysisReport = computed(
  () => isAnalysisSection.value && currentReport.value && !isDetailReport.value,
);
const isOverviewReport = computed(() => sendAnalysisReport.value && currentReport.value === "overview");

const reportsFor = (section) => {
  const remote = remoteCatalog.value[section];
  const source = Array.isArray(remote) && remote.length ? remote : SECTION_REPORTS[section] || [];
  return source.filter(
    (report) => !report.perms || report.perms.some((permission) => hasPermission(permission)),
  );
};
const subreportItems = computed(() =>
  reportsFor(currentSection.value).map((report) => ({
    key: report.key,
    label: localize(report.title || text.value.subreports?.[report.key] || report.key),
  })),
);
const currentReportDef = computed(() =>
  reportsFor(currentSection.value).find((report) => report.key === currentReport.value),
);
const modeItems = computed(() => {
  const modes = currentReportDef.value?.modes || [];
  return modes.map((mode) => ({ key: mode, label: localize(text.value.modes?.[mode] || mode) }));
});

function resetSubreport(section) {
  const reports = reportsFor(section);
  const first = reports[0];
  currentReport.value = first?.key || "";
  currentMode.value = first?.defaultMode || "";
}

function ensureInitialState() {
  if (!availableSections.value.length) return;
  if (!availableSections.value.some((section) => section.key === currentSection.value)) {
    currentSection.value = availableSections.value[0].key;
  }
  const reports = reportsFor(currentSection.value);
  if (!reports.some((report) => report.key === currentReport.value)) {
    resetSubreport(currentSection.value);
  }
}

watch(
  () => [props.open, props.activePreset, props.startDate, props.endDate],
  ([open]) => {
    if (!open) return;
    sheetPreset.value = props.activePreset || "today";
    sheetStart.value = props.startDate || "";
    sheetEnd.value = props.endDate || "";
    search.value = "";
    appliedSearch.value = "";
    activeFilters.value = {};
    selectedRow.value = null;
    ensureInitialState();
    loadCatalog(currentSection.value);
  },
  { immediate: true },
);

async function loadCatalog(section) {
  if (!section || section === "cartera") return;
  try {
    const res = await fetchMobileCached(
      `/api/reports/center/${section}/reports?lang=${currentLang.value || "es"}`,
    );
    if (!res.ok) return;
    const payload = res.data || {};
    const reports = (payload.reports || []).map((report) => ({
      key: report.key,
      title: report.title,
      defaultMode: report.default_mode || "",
      modes: report.modes || [],
    }));
    if (!reports.length) return;
    remoteCatalog.value = { ...remoteCatalog.value, [section]: reports };
    if (
      currentSection.value === section &&
      props.open &&
      !reportsFor(section).some((report) => report.key === currentReport.value)
    ) {
      resetSubreport(section);
    }
  } catch (error) {
    /* 远端目录失败时回退本地 SECTION_REPORTS */
  }
}

watch(currentLang, () => {
  if (props.open && currentSection.value) loadCatalog(currentSection.value);
});

function selectSection(section) {
  if (currentSection.value === section) return;
  currentSection.value = section;
  resetSubreport(section);
  loadCatalog(section);
  search.value = "";
  appliedSearch.value = "";
  activeFilters.value = {};
  selectedRow.value = null;
}

function selectSubreport(reportKey) {
  if (currentReport.value === reportKey) return;
  currentReport.value = reportKey;
  currentMode.value = currentReportDef.value?.defaultMode || "";
  search.value = "";
  appliedSearch.value = "";
  selectedRow.value = null;
}

function selectMode(mode) {
  if (currentMode.value === mode) return;
  currentMode.value = mode;
  selectedRow.value = null;
}

function onPeriodChange({ preset, start, end }) {
  sheetPreset.value = preset;
  sheetStart.value = start;
  sheetEnd.value = end;
  selectedRow.value = null;
}

const allTime = computed(() => sheetPreset.value === "all");

// ====== 筛选项 ======
const filterDefsQuery = useQuery({
  queryKey: computed(() => [
    "mobile",
    "report-center-filters",
    dataSection.value,
    allTime.value ? "all" : sheetStart.value,
    allTime.value ? "" : sheetEnd.value,
    currentLang.value || "es",
  ]),
  enabled: computed(() => props.open && Boolean(dataSection.value) && canViewSection(dataSection.value)),
  queryFn: async () => {
    const params = new URLSearchParams({ lang: currentLang.value || "es" });
    if (!allTime.value) {
      if (sheetStart.value) params.set("start_date", sheetStart.value);
      if (sheetEnd.value) params.set("end_date", sheetEnd.value);
    }
    const res = await fetchMobileCached(
      `/api/reports/center/${dataSection.value}/filters?${params.toString()}`,
    );
    if (!res.ok) return [];
    return res.data?.filters || [];
  },
});
const filterDefs = computed(() =>
  canViewSection(dataSection.value) ? filterDefsQuery.data.value || [] : [],
);

watch(filterDefs, (definitions) => {
  const next = {};
  for (const definition of definitions) {
    if (activeFilters.value[definition.key]) {
      next[definition.key] = activeFilters.value[definition.key];
    }
  }
  if (JSON.stringify(next) !== JSON.stringify(activeFilters.value)) {
    activeFilters.value = next;
  }
});

function filterText(value) {
  if (!value) return "";
  if (typeof value === "string") return value;
  return value[currentLang.value] || value.es || Object.values(value)[0] || "";
}

function filterSelectOptions(filter) {
  const current = activeFilters.value[filter.key] || "";
  const options = (filter.options || []).map((option) => ({
    value: String(option.value),
    label: filterText(option.label),
  }));
  if (current && !options.some((option) => option.value === current)) {
    options.push({ value: current, label: current });
  }
  return options;
}

function onFilterChange(key, value) {
  activeFilters.value = { ...activeFilters.value, [key]: value || "" };
  selectedRow.value = null;
}

// ====== 搜索 ======
let searchTimer = null;
function handleSearchInput() {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchTimer = null;
    appliedSearch.value = search.value.trim();
  }, 450);
}
function applySearchNow() {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
  appliedSearch.value = search.value.trim();
}

// ====== 报表数据 ======
function buildReportParams(page) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(PAGE_SIZE),
    lang: currentLang.value || "es",
  });
  if (allTime.value) {
    params.set("all_time", "true");
  } else {
    if (sheetStart.value) params.set("start_date", sheetStart.value);
    if (sheetEnd.value) params.set("end_date", sheetEnd.value);
  }
  if (appliedSearch.value) params.set("q", appliedSearch.value);
  for (const [key, value] of Object.entries(activeFilters.value)) {
    if (value) params.set(key, value);
  }
  if (sendAnalysisReport.value) {
    params.set("report", currentReport.value);
    if (currentMode.value) params.set("mode", currentMode.value);
  }
  return params;
}

async function fetchReportPage(page) {
  const res = await fetchMobileCached(
    `/api/reports/center/${dataSection.value}?${buildReportParams(page).toString()}`,
  );
  if (!res.ok) throw new Error(localize("No se pudo cargar el reporte."));
  const payload = res.data || {};
  return {
    columns: payload.columns || [],
    rows: payload.rows || [],
    totals: payload.totals || {},
    summary: payload.summary || {},
    top_products: payload.top_products || [],
    total: Number(payload.total || 0),
    scope_note: payload.scope_note || "",
    generated_at: payload.generated_at || "",
  };
}

const reportQuery = useInfiniteQuery({
  queryKey: computed(() => [
    "mobile",
    "report-center",
    dataSection.value,
    sendAnalysisReport.value ? currentReport.value : "",
    sendAnalysisReport.value ? currentMode.value : "",
    allTime.value ? "all" : sheetStart.value,
    allTime.value ? "" : sheetEnd.value,
    appliedSearch.value,
    JSON.stringify(activeFilters.value),
    currentLang.value || "es",
  ]),
  initialPageParam: 1,
  enabled: computed(() => props.open && Boolean(dataSection.value) && canViewSection(dataSection.value)),
  staleTime: 30_000,
  queryFn: ({ pageParam }) => fetchReportPage(pageParam),
  getNextPageParam: (lastPage, allPages) =>
    allPages.length * PAGE_SIZE < Number(lastPage.total || 0) ? allPages.length + 1 : undefined,
});

const pages = computed(() => reportQuery.data.value?.pages || []);
const firstPage = computed(() => pages.value[0] || {});
const summary = computed(() => firstPage.value.summary || {});
const hasMissingMargin = computed(() => {
  const list = rows.value || [];
  return list.some((row) => row && row.margin === null);
});
const columns = computed(() => firstPage.value.columns || []);
const rows = computed(() => pages.value.flatMap((page) => page.rows || []));
const topProducts = computed(() => firstPage.value.top_products || []);
const totals = computed(() => firstPage.value.totals || {});
const scopeNote = computed(() => firstPage.value.scope_note || "");
const isInitialLoading = computed(() => reportQuery.isPending.value && !firstPage.value.columns);
const isRefreshing = computed(() => reportQuery.isFetching.value && !reportQuery.isFetchingNextPage.value);
const isLoadingMore = computed(() => reportQuery.isFetchingNextPage.value);
const loadError = computed(() => {
  if (!reportQuery.isError.value) return "";
  return reportQuery.error.value?.message || localize("No se pudo cargar el reporte.");
});
const staleError = computed(() =>
  reportQuery.isError.value && rows.value.length > 0
    ? localize("No se pudo actualizar. Mostrando datos anteriores.")
    : "",
);

const MONEY_PRIORITY = [
  "total_usd",
  "total_amount_usd",
  "amount_usd",
  "payable_amount_usd",
  "debt_usd",
  "balance_usd",
  "debt",
  "amount",
  "total_bs",
];
const primaryMoneyColumn = computed(() => {
  const moneyCols = columns.value.filter((col) => col.kind === "money");
  for (const key of MONEY_PRIORITY) {
    const found = moneyCols.find((col) => col.key === key);
    if (found) return found;
  }
  return moneyCols[0] || null;
});
const primaryQtyColumn = computed(() => columns.value.find((col) => col.kind === "qty") || null);
const statusColumn = computed(() => columns.value.find((col) => isReportStatusColumn(col)) || null);
const detailColumns = computed(() => {
  const row = selectedRow.value;
  if (!row) return columns.value;
  return columns.value.filter((col) => row[col.key] !== undefined);
});
const totalItems = computed(() =>
  columns.value
    .filter((col) => totals.value[col.key] !== undefined && totals.value[col.key] !== null)
    .map((col) => ({
      key: col.key,
      label: col.label,
      value: formatCell(col, totals.value[col.key]),
    })),
);

function formatIntCell(value) {
  return formatReportInt(value, currentLang.value || "es");
}
function formatMoneyCell(value, key = "") {
  return formatReportMoney(value, key);
}
function formatCell(col, value) {
  if (!col) return "—";
  if (col.kind === "money") return formatMoneyCell(value, col.key);
  if (col.kind === "qty") return formatQty(value);
  if (col.kind === "int") return formatIntCell(value);
  if (col.kind === "percent") return formatReportPct(value);
  if (col.kind === "bool") {
    if (col.key === "over_limit") return value ? localize("Sobre límite") : localize("Dentro del límite");
    if (col.key === "is_active") return value ? localize("Activo") : localize("Inactivo");
    return value ? localize("Sí") : localize("No");
  }
  if (isReportStatusColumn(col)) {
    return col.value_labels?.[value] ?? String(value ?? "—");
  }
  return formatReportText(col, value);
}
function badgeTone(col, value) {
  const type = reportBadgeType(col, value);
  if (type === "success" || type === "danger" || type === "warning") return type;
  return "neutral";
}

const ROW_PRIMARY_KEYS = [
  "client_name",
  "supplier_name",
  "name",
  "product_name",
  "description",
  "order_no",
  "po_no",
  "username",
  "operator",
  "payment_method",
  "date",
];
function rowHeadline(row = {}) {
  for (const key of ROW_PRIMARY_KEYS) {
    const value = row[key];
    if (value !== undefined && value !== null && String(value).trim()) {
      const col = columns.value.find((item) => item.key === key);
      return col ? formatCell(col, value) : String(value);
    }
  }
  const firstText = columns.value.find((col) => !["money", "qty", "int", "percent"].includes(col.kind));
  if (firstText) return formatCell(firstText, row[firstText.key]);
  return "—";
}

function rowSubtitle(row = {}) {
  const headline = rowHeadline(row);
  const parts = [];
  const statusKey = statusColumn.value?.key;
  for (const col of columns.value) {
    if (parts.length >= 2) break;
    if (col.key === statusKey) continue;
    if (ROW_PRIMARY_KEYS[0] === col.key && headline === formatCell(col, row[col.key])) continue;
    if (col.kind === "money" || col.kind === "qty" || col.kind === "int" || col.kind === "percent") continue;
    if (col.kind === "bool") continue;
    const value = row[col.key];
    if (value === undefined || value === null || String(value).trim() === "") continue;
    const textValue = formatCell(col, value);
    if (!textValue || textValue === "—" || textValue === headline) continue;
    if (parts.includes(textValue)) continue;
    parts.push(textValue);
  }
  return parts;
}

function rowStatus(row = {}) {
  const col = statusColumn.value;
  if (!col) return null;
  const value = row[col.key];
  if (value === undefined || value === null || value === "") return null;
  return { col, value };
}

function rowKey(row = {}, index = 0) {
  return row.id ?? row.order_no ?? row.po_no ?? row.code ?? `${rowHeadline(row)}-${index}`;
}

function onRowClick(row) {
  if (!row) return;
  if (currentSection.value === "sales" && currentReport.value === "sellers" && row.operator) {
    activeFilters.value = { ...activeFilters.value, operator: row.operator };
    selectSubreport("items");
    return;
  }
  if (currentSection.value === "purchases" && row.id) {
    purchaseOrderId.value = row.id;
    purchaseOpen.value = true;
    return;
  }
  if (dataSection.value === "clients" && row.id) {
    statementClient.value = { id: row.id, name: row.name || row.client_name || "" };
    statementOpen.value = true;
    return;
  }
  if (dataSection.value === "suppliers" && row.id) {
    if (hasPermission("financial:view") || hasPermission("procurement:pay")) {
      supplierDocsSupplier.value = {
        id: row.id,
        name: row.name || row.supplier_name || "",
        payment_terms: row.payment_terms || 0,
      };
      supplierDocsOpen.value = true;
      return;
    }
  }
  selectedRow.value = row;
}

// ====== 导出当前视图 ======
const canExportCurrent = computed(() => {
  const section = dataSection.value;
  if (["summary", "sales", "cash"].includes(section)) {
    return hasPermission("data:cost_view") && hasPermission("data:profit_view");
  }
  if (["purchases", "inventory"].includes(section)) return hasPermission("data:cost_view");
  return true;
});
const exportFormats = computed(() =>
  ["sales", "purchases"].includes(dataSection.value) ? ["xlsx", "csv", "pdf"] : ["xlsx", "csv"],
);

async function handleExportConfirm({ lang, format }) {
  exportSheetOpen.value = false;
  try {
    const params = {
      section: dataSection.value,
      lang,
      format,
      allTime: allTime.value,
      startDate: sheetStart.value,
      endDate: sheetEnd.value,
      q: appliedSearch.value,
      filters: activeFilters.value,
    };
    if (sendAnalysisReport.value) {
      params.report = currentReport.value;
      params.mode = currentMode.value;
    }
    const ok = await exportReportes(params);
    if (ok) showToast(localize(text.value.exportStarted), "success");
    else showToast(localize(text.value.exportFailed), "error");
  } catch (error) {
    showToast(localize(text.value.exportFailed), "error");
  }
}
</script>
