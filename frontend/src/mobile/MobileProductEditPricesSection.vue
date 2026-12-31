<template>
  <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
    <MobileSectionTitle :title="labels.pricesSection" />
    <div v-if="canViewCost">
      <label for="mobile-edit-cost" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.cost }}</label>
      <input
        id="mobile-edit-cost"
        :value="costPrice"
        type="text"
        inputmode="decimal"
        autocomplete="off"
        class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
        :class="fieldErrors.cost_price ? 'border-danger' : 'border-line'"
        data-testid="edit-product-cost"
        @input="emit('update:costPrice', $event.target.value)"
      />
      <p v-if="fieldErrors.cost_price" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.cost_price }}</p>
    </div>
    <div>
      <label for="mobile-edit-price" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.price }} *</label>
      <input
        id="mobile-edit-price"
        :value="price"
        type="text"
        inputmode="decimal"
        autocomplete="off"
        class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-base font-black tabular-nums text-primary outline-none focus:border-accent"
        :class="fieldErrors.price ? 'border-danger' : 'border-line'"
        data-testid="edit-product-price"
        @input="emit('update:price', $event.target.value)"
      />
      <p v-if="fieldErrors.price" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.price }}</p>
    </div>
    <p
      v-if="belowCost"
      class="flex items-center gap-1.5 rounded-lg bg-danger/10 px-2.5 py-2 text-[11px] font-bold text-danger"
      data-testid="edit-product-below-cost"
    >
      <AlertTriangle :size="14" class="shrink-0" />
      {{ labels.belowCost }}
    </p>
    <div class="grid grid-cols-2 gap-3">
      <div>
        <label for="mobile-edit-mayor" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.mayor }}</label>
        <input
          id="mobile-edit-mayor"
          :value="mayoristaPrice"
          type="text"
          inputmode="decimal"
          autocomplete="off"
          class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
          :class="fieldErrors.mayorista_price ? 'border-danger' : 'border-line'"
          @input="emit('update:mayoristaPrice', $event.target.value)"
        />
      </div>
      <div>
        <label for="mobile-edit-mayor2" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.mayor2 }}</label>
        <input
          id="mobile-edit-mayor2"
          :value="mayor2Price"
          type="text"
          inputmode="decimal"
          autocomplete="off"
          class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
          :class="fieldErrors.mayor2_price ? 'border-danger' : 'border-line'"
          @input="emit('update:mayor2Price', $event.target.value)"
        />
      </div>
      <div>
        <label for="mobile-edit-mayor3" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.mayor3 }}</label>
        <input
          id="mobile-edit-mayor3"
          :value="mayor3Price"
          type="text"
          inputmode="decimal"
          autocomplete="off"
          class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
          :class="fieldErrors.mayor3_price ? 'border-danger' : 'border-line'"
          @input="emit('update:mayor3Price', $event.target.value)"
        />
      </div>
      <div v-if="canViewCost" class="flex flex-col justify-end rounded-xl border border-line bg-surface-raised px-3 py-2">
        <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.margin }}</span>
        <span
          class="mt-0.5 font-mono text-sm font-black tabular-nums"
          :class="marginPct != null && marginPct < 0 ? 'text-danger' : 'text-success'"
        >
          {{ marginPct == null ? "—" : `${marginPct.toFixed(1)}%` }}
        </span>
      </div>
    </div>
    <p
      v-if="fieldErrors.mayorista_price || fieldErrors.mayor2_price || fieldErrors.mayor3_price"
      class="text-[11px] font-semibold text-danger"
    >
      {{ fieldErrors.mayorista_price || fieldErrors.mayor2_price || fieldErrors.mayor3_price }}
    </p>
  </section>
</template>

<script setup>
import { AlertTriangle } from "lucide-vue-next";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";

defineProps({
  canViewCost: { type: Boolean, default: false },
  costPrice: { type: String, default: "" },
  price: { type: String, default: "" },
  mayoristaPrice: { type: String, default: "" },
  mayor2Price: { type: String, default: "" },
  mayor3Price: { type: String, default: "" },
  belowCost: { type: Boolean, default: false },
  marginPct: { type: Number, default: null },
  fieldErrors: { type: Object, required: true },
  labels: { type: Object, required: true },
});

const emit = defineEmits([
  "update:costPrice",
  "update:price",
  "update:mayoristaPrice",
  "update:mayor2Price",
  "update:mayor3Price",
]);
</script>
