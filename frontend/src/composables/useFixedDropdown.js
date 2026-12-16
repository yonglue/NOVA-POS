import { onBeforeUnmount, onMounted, ref } from "vue";

/**
 * 固定定位下拉：表格卡片改成内部滚动后，单元格里的 absolute 下拉会被
 * overflow-auto 裁切。这里按输入框位置算 fixed 坐标，元素仍留在原 DOM 结构里。
 */
export function useFixedDropdown(anchorGetter, options = {}) {
  const maxWidth = options.maxWidth ?? 420;
  const maxViewportRatio = options.maxViewportRatio ?? 0.7;
  const maxListHeight = options.maxListHeight ?? 320;
  const minListHeight = options.minListHeight ?? 120;

  const panelStyle = ref({});
  const listStyle = ref({});
  const anchor = ref(null);
  let rafId = 0;

  const update = (el) => {
    if (el) anchor.value = el;
    const target = anchor.value || anchorGetter?.();
    if (!target || typeof target.getBoundingClientRect !== "function") return;
    const rect = target.getBoundingClientRect();
    if (rect.width === 0 && rect.height === 0) return;

    if (typeof window === "undefined") return;
    const width = Math.min(maxWidth, window.innerWidth * maxViewportRatio);
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    const gap = 4;
    const spaceBelow = window.innerHeight - rect.bottom - gap - 8;
    const spaceAbove = rect.top - gap - 8;
    const openUp = spaceBelow < 180 && spaceAbove > spaceBelow;
    const available = Math.max(minListHeight, openUp ? spaceAbove : spaceBelow);
    const listMax = Math.floor(Math.min(maxListHeight, available));

    panelStyle.value = openUp
      ? {
          left: `${left}px`,
          width: `${Math.floor(width)}px`,
          bottom: `${Math.round(window.innerHeight - rect.top + gap)}px`,
        }
      : {
          left: `${left}px`,
          width: `${Math.floor(width)}px`,
          top: `${Math.round(rect.bottom + gap)}px`,
        };
    listStyle.value = { maxHeight: `${listMax}px` };
  };

  const scheduleUpdate = (el) => {
    if (el) anchor.value = el;
    if (typeof requestAnimationFrame === "undefined") {
      update();
      return;
    }
    cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(() => update());
  };

  const onViewportChange = () => {
    if (anchor.value) scheduleUpdate();
  };

  onMounted(() => {
    window.addEventListener("resize", onViewportChange);
    window.addEventListener("scroll", onViewportChange, true);
  });

  onBeforeUnmount(() => {
    if (typeof cancelAnimationFrame !== "undefined") cancelAnimationFrame(rafId);
    window.removeEventListener("resize", onViewportChange);
    window.removeEventListener("scroll", onViewportChange, true);
  });

  return { panelStyle, listStyle, update, scheduleUpdate };
}