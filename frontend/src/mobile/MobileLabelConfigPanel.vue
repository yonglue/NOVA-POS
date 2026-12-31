<template>
  <section class="space-y-4 rounded-2xl border border-line bg-surface p-3 shadow-sm">
    <div>
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.formatTitle }}</p>
      <div class="grid grid-cols-2 gap-2">
        <button
          type="button"
          class="rounded-xl border px-3 py-2.5 text-left transition-colors"
          :class="mode === 'thermal' ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary'"
          data-testid="mobile-label-mode-thermal"
          @click="emit('update:mode', 'thermal')"
        >
          <Rows3 :size="17" />
          <span class="mt-1 block text-xs font-black">80 mm</span>
          <span class="block text-[10px] font-medium opacity-75">{{ labels.individualLabel }}</span>
        </button>
        <button
          type="button"
          class="rounded-xl border px-3 py-2.5 text-left transition-colors"
          :class="mode === 'a4' ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary'"
          data-testid="mobile-label-mode-a4"
          @click="emit('update:mode', 'a4')"
        >
          <FileText :size="17" />
          <span class="mt-1 block text-xs font-black">A4</span>
          <span class="block text-[10px] font-medium opacity-75">{{ labels.sheetLabel }} {{ preset.a4Cols }} × {{ preset.a4Rows }}</span>
        </button>
      </div>
    </div>

    <div>
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.sizeTitle }}</p>
      <div class="grid grid-cols-3 gap-1.5">
        <button
          v-for="item in labelPresets"
          :key="item.id"
          type="button"
          class="rounded-lg border px-2 py-2 text-center transition-colors"
          :class="labelPreset === item.id ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary'"
          :data-testid="`mobile-label-preset-${item.id}`"
          @click="emit('update:labelPreset', item.id)"
        >
          <span class="block text-[11px] font-black">{{ item.label }}</span>
          <span class="block text-[11px] font-medium opacity-70">mm</span>
        </button>
      </div>
    </div>

    <div>
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.priceTypeTitle }}</p>
      <MobileSegment
        :model-value="priceType"
        :options="priceTypeOptions"
        @update:model-value="emit('update:priceType', $event)"
      />
    </div>

    <div>
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.currencyTitle }}</p>
      <MobileSegment
        :model-value="currency"
        :options="currencyOptions"
        @update:model-value="emit('update:currency', $event)"
      />
      <p class="mt-1.5 text-[10px] font-medium text-muted">
        BCV: <span class="font-mono font-bold text-primary">{{ rateLabel }}</span> Bs/USD
      </p>
    </div>

    <div>
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.copiesTitle }}</p>
      <div class="flex h-11 items-center overflow-hidden rounded-xl border border-line bg-surface">
        <button
          type="button"
          class="flex h-full w-11 items-center justify-center text-muted active:bg-surface-muted active:text-primary"
          :aria-label="$tv('Quitar')"
          data-testid="mobile-label-copies-minus"
          @click="emit('update:copies', Math.max(1, Number(copies) - 1))"
        >
          <Minus :size="16" />
        </button>
        <input
          :value="copies"
          type="number"
          min="1"
          max="99"
          inputmode="numeric"
          class="h-full min-w-0 flex-1 border-0 bg-transparent text-center font-mono text-base font-black text-primary outline-none"
          data-testid="mobile-label-copies-input"
          @input="emit('update:copies', Number($event.target.value))"
        />
        <button
          type="button"
          class="flex h-full w-11 items-center justify-center text-muted active:bg-surface-muted active:text-primary"
          :aria-label="$tv('Agregar')"
          data-testid="mobile-label-copies-plus"
          @click="emit('update:copies', Math.min(99, Number(copies) + 1))"
        >
          <Plus :size="16" />
        </button>
      </div>
    </div>

    <div v-if="mode === 'a4'">
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.startCellTitle }}</p>
      <input
        :value="startCell"
        type="number"
        min="1"
        :max="a4PerSheet"
        inputmode="numeric"
        class="h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
        data-testid="mobile-label-start-cell"
        @input="emit('update:startCell', Number($event.target.value))"
      />
      <p class="mt-1 text-[10px] font-medium text-muted">{{ labels.startCellHint }}</p>
    </div>

    <div>
      <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.contentTitle }}</p>
      <div class="grid grid-cols-2 gap-2 text-[11px] font-bold text-secondary">
        <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
          <input
            :checked="showName"
            type="checkbox"
            class="accent-accent"
            data-testid="mobile-label-show-name"
            @change="emit('update:showName', $event.target.checked)"
          />
          {{ labels.showName }}
        </label>
        <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
          <input
            :checked="showBarcode"
            type="checkbox"
            class="accent-accent"
            data-testid="mobile-label-show-barcode"
            @change="emit('update:showBarcode', $event.target.checked)"
          />
          {{ labels.showBarcode }}
        </label>
        <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
          <input
            :checked="showProductCode"
            type="checkbox"
            class="accent-accent"
            data-testid="mobile-label-show-code"
            @change="emit('update:showProductCode', $event.target.checked)"
          />
          {{ labels.showProductCode }}
        </label>
        <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
          <input
            :checked="showPriceType"
            type="checkbox"
            class="accent-accent"
            data-testid="mobile-label-show-type"
            @change="emit('update:showPriceType', $event.target.checked)"
          />
          {{ labels.showPriceType }}
        </label>
      </div>
    </div>

    <div class="rounded-xl border border-line bg-surface-raised px-3 py-2 text-[10px] font-medium leading-relaxed text-muted">
      <p>{{ summaryCounts }}</p>
      <p class="mt-0.5">{{ mode === "thermal" ? labels.thermalHint : labels.a4Hint }}</p>
      <p class="mt-0.5">{{ labels.printHint }}</p>
    </div>
  </section>
</template>

<script setup>
import { FileText, Minus, Plus, Rows3 } from "lucide-vue-next";
import MobileSegment from "./ui/MobileSegment.vue";

defineProps({
  mode: { type: String, required: true },
  preset: { type: Object, required: true },
  labelPreset: { type: String, required: true },
  labelPresets: { type: Array, required: true },
  priceType: { type: String, required: true },
  priceTypeOptions: { type: Array, required: true },
  currency: { type: String, required: true },
  currencyOptions: { type: Array, required: true },
  rateLabel: { type: String, required: true },
  copies: { type: Number, required: true },
  startCell: { type: Number, required: true },
  a4PerSheet: { type: Number, required: true },
  showName: { type: Boolean, default: true },
  showBarcode: { type: Boolean, default: true },
  showProductCode: { type: Boolean, default: true },
  showPriceType: { type: Boolean, default: true },
  summaryCounts: { type: String, required: true },
  labels: { type: Object, required: true },
});

const emit = defineEmits([
  "update:mode",
  "update:labelPreset",
  "update:priceType",
  "update:currency",
  "update:copies",
  "update:startCell",
  "update:showName",
  "update:showBarcode",
  "update:showProductCode",
  "update:showPriceType",
]);
</script>
