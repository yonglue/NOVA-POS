<template>
  <div
    class="relative flex items-center overflow-hidden rounded-xl border shadow-sm"
    :class="[toneClasses, compact ? 'min-h-[44px] px-3 py-1.5' : 'min-h-[78px] px-3 py-2.5']"
    :data-tone="tone"
    :data-compact="compact ? 'true' : undefined"
  >
    <div
      v-if="tone === 'hero'"
      class="pointer-events-none absolute -right-10 -top-12 h-36 w-36 rounded-full bg-accent/25 blur-3xl"
      aria-hidden="true"
    />
    <div class="relative flex w-full flex-col justify-center">
      <div v-if="$slots.header" class="mb-1.5 flex items-center justify-end">
        <slot name="header" />
      </div>
      <div class="flex w-full items-center justify-between gap-3">
        <div class="min-w-0 flex-1">
          <slot />
        </div>
        <div
          v-if="showMeta && $slots.meta"
          class="flex shrink-0 items-center gap-3 border-l pl-3"
          :class="dividerClass"
        >
          <slot name="meta" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";

// 移动端顶部汇总横幅：各页统一高度、内边距、圆角和主数字字号。
// tone 只负责底色：hero 品牌深蓝 / danger 欠款 / success 库存。
const props = defineProps({
  tone: {
    type: String,
    default: "hero",
    validator: (value) => ["hero", "danger", "success"].includes(value),
  },
  showMeta: {
    type: Boolean,
    default: true,
  },
  // 紧凑单行变体：用于库存价值等只需一个主指标的顶部摘要。
  compact: {
    type: Boolean,
    default: false,
  },
});

const toneClasses = computed(() => {
  if (props.tone === "danger") return "border-transparent bg-gradient-to-r from-danger to-danger/80";
  if (props.tone === "success") return "border-transparent bg-gradient-to-r from-success to-success/80";
  return "border-white/10 bg-hero shadow-lg";
});

const dividerClass = computed(() =>
  props.tone === "hero" ? "border-white/15" : "border-white/20",
);
</script>