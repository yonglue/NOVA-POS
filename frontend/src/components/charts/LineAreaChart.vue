<script setup>
import { computed, ref } from "vue";
import { formatNumber } from "../../utils/money";
import { useChartSize } from "./useChartSize";

let gradientSeq = 0;
const gradientId = `line-area-gradient-${++gradientSeq}`;

const props = defineProps({
  dates: { type: Array, default: () => [] },
  amounts: { type: Array, default: () => [] },
  accentColor: { type: String, default: "#1e40af" },
  textColor: { type: String, default: "#475569" },
  lineColor: { type: String, default: "#e2e8f0" },
  surfaceColor: { type: String, default: "#ffffff" },
  tooltipBg: { type: String, default: "rgba(8, 20, 46, 0.92)" },
  ariaLabel: { type: String, default: "" },
});

const rootRef = ref(null);
const { width, height } = useChartSize(rootRef);
const hoverIndex = ref(-1);

const padding = computed(() => ({
  left: width.value < 360 ? 40 : 48,
  right: 16,
  top: 16,
  bottom: 28,
}));

const plotWidth = computed(() =>
  Math.max(width.value - padding.value.left - padding.value.right, 10),
);
const plotHeight = computed(() =>
  Math.max(height.value - padding.value.top - padding.value.bottom, 10),
);

const numericAmounts = computed(() =>
  props.amounts.map((value) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : 0;
  }),
);

const niceStep = (rawStep) => {
  if (!Number.isFinite(rawStep) || rawStep <= 0) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(rawStep));
  const residual = rawStep / magnitude;
  const factor = residual <= 1 ? 1 : residual <= 2 ? 2 : residual <= 5 ? 5 : 10;
  return factor * magnitude;
};

const yScale = computed(() => {
  const values = numericAmounts.value;
  let min = Math.min(0, ...values);
  let max = Math.max(0, ...values);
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

const points = computed(() => {
  const count = numericAmounts.value.length;
  const { min, max } = yScale.value;
  const span = max - min || 1;
  const stepX =
    count > 1 ? plotWidth.value / (count - 1) : 0;
  return numericAmounts.value.map((value, index) => {
    const x =
      count > 1
        ? padding.value.left + index * stepX
        : padding.value.left + plotWidth.value / 2;
    const y =
      padding.value.top +
      ((max - value) / span) * plotHeight.value;
    return { x, y, value, date: props.dates[index] ?? "" };
  });
});

const linePath = computed(() => {
  const list = points.value;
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

const baseY = computed(() => {
  const { min, max } = yScale.value;
  const zero = Math.min(Math.max(0, min), max);
  const span = max - min || 1;
  return padding.value.top + ((max - zero) / span) * plotHeight.value;
});

const areaPath = computed(() => {
  const list = points.value;
  if (!list.length) return "";
  const line = linePath.value;
  const first = list[0];
  const last = list[list.length - 1];
  return `${line} L ${last.x} ${baseY.value} L ${first.x} ${baseY.value} Z`;
});

const xTickIndices = computed(() => {
  const count = props.dates.length;
  if (count <= 6) return props.dates.map((_, i) => i);
  const step = Math.ceil(count / 6);
  const indices = [];
  for (let i = 0; i < count; i += step) indices.push(i);
  const last = count - 1;
  if (indices[indices.length - 1] !== last) {
    if (last - indices[indices.length - 1] < step / 2) {
      indices[indices.length - 1] = last;
    } else {
      indices.push(last);
    }
  }
  return indices;
});

const formatAxisDate = (value) => {
  const text = String(value ?? "");
  return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.slice(5, 10) : text;
};

const formatTick = (value) =>
  `$${formatNumber(value, Number.isInteger(value) ? 0 : 1)}`;

const updateHover = (event) => {
  const list = points.value;
  if (!list.length) return;
  const rect = event.currentTarget.getBoundingClientRect();
  if (!rect.width) return;
  const x = ((event.clientX - rect.left) / rect.width) * width.value;
  let nearest = 0;
  let best = Infinity;
  for (let i = 0; i < list.length; i += 1) {
    const distance = Math.abs(list[i].x - x);
    if (distance < best) {
      best = distance;
      nearest = i;
    }
  }
  hoverIndex.value = nearest;
};

const hoverPoint = computed(() => {
  if (hoverIndex.value < 0) return null;
  return points.value[hoverIndex.value] || null;
});

const tooltipStyle = computed(() => {
  const point = hoverPoint.value;
  if (!point) return {};
  const alignLeft = point.x > width.value - 140;
  const left = Math.min(Math.max(point.x, 8), width.value - 8);
  const top = Math.max(point.y - 10, 8);
  return {
    left: `${left}px`,
    top: `${top}px`,
    transform: alignLeft ? "translate(-100%, -100%)" : "translate(0, -100%)",
  };
});
</script>

<template>
  <div
    ref="rootRef"
    data-testid="line-area-chart"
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
          <stop :offset="0" :stop-color="accentColor" stop-opacity="0.12" />
          <stop :offset="1" :stop-color="accentColor" stop-opacity="0" />
        </linearGradient>
      </defs>

      <g>
        <template v-for="tick in yScale.ticks" :key="tick">
          <line
            :x1="padding.left"
            :x2="width - padding.right"
            :y1="
              padding.top +
              ((yScale.max - tick) / (yScale.max - yScale.min || 1)) *
                plotHeight
            "
            :y2="
              padding.top +
              ((yScale.max - tick) / (yScale.max - yScale.min || 1)) *
                plotHeight
            "
            :stroke="lineColor"
            stroke-width="1"
            stroke-dasharray="4 4"
            opacity="0.7"
          />
          <text
            :x="padding.left - 8"
            :y="
              padding.top +
              ((yScale.max - tick) / (yScale.max - yScale.min || 1)) *
                plotHeight +
              4
            "
            text-anchor="end"
            :fill="textColor"
            font-size="11"
            font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
          >
            {{ formatTick(tick) }}
          </text>
        </template>
      </g>

      <path v-if="areaPath" :d="areaPath" :fill="`url(#${gradientId})`" />
      <path
        v-if="linePath"
        :d="linePath"
        fill="none"
        :stroke="accentColor"
        stroke-width="3"
        stroke-linecap="round"
        stroke-linejoin="round"
      />

      <template v-for="index in xTickIndices" :key="index">
        <text
          v-if="points[index]"
          :x="points[index].x"
          :y="height - 7"
          text-anchor="middle"
          :fill="textColor"
          font-size="10"
          font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        >
          {{ formatAxisDate(dates[index]) }}
        </text>
      </template>

      <template v-if="hoverPoint">
        <line
          :x1="hoverPoint.x"
          :x2="hoverPoint.x"
          :y1="padding.top"
          :y2="height - padding.bottom"
          :stroke="accentColor"
          stroke-width="1"
          stroke-dasharray="4 4"
          opacity="0.55"
        />
        <circle
          :cx="hoverPoint.x"
          :cy="hoverPoint.y"
          r="5"
          :fill="accentColor"
          :stroke="surfaceColor"
          stroke-width="2"
        />
      </template>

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
      v-if="hoverPoint"
      class="pointer-events-none absolute z-10 whitespace-nowrap rounded-md px-2.5 py-1.5 text-xs font-bold shadow-lg"
      :style="{
        ...tooltipStyle,
        backgroundColor: tooltipBg,
        color: '#fff',
      }"
    >
      <div class="text-[10px] font-medium opacity-80">{{ hoverPoint.date }}</div>
      <div class="tabular-nums">{{ formatTick(hoverPoint.value) }}</div>
    </div>
  </div>
</template>
