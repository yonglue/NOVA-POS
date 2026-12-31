<template>
  <MobileDetailSheet
    :open="open"
    :title="sheetTitle"
    body-class="p-4"
    :before-close="guardClose"
    @close="emit('close')"
  >
    <template v-if="canViewHistory" #actions>
      <MobileIconButton
        tone="outline"
        v-if="activeTab === 'history'"
        :aria-label="labels.refresh"
        :disabled="historyLoading"
        data-testid="btn-mobile-price-history-refresh"
        @click="loadHistory(true)"
      >
        <RefreshCw :size="18" :class="historyLoading ? 'animate-spin' : ''" />
      </MobileIconButton>
    </template>

    <div class="space-y-3">
      <p
        v-if="!isMobileOnline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span>{{ offlineNote }}</span>
      </p>

      <MobileSegment
        v-if="tabOptions.length > 1"
        :model-value="activeTab"
        :options="tabOptions"
        @update:model-value="handleTabChange"
      />

      <p
        v-if="activeTab !== 'history'"
        class="rounded-xl border border-line bg-surface px-3 py-2.5 text-[11px] leading-relaxed text-muted shadow-sm"
      >
        {{ labels.adjustNote }}
      </p>

      <!-- ========== 单个商品调价 ========== -->
      <template v-if="activeTab === 'selection'">
        <section class="space-y-2.5 rounded-2xl border border-line bg-surface p-3 shadow-sm">
          <MobileSectionTitle :title="labels.addProduct" />
          <MobileSearchInput
            v-model="searchQuery"
            :placeholder="labels.searchPlaceholder"
            :clear-label="$tv('Limpiar')"
            data-testid="mobile-price-search"
            @input="handleSearchInput"
            @clear="clearSearch"
          />
          <div v-if="searchLoading" class="flex items-center justify-center gap-2 py-4 text-muted">
            <Loader2 :size="16" class="animate-spin" />
            <span class="text-xs font-semibold">{{ labels.loading }}</span>
          </div>
          <div v-else-if="searchError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-center">
            <p class="text-xs font-semibold text-danger">{{ searchError }}</p>
            <MobileButton variant="secondary" size="sm" class="mt-2" @click="loadSearchResults(searchQuery)">
              <RotateCcw :size="14" />
              {{ labels.retry }}
            </MobileButton>
          </div>
          <p v-else-if="searchLoaded && searchResults.length === 0" class="py-3 text-center text-xs text-muted">
            {{ labels.searchEmpty }}
          </p>
          <div v-else-if="searchResults.length > 0" class="divide-y divide-line/60">
            <button
              v-for="part in searchResults"
              :key="part.id"
              type="button"
              class="flex min-h-[52px] w-full items-center justify-between gap-2 py-2 text-left active:scale-[0.99]"
              data-testid="mobile-price-search-result"
              @click="addProduct(part)"
            >
              <span class="min-w-0 flex-1">
                <span class="block truncate text-xs font-bold text-primary">{{ part.name }}</span>
                <span class="mt-0.5 block truncate font-mono text-[10px] text-muted">{{ part.code }}<template v-if="part.category"> · {{ displayProductCategory(part.category, $tv("General")) }}</template></span>
              </span>
              <span class="shrink-0 font-mono text-xs font-black tabular-nums text-accent">{{ formatMoney(part.price) }}</span>
              <Plus :size="15" class="shrink-0 text-muted" />
            </button>
          </div>
        </section>

        <div class="flex items-center justify-between gap-2 px-0.5">
          <MobileSectionTitle :title="labels.selectedProducts" />
          <span class="font-mono text-[11px] font-bold text-muted">{{ selected.length }}</span>
        </div>

        <MobileEmpty v-if="selected.length === 0" :text="labels.noSelected" />

        <template v-else>
          <article
            v-for="row in selected"
            :key="row.part.id"
            class="rounded-xl border border-line bg-surface p-3 shadow-sm"
            data-testid="mobile-price-selected-row"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0 flex-1">
                <p class="break-words text-sm font-bold text-primary">{{ row.part.name }}</p>
                <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ row.part.code }}<template v-if="row.part.category"> · {{ displayProductCategory(row.part.category, $tv("General")) }}</template></p>
              </div>
              <MobileIconButton
                :aria-label="$tv('Quitar')"
                data-testid="mobile-price-remove"
                @click="removeSelected(row.part.id)"
              >
                <X :size="18" />
              </MobileIconButton>
            </div>

            <div class="mt-1.5 flex items-center justify-between rounded-lg bg-surface-raised px-2.5 py-2">
              <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.currentPrice }}</span>
              <span class="font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(row.part.price) }}</span>
            </div>

            <div class="mt-2.5 grid grid-cols-2 gap-2">
              <div>
                <label class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.percentLabel }}</label>
                <input
                  v-model="row.percent"
                  type="text"
                  inputmode="decimal"
                  autocomplete="off"
                  placeholder="0"
                  class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
                  data-testid="mobile-price-percent"
                  @input="onPercentInput(row)"
                />
              </div>
              <div>
                <label class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.newPriceLabel }}</label>
                <input
                  v-model="row.newPrice"
                  type="text"
                  inputmode="decimal"
                  autocomplete="off"
                  placeholder="0.00"
                  class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-success outline-none focus:border-accent"
                  :class="row.priceError ? 'border-danger' : 'border-line'"
                  data-testid="mobile-price-new"
                  @input="onPriceInput(row)"
                />
              </div>
            </div>

            <p v-if="row.priceError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ row.priceError }}</p>
            <p
              v-else-if="isRowPriceValid(row)"
              class="mt-2 flex items-center justify-end gap-1.5 font-mono text-xs font-bold tabular-nums"
            >
              <span class="text-muted line-through">{{ formatMoney(row.part.price) }}</span>
              <span class="text-muted">→</span>
              <span class="text-success">{{ formatMoney(parseNumeric(row.newPrice)) }}</span>
            </p>
          </article>
        </template>
      </template>

      <!-- ========== 按分类批量调价 ========== -->
      <MobilePriceAdjustMassiveTab
        v-else-if="activeTab === 'massive'"
        v-model:category="massive.category"
        v-model:type="massive.type"
        v-model:value="massive.value"
        :category-options="categoryOptions"
        :value-error="massiveValueError"
        :affected-count="affectedCount"
        :affected-loading="affectedLoading"
        :affected-error="affectedError"
        :categories-error="categoriesError"
        :labels="labels"
      />

      <!-- ========== 价格历史 ========== -->
      <MobilePriceAdjustHistoryTab
        v-else-if="activeTab === 'history'"
        :rows="historyRows"
        :loading="historyLoading"
        :error="historyError"
        :expanded-ids="expandedHistoryIds"
        :adjustment-label="historyAdjustmentLabel"
        :affected-count-text="affectedCountText"
        :labels="labels"
        @retry="loadHistory(true)"
        @toggle="toggleHistoryDetails"
      />
    </div>

    <template v-if="showFooter" #footer>
      <MobileButton
        v-if="activeTab === 'selection'"
        block
        :disabled="!canApplySelection"
        data-testid="mobile-price-apply-selection"
        @click="askApplySelection"
      >
        <Loader2 v-if="applying" :size="16" class="animate-spin" />
        {{ selectionApplyText }}
      </MobileButton>
      <MobileButton
        v-else-if="activeTab === 'massive'"
        block
        :disabled="!canApplyMassive"
        data-testid="mobile-price-apply-massive"
        @click="askApplyMassive"
      >
        <Loader2 v-if="applying" :size="16" class="animate-spin" />
        {{ massiveApplyText }}
      </MobileButton>
    </template>

    <MobileConfirmDialog
      :visible="confirmVisible"
      :title="labels.confirmTitle"
      :message="confirmMessage"
      :cancel-text="labels.cancel"
      :confirm-text="labels.apply"
      danger
      @cancel="confirmVisible = false"
      @confirm="executeApply"
    />
    <MobileConfirmDialog
      :visible="confirmDiscard"
      :title="labels.discardTitle"
      :message="labels.discardMessage"
      :cancel-text="labels.cancel"
      :confirm-text="labels.discardConfirm"
      @cancel="confirmDiscard = false"
      @confirm="confirmDiscardClose"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onDeactivated, onUnmounted, ref, watch } from "vue";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { Loader2, Plus, RefreshCw, RotateCcw, WifiOff, X } from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import MobilePriceAdjustMassiveTab from "./MobilePriceAdjustMassiveTab.vue";
