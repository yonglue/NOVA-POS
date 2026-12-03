import { onBeforeUnmount, onMounted, ref, watch } from "vue";

/**
 * 弹窗列表的纯键盘导航，口径与「Pendientes」挂单池一致：
 * ↑↓ 移动（自动滚动到可见）、Enter 触发当前行、F2 聚焦搜索框。
 * 搜索框里的 ↑↓ 同样移动列表；其它输入框/下拉里的方向键不拦截。
 *
 * keyOf：可选，行的稳定标识。列表因为展开/收起而变化时，用它把焦点留在原行，
 * 而不是按索引硬套到下一条。
 */
export function useListKeyboardNav({
  isOpen,
  rows,
  onEnter,
  searchRef = null,
  enabled = true,
  keyOf = null,
}) {
  const activeIndex = ref(-1);
  const listRef = ref(null);
  const activeKey = ref(null);

  const rowList = () => (Array.isArray(rows.value) ? rows.value : []);
  const rowCount = () => rowList().length;

  const scrollActive = () => {
    if (activeIndex.value < 0) return;
    requestAnimationFrame(() => {
      listRef.value
        ?.querySelector('[data-active="true"]')
        ?.scrollIntoView({ block: "nearest" });
    });
  };

  const syncKey = () => {
    if (!keyOf || activeIndex.value < 0) return;
    const row = rowList()[activeIndex.value];
    activeKey.value = row ? keyOf(row) : null;
  };

  const reset = () => {
    activeIndex.value = rowCount() ? 0 : -1;
    syncKey();
    scrollActive();
  };

  watch(
    () => isOpen.value,
    (open) => {
      if (open) reset();
    },
  );

  watch(
    () => rowCount(),
    () => {
      if (!isOpen.value) return;
      if (!rowCount()) {
        activeIndex.value = -1;
        activeKey.value = null;
        return;
      }
      if (keyOf && activeKey.value != null) {
        const found = rowList().findIndex((row) => keyOf(row) === activeKey.value);
        if (found >= 0) {
          activeIndex.value = found;
          return;
        }
      }
      if (activeIndex.value >= rowCount()) activeIndex.value = rowCount() - 1;
      if (activeIndex.value < 0) activeIndex.value = 0;
      syncKey();
    },
  );

  const isSearchBox = (el) => Boolean(searchRef?.value && el === searchRef.value);

  const handleKeydown = (event) => {
    if (!enabled || !isOpen.value) return;
    const target = event.target;
    const tag = target?.tagName;

    if (event.key === "F2" && searchRef?.value) {
      event.preventDefault();
      event.stopPropagation();
      searchRef.value.focus?.();
      searchRef.value.select?.();
      return;
    }

    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      if (!rowCount()) return;
      // 搜索框里照样翻列表；其它输入控件里的方向键留给它自己
      if (["INPUT", "TEXTAREA", "SELECT"].includes(tag) && !isSearchBox(target)) return;
      event.preventDefault();
      event.stopPropagation();
      const step = event.key === "ArrowDown" ? 1 : -1;
      const len = rowCount();
      activeIndex.value = (activeIndex.value + step + len) % len;
      syncKey();
      scrollActive();
      return;
    }

    if (event.key === "Enter" && !event.isComposing) {
      // 搜索框以外的输入控件回车交给表单自己
      if (["TEXTAREA", "SELECT"].includes(tag)) return;
      if (tag === "INPUT" && !isSearchBox(target)) return;
      const row = rowList()[activeIndex.value];
      if (!row) return;
      event.preventDefault();
      event.stopPropagation();
      onEnter?.(row, activeIndex.value);
    }
  };

  onMounted(() => window.addEventListener("keydown", handleKeydown, true));
  onBeforeUnmount(() => window.removeEventListener("keydown", handleKeydown, true));

  return { activeIndex, listRef, scrollActive, reset };
}
