<script setup>
import { computed, ref } from "vue";
import { useChartSize } from "./useChartSize";

const props = defineProps({
  dates: { type: Array, default: () => [] },
  revenue: { type: Array, default: () => [] },
  profit: { type: Array, default: () => [] },
  revenueLabel: { type: String, default: "" },
  profitLabel: { type: String, default: "" },
  amountLabel: { type: String, default: "" },
  formatValue: { type: Function, default: (value) => String(value) },
  emptyLabel: { type: String, default: "" },
  ariaLabel: { type: String, default: "" },
  colors: {
    type: Object,
    default: () => ({
      textColor: "#667085",
      axisLineColor: "#d0d5dd",
      splitLineColor: "#eaecf0",
      tooltipBg: "rgba(8, 20, 46, 0.92)",
      accentColor: "#0284c7",
      successColor: "#059669",
    }),
  },
});

let gradientSeq = 0;
const gradientId = `financial-trend-gradient-${++gradientSeq}`;

const rootRef = ref(null);
const { width, height } = useChartSize(rootRef);
const hoverIndex = ref(-1);

const toNumber = (value) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
};

const padding = computed(() => ({
  left: width.value < 380 ? 44 : 52,
  right: 16,
  top: 26,
  bottom: 46,
}));

const plotWidth = computed(() =>
  Math.max(width.value - padding.value.left - padding.value.right, 10),
);
const plotHeight = computed(() =>
  Math.max(height.value - padding.value.top - padding.value.bottom, 10),
);

const revenueValues = computed(() => props.revenue.map(toNumber));
const profitValues = computed(() =>
  props.profit.map((value) => (value == null ? null : toNumber(value))),
);

const niceStep = (rawStep) => {
  if (!Number.isFinite(rawStep) || rawStep <= 0) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const residual = rawStep / magnitude;
  const factor = residual <= 1 ? 1 : residual <= 2 ? 2 : residual <= 5 ? 5 : 10;
  return factor * magnitude;
};

const yScale = computed(() => {
  const all = [
    ...revenueValues.value,
    ...profitValues.value.filter((value) => value != null),
  ];
  let min = Math.min(0, ...all);
  let max = Math.max(0, ...all);
  if (min === max) max = min + 1;
  const step = niceStep((max - min) / 4);
  min = Math.floor(min / step) * step;
  max = Math.ceil(max / step) * step;
  if (max <= min) max = min + step;
  const count = Math.max(1, Math.round((max - min) / step));
  const ticks = Array.from(
    { length: count + 1 },
    (_, i) => Number((min + i * step).toPrecision(12)),
  );
  return { min, max, ticks };
});

const yFor = (value) => {
  const { min, max } = yScale.value;
  const span = max - min || 1;
  return padding.value.top + ((max - value) / span) * plotHeight.value;
};

const zeroY = computed(() => yFor(0));

const count = computed(() => props.dates.length);
const bandWidth = computed(() =>
  count.value > 0 ? plotWidth.value / count.value : 0,
);
const barWidth = computed(() =>
  Math.max(4, Math.min(28, bandWidth.value * 0.3)),
);
const centerX = (index) =>
  padding.value.left + bandWidth.value * (index + 0.5);

const bars = computed(() =>
  props.dates.map((_, index) => {
    const value = revenueValues.value[index] ?? 0;
    const y = yFor(value);
    const base = zeroY.value;
    return {
      x: centerX(index) - barWidth.value / 2,
      y: Math.min(y, base),
      width: barWidth.value,
      height: Math.max(Math.abs(base - y), value === 0 ? 0 : 1),
      value,
    };
  }),
);

const profitPoints = computed(() =>
  props.dates
    .map((date, index) => {
      const value = profitValues.value[index];
      if (value == null) return null;
      return {
        index,
        date,
        value,
        x: centerX(index),
        y: yFor(value),
      };
    })
    .filter(Boolean),
);

