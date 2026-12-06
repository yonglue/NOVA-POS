// 单一响应式断点：小于该宽度才可能走移动端只读壳。
export const MOBILE_LAYOUT_MAX_WIDTH = 1024;

// 桌面安装包（pywebview/WebView2）始终用桌面壳：收银机窗口被缩窄时
// 不能突然变成"手机版"，那是两套完全不同的导航。
export function isDesktopShell() {
  if (typeof window === "undefined") return false;
  return Boolean(window.pywebview) || /WebView2/i.test(navigator.userAgent || "");
}

export function isMobileLayout() {
  if (typeof window === "undefined") return false;
  if (isDesktopShell()) return false;
  return window.innerWidth < MOBILE_LAYOUT_MAX_WIDTH;
}
