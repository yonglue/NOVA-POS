<template>
  <Transition name="mobile-loading-fade">
    <div
      v-if="active"
      class="pointer-events-none absolute inset-x-0 bottom-0 z-30 h-[2px] overflow-hidden"
      role="progressbar"
      :aria-label="label || 'Cargando'"
      aria-busy="true"
    >
      <span class="mobile-loading-bar block h-full w-1/3 rounded-full bg-accent" />
    </div>
  </Transition>
</template>

<script setup>
// 移动端页面内的细进度条：用于筛选/搜索/切换周期时提示刷新中，
// 不改变布局高度，避免旧内容被骨架屏整块替换造成闪屏。
defineProps({
  active: { type: Boolean, default: false },
  label: { type: String, default: "" },
});
</script>