<!-- src/components/TrendChart.vue -->
<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import LineAreaChart from "./charts/LineAreaChart.vue";

const props = defineProps({
  dates: { type: Array, default: () => [] },
  amounts: { type: Array, default: () => [] },
  ariaLabel: { type: String, default: "" },
});

const themeVersion = ref(0);
let observer = null;

const getCssVar = (name) => {
  if (typeof window === "undefined") return "";
  return getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim();
};

const chartColors = computed(() => {
  // 依赖主题版本，深浅色切换后重新读取 CSS 语义令牌
  themeVersion.value;
  const isDark = document.documentElement.classList.contains("dark");
  return {
    accentColor: getCssVar("--color-accent") || "#1e40af",
    textColor: getCssVar("--color-secondary") || "#475569",
    lineColor: getCssVar("--color-line") || "#e2e8f0",
    surfaceColor: getCssVar("--color-surface") || (isDark ? "#1e293b" : "#ffffff"),
    tooltipBg: getCssVar("--color-hero-soft") || "rgba(8, 20, 46, 0.92)",
  };
});

onMounted(() => {
  observer = new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      if (mutation.attributeName === "class") themeVersion.value += 1;
    });
  });
  observer.observe(document.documentElement, { attributes: true });
});

onUnmounted(() => {
  if (observer) observer.disconnect();
});
</script>

<template>
  <LineAreaChart
    :dates="props.dates"
    :amounts="props.amounts"
    :accent-color="chartColors.accentColor"
    :text-color="chartColors.textColor"
    :line-color="chartColors.lineColor"
    :surface-color="chartColors.surfaceColor"
    :tooltip-bg="chartColors.tooltipBg"
    :aria-label="ariaLabel"
  />
</template>
