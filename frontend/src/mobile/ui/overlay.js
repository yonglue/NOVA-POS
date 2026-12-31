import { nextTick, onScopeDispose, ref, watch } from "vue";

// 移动端弹层共用的滚动锁：只锁 body，支持多个弹层叠加（详情上再开收款/历史/图片预览），
// 按引用计数释放。
// 注意：不要改 [data-mobile-scroll] 的 overflow-y。弹层都 Teleport 到 body 且铺满视口，
// 底层滚动容器不可能被手势滚到；在 iOS Safari 上切换它的 overflow 会让整个长列表
// 重新计算滚动区域，关闭详情返回列表时出现明显卡顿。
let lockCount = 0;
let previousBodyOverflow = null;

export function lockMobileScroll() {
  if (typeof document === "undefined") return () => {};

  if (lockCount === 0) {
    previousBodyOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
  }
  lockCount += 1;

  let released = false;
  return () => {
    if (released) return;
    released = true;
    lockCount = Math.max(0, lockCount - 1);
    if (lockCount > 0) return;
    document.body.style.overflow = previousBodyOverflow || "";
    previousBodyOverflow = null;
  };
}

/**
 * iOS 主屏幕独立 PWA：没有浏览器返回按钮，系统侧滑返回会把两个历史快照并排展示。
 * 这类环境下的底部弹层不写 history 标记，改由弹层自己处理左边缘滑动关闭。
 */
export function isIOSStandalonePwa() {
  if (typeof window === "undefined" || typeof navigator === "undefined") return false;
  const nav = window.navigator || navigator;
  const standalone =
    nav.standalone === true ||
    (typeof window.matchMedia === "function" &&
      window.matchMedia("(display-mode: standalone)").matches);
  if (!standalone) return false;
  const ua = String(nav.userAgent || "");
  return /iPad|iPhone|iPod/.test(ua) || (nav.platform === "MacIntel" && nav.maxTouchPoints > 1);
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

/**
 * 让 fixed 全屏弹层跟随 visualViewport：iOS/Android 键盘弹起时 visual viewport
 * 变矮并可能发生偏移，若仍按 layout viewport 的 inset-0 定位，底部按钮会被键盘遮住。
 * 仅在视口确实被压缩/偏移且未双指缩放时返回内联 frame，平时返回空对象不干扰布局。
 */
export function useVisualViewportFrame() {
  const frame = ref({});
  let viewport = null;
  let bound = false;
  let rafId = null;

  const applyUpdate = () => {
    rafId = null;
    if (!viewport || typeof window === "undefined") return;
    const height = Math.round(viewport.height);
    const offsetTop = Math.max(0, Math.round(viewport.offsetTop || 0));
    const reduced = height < window.innerHeight - 1 || offsetTop > 0;
    const zoomed = Number(viewport.scale || 1) > 1.01;
    if (!reduced || zoomed) {
      if (frame.value.height || frame.value.top) frame.value = {};
      return;
    }
    const nextTop = `${offsetTop}px`;
    const nextHeight = `${height}px`;
    if (frame.value.top === nextTop && frame.value.height === nextHeight && frame.value.bottom === "auto") {
      return;
    }
    frame.value = { top: nextTop, height: nextHeight, bottom: "auto" };
  };

  const update = () => {
    if (rafId !== null) return;
    if (typeof requestAnimationFrame === "function") {
      rafId = requestAnimationFrame(applyUpdate);
    } else {
      applyUpdate();
    }
  };

  const bind = () => {
    if (bound || typeof window === "undefined" || !window.visualViewport) return;
    viewport = window.visualViewport;
    viewport.addEventListener("resize", update);
    viewport.addEventListener("scroll", update);
    bound = true;
    applyUpdate();
  };

  bind();
  onScopeDispose(() => {
    if (rafId !== null && typeof cancelAnimationFrame === "function") {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    if (!viewport || !bound) return;
    viewport.removeEventListener("resize", update);
    viewport.removeEventListener("scroll", update);
    bound = false;
  });

  return { frame, active: () => Boolean(frame.value.height) };
}

const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled]):not([type='hidden'])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
].join(",");

/**
 * 弹层焦点陷阱与焦点归还：打开时记住触发元素，Tab 在弹层内循环，
 * 关闭/卸载时把焦点还给触发元素，避免键盘用户丢失位置。
 */
export function useDialogFocusTrap(rootRef, isOpen) {
  let previous = null;
  let boundEl = null;

  const onKeydown = (event) => {
    if (event.key !== "Tab") return;
    const root = rootRef.value;
    if (!root) return;
    const items = Array.from(root.querySelectorAll(FOCUSABLE_SELECTOR)).filter(
      (el) => el.getClientRects().length > 0 && el.getAttribute("aria-hidden") !== "true",
    );
    if (!items.length) {
      event.preventDefault();
      root.focus?.({ preventScroll: true });
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    const outside = !active || !root.contains(active) || active === root;
    if (event.shiftKey) {
      if (outside || active === first) {
        event.preventDefault();
        last.focus();
      }
    } else if (outside || active === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const unbind = () => {
    if (!boundEl) return;
    boundEl.removeEventListener("keydown", onKeydown);
    boundEl = null;
  };

  const bind = () => {
    const root = rootRef.value;
    if (!root || boundEl === root) return;
    unbind();
    boundEl = root;
    boundEl.addEventListener("keydown", onKeydown);
  };

  const restore = () => {
    if (previous && previous.isConnected && typeof previous.focus === "function") {
      previous.focus({ preventScroll: true });
    }
    previous = null;
  };

  watch(
    isOpen,
    (open, wasOpen) => {
      if (open) {
        if (!previous && typeof document !== "undefined" && document.activeElement instanceof HTMLElement) {
          previous = document.activeElement === document.body ? null : document.activeElement;
        }
        nextTick(bind);
        return;
      }
      unbind();
      if (wasOpen) restore();
    },
    { immediate: true },
  );

  onScopeDispose(() => {
    unbind();
    if (isOpen.value) restore();
  });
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
