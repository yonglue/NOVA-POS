import { onScopeDispose, watch } from "vue";

// 移动端弹层共用的滚动锁：同时锁 body 与 MobileLayout 的内部滚动容器，
// 支持多个弹层叠加（详情上再开收款/历史/图片预览），按引用计数释放。
let lockCount = 0;
let previous = null;

function findScroller() {
  return document.querySelector("[data-mobile-scroll]");
}

export function lockMobileScroll() {
  if (typeof document === "undefined") return () => {};

  if (lockCount === 0) {
    const scroller = findScroller();
    previous = {
      bodyOverflow: document.body.style.overflow,
      scrollerOverflow: scroller ? scroller.style.overflowY : "",
    };
    document.body.style.overflow = "hidden";
    if (scroller) scroller.style.overflowY = "hidden";
  }
  lockCount += 1;

  let released = false;
  return () => {
    if (released) return;
    released = true;
    lockCount = Math.max(0, lockCount - 1);
    if (lockCount > 0) return;
    document.body.style.overflow = previous?.bodyOverflow || "";
    const scroller = findScroller();
    if (scroller) scroller.style.overflowY = previous?.scrollerOverflow || "";
    previous = null;
  };
}

export function isTextEntryTarget(target) {
  if (!(target instanceof Element)) return false;
  const editable = target.closest("[contenteditable='true']");
  if (editable) return true;
  const field = target.closest("textarea, select, input");
  if (!field) return false;
  if (field.tagName !== "INPUT") return true;
  const type = (field.getAttribute("type") || "text").toLowerCase();
  return !["button", "submit", "reset", "checkbox", "radio", "file", "range", "color", "hidden"].includes(type);
}

// ===== 移动端返回键：弹层打开时压入一条 history 标记 =====
// 多个弹层共用同一条标记；按一次返回只关闭最上层弹层，标记还在则
// 重新压入，保证不会误退出页面。全部弹层关闭时自动把标记退掉。
const backStack = [];
let markerInHistory = false;
let closingMarker = false;
let popListenerBound = false;

function isLayerMarker(state) {
  return Boolean(state && state.__novaMobileLayer === true);
}

function stripLayerMarker(state) {
  if (!state || typeof state !== "object") return {};
  const { __novaMobileLayer, ...rest } = state;
  return rest;
}

function pushLayerMarker() {
  if (typeof window === "undefined") return;
  window.history.pushState(
    { ...stripLayerMarker(window.history.state), __novaMobileLayer: true },
    "",
    window.location.href,
  );
  markerInHistory = true;
}

function handlePopState() {
  if (isLayerMarker(window.history.state)) return;

  if (closingMarker) {
    closingMarker = false;
    markerInHistory = false;
    if (backStack.length > 0) pushLayerMarker();
    return;
  }

  if (!markerInHistory) return;
  markerInHistory = false;

  const top = backStack[backStack.length - 1];
  if (!top || !top.active) return;

  let shouldClose = true;
  try {
    shouldClose = top.onBack() !== false;
  } catch (error) {
    console.error("Mobile back handler failed", error);
  }
  if (shouldClose) {
    top.active = false;
    backStack.pop();
  }
  if (backStack.length > 0) pushLayerMarker();
}

function ensurePopListener() {
  if (popListenerBound || typeof window === "undefined") return;
  window.addEventListener("popstate", handlePopState);
  popListenerBound = true;
}

/**
 * 注册一个移动端弹层的返回键处理，返回释放函数。
 * onBack 返回 false 表示本次不关闭（例如收款正在提交），标记会重新压入。
 */
export function pushMobileBack(onBack) {
  if (typeof window === "undefined") return () => {};
  ensurePopListener();

  const entry = { onBack, active: true };
  backStack.push(entry);
  if (!markerInHistory && !closingMarker) {
    if (isLayerMarker(window.history.state)) {
      markerInHistory = true;
    } else {
      pushLayerMarker();
    }
  }

  return () => {
    if (!entry.active) return;
    entry.active = false;
    const index = backStack.indexOf(entry);
    if (index >= 0) backStack.splice(index, 1);

    if (backStack.length > 0 || !markerInHistory) return;
    if (isLayerMarker(window.history.state)) {
      markerInHistory = false;
      closingMarker = true;
      window.history.back();
    } else {
      markerInHistory = false;
    }
  };
}

/** 响应式弹层状态绑定返回键；组件卸载时自动释放。 */
export function useMobileBack(isOpen, onBack) {
  let release = null;
  const sync = (open) => {
    if (open && !release) {
      release = pushMobileBack(onBack);
    } else if (!open && release) {
      const current = release;
      release = null;
      current();
    }
  };
  watch(isOpen, sync, { immediate: true });
  onScopeDispose(() => {
    if (!release) return;
    const current = release;
    release = null;
    current();
  });
}