<template>
  <label :class="['block text-[11px] font-semibold text-muted uppercase mb-1', customClass]">
    <slot></slot>
  </label>
</template>
<script setup>
defineProps({ customClass: { type: String, default: '' } })
</script>
