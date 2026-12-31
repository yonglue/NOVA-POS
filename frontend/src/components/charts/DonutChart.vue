<script setup>
import { computed, ref } from "vue";
import { useChartSize } from "./useChartSize";

const props = defineProps({
  data: { type: Array, default: () => [] },
  palette: { type: Array, default: () => [] },
  textColor: { type: String, default: "#667085" },
  surfaceColor: { type: String, default: "#ffffff" },
  tooltipBg: { type: String, default: "rgba(8, 20, 46, 0.92)" },
  formatValue: { type: Function, default: (value) => String(value) },
  ariaLabel: { type: String, default: "" },
});

const rootRef = ref(null);
const { width, height } = useChartSize(rootRef);
const hoveredIndex = ref(-1);

const toPositive = (value) => {
  const n = Number(value);
  return Number.isFinite(n) && n > 0 ? n : 0;
};

const rows = computed(() =>
  props.data
    .map((item) => ({
      name: String(item?.name ?? ""),
      value: toPositive(item?.value),
    }))
    .filter((item) => item.value > 0),
);

const total = computed(() =>
  rows.value.reduce((sum, item) => sum + item.value, 0),
);

const layout = computed(() => {
  const compact = width.value < 360;
  const outer = Math.max(
    24,
    Math.min(compact ? width.value * 0.24 : width.value * 0.28, height.value * 0.36),
  );
  const inner = outer * 0.57;
  const cx = compact ? width.value * 0.3 : width.value * 0.33;
  const cy = height.value / 2;
  const legendLeft = Math.max(cx + outer + 12, width.value * 0.5);
  return {
    outer,
    inner,
    cx,
    cy,
    radius: (outer + inner) / 2,
    strokeWidth: outer - inner,
    legendLeft,
  };
});

const colorAt = (index) => {
  const palette = props.palette.length ? props.palette : ["#0284c7"];
  return palette[index % palette.length];
};

const segments = computed(() => {
  if (!total.value) return [];
  const { radius } = layout.value;
  const circumference = 2 * Math.PI * radius;
  const gap = Math.min(2, circumference * 0.01);
  let offset = 0;
  return rows.value.map((row, index) => {
    const share = row.value / total.value;
    const length = share * circumference;
    const visible = Math.max(length - gap, 0.1);
    const segment = {
      index,
      name: row.name,
      value: row.value,
      share,
      percent: Math.round(share * 1000) / 10,
      color: colorAt(index),
      dasharray: `${visible} ${Math.max(circumference - visible, 0)}`,
      dashoffset: -offset,
      midAngle: -Math.PI / 2 + (offset + length / 2) / circumference * Math.PI * 2,
    };
    offset += length;
    return segment;
  });
});

const hint = computed(() => {
  if (hoveredIndex.value < 0) return null;
  return segments.value[hoveredIndex.value] || null;
});

const tooltipStyle = computed(() => {
  const item = hint.value;
  if (!item) return {};
  const { cx, cy, outer } = layout.value;
  const x = cx + Math.cos(item.midAngle) * outer * 0.92;
  const y = cy + Math.sin(item.midAngle) * outer * 0.92;
  const alignLeft = x > width.value * 0.56;
  const left = Math.min(Math.max(x, 8), width.value - 8);
  const top = Math.min(Math.max(y, 8), height.value - 8);
  return {
    left: `${left}px`,
    top: `${top}px`,
    transform: alignLeft ? "translate(-100%, -50%)" : "translate(0, -50%)",
  };
});
</script>

<template>
  <div
    ref="rootRef"
    data-testid="donut-chart"
    class="relative h-full w-full min-h-[250px]"
    @pointerleave="hoveredIndex = -1"
  >
    <svg
      v-if="width > 0 && height > 0"
      :width="width"
      :height="height"
      :viewBox="`0 0 ${width} ${height}`"
      class="block h-full w-full overflow-visible"
      role="img"
      :aria-label="ariaLabel"
    >
      <circle
        v-if="layout.outer"
        :cx="layout.cx"
        :cy="layout.cy"
        :r="layout.radius"
        fill="none"
        :stroke="surfaceColor"
        :stroke-width="layout.strokeWidth"
        opacity="0"
      />
      <circle
        v-for="segment in segments"
        :key="segment.index"
        data-testid="donut-segment"
        :cx="layout.cx"
        :cy="layout.cy"
        :r="layout.radius"
        fill="none"
        :stroke="segment.color"
        :stroke-width="
          hoveredIndex === segment.index
            ? layout.strokeWidth + 2
            : layout.strokeWidth
        "
        :stroke-dasharray="segment.dasharray"
        :stroke-dashoffset="segment.dashoffset"
        :transform="`rotate(-90 ${layout.cx} ${layout.cy})`"
        :opacity="
          hoveredIndex === -1 || hoveredIndex === segment.index ? 1 : 0.45
        "
        style="transition: stroke-width 0.15s, opacity 0.15s"
        @pointerenter="hoveredIndex = segment.index"
      />
    </svg>

    <div
      class="absolute flex -translate-y-1/2 flex-col gap-1.5"
      :style="{
        left: `${layout.legendLeft}px`,
        top: '50%',
        width: `${Math.max(width - layout.legendLeft - 16, 70)}px`,
      }"
    >
      <div
        v-for="segment in segments"
        :key="`legend-${segment.index}`"
        class="flex min-w-0 cursor-default items-center gap-2 text-[11px] font-bold"
        :style="{
          color: textColor,
          opacity:
            hoveredIndex === -1 || hoveredIndex === segment.index ? 1 : 0.55,
        }"
        @pointerenter="hoveredIndex = segment.index"
      >
        <span
          class="inline-block h-2 w-2 shrink-0 rounded-full"
          :style="{ backgroundColor: segment.color }"
        ></span>
        <span class="truncate">{{ segment.name }}</span>
      </div>
    </div>

    <div
      v-if="hint"
      class="pointer-events-none absolute z-10 whitespace-nowrap rounded-md px-2.5 py-1.5 text-xs text-white shadow-lg"
      :style="{ ...tooltipStyle, backgroundColor: tooltipBg }"
    >
      <div class="flex items-center gap-1.5">
        <span
          class="inline-block h-2 w-2 rounded-full"
          :style="{ backgroundColor: hint.color }"
        ></span>
        <span class="font-bold">{{ hint.name }}</span>
      </div>
      <div class="mt-0.5 tabular-nums">
        ${{ formatValue(hint.value) }} ({{ hint.percent }}%)
      </div>
    </div>
  </div>
</template>
