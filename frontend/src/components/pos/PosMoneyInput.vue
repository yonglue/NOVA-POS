<template>
  <input
    ref="inputEl"
    :value="draft"
    @input="onInput"
    @focus="onFocus"
    @blur="onBlur"
    type="text"
    inputmode="decimal"
    autocomplete="off"
    :placeholder="placeholder"
    class="h-10 w-full min-w-0 rounded-lg border border-line-strong bg-surface px-2.5 text-right font-mono font-black text-[22px] leading-none text-primary shadow-[inset_0_1px_2px_0_rgba(15,23,42,0.06)] outline-none ring-0 transition-all placeholder:text-muted/60 focus:border-accent focus:shadow-none focus:outline-none focus:ring-2 focus:ring-accent/25"
    @keydown.space.prevent="$emit('space')"
    @keydown.up.prevent="$emit('up')"
    @keydown.down.prevent="$emit('down')"
    @keydown.enter.prevent="$emit('enter')"
  />
</template>

<script setup>
import { ref, watch } from "vue";
import { getLanguage } from "../../composables/useI18n";
import { parseMoneyInput as parseAmount } from "../../utils/money.js";

const props = defineProps({
  modelValue: { type: Number, default: 0 },
  step: { type: Number, default: 10 },
  placeholder: { type: String, default: "0.00" },
});

const emit = defineEmits(["update:modelValue", "space", "up", "down", "enter"]);

const inputEl = ref(null);
const draft = ref("");
const focused = ref(false);

const isSpanish = () => getLanguage() === "es";

/** 显示值：西语千分位 "." + 小数 ","，整数不带小数 */
function pretty(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "";
  return n.toLocaleString(isSpanish() ? "es-VE" : "en-US", {
    minimumFractionDigits: Number.isInteger(n) ? 0 : 2,
    maximumFractionDigits: 2,
  });
}

function onInput(event) {
  draft.value = event.target.value;
  emit("update:modelValue", parseAmount(draft.value));
}

function onFocus() {
  focused.value = true;
  draft.value = Number(props.modelValue) ? pretty(props.modelValue) : "";
}

function onBlur() {
  focused.value = false;
  draft.value = pretty(props.modelValue);
}

watch(
  () => props.modelValue,
  (value) => {
    // 父组件程序化改金额（空格清空/填满）时要同步刷新，即使输入框仍聚焦。
    // 但如果当前草稿解析出来已经等于新值，说明是用户自己刚输入的，不能重排光标。
    const parsed = parseAmount(draft.value);
    if (
      Number.isFinite(parsed) &&
      Math.abs(parsed - Number(value)) < 0.005
    ) {
      return;
    }
    draft.value = Number(value) ? pretty(value) : "";
  },
  { immediate: true }
);

defineExpose({
  focus: (options = {}) => {
    const el = inputEl.value;
    if (!el) return;
    el.focus();
    if (options?.select) el.select();
  },
});
</script>
