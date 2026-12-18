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

// ===== 移动端返回键：每个弹层一条 history 标记 =====
// 嵌套弹层按打开顺序各自占一条历史记录，系统返回/原生右滑每次只关闭最上层，
// 不会在关闭上层时露出底层页面或误退出应用。
const backStack = [];
const settleWaiters = [];
let reconcileScheduled = false;
let pendingPop = 0;

function isLayerMarker(state) {
  return Boolean(state && state.__novaMobileLayer === true);
}

function stripLayerMarker(state) {
  if (!state || typeof state !== "object") return {};
  const { __novaMobileLayer, ...rest } = state;
  return rest;
}

// 页面刷新后可能残留一条旧标记；沿用当前 history.state，避免打开弹层时多压一条。
let markerCount =
  typeof window !== "undefined" && isLayerMarker(window.history.state) ? 1 : 0;

function pushLayerMarker() {
  if (typeof window === "undefined") return;
  window.history.pushState(
    { ...stripLayerMarker(window.history.state), __novaMobileLayer: true },
    "",
    window.location.href,
  );
  markerCount += 1;
}

function flushSettleWaiters() {
  while (settleWaiters.length > 0) {
    settleWaiters.shift()();
  }
}

function maybeFlushSettled() {
  if (reconcileScheduled || pendingPop > 0) return;
  if (markerCount !== backStack.length) return;
  flushSettleWaiters();
}

function reconcileHistory() {
  if (typeof window === "undefined" || reconcileScheduled) return;
  reconcileScheduled = true;
  Promise.resolve().then(() => {
    reconcileScheduled = false;
    if (typeof window === "undefined" || pendingPop > 0) return;

    if (markerCount > 0 && !isLayerMarker(window.history.state)) {
      markerCount = 0;
    }
    const desired = backStack.length;
    while (markerCount < desired) pushLayerMarker();
    if (markerCount > desired) {
      const delta = markerCount - desired;
      pendingPop = delta;
      window.history.go(-delta);
      return;
    }
    maybeFlushSettled();
  });
}

function handlePopState() {
  if (typeof window === "undefined") return;

  if (pendingPop > 0) {
    markerCount = Math.max(0, markerCount - pendingPop);
    pendingPop = 0;
    reconcileHistory();
    return;
  }

  if (backStack.length === 0) {
    markerCount = 0;
    // 桌面端前进到遗留 marker 时顺手清掉标记，保持状态干净。
    if (isLayerMarker(window.history.state)) {
      window.history.replaceState(
        stripLayerMarker(window.history.state),
        "",
        window.location.href,
      );
    }
    maybeFlushSettled();
    return;
  }

  markerCount = Math.max(0, markerCount - 1);
  const top = backStack[backStack.length - 1];
  if (!top || !top.active) {
    reconcileHistory();
    return;
  }

  let shouldClose = true;
  try {
    shouldClose = top.onBack() !== false;
  } catch (error) {
    console.error("Mobile back handler failed", error);
  }

  if (shouldClose) {
    top.active = false;
    backStack.pop();
    if (markerCount === backStack.length) {
      maybeFlushSettled();
    } else {
      reconcileHistory();
    }
  } else {
    // onBack 拦截了返回（例如收款正在提交），把刚消耗的标记补回来。
    while (markerCount < backStack.length) pushLayerMarker();
    maybeFlushSettled();
  }
}

let popListenerBound = false;

function ensurePopListener() {
  if (popListenerBound || typeof window === "undefined") return;
  window.addEventListener("popstate", handlePopState);
  popListenerBound = true;
}

/**
 * 等待程序化关闭弹层触发的 history.go() 处理完毕。
 * 用于「关闭当前详情后立刻打开另一个详情」的接力场景，避免两次返回事件互相抢栈。
 */
export function whenMobileBackSettled() {
  if (typeof window === "undefined") return Promise.resolve();
  if (!reconcileScheduled && pendingPop === 0) {
    if (markerCount === backStack.length) return Promise.resolve();
    reconcileHistory();
  }
  return new Promise((resolve) => settleWaiters.push(resolve));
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
  if (pendingPop === 0 && !reconcileScheduled) {
    while (markerCount < backStack.length) pushLayerMarker();
    if (markerCount > backStack.length) reconcileHistory();
  } else {
    reconcileHistory();
  }

  return () => {
    if (!entry.active) return;
    entry.active = false;
    const index = backStack.indexOf(entry);
    if (index >= 0) backStack.splice(index, 1);
    reconcileHistory();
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
  // DOM 渲染完成后再压标记：Safari 原生返回动画使用历史条目快照，
  // 等弹层出现在屏幕上再压栈，能避免关闭嵌套上层时露出旧页面快照。
  watch(isOpen, sync, { immediate: true, flush: "post" });
  onScopeDispose(() => {
    if (!release) return;
    const current = release;
    release = null;
    current();
  });
}
