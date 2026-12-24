<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="px-4 pb-4 pt-3"
    @close="$emit('close')"
  >
    <div class="space-y-3">
      <div class="rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobilePeriodPicker
          :preset="periodPreset"
          :start-date="startDate"
          :end-date="endDate"
          :show-range-label="false"
          @change="onPeriodChange"
        />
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
            data-testid="audit-records-period-badge"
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
          v-for="record in items"
          :key="record.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="inventory-audit-row"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="font-mono text-[11px] font-semibold text-muted">{{ formatInventoryLocalTimestamp(record.created_at) }}</p>
              <p class="mt-1 truncate text-sm font-bold text-primary">{{ record.username || "—" }}</p>
            </div>
            <MobileBadge :tone="record.changed_count === 0 ? 'success' : 'warning'">
              {{ record.changed_count === 0 ? labels.noDiff : auditChangedLabel(record.changed_count) }}
            </MobileBadge>
          </div>

          <div v-if="record.counted_count != null" class="mt-3 grid grid-cols-3 gap-2">
            <div class="rounded-lg bg-surface-raised px-2 py-2 text-center">
              <p class="font-mono text-base font-black leading-none text-primary">{{ record.counted_count }}</p>
              <p class="mt-1 text-[10px] font-semibold text-muted">{{ labels.counted }}</p>
            </div>
            <div class="rounded-lg bg-surface-raised px-2 py-2 text-center">
              <p class="font-mono text-base font-black leading-none" :class="record.changed_count ? 'text-warning' : 'text-success'">{{ record.changed_count }}</p>
              <p class="mt-1 text-[10px] font-semibold text-muted">{{ labels.changed }}</p>
            </div>
            <div class="rounded-lg bg-surface-raised px-2 py-2 text-center">
              <p class="font-mono text-base font-black leading-none text-primary">{{ record.unchanged_count }}</p>
              <p class="mt-1 text-[10px] font-semibold text-muted">{{ labels.unchanged }}</p>
            </div>
          </div>

          <div class="mt-2.5 space-y-1 border-t border-line/60 pt-2.5 text-[11px] leading-relaxed text-secondary">
            <p v-if="record.reason"><span class="text-muted">{{ labels.reason }}:</span> {{ record.reason }}</p>
            <p v-if="record.notes"><span class="text-muted">{{ labels.notes }}:</span> {{ record.notes }}</p>
            <p v-if="record.batch_no" class="truncate font-mono text-[10px] text-muted">{{ labels.batch }}: {{ record.batch_no }}</p>
            <p v-if="record.counted_count == null && record.details" class="text-muted">{{ record.details }}</p>
          </div>

          <div v-if="record.items?.length" class="mt-3 space-y-2 border-t border-line/60 pt-2.5">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.adjustments }}</p>
            <div
              v-for="line in record.items"
              :key="line.id"
              class="flex items-start justify-between gap-3 rounded-lg bg-surface-raised px-2.5 py-2"
            >
              <div class="min-w-0 flex-1">
                <p class="truncate text-xs font-bold text-primary">{{ line.name || "—" }}</p>
                <p class="truncate font-mono text-[10px] text-muted">{{ line.code || "—" }}</p>
                <p v-if="line.reason" class="mt-0.5 line-clamp-2 text-[10px] text-muted">{{ line.reason }}</p>
              </div>
              <div class="shrink-0 text-right">
                <p class="font-mono text-sm font-black text-warning">{{ inventorySignedQty(line) }}</p>
                <p class="mt-0.5 text-[10px] font-semibold text-muted">
                  {{ labels.balance }}: <span class="font-mono font-black text-primary">{{ formatQty(line.balance_after) }}</span>
                </p>
              </div>
            </div>
          </div>
        </article>

        <p v-if="loading && items.length > 0" class="flex items-center justify-center gap-1.5 py-2 text-[11px] font-semibold text-muted">
          <Loader2 :size="13" class="animate-spin" />
          {{ labels.loading }}
        </p>
        <p v-else-if="errorMessage" class="py-2 text-center text-[11px] font-semibold text-danger">{{ errorMessage }}</p>
        <div v-if="hasMore" ref="sentinelEl" class="h-px" aria-hidden="true"></div>
        <p v-else class="py-4 text-center text-[11px] font-semibold text-muted">{{ labels.noMore }}</p>
      </template>
    </div>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, nextTick, onDeactivated, onUnmounted, ref, watch } from "vue";
