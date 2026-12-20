<template>
  <button
    :type="type"
    :disabled="disabled"
    class="inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-xl font-bold transition-transform active:scale-[0.98] [&>svg]:shrink-0 disabled:pointer-events-none disabled:opacity-50"
    :class="[sizeClass, variantClass, block ? 'w-full' : '']"
  >
    <slot />
  </button>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  // primary 主操作 / secondary 描边 / danger 危险 / success 成功淡底 / ghost 纯文字
  variant: { type: String, default: "primary" },
  // md = 44px 主按钮，sm = 36px 次要按钮
  size: { type: String, default: "md" },
  block: { type: Boolean, default: false },
  type: { type: String, default: "button" },
  disabled: { type: Boolean, default: false },
});

const sizeClass = computed(() =>
  props.size === "sm" ? "h-9 px-3 text-xs" : "h-11 px-4 text-sm",
);

const variantClass = computed(() => {
  switch (props.variant) {
    case "secondary":
      return "border border-line bg-surface text-primary shadow-sm";
    case "danger":
      return "bg-danger text-white shadow-sm";
    case "success":
      return "bg-success/10 text-success";
    case "overlay":
      return "border border-white/20 bg-black/45 text-white shadow-lg backdrop-blur-sm";
    case "ghost":
      return "text-accent";
    default:
      return "bg-accent text-white shadow-sm";
  }
});
</script>