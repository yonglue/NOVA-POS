<template>
  <div
    class="relative flex min-w-0 justify-between gap-2"
    :class="$slots.center && !subtitle ? 'items-center' : 'items-start'"
  >
    <div v-if="$slots.leading" class="-ml-2 shrink-0 self-center">
      <slot name="leading" />
    </div>
    <div class="min-w-0" :class="$slots.center ? 'shrink-0' : 'flex-1'">
      <h1 class="flex min-w-0 items-center gap-1.5 text-lg font-bold leading-tight text-primary">
        <component :is="icon" v-if="icon" :size="18" class="shrink-0 text-accent" />
        <span class="truncate">{{ title }}</span>
      </h1>
      <p v-if="subtitle" class="mt-0.5 truncate text-[11px] font-bold text-muted" :class="icon ? 'pl-[24px]' : ''">
        {{ subtitle }}
      </p>
    </div>
    <div
      v-if="$slots.center"
      class="flex min-w-0 flex-1 items-center justify-center px-1 text-center"
      :style="{ maxWidth: centerMaxWidth }"
    >
      <slot name="center" />
    </div>
    <div v-if="$slots.right" class="flex shrink-0 items-center gap-2">
      <slot name="right" />
    </div>
  </div>
</template>

<script setup>
// 移动端统一顶栏：18px 主色图标 + text-lg 粗体标题，店名等放副标题或 #center 插槽，右侧操作走 #right 插槽，返回等前置按钮走 #leading
defineProps({
  title: { type: String, required: true },
  icon: { type: [Object, Function], default: null },
  subtitle: { type: String, default: "" },
  // 中间标题（如首页店名）可占的最大宽度；左右两侧按钮仍保留空间。
  centerMaxWidth: { type: String, default: "48%" },
});
</script>