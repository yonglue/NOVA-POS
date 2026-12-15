<template>
  <div class="flex min-w-0 items-start justify-between gap-3">
    <div v-if="$slots.leading" class="-ml-2 shrink-0 self-center">
      <slot name="leading" />
    </div>
    <div class="min-w-0 flex-1">
      <h1 class="flex min-w-0 items-center gap-1.5 text-lg font-bold leading-tight text-primary">
        <component :is="icon" v-if="icon" :size="18" class="shrink-0 text-accent" />
        <span class="truncate">{{ title }}</span>
      </h1>
      <p v-if="subtitle" class="mt-0.5 truncate text-[11px] font-bold text-muted" :class="icon ? 'pl-[24px]' : ''">
        {{ subtitle }}
      </p>
    </div>
    <div v-if="$slots.right" class="flex shrink-0 items-center gap-2">
      <slot name="right" />
    </div>
  </div>
</template>

<script setup>
// 移动端统一顶栏：18px 主色图标 + text-lg 粗体标题，店名等放副标题，右侧操作走 #right 插槽，返回等前置按钮走 #leading
defineProps({
  title: { type: String, required: true },
  icon: { type: [Object, Function], default: null },
  subtitle: { type: String, default: "" },
});
</script>