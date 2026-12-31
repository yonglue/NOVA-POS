<template>
  <component
    :is="tag"
    :type="tag === 'button' ? 'button' : undefined"
    :disabled="tag === 'button' ? disabled : undefined"
    :aria-label="ariaLabel"
    class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full transition-transform active:scale-90 disabled:pointer-events-none disabled:opacity-50"
    :class="toneClass"
  >
    <slot />
  </component>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  // button 普通按钮 / a 链接（href、target 等透传）
  tag: { type: String, default: "button" },
  ariaLabel: { type: String, required: true },
  // plain 无底色 / outline 描边白底胶囊 / accent 主色淡底 / success 成功淡底 / solid 主色实底
  tone: { type: String, default: "plain" },
  disabled: { type: Boolean, default: false },
});

const toneClass = computed(() => {
  switch (props.tone) {
    case "accent":
      return "bg-accent/10 text-accent";
    case "success":
      return "bg-success/10 text-success";
    case "solid":
      return "bg-accent text-white";
    case "outline":
      return "border border-line bg-surface text-primary shadow-xs hover:bg-surface-muted";
    case "overlay":
      return "border border-white/15 bg-black/45 text-white shadow-lg backdrop-blur-sm hover:bg-black/55";
    default:
      return "text-primary hover:bg-surface-muted";
  }
});
</script>