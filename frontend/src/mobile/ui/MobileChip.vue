<template>
  <button
    type="button"
    :aria-pressed="active"
    class="inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-full border text-[11px] font-bold transition-colors active:scale-95"
    :class="[
      active ? 'border-accent bg-accent text-white' : inactiveClass,
      block ? 'min-w-0 flex-1 justify-between px-2' : 'shrink-0 px-3',
    ]"
    @click="$emit('click', $event)"
  >
    <slot />
  </button>
</template>

<script setup>
import { computed } from "vue";

// 筛选 / 周期预设胶囊，内容走默认插槽（可放文字+数字）
// tone 控制未选中时的语义色：default / warning / danger
// block：等宽撑满并左右分布（左侧文字、右侧数字）
const props = defineProps({
  active: { type: Boolean, default: false },
  tone: { type: String, default: "default" },
  block: { type: Boolean, default: false },
});
defineEmits(["click"]);

const inactiveClass = computed(() => {
  if (props.tone === "warning") return "border-warning/30 bg-warning/5 text-warning";
  if (props.tone === "danger") return "border-danger/30 bg-danger/5 text-danger";
  return "border-line bg-surface text-muted";
});
</script>