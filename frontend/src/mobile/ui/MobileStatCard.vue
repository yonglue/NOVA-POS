<template>
  <component
    :is="clickable ? 'button' : 'div'"
    :type="clickable ? 'button' : undefined"
    class="block min-w-0 rounded-xl border p-2.5 text-left transition-transform"
    :class="[toneBox, clickable ? 'cursor-pointer active:scale-95' : '']"
    @click="clickable && $emit('click', $event)"
  >
    <span class="flex items-center justify-between gap-1 text-[10px] font-bold uppercase tracking-wider" :class="labelTone">
      <span class="truncate">{{ label }}</span>
      <ChevronRight v-if="clickable" :size="12" class="shrink-0 opacity-70" />
    </span>
    <span class="mt-1 block truncate font-mono text-xl font-black leading-tight tabular-nums" :class="valueTone">
      <slot>{{ value }}</slot>
    </span>
    <span v-if="hint || $slots.hint" class="mt-0.5 block truncate text-[10px] text-muted">
      <slot name="hint">{{ hint }}</slot>
    </span>
    <span v-if="$slots.extra" class="mt-1.5 block border-t border-line/60 pt-1.5">
      <slot name="extra" />
    </span>
  </component>
</template>

<script setup>
import { computed } from "vue";
import { ChevronRight } from "lucide-vue-next";

// 统计卡：小标签 + 主数字 + 可选提示；tone 控制语义色
const props = defineProps({
  label: { type: String, required: true },
  value: { type: String, default: "" },
  hint: { type: String, default: "" },
  // neutral / danger / warning / success / info
  tone: { type: String, default: "neutral" },
  clickable: { type: Boolean, default: false },
});
defineEmits(["click"]);

const toneBox = computed(() => {
  if (props.tone === "warning") return "border-warning/30 bg-warning/5";
  if (props.tone === "success") return "border-success/30 bg-success/5";
  return "border-line bg-surface";
});
const labelTone = computed(() => {
  if (props.tone === "warning") return "text-warning";
  if (props.tone === "success") return "text-success";
  return "text-muted";
});
const valueTone = computed(() => {
  if (props.tone === "danger") return "text-danger";
  if (props.tone === "warning") return "text-warning";
  if (props.tone === "success") return "text-success";
  if (props.tone === "info") return "text-info";
  return "text-primary";
});
</script>