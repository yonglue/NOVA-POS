<template>
  <span :class="['px-2.5 py-1 rounded-md text-xs font-bold border', badgeClass]">
    <slot></slot>
  </span>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ type: { type: String, default: 'gray' } })
const badgeClass = computed(() => {
  const map = {
    success: 'bg-emerald-500/10 text-emerald-600 border-transparent dark:bg-emerald-950/30 dark:text-emerald-400',
    warning: 'bg-amber-500/10 text-amber-600 border-transparent dark:bg-amber-950/30 dark:text-amber-500',
    danger: 'bg-rose-500/10 text-rose-600 border-transparent dark:bg-rose-950/30 dark:text-rose-400',
    gray: 'bg-slate-500/10 text-slate-600 border-transparent dark:bg-slate-950/30 dark:text-slate-400'
  }
  return map[props.type] || map.gray
})
</script>
