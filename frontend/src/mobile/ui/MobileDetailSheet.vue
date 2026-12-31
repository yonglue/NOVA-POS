<template>
  <Teleport to="body">
    <div
      v-if="open"
      ref="sheetEl"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      tabindex="-1"
      class="mobile-detail-sheet fixed inset-0 z-[var(--mobile-z-detail-sheet)] flex touch-pan-y flex-col outline-none"
      :class="immersive ? 'bg-black' : 'bg-surface-raised'"
      :style="[viewportFrame, {
        transform: `translateX(${swipeX}px)`,
        transition: isSwiping ? 'none' : 'transform 0.18s cubic-bezier(0.16, 1, 0.3, 1)',
        boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0, 0, 0, 0.1)' : 'none',
      }]"
      @touchstart.passive="onTouchStart"
      @touchmove="onTouchMove"
      @touchend.passive="onTouchEnd"
      @touchcancel.passive="onTouchCancel"
      @keydown.esc.stop.prevent="emitClose"
    >
      <header v-if="!immersive" class="flex shrink-0 items-center gap-2 border-b border-line bg-surface px-4 pb-2 pt-[calc(8px+env(safe-area-inset-top))]" @click="onHeaderClick">
        <MobileIconButton :aria-label="$tv('Volver')" @click="emitClose">
          <ArrowLeft :size="20" />
        </MobileIconButton>
        <h2 class="min-w-0 flex-1 truncate text-sm font-bold text-primary">{{ title }}</h2>
        <div v-if="$slots.actions" class="flex shrink-0 items-center gap-1.5">
          <slot name="actions" />
        </div>
      </header>

      <div
        ref="bodyEl"
        class="flex flex-1 flex-col overflow-y-auto overscroll-contain"
        :class="[bodyClass, immersive ? 'bg-black' : 'bg-surface-raised']"
        :style="!immersive && !$slots.footer ? { paddingBottom: 'calc(16px + env(safe-area-inset-bottom))' } : null"
      >
        <slot />
      </div>

      <div
        v-if="$slots.footer"
        class="shrink-0 border-t border-line bg-surface px-4 pt-2.5 pb-[calc(12px+env(safe-area-inset-bottom))]"
      >
        <slot name="footer" />
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, watch, nextTick, onUnmounted, onDeactivated } from "vue";
import { ArrowLeft } from "lucide-vue-next";
import MobileIconButton from "./MobileIconButton.vue";
import { lockMobileScroll, useDialogFocusTrap, useMobileBack, useVisualViewportFrame } from "./overlay";

// 移动端全屏详情壳：统一返回头、右滑返回手势、头部操作插槽和固定底栏
// 左边缘区域留给 iOS/Android 系统返回手势，自定义右滑只响应该区域之外的拖动，
// 避免原生返回动画和 translateX 同时执行。
//
// 返回按钮/系统返回/右滑超过阈值都直接 emit close，不再做整屏滑出动画：
// 满屏 fixed 图层带阴影做 transform 动画在 iPhone 上会掉帧，而且原先等待动画的
// 定时器会让返回多停 200ms；即时关闭体感最快。
const NATIVE_EDGE_GUARD = 56;
const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  bodyClass: { type: String, default: "" },
  // 沉浸式全屏：隐藏标准顶栏，内容铺满整个视口（全屏扫码等场景）。
  immersive: { type: Boolean, default: false },
  // 返回/关闭前校验：返回 false 时保留当前弹层与返回栈标记（用于未保存确认等）。
  beforeClose: { type: Function, default: null },
});
const emit = defineEmits(["close"]);

const sheetEl = ref(null);
const bodyEl = ref(null);
const { frame: viewportFrame } = useVisualViewportFrame();
useDialogFocusTrap(sheetEl, () => props.open);
const swipeX = ref(0);
const isSwiping = ref(false);
let tracking = false;
let startX = 0;
let startY = 0;
let releaseScrollLock = null;

function resetSwipe() {
  tracking = false;
  isSwiping.value = false;
  swipeX.value = 0;
}

function guardedClose() {
  if (props.beforeClose && props.beforeClose() === false) return false;
  emit("close");
  return undefined;
}

function emitClose() {
  if (!props.open) return;
  resetSwipe();
  guardedClose();
}

function onHeaderClick(event) {
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (target.closest("button, a, input, textarea, select, label, [role='button'], [data-mobile-no-top]")) {
    return;
  }
  const el = bodyEl.value;
  if (!el || el.scrollTop <= 0) return;
  el.scrollTo({ top: 0, behavior: "smooth" });
}

function getScrollTop() {
  return bodyEl.value?.scrollTop || 0;
}

function setScrollTop(top) {
  const el = bodyEl.value;
  if (!el) return;
  el.scrollTop = Math.max(0, Number(top) || 0);
}

defineExpose({ getScrollTop, setScrollTop });

const isFormTarget = (target) =>
  target instanceof Element &&
  Boolean(target.closest("input, textarea, select, [contenteditable='true']"));

const onTouchStart = (event) => {
  if (!props.open || event.touches.length !== 1) return;
  const touch = event.touches[0];
  // 系统返回手势优先：左边缘 56px 内不使用自定义手势。
  if (touch.clientX < NATIVE_EDGE_GUARD || isFormTarget(event.target)) return;
  startX = touch.clientX;
  startY = touch.clientY;
  tracking = true;
  isSwiping.value = true;
};

const onTouchMove = (event) => {
  if (!tracking || event.touches.length !== 1) return;
  const deltaX = event.touches[0].clientX - startX;
  const deltaY = event.touches[0].clientY - startY;
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY)) {
    if (event.cancelable) event.preventDefault();
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};

const onTouchEnd = () => {
  if (!tracking) return;
  tracking = false;
  isSwiping.value = false;
  if (swipeX.value > 100) {
    emitClose();
  } else {
    swipeX.value = 0;
  }
};

const onTouchCancel = () => {
  resetSwipe();
};

watch(
  () => props.open,
  (open) => {
    resetSwipe();
    if (open) {
      if (!releaseScrollLock) releaseScrollLock = lockMobileScroll();
      nextTick(() => sheetEl.value?.focus({ preventScroll: true }));
    } else if (releaseScrollLock) {
      releaseScrollLock();
      releaseScrollLock = null;
    }
  },
  { immediate: true },
);

useMobileBack(() => props.open, () => {
  if (!props.open) return;
  resetSwipe();
  return guardedClose();
});

onDeactivated(() => {
  if (props.open) emit("close");
});

onUnmounted(() => {
  resetSwipe();
  if (releaseScrollLock) {
    releaseScrollLock();
    releaseScrollLock = null;
  }
});
</script>