import { CalendarDays, Loader2, RotateCcw, WifiOff } from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import { localizeReactive, localizeTemplate, useI18n } from "../composables/useI18n";
import { formatCompactPeriodRange } from "./dateFormat";
import { fetchMobileCached } from "./offline";
import { readApiError } from "../utils/api";
import { formatQty } from "../utils/quantity";
import { formatInventoryLocalTimestamp, inventorySignedQty } from "./inventoryFormat";

const props = defineProps({ open: { type: Boolean, default: false } });
defineEmits(["close"]);

const labels = localizeReactive({
  title: "Registros de conteo",
  listTitle: "Conteos",
  total: "Total",
  loading: "Cargando conteos...",
  empty: "No hay conteos en este período.",
  noMore: "No hay más conteos.",
  offlineCache: "Sin conexión: mostrando conteos guardados.",
  noDiff: "Sin diferencias",
  counted: "Contados",
  changed: "Ajustados",
  unchanged: "Sin diferencia",
  reason: "Motivo",
  notes: "Nota",
  batch: "Lote",
  adjustments: "Ajustes",
  balance: "Saldo",
});

const PAGE_SIZE = 20;
const { currentLang } = useI18n();
const periodPreset = ref("all");
const startDate = ref("");
const endDate = ref("");
const periodLabel = computed(() => {
  if (periodPreset.value === "all") return "";
  return formatCompactPeriodRange(startDate.value, endDate.value, currentLang.value);
});
const items = ref([]);
const total = ref(0);
const loading = ref(false);
const fromCache = ref(false);
const errorMessage = ref("");
const sentinelEl = ref(null);
let requestSeq = 0;
let observer = null;

const hasMore = computed(() => items.value.length < total.value);

function auditChangedLabel(count) {
  return localizeTemplate("{n} ajustados", { n: count ?? 0 });
}

function buildUrl(offset) {
  const params = new URLSearchParams();
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", String(offset));
  if (startDate.value) params.set("start_date", startDate.value);
  if (endDate.value) params.set("end_date", endDate.value);
  return `/api/inventory/audits?${params.toString()}`;
}

async function load(reset = false) {
  if (!props.open) return;
  const offset = reset ? 0 : items.value.length;
  if (!reset && (loading.value || !hasMore.value)) return;
  const seq = ++requestSeq;
  loading.value = true;
  errorMessage.value = "";
  try {
    const res = await fetchMobileCached(buildUrl(offset));
    if (seq !== requestSeq) return;
    if (!res?.ok) {
      errorMessage.value = readApiError(res?.response) || localizeTemplate("No se pudieron cargar los conteos.");
      return;
    }
    const data = res.data || {};
    const pageItems = Array.isArray(data.items) ? data.items : [];
    items.value = reset ? pageItems : [...items.value, ...pageItems];
    total.value = Number(data.total) || 0;
    fromCache.value = Boolean(res.fromCache);
  } catch {
    if (seq === requestSeq) errorMessage.value = localizeTemplate("No se pudieron cargar los conteos.");
  } finally {
    if (seq === requestSeq) {
      loading.value = false;
      nextTick(setupObserver);
    }
  }
}

function onPeriodChange({ preset, start, end }) {
  periodPreset.value = preset;
  startDate.value = start || "";
  endDate.value = end || "";
  load(true);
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

watch(
  () => props.open,
  (open) => {
    if (open) {
      load(true);
    } else {
      teardownObserver();
      errorMessage.value = "";
    }
  },
);

onDeactivated(() => teardownObserver());
onUnmounted(() => teardownObserver());
</script>
