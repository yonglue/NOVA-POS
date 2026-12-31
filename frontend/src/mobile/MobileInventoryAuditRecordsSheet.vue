<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="p-4"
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
        <div v-else-if="errorMessage" class="flex flex-col items-center gap-1.5 py-2 text-center">
          <p class="text-[11px] font-semibold text-danger">{{ errorMessage }}</p>
          <MobileButton variant="secondary" size="sm" class="!px-3" data-testid="inventory-audits-load-retry" @click="retryLoad">
            <RotateCcw :size="13" />
            {{ $tv("Reintentar") }}
          </MobileButton>
        </div>
        <div v-if="hasMore" ref="sentinelEl" class="h-px" aria-hidden="true"></div>
        <p v-else class="py-4 text-center text-[11px] font-semibold text-muted">{{ labels.noMore }}</p>
      </template>
    </div>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, nextTick, onDeactivated, onUnmounted, ref, watch } from "vue";
import { useInfiniteQuery } from "@tanstack/vue-query";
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
const sentinelEl = ref(null);
let observer = null;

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

const auditsQuery = useInfiniteQuery({
  queryKey: computed(() => [
    "mobile",
    "inventory-audits",
    startDate.value,
    endDate.value,
  ]),
  enabled: computed(() => props.open),
  initialPageParam: 0,
  queryFn: async ({ pageParam }) => {
    const res = await fetchMobileCached(buildUrl(pageParam));
    if (!res?.ok) {
      throw new Error(
        readApiError(res?.response) || localizeTemplate("No se pudieron cargar los conteos."),
      );
    }
    const data = res.data || {};
    return {
      items: Array.isArray(data.items) ? data.items : [],
      total: Number(data.total) || 0,
      fromCache: Boolean(res.fromCache),
    };
  },
  getNextPageParam: (lastPage, allPages) => {
    const loaded = allPages.reduce((sum, page) => sum + page.items.length, 0);
    return loaded < lastPage.total ? loaded : undefined;
  },
});

const items = computed(() =>
  (auditsQuery.data.value?.pages || []).flatMap((page) => page.items),
);
const total = computed(() => {
  const pages = auditsQuery.data.value?.pages || [];
  return pages.length ? pages[pages.length - 1].total : 0;
});
const fromCache = computed(() => {
  const pages = auditsQuery.data.value?.pages || [];
  return pages.length ? pages[pages.length - 1].fromCache : false;
});
const loading = computed(
  () => auditsQuery.isPending.value || auditsQuery.isFetchingNextPage.value,
);
const errorMessage = computed(() => {
  if (!auditsQuery.isError.value) return "";
  return auditsQuery.error.value?.message || localizeTemplate("No se pudieron cargar los conteos.");
});
const hasMore = computed(() => Boolean(auditsQuery.hasNextPage.value));

async function load(reset = false) {
  if (!props.open) return;
  if (reset) {
    await auditsQuery.refetch();
  } else if (!loading.value && hasMore.value) {
    await auditsQuery.fetchNextPage();
  }
  nextTick(setupObserver);
}

function retryLoad() {
  if (auditsQuery.isFetchNextPageError?.value) return load(false);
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
      nextTick(setupObserver);
    } else {
      teardownObserver();
    }
  },
);

onDeactivated(() => teardownObserver());
onUnmounted(() => teardownObserver());
</script>
