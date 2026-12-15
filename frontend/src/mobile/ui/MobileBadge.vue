<template>
  <span
    class="inline-flex shrink-0 items-center rounded-md px-1.5 py-0.5 text-[10px] font-bold uppercase leading-none"
    :class="toneClass"
  >
    <slot />
  </span>
</template>

<script setup>
import { computed } from "vue";

// 状态徽章：neutral / success / danger / warning / accent / info
const props = defineProps({
  tone: { type: String, default: "neutral" },
});

const toneClass = computed(() => {
  switch (props.tone) {
    case "success":
      return "bg-success/10 text-success";
    case "danger":
      return "bg-danger/10 text-danger";
    case "warning":
      return "bg-warning/10 text-warning";
    case "accent":
      return "bg-accent/10 text-accent";
    case "info":
      return "bg-info/10 text-info";
    default:
      return "bg-surface-muted text-secondary";
  }
});
</script>