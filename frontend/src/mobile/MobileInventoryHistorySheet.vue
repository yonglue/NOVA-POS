<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="p-4"
    @close="$emit('close')"
  >
    <template v-if="canExport" #actions>
      <MobileIconButton
        tone="outline"
        :aria-label="$tv('Exportar movimientos')"
        data-testid="btn-mobile-history-export"
        @click="openExportDialog"
      >
        <Download :size="18" />
      </MobileIconButton>
    </template>

    <div class="space-y-3">
      <div class="rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobilePeriodPicker
          :preset="periodPreset"
          :start-date="startDate"
          :end-date="endDate"
          :show-range-label="false"
          @change="onPeriodChange"
        />
        <div class="mt-3">
          <MobileSegment
            stacked
            :model-value="kind"
            :options="kindOptions"
            @update:model-value="setKind"
          />
        </div>
        <div class="mt-3">
          <MobileSearchInput
            v-model="query"
            :placeholder="labels.searchPlaceholder"
            :clear-label="$tv('Limpiar')"
            @input="onSearchInput"
            @clear="clearSearch"
          />
        </div>
      </div>

      <p v-if="fromCache" class="flex items-center gap-1.5 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold text-warning-dark">
        <WifiOff :size="14" class="shrink-0" />
        {{ labels.offlineCache }}
      </p>

      <div class="flex items-center justify-between gap-2 px-0.5">
        <MobileSectionTitle :title="labels.listTitle" />
        <div class="flex min-w-0 items-center gap-2">
          <span
            v-if="periodLabel"
            data-testid="inventory-history-period-badge"
            class="inline-flex items-center gap-1 whitespace-nowrap font-mono text-[10px] font-semibold leading-none tabular-nums text-muted"
          >
            <CalendarDays :size="11" class="shrink-0 opacity-80" aria-hidden="true" />
            <span>{{ periodLabel }}</span>
          </span>
          <span class="shrink-0 font-mono text-[11px] font-bold tabular-nums text-muted">{{ labels.total }}: {{ total }}</span>
        </div>
      </div>

      <div v-if="loading && items.length === 0" class="flex flex-col items-center gap-2 py-10 text-muted">
        <Loader2 :size="20" class="animate-spin" />
        <span class="text-xs font-semibold">{{ labels.loading }}</span>
      </div>

      <div
        v-else-if="errorMessage && items.length === 0"
        class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center"
      >
        <p class="text-xs font-semibold text-danger">{{ errorMessage }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" @click="load(true)">
          <RotateCcw :size="14" />
          {{ $tv("Reintentar") }}
        </MobileButton>
      </div>

      <MobileEmpty v-else-if="items.length === 0" :text="labels.empty" />

      <template v-else>
        <article
          v-for="row in items"
          :key="row.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="inventory-history-row"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex min-w-0 items-center gap-1.5">
                <MobileBadge :tone="inventoryKindTone(row.kind)">{{ inventoryKindLabel(row.kind) }}</MobileBadge>
                <span class="truncate font-mono text-[10px] font-semibold text-muted">{{ formatInventoryTimestamp(row.timestamp) }}</span>
              </div>
              <p class="mt-1.5 line-clamp-2 text-sm font-bold leading-tight text-primary">{{ row.name || "—" }}</p>
              <p class="mt-0.5 truncate font-mono text-[11px] text-muted">{{ row.code || "—" }}</p>
            </div>
            <div class="shrink-0 text-right">
              <p
                class="font-mono text-lg font-black leading-none tabular-nums"
                :class="inventorySignedQty(row).startsWith('−') ? 'text-danger' : 'text-success'"
              >{{ inventorySignedQty(row) }}</p>
              <p class="mt-1.5 text-[10px] font-semibold text-muted">
                {{ labels.balance }}:
                <span class="font-mono font-black text-primary">{{ formatQty(row.balance_after) }}</span>
              </p>
            </div>
          </div>

          <div class="mt-2.5 space-y-1 border-t border-line/60 pt-2.5 text-[11px] leading-relaxed text-secondary">
            <p v-if="row.reason"><span class="text-muted">{{ labels.reason }}:</span> {{ formatInventoryReason(row.reason) }}</p>
            <p v-if="row.counterparty"><span class="text-muted">{{ labels.counterparty }}:</span> {{ formatInventoryCounterparty(row.counterparty) }}</p>
            <div class="flex flex-wrap gap-x-3 gap-y-0.5 text-muted">
              <span v-if="row.operator">{{ labels.operator }}: <span class="font-semibold text-secondary">{{ row.operator }}</span></span>
              <span v-if="row.batch_no" class="truncate font-mono">{{ labels.batch }}: {{ row.batch_no }}</span>
            </div>
            <div v-if="row.unit_price != null || row.total_amount != null" class="flex flex-wrap gap-x-3 gap-y-0.5 text-muted">
              <span v-if="row.unit_price != null">{{ labels.unitPrice }}: <span class="font-mono font-bold text-secondary">{{ formatMoney(row.unit_price) }}</span></span>
              <span v-if="row.total_amount != null">{{ labels.totalAmount }}: <span class="font-mono font-bold text-secondary">{{ formatMoney(row.total_amount) }}</span></span>
            </div>
          </div>

          <div
            v-if="canVoidRow(row)"
            class="mt-2.5 flex justify-end border-t border-line/60 pt-2.5"
          >
            <MobileButton
              variant="danger"
              size="sm"
              :disabled="voidingId === row.id"
              data-testid="btn-mobile-history-void"
              @click="askVoid(row)"
            >
              <Loader2 v-if="voidingId === row.id" :size="14" class="animate-spin" />
              <Trash2 v-else :size="14" />
              {{ labels.voidAction }}
            </MobileButton>
          </div>
        </article>

        <p v-if="loading && items.length > 0" class="flex items-center justify-center gap-1.5 py-2 text-[11px] font-semibold text-muted">
          <Loader2 :size="13" class="animate-spin" />
          {{ labels.loading }}
        </p>
        <div v-else-if="errorMessage" class="flex flex-col items-center gap-1.5 py-2 text-center">
          <p class="text-[11px] font-semibold text-danger">{{ errorMessage }}</p>
          <MobileButton variant="secondary" size="sm" class="!px-3" data-testid="inventory-history-load-retry" @click="retryLoad">
            <RotateCcw :size="13" />
            {{ $tv("Reintentar") }}
          </MobileButton>
        </div>
        <div v-if="hasMore" ref="sentinelEl" class="h-px" aria-hidden="true"></div>
        <p v-else class="py-4 text-center text-[11px] font-semibold text-muted">{{ labels.noMore }}</p>
      </template>
    </div>
  </MobileDetailSheet>

  <MobileConfirmDialog
    :visible="!!voidTarget"
    :title="$tv('Anular')"
    :message="$tv('¿Anular este movimiento? El stock se revertirá y quedará una contrapartida en el historial.')"
    :cancel-text="$tv('Cancelar')"
    :confirm-text="$tv('Anular')"
    danger
    @cancel="voidTarget = null"
    @confirm="confirmVoid"
  />

  <MobileExportSheet
    :open="exportOpen"
    :title="$tv('Exportar movimientos')"
    :default-lang="exportLang"
    default-format="xlsx"
    :allowed-formats="['xlsx', 'csv', 'pdf']"
    @cancel="exportOpen = false"
    @confirm="confirmExport"
  />
</template>

<script setup>
import { computed, nextTick, onDeactivated, onUnmounted, ref, watch } from "vue";
import { useInfiniteQuery } from "@tanstack/vue-query";
import { CalendarDays, Download, Loader2, RotateCcw, Trash2, WifiOff } from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import MobileExportSheet from "./ui/MobileExportSheet.vue";
import { localize, localizeReactive, localizeTemplate, useI18n } from "../composables/useI18n";
import { formatCompactPeriodRange } from "./dateFormat";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import { notifyInventoryChanged } from "../composables/useInventorySync";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { formatQty } from "../utils/quantity";
import {
  formatInventoryCounterparty,
  formatInventoryReason,
  formatInventoryTimestamp,
  inventoryKindLabel,
  inventoryKindTone,
  inventorySignedQty,
} from "./inventoryFormat";

const props = defineProps({ open: { type: Boolean, default: false } });
defineEmits(["close"]);

const labels = localizeReactive({
  title: "Movimientos de inventario",
  searchPlaceholder: "Producto, código o motivo...",
  listTitle: "Movimientos",
  total: "Total",
  loading: "Cargando movimientos...",
  empty: "No hay movimientos en este período.",
  noMore: "No hay más movimientos.",
  offlineCache: "Sin conexión: mostrando movimientos guardados.",
  balance: "Saldo",
  reason: "Motivo",
  counterparty: "Tercero",
  operator: "Operador",
  batch: "Lote",
  unitPrice: "Costo unitario",
  totalAmount: "Monto total",
  voidAction: "Anular",
});

const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const { exportTransactionsExcel } = useExports();
const { currentLang } = useI18n();
const canExport = computed(
  () => hasPermission("transactions:history") && hasPermission("data:cost_view") && canViewCost.value,
);
const canVoidTransactions = computed(() => hasPermission("parts:stock_adjust"));
const exportLang = computed(() => String(currentLang.value || "es").slice(0, 2));

const PAGE_SIZE = 20;
const kind = ref("all");
const periodPreset = ref("all");
const startDate = ref("");
const endDate = ref("");
const periodLabel = computed(() => {
  if (periodPreset.value === "all") return "";
  return formatCompactPeriodRange(startDate.value, endDate.value, currentLang.value);
});
const query = ref("");
const debouncedQuery = ref("");
const exportOpen = ref(false);
const voidTarget = ref(null);
const voidingId = ref(null);
const sentinelEl = ref(null);
let searchTimer = null;
let observer = null;

const kindOptions = computed(() => [
  { key: "all", label: localizeTemplate("Todos") },
  { key: "in", label: localizeTemplate("Entradas") },
  { key: "out", label: localizeTemplate("Salidas") },
  { key: "adjust", label: localizeTemplate("Ajustes") },
]);

function buildUrl(offset) {
  const params = new URLSearchParams();
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", String(offset));
  params.set("kind", kind.value);
  if (startDate.value) params.set("start_date", startDate.value);
  if (endDate.value) params.set("end_date", endDate.value);
  const q = debouncedQuery.value.trim();
  if (q) params.set("q", q);
  return `/api/inventory/transactions?${params.toString()}`;
}

const historyQuery = useInfiniteQuery({
  queryKey: computed(() => [
    "mobile",
    "inventory-history",
    kind.value,
    startDate.value,
    endDate.value,
    debouncedQuery.value.trim(),
  ]),
  enabled: computed(() => props.open),
  initialPageParam: 0,
  queryFn: async ({ pageParam }) => {
    const res = await fetchMobileCached(buildUrl(pageParam));
    if (!res?.ok) {
      throw new Error(
        readApiError(res?.response) || localizeTemplate("No se pudieron cargar los movimientos."),
      );
    }
    const data = res.data || {};
    return {
      items: Array.isArray(data.items) ? data.items : [],
      total: Number(data.total) || 0,
      canViewCost: data.can_view_cost !== false,
      fromCache: Boolean(res.fromCache),
    };
  },
  getNextPageParam: (lastPage, allPages) => {
    const loaded = allPages.reduce((sum, page) => sum + page.items.length, 0);
    return loaded < lastPage.total ? loaded : undefined;
  },
});

const items = computed(() =>
  (historyQuery.data.value?.pages || []).flatMap((page) => page.items),
);
const total = computed(() => {
  const pages = historyQuery.data.value?.pages || [];
  return pages.length ? pages[pages.length - 1].total : 0;
});
const canViewCost = computed(() => {
  const pages = historyQuery.data.value?.pages || [];
  return pages.length ? pages[pages.length - 1].canViewCost : true;
});
const fromCache = computed(() => {
  const pages = historyQuery.data.value?.pages || [];
  return pages.length ? pages[pages.length - 1].fromCache : false;
});
const loading = computed(
  () => historyQuery.isPending.value || historyQuery.isFetchingNextPage.value,
);
const errorMessage = computed(() => {
  if (!historyQuery.isError.value) return "";
  return historyQuery.error.value?.message || localizeTemplate("No se pudieron cargar los movimientos.");
});
const hasMore = computed(() => Boolean(historyQuery.hasNextPage.value));

async function load(reset = false) {
  if (!props.open) return;
  if (reset) {
    await historyQuery.refetch();
  } else if (!loading.value && hasMore.value) {
    await historyQuery.fetchNextPage();
  }
  nextTick(setupObserver);
}

function retryLoad() {
  if (historyQuery.isFetchNextPageError?.value) return load(false);
  return load(true);
}

watch(
  [() => props.open, items, hasMore],
  () => {
    nextTick(setupObserver);
  },
);

function onPeriodChange({ preset, start, end }) {
  periodPreset.value = preset;
  startDate.value = start || "";
  endDate.value = end || "";
}

function setKind(value) {
  if (kind.value === value) return;
  kind.value = value;
}

function onSearchInput() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    debouncedQuery.value = query.value;
  }, 300);
}

