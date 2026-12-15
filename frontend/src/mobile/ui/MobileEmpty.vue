<template>
  <div class="flex flex-col items-center justify-center px-5 py-16 text-center">
    <p class="text-xs font-medium text-muted">{{ text }}</p>
  </div>
</template>

<script setup>
// 统一空状态：只显示一行说明文案
defineProps({
  text: { type: String, required: true },
});
</script>