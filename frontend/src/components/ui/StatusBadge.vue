<template>
  <span :class="['whitespace-nowrap px-2 py-0.5 rounded-sm text-[11px] font-bold border', badgeClass]">
    <slot></slot>
  </span>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ type: { type: String, default: 'gray' } })
const badgeClass = computed(() => {
  const map = {
    success: 'bg-success/10 text-success border-transparent  ',
    warning: 'bg-warning/10 text-warning border-transparent  ',
    danger: 'bg-danger/10 text-danger border-transparent  ',
    gray: 'bg-surface-muted text-secondary border-transparent'
  }
  return map[props.type] || map.gray
})
</script>