function clearSearch() {
  query.value = "";
  clearTimeout(searchTimer);
  debouncedQuery.value = "";
}

function teardownObserver() {
  if (observer) {
    observer.disconnect();
    observer = null;
  }
}

function setupObserver() {
  teardownObserver();
  if (!props.open || !hasMore.value || !sentinelEl.value) return;
  observer = new IntersectionObserver(
    (entries) => {
      if (entries[0]?.isIntersecting) load(false);
    },
    { rootMargin: "180px 0px" },
  );
  observer.observe(sentinelEl.value);
}

const VOID_SYSTEM_PREFIXES = [
  "Ajuste de inventario",
  "Edición de producto",
  "Importación",
  "Carga inicial",
  "REVERSAL",
  "Ingreso rápido móvil",
];

function canVoidRow(row) {
  if (!canVoidTransactions.value || !row) return false;
  if (!["in", "out"].includes(row.kind)) return false;
  // 只允许手工流水；批量、盘点、导入、商品编辑和反向流水都走各自单据流程。
  const batchNo = String(row.batch_no || "").trim();
  if (batchNo && !batchNo.startsWith("MANUAL-")) return false;
  const counterparty = String(row.counterparty || "").trim();
  return !VOID_SYSTEM_PREFIXES.some((prefix) => counterparty.startsWith(prefix));
}