const profitLinePath = computed(() => {
  const list = profitPoints.value;
  if (!list.length) return "";
  if (list.length === 1) {
    return `M ${list[0].x} ${list[0].y} L ${list[0].x} ${list[0].y}`;
  }
  return list.reduce((d, point, index) => {
    if (index === 0) return `M ${point.x} ${point.y}`;
    const prev = list[index - 1];
    const dx = (point.x - prev.x) / 3;
    return `${d} C ${prev.x + dx} ${prev.y}, ${point.x - dx} ${point.y}, ${point.x} ${point.y}`;
  }, "");
});

const profitAreaPath = computed(() => {
  const list = profitPoints.value;
  if (list.length < 2) return "";
  const first = list[0];
  const last = list[list.length - 1];
  return `${profitLinePath.value} L ${last.x} ${zeroY.value} L ${first.x} ${zeroY.value} Z`;
});

const formatAxisDate = (value) => {
  const text = String(value ?? "");
  return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.slice(5, 10) : text;
};

const xTickIndices = computed(() => {
  const total = count.value;
  if (total <= 5) return props.dates.map((_, i) => i);
  const step = Math.ceil(total / 5);
  const indices = [];
  for (let i = 0; i < total; i += step) indices.push(i);
  const last = total - 1;
  if (indices[indices.length - 1] !== last) {
    if (last - indices[indices.length - 1] < step / 2) {
      indices[indices.length - 1] = last;
    } else {
      indices.push(last);
    }
  }
  return indices;
});

const updateHover = (event) => {
  if (!count.value) return;
  const rect = event.currentTarget.getBoundingClientRect();
  if (!rect.width) return;
  const x = ((event.clientX - rect.left) / rect.width) * width.value;
  const ratio = (x - padding.value.left) / (bandWidth.value || 1);
  const index = Math.min(
    Math.max(Math.floor(ratio), 0),
    count.value - 1,
  );
  hoverIndex.value = index;
};

const hoveredRevenue = computed(() => {
  if (hoverIndex.value < 0) return null;
  return revenueValues.value[hoverIndex.value] ?? 0;
});

const hoveredProfit = computed(() => {
  if (hoverIndex.value < 0) return null;
  return profitValues.value[hoverIndex.value];
});

const tooltipStyle = computed(() => {
  if (hoverIndex.value < 0) return {};
  const cx = centerX(hoverIndex.value);
  const alignLeft = cx > width.value - 190;
  const left = Math.min(Math.max(cx, 8), width.value - 8);
  return {
    left: `${left}px`,
    top: `${padding.value.top + 4}px`,
    transform: alignLeft ? "translate(-100%, 0)" : "translate(0, 0)",
  };
});
</script>

