<template>
  <!-- 入库 / 出库清单 -->
  <template v-if="opsMode === 'in' || opsMode === 'out'">
    <div class="flex items-center justify-between gap-2">
      <MobileSectionTitle :title="opsMode === 'in' ? labels.inListTitle : labels.outListTitle" />
      <MobileButton v-if="lines.length > 0" variant="ghost" size="sm" @click="emit('clear-lines')">
        {{ labels.clear }}
      </MobileButton>
    </div>
    <div
      v-if="lines.length === 0"
      class="rounded-xl border border-dashed border-line bg-surface-muted px-4 py-8 text-center text-xs font-medium text-muted"
    >
      {{ opsMode === 'in' ? labels.inEmpty : labels.outEmpty }}
    </div>
    <div v-else class="space-y-2.5">
      <div
        v-for="line in lines"
        :key="line.part.id"
        class="rounded-xl border border-line bg-surface p-3 shadow-sm"
        data-testid="inventory-op-line"
      >
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0 flex-1">
            <p class="truncate font-mono text-[10px] text-muted">{{ line.part.code }}</p>
            <p class="mt-0.5 line-clamp-2 text-sm font-bold leading-tight text-primary">{{ line.part.name }}</p>
          </div>
          <button
            type="button"
            class="-mr-1 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-muted transition-colors active:bg-surface-muted active:text-danger"
            :aria-label="$tv('Quitar producto')"
            @click="emit('remove-line', line.part.id)"
          >
            <Trash2 :size="17" />
          </button>
        </div>
        <div class="mt-2 flex items-end justify-between gap-3">
          <div class="min-w-0 text-[11px] text-muted">
            <p>
              {{ labels.stock }}:
              <span class="font-mono font-black text-primary">{{ formatStockBreakdown(line.part) }}</span>
            </p>
            <p class="mt-0.5 font-semibold" :class="stockAfter(line) < 0 ? 'text-danger' : 'text-success'">
              {{ labels.after }}: <span class="font-mono font-black">{{ formatQty(stockAfter(line)) }} {{ unitLabel(line.part, stockAfter(line)) }}</span>
            </p>
          </div>
          <div class="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              class="flex h-10 w-10 items-center justify-center rounded-full border border-line bg-surface-raised text-primary transition-transform active:scale-95 disabled:opacity-40"
              :disabled="line.quantity <= 1"
              :aria-label="$tv('Disminuir')"
              @click="emit('step-line', line, -1)"
            >
              <Minus :size="16" />
            </button>
            <input
              :value="formatQty(line.quantity)"
              :inputmode="allowsDecimalQty(line.part) ? 'decimal' : 'numeric'"
              class="h-10 w-16 rounded-xl border border-line bg-surface px-2 text-center font-mono text-sm font-black tabular-nums text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
              :aria-label="$tv('Cantidad')"
              @focus="$event.target.select()"
              @change="emit('set-line-qty', line, $event.target.value)"
            />
            <button
              type="button"
              class="flex h-10 w-10 items-center justify-center rounded-full border border-line bg-surface-raised text-primary transition-transform active:scale-95"
              :aria-label="$tv('Aumentar')"
              @click="emit('step-line', line, 1)"
            >
              <Plus :size="16" />
            </button>
          </div>
        </div>
      </div>
    </div>
  </template>

  <!-- 盘点 -->
  <template v-else-if="opsMode === 'count'">
    <div class="flex items-center justify-between gap-2">
      <MobileSectionTitle :title="labels.countTitle" />
      <MobileButton v-if="countEntries.length > 0" variant="ghost" size="sm" @click="emit('request-clear-count')">
        {{ labels.clear }}
      </MobileButton>
    </div>
    <div
      v-if="countEntries.length === 0"
      class="rounded-xl border border-dashed border-line bg-surface-muted px-4 py-8 text-center text-xs font-medium text-muted"
    >
      {{ labels.countEmpty }}
    </div>
    <div v-else class="space-y-2.5">
      <div
        v-for="entry in countEntries"
        :key="entry.part.id"
        class="rounded-xl border border-line bg-surface p-3 shadow-sm"
        data-testid="inventory-count-line"
      >
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0 flex-1">
            <p class="truncate font-mono text-[10px] text-muted">{{ entry.part.code }}</p>
            <p class="mt-0.5 line-clamp-2 text-sm font-bold leading-tight text-primary">{{ entry.part.name }}</p>
          </div>
          <button
            type="button"
            class="-mr-1 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-muted transition-colors active:bg-surface-muted active:text-danger"
            :aria-label="$tv('Quitar producto')"
            @click="emit('remove-count', entry.part.id)"
          >
            <Trash2 :size="17" />
          </button>
        </div>
        <div class="mt-2 flex items-end justify-between gap-3">
          <div class="min-w-0 text-[11px] text-muted">
            <p>
              {{ labels.system }}:
              <span class="font-mono font-black text-primary">{{ formatQty(entry.expected_stock) }} {{ unitLabel(entry.part, entry.expected_stock) }}</span>
            </p>
            <p class="mt-0.5 font-semibold" :class="auditLineDiff(entry) === 0 ? 'text-success' : 'text-warning-dark'">
              {{ diffLabel(entry) }}
            </p>
          </div>
          <div class="flex shrink-0 items-center gap-1.5">
            <label class="sr-only" :for="`count-actual-${entry.part.id}`">{{ labels.counted }}</label>
            <input
              :id="`count-actual-${entry.part.id}`"
              :value="formatQty(entry.actual_stock)"
              :inputmode="allowsDecimalQty(entry.part) ? 'decimal' : 'numeric'"
              class="h-10 w-16 rounded-xl border border-line bg-surface px-2 text-center font-mono text-sm font-black tabular-nums text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
              @focus="$event.target.select()"
              @change="emit('set-count-actual', entry, $event.target.value)"
            />
            <span class="shrink-0 whitespace-nowrap text-[10px] font-semibold text-muted">{{ unitLabel(entry.part, entry.actual_stock) }}</span>
          </div>
        </div>
      </div>
    </div>
  </template>
</template>

<script setup>
import { Minus, Plus, Trash2 } from "lucide-vue-next";
import { formatStockBreakdown } from "../utils/packaging";
import { allowsDecimalQty, formatQty } from "../utils/quantity";
import { auditLineDiff } from "./inventoryOps";
import MobileButton from "./ui/MobileButton.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";

defineProps({
  opsMode: { type: String, required: true },
  lines: { type: Array, default: () => [] },
  countEntries: { type: Array, default: () => [] },
  labels: { type: Object, required: true },
  stockAfter: { type: Function, required: true },
  unitLabel: { type: Function, required: true },
  diffLabel: { type: Function, required: true },
});

const emit = defineEmits([
  "clear-lines",
  "remove-line",
  "step-line",
  "set-line-qty",
  "request-clear-count",
  "remove-count",
  "set-count-actual",
]);
</script>
