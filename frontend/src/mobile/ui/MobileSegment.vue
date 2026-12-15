<template>
  <div class="flex rounded-xl bg-surface-muted p-1">
    <button
      v-for="option in options"
      :key="option.key"
      type="button"
      :aria-pressed="option.key === modelValue"
      class="flex h-9 flex-1 items-center justify-center rounded-lg px-1 text-[11px] font-bold transition-all active:scale-95"
      :class="option.key === modelValue ? ['bg-surface shadow-sm', toneText(option.tone)] : 'text-muted'"
      @click="$emit('update:modelValue', option.key)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<script setup>
// 移动端分段切换：Todos / Con deuda、订单状态等。options = [{ key, label, tone? }]
defineProps({
  modelValue: { type: [String, Number], required: true },
  options: { type: Array, required: true },
});
defineEmits(["update:modelValue"]);

const toneText = (tone) => {
  if (tone === "danger") return "text-danger";
  if (tone === "warning") return "text-warning";
  if (tone === "success") return "text-success";
  if (tone === "primary") return "text-primary";
  return "text-accent";
};
</script>