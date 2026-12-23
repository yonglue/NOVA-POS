<template>
  <div class="flex rounded-xl bg-surface-muted p-0.5">
    <button
      v-for="option in options"
      :key="option.key"
      type="button"
      :aria-pressed="option.key === modelValue"
      class="flex h-8 min-w-0 flex-1 items-center justify-center rounded-lg px-0.5 text-[11px] font-bold transition-all active:scale-95"
      :class="[
        option.key === modelValue ? ['bg-surface shadow-sm', toneText(option.tone)] : 'text-muted',
        stacked ? 'flex-col gap-0' : 'gap-0.5',
      ]"
      @click="$emit('update:modelValue', option.key)"
    >
      <span class="min-w-0 truncate tracking-tight">{{ option.label }}</span>
      <span
        v-if="option.count !== undefined"
        class="shrink-0 font-mono text-[10px] font-black leading-none tabular-nums"
        :class="option.key === modelValue ? 'opacity-70' : 'opacity-60'"
      >{{ option.count }}</span>
    </button>
  </div>
</template>

<script setup>
// 移动端分段切换：Todos / Con deuda、订单状态等。options = [{ key, label, tone?, count? }]
defineProps({
  modelValue: { type: [String, Number], required: true },
  options: { type: Array, required: true },
  // 4 项且西语标签较长时，把数量放到标签下方，避免窄屏截断
  stacked: { type: Boolean, default: false },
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