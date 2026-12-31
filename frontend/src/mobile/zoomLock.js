// @ts-check
import { isMobileLayout } from "../utils/layout";

export const MOBILE_ZOOM_LOCK_CLASS = "mobile-zoom-lock";

/**
 * 移动端禁止页面缩放：
 * - 阻止 iOS Safari 的双指捏合手势（gesturestart / gesturechange）
 * - 多指开始触摸时临时挂载非 passive 的 touchmove，阻止 Android / WebView 捏合缩放；
 *   单指时不挂 touchmove，避免影响列表滚动与弹层滑动的流畅度
 * - 给 <html> 挂 .mobile-zoom-lock，由 style.css 统一禁止双击放大、输入框聚焦放大和字号自动缩放
 * 桌面安装壳（pywebview / WebView2）由 isMobileLayout() 排除，不生效。
 */
export function installMobileZoomLock({ doc, win, isMobile } = {}) {
  const documentRef = doc || (typeof document !== "undefined" ? document : null);
  const windowRef = win || (typeof window !== "undefined" ? window : null);
  const mobileCheck = isMobile || isMobileLayout;
  if (!documentRef || !windowRef) return () => {};

  const root = documentRef.documentElement;
  let touchMoveBound = false;
  let lastLocked = null;

  const preventIfMobile = (event) => {
    if (!mobileCheck()) return;
    if (event.cancelable) event.preventDefault();
  };

  const onMultiTouchMove = (event) => {
    if (!mobileCheck()) return;
    if ((event.touches?.length || 0) > 1 && event.cancelable) {
      event.preventDefault();
    }
  };

  const bindMultiTouchMove = () => {
    if (touchMoveBound) return;
    documentRef.addEventListener("touchmove", onMultiTouchMove, { passive: false });
    touchMoveBound = true;
  };

  const unbindMultiTouchMove = () => {
    if (!touchMoveBound) return;
    documentRef.removeEventListener("touchmove", onMultiTouchMove);
    touchMoveBound = false;
  };

  const handleTouchStart = (event) => {
    if (!mobileCheck()) return;
    if ((event.touches?.length || 0) > 1) bindMultiTouchMove();
  };

  const handleTouchEnd = (event) => {
    if ((event.touches?.length || 0) <= 1) unbindMultiTouchMove();
  };

  const syncClass = () => {
    const locked = Boolean(mobileCheck());
    if (locked === lastLocked) return;
    lastLocked = locked;
    if (locked) root?.classList?.add(MOBILE_ZOOM_LOCK_CLASS);
    else {
      root?.classList?.remove(MOBILE_ZOOM_LOCK_CLASS);
      unbindMultiTouchMove();
    }
  };

  documentRef.addEventListener("gesturestart", preventIfMobile, { passive: false });
  documentRef.addEventListener("gesturechange", preventIfMobile, { passive: false });
  documentRef.addEventListener("touchstart", handleTouchStart, { passive: true });
  documentRef.addEventListener("touchend", handleTouchEnd, { passive: true });
  documentRef.addEventListener("touchcancel", handleTouchEnd, { passive: true });
  windowRef.addEventListener("resize", syncClass);
  windowRef.addEventListener("pywebviewready", syncClass);
  syncClass();

  return () => {
    documentRef.removeEventListener("gesturestart", preventIfMobile);
    documentRef.removeEventListener("gesturechange", preventIfMobile);
    documentRef.removeEventListener("touchstart", handleTouchStart);
    documentRef.removeEventListener("touchend", handleTouchEnd);
    documentRef.removeEventListener("touchcancel", handleTouchEnd);
    windowRef.removeEventListener("resize", syncClass);
    windowRef.removeEventListener("pywebviewready", syncClass);
    unbindMultiTouchMove();
    root?.classList?.remove(MOBILE_ZOOM_LOCK_CLASS);
  };
}