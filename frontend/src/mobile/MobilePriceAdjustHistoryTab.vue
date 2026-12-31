<template>
  <div v-if="loading && rows.length === 0" class="flex flex-col items-center gap-2 py-10 text-muted">
    <Loader2 :size="20" class="animate-spin" />
    <span class="text-xs font-semibold">{{ labels.loading }}</span>
  </div>

  <div
    v-else-if="error && rows.length === 0"
    class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center"
  >
    <p class="text-xs font-semibold text-danger">{{ error }}</p>
    <MobileButton variant="secondary" size="sm" class="mt-2" @click="emit('retry')">
      <RotateCcw :size="14" />
      {{ labels.retry }}
    </MobileButton>
  </div>

  <MobileEmpty v-else-if="rows.length === 0" :text="labels.historyEmpty" />

  <template v-else>
    <article
      v-for="log in rows"
      :key="log.id"
      class="rounded-xl border border-line bg-surface p-3 shadow-sm"
      data-testid="mobile-price-history-row"
    >
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0 flex-1">
          <p class="truncate font-mono text-[11px] font-semibold text-muted">{{ log.timestamp }}</p>
          <p class="mt-0.5 truncate text-[11px] font-semibold text-secondary">{{ labels.operator }}: {{ log.operator }}</p>
        </div>
        <MobileBadge :tone="log.adjustment_type === 'custom' ? 'neutral' : 'accent'" class="shrink-0">
          {{ adjustmentLabel(log) }}
        </MobileBadge>
      </div>

      <div class="mt-2 flex items-center justify-between gap-2">
        <p class="text-[11px] font-semibold text-muted">{{ affectedCountText(log.affected_count) }}</p>
        <button
          v-if="log._details.length > 0"
          type="button"
          class="inline-flex h-9 shrink-0 items-center gap-1 rounded-lg px-2 text-[11px] font-bold text-accent active:scale-95"
          data-testid="mobile-price-history-toggle"
          @click="emit('toggle', log.id)"
        >
          {{ isExpanded(log.id) ? labels.hideDetails : labels.viewDetails }}
          <ChevronDown :size="14" :class="isExpanded(log.id) ? 'rotate-180' : ''" />
        </button>
      </div>

      <div
        v-if="isExpanded(log.id) && log._details.length > 0"
        class="mt-2 space-y-1.5 border-t border-line/60 pt-2"
        data-testid="mobile-price-history-details"
      >
        <div
          v-for="(detail, index) in log._details"
          :key="index"
          class="rounded-lg bg-surface-raised px-2.5 py-2"
        >
          <p class="break-words text-xs font-bold text-primary">{{ detail.name || detail.code || "—" }}</p>
          <p v-if="detail.code" class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ detail.code }}</p>
          <p class="mt-1 flex items-center justify-end gap-1.5 font-mono text-xs font-bold tabular-nums">
            <span class="text-muted line-through">{{ formatMoney(detail.old_price) }}</span>
            <span class="text-muted">→</span>
            <span class="text-success">{{ formatMoney(detail.new_price) }}</span>
          </p>
        </div>
      </div>
    </article>
  </template>
</template>

<script setup>
import { ChevronDown, Loader2, RotateCcw } from "lucide-vue-next";
import { formatMoney } from "../utils/money";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";

const props = defineProps({
  rows: { type: Array, required: true },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
  expandedIds: { type: Array, required: true },
  adjustmentLabel: { type: Function, required: true },
  affectedCountText: { type: Function, required: true },
  labels: { type: Object, required: true },
});

const emit = defineEmits(["retry", "toggle"]);

const isExpanded = (id) => props.expandedIds.includes(id);
</script>
