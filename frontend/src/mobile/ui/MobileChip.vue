<template>
  <button
    type="button"
    class="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full border px-3 text-[11px] font-bold transition-colors active:scale-95"
    :class="active ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted'"
    @click="$emit('click', $event)"
  >
    <slot />
  </button>
</template>

<script setup>
// 筛选 / 周期预设胶囊，内容走默认插槽（可放文字+数字）
defineProps({
  active: { type: Boolean, default: false },
});
defineEmits(["click"]);
</script>