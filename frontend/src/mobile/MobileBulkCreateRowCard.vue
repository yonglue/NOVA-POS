<template>
  <article
    class="overflow-hidden rounded-2xl border bg-surface shadow-sm"
    :class="status.type === 'error' ? 'border-danger/30' : status.type === 'existing' ? 'border-warning/30' : 'border-line'"
    :data-testid="`bulk-row-${index}`"
  >
    <button
      type="button"
      class="flex w-full items-start gap-2.5 p-3 text-left active:bg-surface-muted/60"
      :aria-expanded="expanded"
      :data-testid="`bulk-row-toggle-${index}`"
      @click="emit('toggle', row)"
    >
      <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-surface-muted font-mono text-[11px] font-black text-muted">{{ index + 1 }}</span>
      <span class="min-w-0 flex-1">
        <span class="block truncate text-sm font-bold text-primary">{{ row.name || row.code || labels.newRow }}</span>
        <span class="mt-1 flex flex-wrap items-center gap-1.5">
          <span class="truncate font-mono text-[10px] text-muted">{{ row.code || "—" }}</span>
          <span class="text-[10px] text-muted">· {{ displayProductBrand(row.brand, $tv("GENERAL")) }}</span>
          <MobileBadge :tone="badgeTone">{{ status.label }}</MobileBadge>
        </span>
      </span>
      <span class="shrink-0 text-right">
        <span class="block font-mono text-sm font-black tabular-nums text-accent">{{ formatMoney(parseBulkNum(row.price) || 0) }}</span>
        <ChevronDown :size="16" class="mt-1 inline-block text-muted transition-transform" :class="expanded ? 'rotate-180' : ''" />
      </span>
    </button>

    <div v-if="expanded" class="space-y-3 border-t border-line px-3 py-3" :data-testid="`bulk-row-editor-${index}`">
      <p
        v-if="status.detail"
        class="rounded-lg px-2.5 py-2 text-[11px] font-semibold leading-relaxed"
        :class="status.type === 'existing' ? 'bg-warning/10 text-warning-dark' : 'bg-danger/10 text-danger'"
      >
        {{ status.detail }}
      </p>

      <div class="grid grid-cols-2 gap-3">
        <div class="col-span-2">
          <label :for="`bulk-code-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.code }} *</label>
          <input
            :id="`bulk-code-${row.uid}`"
            v-model="modelRow.code"
            type="text"
            spellcheck="false"
            autocapitalize="characters"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold uppercase text-primary outline-none focus:border-accent"
            :data-testid="`bulk-code-${index}`"
            @blur="emit('normalize-code', row)"
          />
        </div>
        <div class="col-span-2">
          <label :for="`bulk-name-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.name }} *</label>
          <input
            :id="`bulk-name-${row.uid}`"
            v-model="modelRow.name"
            type="text"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
            :data-testid="`bulk-name-${index}`"
          />
        </div>
        <div>
          <label :for="`bulk-brand-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.brand }}</label>
          <input
            :id="`bulk-brand-${row.uid}`"
            v-model="modelRow.brand"
            type="text"
            spellcheck="false"
            autocapitalize="characters"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold uppercase text-primary outline-none focus:border-accent"
            @blur="emit('normalize-brand', row)"
          />
        </div>
        <div>
          <label :for="`bulk-category-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.category }}</label>
          <select
            :id="`bulk-category-${row.uid}`"
            v-model="modelRow.category"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent"
          >
            <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ displayProductCategory(cat, $tv("General")) }}</option>
          </select>
        </div>
        <div>
          <label :for="`bulk-unit-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.baseUnit }}</label>
          <select
            :id="`bulk-unit-${row.uid}`"
            v-model="modelRow.base_unit"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent"
          >
            <option v-for="unit in optionWith(unitOptions, row.base_unit)" :key="unit" :value="unit">{{ formatStockUnit(unit) }}</option>
          </select>
        </div>
        <div>
          <label :for="`bulk-pack-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packaging }}</label>
          <select
            :id="`bulk-pack-${row.uid}`"
            v-model="modelRow.packaging_unit"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent"
            @change="emit('packaging-change', row)"
          >
            <option value="">{{ $tv("Sin empaque") }}</option>
            <option v-for="pack in optionWith(packagingOptions, row.packaging_unit)" :key="pack" :value="pack">{{ formatStockUnit(pack) }}</option>
          </select>
        </div>
        <div>
          <label :for="`bulk-pack-qty-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packagingQty }}</label>
          <input
            :id="`bulk-pack-qty-${row.uid}`"
            v-model="modelRow.packaging_qty"
            type="number"
            min="1"
            step="1"
            :disabled="!row.packaging_unit"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-center font-mono text-sm font-bold text-primary outline-none focus:border-accent disabled:bg-surface-muted disabled:text-muted"
          />
        </div>
        <div>
          <label :for="`bulk-iva-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.iva }}</label>
          <select
            :id="`bulk-iva-${row.uid}`"
            v-model="modelRow.iva_pct"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 font-mono text-xs font-bold text-primary outline-none focus:border-accent"
          >
            <option v-for="iva in ivaOptions" :key="iva" :value="iva">{{ iva === "0" ? "0%" : iva + "%" }}</option>
          </select>
        </div>
        <template v-if="includeCost">
          <div>
            <label :for="`bulk-cost-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.cost }}</label>
            <input
              :id="`bulk-cost-${row.uid}`"
              v-model="modelRow.cost_price"
              type="text"
              inputmode="decimal"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              @input="emit('cost-input', row)"
            />
          </div>
          <div>
            <label :for="`bulk-margin-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.margin }}</label>
            <input
              :id="`bulk-margin-${row.uid}`"
              v-model="modelRow.margin_pct"
              type="text"
              inputmode="decimal"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              @input="emit('margin-input', row)"
            />
          </div>
        </template>
        <div class="col-span-2">
          <label :for="`bulk-price-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.price }} *</label>
          <input
            :id="`bulk-price-${row.uid}`"
            v-model="modelRow.price"
            type="text"
            inputmode="decimal"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-base font-black tabular-nums text-primary outline-none focus:border-accent"
            :data-testid="`bulk-price-${index}`"
            @input="emit('price-input', row)"
          />
        </div>
      </div>

      <MobileButton
        variant="ghost"
        size="sm"
        block
        class="!text-danger"
        :data-testid="`bulk-remove-${index}`"
        @click="emit('remove', index)"
      >
        <Trash2 :size="14" />
        {{ labels.removeRow }}
      </MobileButton>
    </div>
  </article>
