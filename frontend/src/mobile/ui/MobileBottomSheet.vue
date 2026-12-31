<template>
  <Teleport to="body">
    <Transition name="mobile-bottom-sheet">
      <div
        v-if="open"
        ref="sheetEl"
        role="dialog"
        aria-modal="true"
        :aria-label="ariaLabel || title"
        tabindex="-1"
        class="mobile-bottom-sheet-root fixed inset-0 z-[var(--mobile-z-bottom-sheet)] flex flex-col justify-end outline-none"
        :style="viewportFrame"
        @click.self="requestClose"
        @keydown.esc.stop.prevent="requestClose"
      >
        <div
          class="mobile-bottom-sheet-panel relative z-10 flex w-full flex-col overflow-hidden rounded-t-3xl bg-surface shadow-2xl"
          :class="panelClass"
          :style="viewportFrame.height ? { maxHeight: '100%' } : null"
        >
          <header class="flex shrink-0 items-start justify-between gap-3 border-b border-line px-4 py-3">
            <div class="min-w-0">
              <h2 class="truncate text-base font-bold text-primary">{{ title }}</h2>
              <slot name="subtitle" />
            </div>
            <MobileIconButton :aria-label="$tv('Cerrar')" @click="requestClose">
              <X :size="20" />
            </MobileIconButton>
          </header>

          <div
            class="min-h-0 flex-1 overflow-y-auto overscroll-contain"
            :class="bodyClass"
            :style="!$slots.footer ? { paddingBottom: 'calc(16px + env(safe-area-inset-bottom))' } : null"
          >
            <slot />
          </div>

          <div
            v-if="$slots.footer"
            class="shrink-0 border-t border-line bg-surface px-4 pt-3 pb-[calc(12px+env(safe-area-inset-bottom))]"
          >
            <slot name="footer" />
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { nextTick, onDeactivated, onUnmounted, ref, watch } from "vue";
import { X } from "lucide-vue-next";
import MobileIconButton from "./MobileIconButton.vue";
import { isIOSStandalonePwa, lockMobileScroll, useDialogFocusTrap, useMobileBack, useVisualViewportFrame } from "./overlay";

// 移动端底部弹层统一壳：遮罩 token、层级、滚动锁、焦点、返回键和底部安全区只在这里维护。
const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  ariaLabel: { type: String, default: "" },
  panelClass: { type: String, default: "max-h-[92dvh]" },
  bodyClass: { type: String, default: "" },
  closeDisabled: { type: Boolean, default: false },
  // 返回/关闭前校验：返回 false 时保留当前弹层与返回键处理（用于未保存确认等）。
  beforeClose: { type: Function, default: null },
});
const emit = defineEmits(["close"]);

// iOS 独立 PWA 的原生侧滑返回会把上一历史快照和当前页并排预览；
// 底部弹层不产生历史标记，并自己接管左边缘右滑关闭，避免出现双页分屏。
const useEdgeSwipeBack = isIOSStandalonePwa();
const EDGE_GUARD_PX = 24;
const EDGE_CLOSE_PX = 48;

const sheetEl = ref(null);
const { frame: viewportFrame } = useVisualViewportFrame();
useDialogFocusTrap(sheetEl, () => props.open);
let releaseScrollLock = null;
let gestureEl = null;
let edgeSwipe = null;

function requestClose() {
  if (props.closeDisabled) return false;
  if (props.beforeClose && props.beforeClose() === false) return false;
  emit("close");
  return true;
}

function releaseLock() {
  if (!releaseScrollLock) return;
  releaseScrollLock();
  releaseScrollLock = null;
}

function onSheetTouchStart(event) {
  if (!props.open || event.touches.length !== 1) return;
  const touch = event.touches[0];
  if (touch.clientX > EDGE_GUARD_PX) return;
  // iOS Safari 13.4+ 可用 touchstart.preventDefault 阻止系统侧滑返回手势。
  if (event.cancelable) event.preventDefault();
  edgeSwipe = { startX: touch.clientX, startY: touch.clientY };
}

function onSheetTouchMove(event) {
  if (!edgeSwipe || event.touches.length !== 1) return;
  const touch = event.touches[0];
  const dx = touch.clientX - edgeSwipe.startX;
  const dy = touch.clientY - edgeSwipe.startY;
  if (dx > 0 && Math.abs(dx) > Math.abs(dy)) {
    if (event.cancelable) event.preventDefault();
    if (dx >= EDGE_CLOSE_PX) {
      edgeSwipe = null;
      requestClose();
    }
    return;
  }
  if (Math.abs(dy) > Math.abs(dx) + 10) edgeSwipe = null;
}

function onSheetTouchEnd() {
  edgeSwipe = null;
}

function unbindEdgeSwipe() {
  if (!gestureEl) return;
  gestureEl.removeEventListener("touchstart", onSheetTouchStart);
  gestureEl.removeEventListener("touchmove", onSheetTouchMove);
  gestureEl.removeEventListener("touchend", onSheetTouchEnd);
  gestureEl.removeEventListener("touchcancel", onSheetTouchEnd);
  gestureEl = null;
  edgeSwipe = null;
}

function bindEdgeSwipe() {
  if (!useEdgeSwipeBack) return;
  const el = sheetEl.value;
  if (!el || gestureEl === el) return;
  unbindEdgeSwipe();
  gestureEl = el;
  gestureEl.addEventListener("touchstart", onSheetTouchStart, { passive: false });
  gestureEl.addEventListener("touchmove", onSheetTouchMove, { passive: false });
  gestureEl.addEventListener("touchend", onSheetTouchEnd);
  gestureEl.addEventListener("touchcancel", onSheetTouchEnd);
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      unbindEdgeSwipe();
      const root = sheetEl.value;
      if (root && root.contains(document.activeElement)) {
        document.activeElement.blur?.();
      }
      releaseLock();
      return;
    }
    if (!releaseScrollLock) releaseScrollLock = lockMobileScroll();
    nextTick(() => {
      sheetEl.value?.focus({ preventScroll: true });
      bindEdgeSwipe();
    });
  },
  { immediate: true },
);

useMobileBack(
  () => props.open && !useEdgeSwipeBack,
  () => requestClose(),
);

onDeactivated(() => {
  unbindEdgeSwipe();
  if (props.open) emit("close");
});

onUnmounted(() => {
  unbindEdgeSwipe();
  releaseLock();
});
</script>

<style scoped>
/* 只过渡遮罩背景色和面板位移，不对根节点做 opacity 动画；
   否则关闭/返回时整个面板变半透明，底层列表会透出来形成重影。 */
.mobile-bottom-sheet-root { background-color: var(--color-scrim); }
.mobile-bottom-sheet-enter-active,
.mobile-bottom-sheet-leave-active { transition: background-color 0.18s ease; }
.mobile-bottom-sheet-enter-from,
.mobile-bottom-sheet-leave-to { background-color: transparent; }
.mobile-bottom-sheet-enter-active .mobile-bottom-sheet-panel { transition: transform 0.24s cubic-bezier(0.16, 1, 0.3, 1); }
.mobile-bottom-sheet-leave-active .mobile-bottom-sheet-panel { transition: transform 0.18s ease-in; }
.mobile-bottom-sheet-enter-from .mobile-bottom-sheet-panel,
.mobile-bottom-sheet-leave-to .mobile-bottom-sheet-panel { transform: translateY(100%); }
</style>