// 单一响应式断点：小于该宽度一律走移动端只读壳。
// 与 Windows 启动器最小窗口 1024×700 对齐；不要在页面里另写 768。
export const MOBILE_LAYOUT_MAX_WIDTH = 1024;

export function isMobileLayout() {
  if (typeof window === "undefined") return false;
  return window.innerWidth < MOBILE_LAYOUT_MAX_WIDTH;
}
