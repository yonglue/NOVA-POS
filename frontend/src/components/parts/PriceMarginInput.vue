<template>
  <BaseInput
    :model-value="priceDisplay"
    :label="label"
    :error="error"
    :type="type"
    size="sm"
    :allow-calc="allowCalc"
    :disabled="disabled"
    class="price-margin-input pr-[76px]"
    :data-testid="testid"
    @update:model-value="onPriceUpdate"
    @focus="onPriceFocus"
    @blur="onPriceBlur"
  >
    <template #suffix>
      <div
        class="flex h-[26px] items-center gap-0.5 rounded-md border px-1.5"
        :class="marginInvalid ? 'border-danger bg-danger/5' : 'border-line bg-surface-muted'"
      >
        <input
          v-model="marginDraft"
          type="text"
          inputmode="decimal"
          autocomplete="off"
          autocorrect="off"
          autocapitalize="off"
          spellcheck="false"
          :disabled="!canEditMargin"
          :aria-label="$tv('Margen de venta')"
          :data-testid="testid ? `${testid}-margin` : null"
          :title="marginTitle"
          class="w-9 border-0 bg-transparent p-0 text-right font-mono text-[11px] font-bold text-primary outline-none disabled:text-muted"
          @focus="onMarginFocus"
          @input="onMarginInput"
          @blur="onMarginBlur"
          @keydown.enter.prevent="onMarginBlur"
        />
        <span class="text-[10px] font-bold text-muted">%</span>
      </div>
    </template>
  </BaseInput>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import BaseInput from "../ui/BaseInput.vue";
import { grossMarginPct, priceFromGrossMargin } from "../../utils/margin";
import { formatPlainNumber } from "../../utils/money";

const props = defineProps({
  modelValue: { type: [String, Number], default: 0 },
  cost: { type: [String, Number], default: 0 },
  label: { type: String, default: "" },
  error: { type: String, default: "" },
  testid: { type: String, default: "" },
  disabled: { type: Boolean, default: false },
  showMargin: { type: Boolean, default: true },
  type: { type: String, default: "number" },
  allowCalc: { type: Boolean, default: true },
});

const emit = defineEmits(["update:modelValue"]);

const priceFocused = ref(false);
const priceDraft = ref("");
const marginFocused = ref(false);
const marginDraft = ref("");
const marginInvalid = ref(false);

const priceValue = computed(() => Number(props.modelValue) || 0);
const hasPrice = computed(() => {
  const raw = String(props.modelValue ?? "").trim();
  return raw !== "" && Number.isFinite(Number(raw));
});
const formattedPrice = computed(() =>
  hasPrice.value ? formatPlainNumber(priceValue.value, 2) : "",
);
const priceDisplay = computed(() =>
  priceFocused.value ? priceDraft.value : formattedPrice.value,
);
const costValue = computed(() => Number(props.cost) || 0);
const canEditMargin = computed(
  () => props.showMargin && !props.disabled && costValue.value > 0,
);
const currentMargin = computed(() =>
  grossMarginPct(priceValue.value, costValue.value),
);
const displayMargin = computed(() =>
  currentMargin.value == null ? "" : Number(currentMargin.value).toFixed(1),
);
const marginTitle = computed(() => {
  if (!props.showMargin) return "";
  if (costValue.value <= 0) return "Ingrese el costo para calcular el margen";
  return "Margen de venta = (precio - costo) / precio";
});

const syncDraft = () => {
  if (marginFocused.value) return;
  marginDraft.value = displayMargin.value;
  marginInvalid.value = false;
};

watch(
  [priceValue, costValue],
  () => {
    if (!priceFocused.value) priceDraft.value = formattedPrice.value;
    syncDraft();
  },
  { immediate: true },
);

const onPriceUpdate = (value) => {
  priceDraft.value = String(value ?? "");
  emit("update:modelValue", value);
  if (!marginFocused.value) syncDraft();
};

const onPriceFocus = () => {
  priceFocused.value = true;
  priceDraft.value = formattedPrice.value;
};

const onPriceBlur = () => {
  priceFocused.value = false;
  priceDraft.value = formattedPrice.value;
  if (!marginFocused.value) syncDraft();
};

const onMarginFocus = () => {
  if (!canEditMargin.value) return;
  marginFocused.value = true;
  marginDraft.value = displayMargin.value;
  marginInvalid.value = false;
};

const onMarginInput = () => {
  marginInvalid.value = false;
  if (!canEditMargin.value) return;
  const raw = String(marginDraft.value ?? "").trim().replace(",", ".");
  if (raw === "" || raw === "-" || raw === "." || raw === "-.") return;
  const pct = Number(raw);
  if (!Number.isFinite(pct) || pct >= 100) {
    marginInvalid.value = true;
    return;
  }
  const nextPrice = priceFromGrossMargin(costValue.value, pct);
  if (nextPrice == null) {
    marginInvalid.value = true;
    return;
  }
  emit("update:modelValue", nextPrice);
};

const onMarginBlur = () => {
  marginFocused.value = false;
  marginInvalid.value = false;
  marginDraft.value = displayMargin.value;
};
</script>
