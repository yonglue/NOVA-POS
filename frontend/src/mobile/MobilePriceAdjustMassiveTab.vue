<template>
  <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
    <div>
      <label for="mobile-price-massive-category" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.massiveCategory }}</label>
      <select
        id="mobile-price-massive-category"
        :value="category"
        class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent"
        data-testid="mobile-price-massive-category"
        @change="emit('update:category', $event.target.value)"
      >
        <option v-for="opt in categoryOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
      </select>
    </div>

    <div>
      <label for="mobile-price-massive-type" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.massiveType }}</label>
      <select
        id="mobile-price-massive-type"
        :value="type"
        class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent"
        data-testid="mobile-price-massive-type"
        @change="emit('update:type', $event.target.value)"
      >
        <option value="percent">{{ labels.typePercent }}</option>
        <option value="fixed">{{ labels.typeFixed }}</option>
      </select>
    </div>

    <div>
      <label for="mobile-price-massive-value" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.massiveValue }}</label>
      <input
        id="mobile-price-massive-value"
        :value="value"
        type="text"
        inputmode="decimal"
        autocomplete="off"
        placeholder="0"
        class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-success outline-none focus:border-accent"
        :class="valueError ? 'border-danger' : 'border-line'"
        data-testid="mobile-price-massive-value"
        @input="emit('update:value', $event.target.value)"
      />
      <p v-if="valueError" class="mt-1 text-[11px] font-semibold text-danger">{{ valueError }}</p>
    </div>

    <div class="flex items-center justify-between gap-2 rounded-xl bg-surface-raised px-3 py-2.5">
      <span class="text-[11px] font-semibold text-secondary">{{ labels.affected }}</span>
      <span class="font-mono text-sm font-black tabular-nums text-primary" data-testid="mobile-price-massive-count">
        <Loader2 v-if="affectedLoading" :size="14" class="inline animate-spin text-muted" />
        <template v-else-if="affectedError">—</template>
        <template v-else-if="affectedCount !== null">{{ affectedCount }}</template>
        <template v-else>—</template>
      </span>
    </div>
    <p v-if="affectedError" class="text-center text-[11px] font-semibold text-danger">{{ affectedError }}</p>
    <p v-if="categoriesError" class="text-center text-[11px] font-semibold text-danger">{{ categoriesError }}</p>
  </section>
</template>

<script setup>
import { Loader2 } from "lucide-vue-next";

defineProps({
  category: { type: String, required: true },
  type: { type: String, required: true },
  value: { type: String, default: "" },
  categoryOptions: { type: Array, required: true },
  valueError: { type: String, default: "" },
  affectedCount: { type: Number, default: null },
  affectedLoading: { type: Boolean, default: false },
  affectedError: { type: String, default: "" },
  categoriesError: { type: String, default: "" },
  labels: { type: Object, required: true },
});

const emit = defineEmits(["update:category", "update:type", "update:value"]);
</script>