import MobilePriceAdjustHistoryTab from "./MobilePriceAdjustHistoryTab.vue";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { displayProductCategory } from "../utils/productDisplay";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "applied"]);

const queryClient = useQueryClient();
const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canManage = computed(() => hasPermission("parts:manage"));
const canViewHistory = computed(() => hasPermission("parts:view"));

const labels = localizeReactive({
  title: "Ajustes de Precios",
  historyTitle: "Historial de precios",
  tabSelection: "Por producto",
  tabMassive: "Masivo",
  tabHistory: "Histórico",
  adjustNote: "Los ajustes de precio solo modifican el precio de lista; mayorista y especial no se recalculan.",
  addProduct: "Agregar producto",
  searchPlaceholder: "Buscar producto por código o nombre",
  searchEmpty: "No se encontraron productos.",
  selectedProducts: "Productos seleccionados",
  noSelected: "Aún no hay productos seleccionados",
  currentPrice: "Precio Actual",
  percentLabel: "% Ajuste",
  newPriceLabel: "Nuevo precio de lista",
  applySelection: "Aplicar precios ({count})",
  applyCategory: "Aplicar a toda la Categoría",
  massiveCategory: "Categoría",
  massiveType: "Tipo de Ajuste",
  massiveValue: "Valor",
  affected: "Afectados",
  typePercent: "% Porcentaje",
  typeFixed: "$ Monto Fijo",
  affectedProducts: "{count} productos afectados",
  custom: "Personalizado",
  operator: "Operador",
  viewDetails: "Ver Detalles",
  hideDetails: "Ocultar detalles",
  historyEmpty: "No hay historial de ajustes de precios",
  offlineAdjustNote: "Sin conexión: los ajustes de precio requieren conexión.",
  offlineHistoryNote: "Sin conexión: mostrando historial guardado.",
  confirmTitle: "Confirmar Ajuste de Precios",
  apply: "Aplicar",
  cancel: "Cancelar",
  retry: "Reintentar",
  loading: "Cargando...",
  refresh: "Actualizar",
  loadError: "No se pudieron cargar los datos.",
  invalidValue: "Valor inválido",
  negativePrice: "El nuevo precio no puede ser menor que 0",
  zeroAdjustment: "El valor del ajuste no puede ser 0",
  discardTitle: "Cambios sin guardar",
  discardMessage: "Hay cambios sin guardar. ¿Descartar?",
  discardConfirm: "Descartar",
});

