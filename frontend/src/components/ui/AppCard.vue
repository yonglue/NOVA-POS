<!-- src/components/ui/AppCard.vue -->
<!--
  统一卡片 / 面板容器。替代 bg-surface + border + rounded + p-3/p-3.5/p-4/p-5/p-6 的混用。

  用法：
    <AppCard padding="md">
      <template #header>标题</template>
      内容
      <template #footer>操作</template>
    </AppCard>
-->
<script setup>
import { computed } from "vue";

const props = defineProps({
  padding: {
    type: String,
    default: "md", // none | sm | md | lg
    validator: (v) => ["none", "sm", "md", "lg"].includes(v),
  },
  bordered: { type: Boolean, default: true },
  shadow: { type: Boolean, default: true },
  flat: { type: Boolean, default: false }, // 无圆角、无边框（用于表格内嵌区块）
});

const PADDING_CLASS = {
  none: "p-0",
  sm: "p-3",
  md: "p-4",
  lg: "p-6",
};

const classes = computed(() => [
  "bg-surface",
  props.flat ? "" : "rounded-xl",
  props.bordered && !props.flat ? "border border-line" : "",
  props.shadow && !props.flat ? "shadow-xs" : "",
  PADDING_CLASS[props.padding],
]);
</script>

<template>
  <div :class="classes">
    <header
      v-if="$slots.header"
      class="flex items-center justify-between gap-3 mb-4 pb-3 border-b border-line"
    >
      <slot name="header" />
    </header>

    <slot />

    <footer
      v-if="$slots.footer"
      class="mt-4 pt-3 border-t border-line flex items-center justify-end gap-2"
    >
      <slot name="footer" />
    </footer>
  </div>
</template>
