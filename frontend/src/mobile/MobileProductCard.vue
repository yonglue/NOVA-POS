<template>
  <div
    :role="selectionMode ? 'checkbox' : 'button'"
    :aria-checked="selectionMode ? selected : undefined"
    :data-selected="selectionMode ? (selected ? 'true' : 'false') : undefined"
    tabindex="0"
    data-testid="part-card"
    class="relative flex cursor-pointer flex-col rounded-xl border bg-surface p-2.5 shadow-sm transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
    :class="selectionMode && selected ? 'border-accent bg-accent/5 ring-2 ring-accent/25' : 'border-line'"
    @click="$emit('select', part)"
    @keydown.enter.prevent="$emit('select', part)"
    @keydown.space.prevent="$emit('select', part)"
  >
    <div class="flex items-start justify-between gap-3">
      <div class="flex min-w-0 flex-1 items-start gap-2.5">
        <span
          v-if="selectionMode"
          class="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border-2 transition-colors"
          :class="selected ? 'border-accent bg-accent text-white' : 'border-line bg-surface'"
          data-testid="part-select-box"
        >
          <Check v-if="selected" :size="13" :stroke-width="3" />
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex min-w-0 items-center gap-1.5">
            <span class="truncate font-mono text-[11px] font-bold text-muted">{{ part.code }}</span>
            <MobileBadge v-if="hasBrandBadge" tone="accent">{{ part.brand }}</MobileBadge>
          </div>
          <h3 class="mt-1 line-clamp-2 text-sm font-bold leading-snug text-primary">{{ part.name }}</h3>
        </div>
      </div>
      <div class="flex max-w-[48%] shrink-0 flex-col items-end text-right">
        <p class="text-[10px] font-bold uppercase leading-none tracking-wider text-muted">{{ labels.stock }}</p>
        <p class="mt-1 max-w-full break-words font-mono text-sm font-black leading-tight tabular-nums" :class="stockClass">{{ formatStockBreakdown(part) }}</p>
        <span
          v-if="lowStock"
          class="mt-1 inline-flex items-center gap-0.5 rounded-md bg-warning/10 px-1.5 py-0.5 text-[10px] font-black leading-none text-warning"
        >
          <AlertTriangle :size="9" /> {{ labels.lowStockBadge }}
        </span>
      </div>
    </div>
    <div class="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <span class="inline-flex min-w-0 items-baseline gap-1">
        <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.regular }}</span>
        <span class="truncate font-mono text-[13px] font-black tabular-nums text-primary" :title="formatMoney(part.price)">{{ formatMoney(part.price) }}</span>
      </span>
      <span v-if="Number(part.mayor2_price) > 0" class="inline-flex min-w-0 items-baseline gap-1">
        <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.mayor2 }}</span>
        <span class="truncate font-mono text-[13px] font-black tabular-nums text-info" :title="formatMoney(part.mayor2_price)">{{ formatMoney(part.mayor2_price) }}</span>
      </span>
      <span v-if="Number(part.mayorista_price) > 0" class="inline-flex min-w-0 items-baseline gap-1">
        <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.mayor }}</span>
        <span class="truncate font-mono text-[13px] font-black tabular-nums text-success" :title="formatMoney(part.mayorista_price)">{{ formatMoney(part.mayorista_price) }}</span>
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { AlertTriangle, Check } from "lucide-vue-next";
import { formatMoney } from "../utils/money";
import { formatStockBreakdown } from "../utils/packaging";
import MobileBadge from "./ui/MobileBadge.vue";

const props = defineProps({
  part: { type: Object, required: true },
  labels: { type: Object, required: true },
  selectionMode: { type: Boolean, default: false },
  selected: { type: Boolean, default: false },
});
defineEmits(["select"]);

const reorderPoint = computed(() => Math.max(Number(props.part?.min_stock) || 0, 5));
const lowStock = computed(() => {
  const stock = Number(props.part?.stock || 0);
  return stock > 0 && stock <= reorderPoint.value;
});
const stockClass = computed(() => {
  const stock = Number(props.part?.stock || 0);
  if (stock <= 0) return "text-danger";
  return lowStock.value ? "text-warning" : "text-success";
});
const hasBrandBadge = computed(() => {
  const brand = String(props.part?.brand || "").trim();
  return Boolean(brand) && brand.toUpperCase() !== "GENERAL";
});
</script>
