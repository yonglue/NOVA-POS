import { onMounted, onUnmounted, ref } from "vue";

/**
 * 给纯 SVG 图表提供真实容器尺寸；缺少 ResizeObserver 时退回到窗口尺寸监听。
 */
export function useChartSize(targetRef, fallback = { width: 640, height: 288 }) {
  const width = ref(fallback.width);
  const height = ref(fallback.height);
  let observer = null;

  const measure = () => {
    const el = targetRef.value;
    if (!el || typeof el.getBoundingClientRect !== "function") return;
    const rect = el.getBoundingClientRect();
    if (rect.width > 1) width.value = rect.width;
    if (rect.height > 1) height.value = rect.height;
  };

  onMounted(() => {
    measure();
    if (typeof ResizeObserver !== "undefined" && targetRef.value) {
      observer = new ResizeObserver(measure);
      observer.observe(targetRef.value);
    }
    window.addEventListener("resize", measure);
  });

  onUnmounted(() => {
    if (observer) observer.disconnect();
    window.removeEventListener("resize", measure);
  });

  return { width, height };
}