const activeTab = ref("selection");
const applying = ref(false);
const confirmVisible = ref(false);
const confirmMode = ref("selection");
const confirmDiscard = ref(false);

const selected = ref([]);
const searchQuery = ref("");
const debouncedSearchQuery = ref("");
let searchTimeout = null;

const massive = ref({ category: "ALL", type: "percent", value: "" });
const expandedHistoryIds = ref([]);
const isDirty = computed(
  () => selected.value.length > 0 || String(massive.value.value ?? "").trim() !== "",
);

function guardClose() {
  if (applying.value) return false;
  if (isDirty.value) {
    confirmDiscard.value = true;
    return false;
  }
  return true;
}


function confirmDiscardClose() {
  confirmDiscard.value = false;
  emit("close");
}

const getErrorMessage = (err) =>
  typeof err?.message === "string" && err.message
    ? err.message
    : localize("No se pudieron cargar los datos.");

const searchQueryObj = useQuery({
  queryKey: computed(() => [
    "mobile",
    "price-adjust-search",
    debouncedSearchQuery.value.trim(),
  ]),
  enabled: computed(() => props.open && canManage.value && activeTab.value === "selection"),
  queryFn: async () => {
    const params = new URLSearchParams({ page: "1", page_size: "20" });
    const q = debouncedSearchQuery.value.trim();
    if (q) params.set("q", q);
    const res = await fetchMobileCached(`/api/products/paginated?${params.toString()}`, { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    return (Array.isArray(res.data?.items) ? res.data.items : []).slice(0, 20);
  },
});

const searchResults = computed(() => searchQueryObj.data.value || []);
const searchLoaded = computed(() => searchQueryObj.data.value !== undefined);
const searchLoading = computed(() => searchQueryObj.isFetching.value);
const searchError = computed(() =>
  searchQueryObj.isError.value ? getErrorMessage(searchQueryObj.error.value) : "",
);

const categoriesQueryObj = useQuery({
  queryKey: ["mobile", "price-adjust-categories"],
  enabled: computed(() => props.open && canManage.value && activeTab.value === "massive"),
  queryFn: async () => {
    const res = await fetchMobileCached("/api/categories", { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    return Array.isArray(res.data) ? res.data : [];
  },
});

const categories = computed(() => categoriesQueryObj.data.value || []);
const categoriesError = computed(() =>
  categoriesQueryObj.isError.value ? getErrorMessage(categoriesQueryObj.error.value) : "",
);

const affectedCountQueryObj = useQuery({
  queryKey: computed(() => [
    "mobile",
    "price-adjust-affected-count",
    massive.value.category,
  ]),
  enabled: computed(() => props.open && canManage.value && activeTab.value === "massive"),
  queryFn: async () => {
    const params = new URLSearchParams({ page: "1", page_size: "1" });
    if (massive.value.category !== "ALL") params.set("category", massive.value.category);
    const res = await fetchMobileCached(`/api/products/paginated?${params.toString()}`, { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    return Number(res.data?.total ?? 0);
  },
});

const affectedCount = computed(() =>
  affectedCountQueryObj.data.value === undefined ? null : affectedCountQueryObj.data.value,
);
const affectedLoading = computed(() => affectedCountQueryObj.isFetching.value);
const affectedError = computed(() =>
  affectedCountQueryObj.isError.value ? getErrorMessage(affectedCountQueryObj.error.value) : "",
);

const historyQueryObj = useQuery({
  queryKey: ["mobile", "price-adjust-history"],
  enabled: computed(() => props.open && canViewHistory.value && activeTab.value === "history"),
  queryFn: async () => {
    const res = await fetchMobileCached("/api/parts/price-history?limit=50", { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    return Array.isArray(res.data) ? res.data : [];
  },
});

const historyLogs = computed(() => historyQueryObj.data.value || []);
const historyLoading = computed(() => historyQueryObj.isFetching.value);
const historyError = computed(() =>
  historyQueryObj.isError.value ? getErrorMessage(historyQueryObj.error.value) : "",
);

const tabOptions = computed(() => {
  const options = [];
  if (canManage.value) {
    options.push({ key: "selection", label: labels.tabSelection });
    options.push({ key: "massive", label: labels.tabMassive });
  }
  if (canViewHistory.value) {
    options.push({ key: "history", label: labels.tabHistory });
  }
  return options;
});

const sheetTitle = computed(() => {
  if (!canManage.value && canViewHistory.value) return labels.historyTitle;
  return labels.title;
});

const offlineNote = computed(() => {
  if (activeTab.value === "history" || !canManage.value) return labels.offlineHistoryNote;
  return labels.offlineAdjustNote;
});

const categoryOptions = computed(() => {
  const options = [{ value: "ALL", label: localize("Todas las Categorías") }];
  categories.value.forEach((cat) => {
    if (cat?.name) options.push({ value: cat.name, label: displayProductCategory(cat.name, localize("General")) });
  });
  return options;
});

function parseNumeric(value) {
  const text = String(value ?? "").trim().replace(",", ".");
  if (!text) return null;
  const n = Number(text);
  return Number.isFinite(n) ? n : null;
}

function round2(value) {
  return Math.round((Number(value) || 0) * 100) / 100;
}

function isRowPriceValid(row) {
  if (!row?.part || row.priceError) return false;
  const value = parseNumeric(row.newPrice);
  return value !== null && value >= 0;
}

const validSelectedRows = computed(() => selected.value.filter(isRowPriceValid));
const hasInvalidSelected = computed(() => selected.value.some((row) => Boolean(row.priceError)));

const selectionApplyText = computed(() =>
  localizeTemplate("Aplicar precios ({count})", { count: validSelectedRows.value.length }),
);

const canApplySelection = computed(
  () => canManage.value
    && isMobileOnline.value
    && !applying.value
    && validSelectedRows.value.length > 0
    && !hasInvalidSelected.value,
);

const massiveParsedValue = computed(() => parseNumeric(massive.value.value));

const massiveValueError = computed(() => {
  if (!String(massive.value.value ?? "").trim()) return "";
  const value = massiveParsedValue.value;
  if (value === null) return labels.invalidValue;
  if (value === 0) return labels.zeroAdjustment;
  return "";
});

const canApplyMassive = computed(
  () => canManage.value
    && isMobileOnline.value
    && !applying.value
    && !massiveValueError.value
    && massiveParsedValue.value !== null
    && massiveParsedValue.value !== 0
    && !affectedLoading.value
    && !affectedError.value
    && Number(affectedCount.value) > 0,
);

const massiveApplyText = computed(() => {
  const count = affectedCount.value ?? 0;
  return `${labels.applyCategory} (${count})`;
});

const confirmMessage = computed(() => {
  if (confirmMode.value === "massive") {
    const categoryLabel = categoryOptions.value.find((opt) => opt.value === massive.value.category)?.label
      || massive.value.category
      || localize("Todas las Categorías");
    return localizeTemplate("¿Aplicar un ajuste de {adjustment} a {count} productos ({category})?", {
      adjustment: adjustmentText(massive.value.type, massiveParsedValue.value),
      count: affectedCount.value ?? 0,
      category: categoryLabel,
    });
  }
  return localizeTemplate("¿Guardar los nuevos precios para los {count} productos seleccionados?", {
    count: validSelectedRows.value.length,
  });
});

const showFooter = computed(() => canManage.value && activeTab.value !== "history");

const historyRows = computed(() =>
  historyLogs.value.map((log) => ({ ...log, _details: parseHistoryDetails(log) })),
);

function adjustmentText(type, value) {
  const n = Number(value) || 0;
  if (!n) return type === "percent" ? "0%" : formatMoney(0);
  const sign = n > 0 ? "+" : "-";
  const abs = Math.abs(n);
  if (type === "percent") return `${sign}${abs}%`;
  return `${sign}${formatMoney(abs)}`;
}

function historyAdjustmentLabel(log) {
  if (log?.adjustment_type === "percent") return adjustmentText("percent", log.adjustment_value);
  if (log?.adjustment_type === "fixed") return adjustmentText("fixed", log.adjustment_value);
  return labels.custom;
}

function affectedCountText(count) {
  const total = Number(count || 0);
  if (total === 1) return localize("1 producto afectado");
  return localizeTemplate("{count} productos afectados", { count: total });
}

function parseHistoryDetails(log) {
  const raw = log?.details;
  if (Array.isArray(raw)) return raw;
  if (typeof raw !== "string" || !raw.trim()) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function isHistoryExpanded(id) {
  return expandedHistoryIds.value.includes(id);
}

function toggleHistoryDetails(id) {
  expandedHistoryIds.value = isHistoryExpanded(id)
    ? expandedHistoryIds.value.filter((item) => item !== id)
    : [...expandedHistoryIds.value, id];
}

function loadSearchResults(query) {
  if (!canManage.value) return;
  const next = String(query ?? "");
  if (debouncedSearchQuery.value !== next) {
    debouncedSearchQuery.value = next;
    return;
  }
  return searchQueryObj.refetch();
}

function handleSearchInput() {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    debouncedSearchQuery.value = searchQuery.value;
  }, 350);
}

function clearSearch() {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  debouncedSearchQuery.value = "";
}

function addProduct(part) {
  if (!part?.id) return;
  if (selected.value.some((row) => row.part?.id === part.id)) {
    showToast(localize("Este producto ya está en la lista"), "warning");
    return;
  }
  selected.value.push({
    part: { ...part },
    percent: "",
    newPrice: "",
    priceError: "",
  });
}

function removeSelected(partId) {
  selected.value = selected.value.filter((row) => row.part?.id !== partId);
}

function onPercentInput(row) {
  const raw = String(row.percent ?? "").trim();
  if (!raw) {
    row.newPrice = "";
    row.priceError = "";
    return;
  }
  const pct = parseNumeric(raw);
  if (pct === null) {
    row.newPrice = "";
    row.priceError = localize("Valor inválido");
    return;
  }
  const current = Number(row.part?.price) || 0;
  const next = round2(current * (1 + pct / 100));
  if (next < 0) {
    row.newPrice = "";
    row.priceError = localize("El nuevo precio no puede ser menor que 0");
    return;
  }
  row.newPrice = String(next);
  row.priceError = "";
}

function onPriceInput(row) {
  const raw = String(row.newPrice ?? "").trim();
  if (raw && row.percent !== "") row.percent = "";
  if (!raw) {
    row.priceError = "";
    return;
  }
  const value = parseNumeric(raw);
  if (value === null) {
    row.priceError = localize("Valor inválido");
    return;
  }
  if (value < 0) {
    row.priceError = localize("El nuevo precio no puede ser menor que 0");
    return;
  }
  row.priceError = "";
}

function loadAffectedCount() {
  if (!canManage.value || activeTab.value !== "massive") return;
  return affectedCountQueryObj.refetch();
}

function loadHistory(force = false) {
  if (!canViewHistory.value) return;
  if (force) return historyQueryObj.refetch();
}

function handleTabChange(tab) {
  if (tab === activeTab.value) return;
  activeTab.value = tab;
  if (tab === "history") {
    loadHistory(true);
  }
}

function askApplySelection() {
  if (!canApplySelection.value) return;
  confirmMode.value = "selection";
  confirmVisible.value = true;
}

function askApplyMassive() {
  if (!canApplyMassive.value) return;
  confirmMode.value = "massive";
  confirmVisible.value = true;
}

async function executeApply() {
  if (applying.value) return;
  confirmVisible.value = false;
  const mode = confirmMode.value;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: los ajustes de precio requieren conexión."), "error");
    return;
  }

  let payload;
  if (mode === "selection") {
    if (!canApplySelection.value) return;
    const customPrices = {};
    validSelectedRows.value.forEach((row) => {
      customPrices[String(row.part.id)] = parseNumeric(row.newPrice);
    });
    payload = { custom_prices: customPrices, type: "custom", value: 0 };
  } else {
    if (!canApplyMassive.value) return;
    payload = { category: massive.value.category, type: massive.value.type, value: massiveParsedValue.value };
  }

  applying.value = true;
  try {
    const res = await apiFetch("/api/products/batch-price", {
      method: "POST",
      body: JSON.stringify(payload),
      silent: true,
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json().catch(() => ({ updated: 0 }));
    const updated = Number(data?.updated || 0);
    showToast(localizeTemplate("Ajuste aplicado a {n} productos", { n: updated }), "success");
    emit("applied", updated);
    queryClient.invalidateQueries({ queryKey: ["mobile", "price-adjust-history"] });
    if (mode === "selection") {
      selected.value = [];
      searchQuery.value = "";
      if (debouncedSearchQuery.value !== "") {
        debouncedSearchQuery.value = "";
      } else {
        searchQueryObj.refetch();
      }
    } else {
      massive.value.value = "";
      loadAffectedCount();
    }
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    applying.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      if (searchTimeout) {
        clearTimeout(searchTimeout);
        searchTimeout = null;
      }
      confirmVisible.value = false;
      confirmDiscard.value = false;
      expandedHistoryIds.value = [];
      return;
    }
    selected.value = [];
    searchQuery.value = "";
    debouncedSearchQuery.value = "";
    massive.value = { category: "ALL", type: "percent", value: "" };
    expandedHistoryIds.value = [];
    confirmVisible.value = false;
    confirmDiscard.value = false;
    activeTab.value = canManage.value ? "selection" : "history";
    if (activeTab.value === "selection") {
      searchQueryObj.refetch();
    } else if (activeTab.value === "history") {
      loadHistory(true);
    }
  },
  { immediate: true },
);

onDeactivated(() => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  if (!applying.value) emit("close");
});

onUnmounted(() => {
  if (searchTimeout) clearTimeout(searchTimeout);
});
</script>