</template>

<script setup>
import { computed } from "vue";
import { ChevronDown, Trash2 } from "lucide-vue-next";
import { formatMoney } from "../utils/money";
import { formatStockUnit } from "../utils/packaging";
import { displayProductBrand, displayProductCategory } from "../utils/productDisplay";
import { parseBulkNum } from "./bulkCreate";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";

const props = defineProps({
  row: { type: Object, required: true },
  index: { type: Number, required: true },
  expanded: { type: Boolean, default: false },
  status: { type: Object, required: true },
  includeCost: { type: Boolean, default: false },
  categoryOptions: { type: Array, required: true },
  unitOptions: { type: Array, required: true },
  packagingOptions: { type: Array, required: true },
  labels: { type: Object, required: true },
});

const emit = defineEmits([
  "toggle",
  "remove",
  "normalize-code",
  "normalize-brand",
  "packaging-change",
  "cost-input",
  "margin-input",
  "price-input",
]);

const modelRow = computed(() => props.row);

const badgeTone = computed(() =>
  props.status.type === "ready" ? "success" : props.status.type === "existing" ? "warning" : "danger",
);

const optionWith = (options, current) => {
  const list = [...options];
  if (current && !list.includes(current)) list.push(current);
  return list;
};

const ivaOptions = computed(() => {
  const base = ["16", "8", "0"];
  const current = String(parseBulkNum(props.row.iva_pct) ?? 16);
  return base.includes(current) ? base : [...base, current];
});
</script>
