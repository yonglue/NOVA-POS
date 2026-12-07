<!-- src/components/ui/AppSegmented.vue -->
<!--
  统一分段控件（筛选 Tab / 视图切换）。
  之前各页面自己写：有的 rounded-lg 有的 rounded-xl，选中态有 slate-800 / emerald-600 / rose-600 三种颜色。

  用法：
    <AppSegmented v-model="statusFilter" :items="[{ value: 'ALL', label: 'Todo' }, ...]" />

  窄屏放不下时横向滚动，并在可滚的一侧压一层渐变，提示「后面还有」。
-->
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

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
  sm: "h-8 px-3 text-xs",
  md: "h-9 px-4 text-xs",
  lg: "h-11 px-4 text-sm",
};

const iconSize = computed(
  () => ({ sm: 12, md: 14, lg: 16 })[props.size] || 14,
);

const rootRef = ref(null);
let observer = null;
const showStartEdge = ref(false);
const showEndEdge = ref(false);

// 只在真的滚得动的那一侧显示渐变，否则 1~2 个 tab 的控件也会挂个假的"还有更多"
function updateEdges() {
  const el = rootRef.value;
  if (!el) return;
  showStartEdge.value = el.scrollLeft > 2;
  showEndEdge.value = el.scrollLeft + el.clientWidth < el.scrollWidth - 2;
}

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

watch(() => props.modelValue, () => {
  scrollActiveIntoView();
  updateEdges();
});
onMounted(() => {
  scrollActiveIntoView();
  updateEdges();
  if (typeof ResizeObserver !== "undefined" && rootRef.value) {
    observer = new ResizeObserver(updateEdges);
    observer.observe(rootRef.value);
  }
});
onBeforeUnmount(() => observer?.disconnect());
</script>

<template>
  <div class="relative w-fit max-w-full">
    <div
      ref="rootRef"
      class="flex w-fit max-w-full items-center gap-0.5 overflow-x-auto overscroll-x-contain p-0.5 bg-surface-raised border border-line rounded-md"
      role="tablist"
      @scroll.passive="updateEdges"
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

    <!-- 两端渐变：只提示「这一侧还有内容」，不拦点击 -->
    <span
      v-if="showStartEdge"
      aria-hidden="true"
      data-testid="seg-edge-start"
      class="pointer-events-none absolute inset-y-px left-px w-8 rounded-l-md bg-gradient-to-r from-surface-raised via-surface-raised/85 to-transparent"
    />
    <span
      v-if="showEndEdge"
      aria-hidden="true"
      data-testid="seg-edge-end"
      class="pointer-events-none absolute inset-y-px right-px w-8 rounded-r-md bg-gradient-to-l from-surface-raised via-surface-raised/85 to-transparent"
    />
  </div>
</template>