function openExportDialog() {
  if (!canExport.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: exportar movimientos requiere conexión."), "error");
    return;
  }
  exportOpen.value = true;
}

async function confirmExport({ lang, format }) {
  exportOpen.value = false;
  try {
    const ok = await exportTransactionsExcel({
      lang,
      format,
      q: query.value.trim() || undefined,
      kind: kind.value !== "all" ? kind.value : undefined,
      startDate: startDate.value || undefined,
      endDate: endDate.value || undefined,
    });
    if (ok) {
      showToast(localize("Lista descargada"), "success");
    } else {
      showToast(localize("No se pudo exportar."), "error");
    }
  } catch (error) {
    showToast(localize("Error de descarga"), "error");
  }
}

function askVoid(row) {
  if (!canVoidRow(row) || voidingId.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: anular movimientos requiere conexión."), "error");
    return;
  }
  voidTarget.value = row;
}

async function confirmVoid() {
  const row = voidTarget.value;
  voidTarget.value = null;
  if (!row?.id || voidingId.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: anular movimientos requiere conexión."), "error");
    return;
  }
  voidingId.value = row.id;
  try {
    const res = await apiFetch(`/api/transactions/${row.id}`, { method: "DELETE", silent: true });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(localize("Movimiento anulado"), "success");
    notifyInventoryChanged({
      source: "mobile-void-movement",
      partIds: row.part_id ? [row.part_id] : [],
    });
    await load(true);
  } catch (error) {
    showToast(localize("No se pudo anular el movimiento"), "error");
  } finally {
    voidingId.value = null;
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      nextTick(setupObserver);
    } else {
      teardownObserver();
      exportOpen.value = false;
      voidTarget.value = null;
    }
  },
);

onDeactivated(() => {
  teardownObserver();
  clearTimeout(searchTimer);
});
onUnmounted(() => {
  teardownObserver();
  clearTimeout(searchTimer);
});
</script>