<template>
  <div
    ref="rootRef"
    data-testid="financial-trend-chart"
    class="relative h-full w-full min-h-[250px]"
    @pointerleave="hoverIndex = -1"
  >
    <svg
      v-if="width > 0 && height > 0"
      :width="width"
      :height="height"
      :viewBox="`0 0 ${width} ${height}`"
      class="block h-full w-full overflow-visible"
      role="img"
      :aria-label="ariaLabel"
      @pointermove="updateHover"
      @pointerdown="updateHover"
    >
      <defs>
        <linearGradient :id="gradientId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#10b981" stop-opacity="0.2" />
          <stop offset="1" stop-color="#10b981" stop-opacity="0" />
        </linearGradient>
      </defs>

      <text
        v-if="amountLabel"
        :x="8"
        :y="14"
        :fill="colors.textColor"
        font-size="10"
      >
        {{ amountLabel }}
      </text>

      <template v-for="tick in yScale.ticks" :key="tick">
        <line
          :x1="padding.left"
          :x2="width - padding.right"
          :y1="yFor(tick)"
          :y2="yFor(tick)"
          :stroke="colors.splitLineColor"
          stroke-width="1"
          stroke-dasharray="4 4"
        />
        <text
          :x="padding.left - 8"
          :y="yFor(tick) + 4"
          text-anchor="end"
          :fill="colors.textColor"
          font-size="10"
          font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        >
          {{ formatValue(tick) }}
        </text>
      </template>

      <line
        :x1="padding.left"
        :x2="width - padding.right"
        :y1="height - padding.bottom"
        :y2="height - padding.bottom"
        :stroke="colors.axisLineColor"
        stroke-width="1"
      />

      <template v-for="index in xTickIndices" :key="index">
        <text
          :x="centerX(index)"
          :y="height - padding.bottom + 16"
          text-anchor="middle"
          :fill="colors.textColor"
          font-size="10"
          font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        >
          {{ formatAxisDate(dates[index]) }}
        </text>
      </template>

      <rect
        v-if="hoverIndex >= 0"
        :x="padding.left + bandWidth * hoverIndex"
        :y="padding.top"
        :width="bandWidth"
        :height="plotHeight"
        :fill="colors.splitLineColor"
        opacity="0.35"
        pointer-events="none"
      />

      <g>
        <rect
          v-for="(bar, index) in bars"
          :key="index"
          data-testid="trend-bar"
          :x="bar.x"
          :y="bar.y"
          :width="bar.width"
          :height="bar.height"
          rx="4"
          :fill="colors.accentColor"
        />
      </g>

      <path
        v-if="profitAreaPath"
        :d="profitAreaPath"
        :fill="`url(#${gradientId})`"
        pointer-events="none"
      />
      <path
        v-if="profitLinePath"
        data-testid="profit-line"
        :d="profitLinePath"
        fill="none"
        :stroke="colors.successColor"
        stroke-width="3"
        stroke-linecap="round"
        stroke-linejoin="round"
        pointer-events="none"
      />
      <circle
        v-for="point in profitPoints"
        :key="`dot-${point.index}`"
        :cx="point.x"
        :cy="point.y"
        r="3"
        :fill="colors.successColor"
        pointer-events="none"
      />

      <rect
        :x="padding.left"
        :y="padding.top"
        :width="plotWidth"
        :height="plotHeight"
        fill="transparent"
        style="touch-action: pan-y"
      />
    </svg>

    <div
      class="pointer-events-none absolute inset-x-0 bottom-0 flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[11px] font-bold"
      :style="{ color: colors.textColor }"
    >
      <span class="inline-flex items-center gap-1.5">
        <span
          class="inline-block h-2.5 w-2.5 rounded-sm"
          :style="{ backgroundColor: colors.accentColor }"
        ></span>
        {{ revenueLabel }}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span
          class="inline-block h-2.5 w-2.5 rounded-full"
          :style="{ backgroundColor: colors.successColor }"
        ></span>
        {{ profitLabel }}
      </span>
    </div>

    <div
      v-if="hoverIndex >= 0"
      class="pointer-events-none absolute z-10 whitespace-nowrap rounded-md px-2.5 py-1.5 text-xs text-white shadow-lg"
      :style="{ ...tooltipStyle, backgroundColor: colors.tooltipBg }"
    >
      <div class="text-[10px] font-medium opacity-80">{{ dates[hoverIndex] }}</div>
      <div class="mt-0.5 flex items-center gap-1.5">
        <span
          class="inline-block h-2 w-2 rounded-sm"
          :style="{ backgroundColor: colors.accentColor }"
        ></span>
        <span>{{ revenueLabel }}:</span>
        <span class="font-bold tabular-nums">${{ formatValue(hoveredRevenue) }}</span>
      </div>
      <div
        v-if="hoveredProfit != null"
        class="mt-0.5 flex items-center gap-1.5"
      >
        <span
          class="inline-block h-2 w-2 rounded-full"
          :style="{ backgroundColor: colors.successColor }"
        ></span>
        <span>{{ profitLabel }}:</span>
        <span class="font-bold tabular-nums">${{ formatValue(hoveredProfit) }}</span>
      </div>
      <div v-else-if="emptyLabel" class="mt-0.5 text-[10px] opacity-75">
        {{ emptyLabel }}
      </div>
    </div>
  </div>
</template>
