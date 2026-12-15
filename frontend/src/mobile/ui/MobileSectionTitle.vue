<template>
  <div class="flex items-center justify-between gap-2">
    <h2 class="text-[13px] font-black tracking-wide text-primary">{{ title }}</h2>
    <slot name="right" />
  </div>
</template>

<script setup>
// 区块标题：统一 13px 特粗；右侧操作走 #right 插槽
defineProps({
  title: { type: String, required: true },
});
</script>