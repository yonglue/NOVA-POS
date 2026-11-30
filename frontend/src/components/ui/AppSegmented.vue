<!-- src/components/ui/AppSegmented.vue -->
<!--
  统一分段控件（筛选 Tab / 视图切换）。
  之前各页面自己写：有的 rounded-lg 有的 rounded-xl，选中态有 slate-800 / emerald-600 / rose-600 三种颜色。

  用法：
    <AppSegmented v-model="statusFilter" :items="[{ value: 'ALL', label: 'Todo' }, ...]" />
-->
<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";

const props = defineProps({
  modelValue: { type: [String, Number], default: "" },
  items: { type: Array, required: true },
  size: { type: String, default: "sm", validator: (v) => ["sm", "md", "lg"].includes(v) },
});

const emit = defineEmits(["update:modelValue", "change"]);

function select(value) {
  if (value === props.modelValue) return;
  emit("update:modelValue", value);
  emit("change", value);
}

const SEG_CLASS = {
  sm: "h-6 px-3 text-[11px]",
  md: "h-7 px-3.5 text-xs",
  lg: "h-9 px-4 text-sm",
};

const iconSize = computed(
  () => ({ sm: 12, md: 14, lg: 16 })[props.size] || 14,
);

const rootRef = ref(null);

function scrollActiveIntoView() {
  nextTick(() => {
    const root = rootRef.value;
    if (!root) return;
    const active = root.querySelector('[aria-selected="true"]');
    if (!active) return;
    const rootRect = root.getBoundingClientRect();
    const activeRect = active.getBoundingClientRect();
    const left = activeRect.left - rootRect.left + root.scrollLeft;
    const right = left + activeRect.width;
    if (left < root.scrollLeft) {
      root.scrollTo({ left: Math.max(0, left - 8), behavior: "smooth" });
    } else if (right > root.scrollLeft + root.clientWidth) {
      root.scrollTo({
        left: right - root.clientWidth + 8,
        behavior: "smooth",
      });
    }
  });
}

watch(() => props.modelValue, scrollActiveIntoView);
onMounted(scrollActiveIntoView);
</script>

<template>
  <div
    ref="rootRef"
    class="flex w-fit max-w-full items-center gap-0.5 overflow-x-auto overscroll-x-contain p-0.5 bg-surface-raised border border-line rounded-md"
    role="tablist"
  >
    <button
      v-for="item in items"
      :key="item.value"
      type="button"
      role="tab"
      :aria-selected="item.value === modelValue"
      :data-testid="item.testId || undefined"
      :class="[
        SEG_CLASS[size],
        'inline-flex shrink-0 items-center gap-1.5 rounded-sm font-semibold transition-colors cursor-pointer whitespace-nowrap',
        item.value === modelValue
          ? 'bg-accent text-white'
          : 'text-secondary hover:bg-surface-muted hover:text-primary',
      ]"
      @click="select(item.value)"
    >
      <component v-if="item.icon" :is="item.icon" :size="iconSize" class="shrink-0" />
      {{ item.label }}
      <span
        v-if="item.count !== undefined"
        :class="[
          'font-mono text-[10px] font-bold px-1 rounded-sm',
          item.value === modelValue
            ? 'bg-white/20 text-white'
            : 'bg-surface-muted text-muted',
        ]"
        >{{ item.count }}</span
      >
    </button>
  </div>
</template>
