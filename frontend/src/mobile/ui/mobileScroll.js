export const MOBILE_SCROLL_TO_TOP_EVENT = "mobile-scroll-to-top";

// 列表页筛选/搜索/状态/周期变更时通知布局层归零主滚动容器，
// 同时清除该 Tab 记住的旧滚动位置。
export function resetMobileScrollTop(options = {}) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(
    new CustomEvent(MOBILE_SCROLL_TO_TOP_EVENT, {
      detail: { behavior: options.behavior === "smooth" ? "smooth" : "auto" },
    }),
  );
}
