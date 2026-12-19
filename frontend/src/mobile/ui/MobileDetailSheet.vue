<template>
  <Teleport to="body">
    <div
      v-if="open"
      ref="sheetEl"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      tabindex="-1"
      class="mobile-detail-sheet fixed inset-0 z-[100] flex touch-pan-y flex-col bg-surface-raised outline-none"
      :style="{
        transform: `translateX(${swipeX}px)`,
        transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)',
        boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0, 0, 0, 0.1)' : 'none',
      }"
      @touchstart.passive="onTouchStart"
      @touchmove="onTouchMove"
      @touchend.passive="onTouchEnd"
      @touchcancel.passive="onTouchCancel"
      @keydown.esc.stop.prevent="$emit('close')"
    >
      <header class="flex shrink-0 items-center gap-2 border-b border-line bg-surface px-3 pb-3 pt-[calc(12px+env(safe-area-inset-top))]">
        <MobileIconButton :aria-label="$tv('Volver')" @click="$emit('close')">
          <ArrowLeft :size="20" />
        </MobileIconButton>
        <h2 class="min-w-0 flex-1 truncate text-sm font-bold text-primary">{{ title }}</h2>
        <div v-if="$slots.actions" class="flex shrink-0 items-center gap-1.5">
          <slot name="actions" />
        </div>
      </header>

      <div
        class="flex flex-1 flex-col overflow-y-auto overscroll-contain bg-surface-raised"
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
  </Teleport>
</template>

<script setup>
import { ref, watch, nextTick, onUnmounted, onDeactivated } from "vue";
import { ArrowLeft } from "lucide-vue-next";
import MobileIconButton from "./MobileIconButton.vue";
import { lockMobileScroll, useMobileBack } from "./overlay";

// 移动端全屏详情壳：统一返回头、右滑返回手势、头部操作插槽和固定底栏
// 左边缘区域留给 iOS/Android 系统返回手势，自定义右滑只响应该区域之外的拖动，
// 避免原生返回动画和 translateX 同时执行。
const NATIVE_EDGE_GUARD = 56;
const SWIPE_CLOSE_DELAY = 220;
const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  bodyClass: { type: String, default: "" },
});
const emit = defineEmits(["close"]);

const sheetEl = ref(null);
const swipeX = ref(0);
const isSwiping = ref(false);
let tracking = false;
let startX = 0;
let startY = 0;
let releaseScrollLock = null;
let closeTimer = null;

function clearCloseTimer() {
  if (closeTimer) {
    clearTimeout(closeTimer);
    closeTimer = null;
  }
}

function resetSwipe() {
  tracking = false;
  isSwiping.value = false;
  swipeX.value = 0;
  clearCloseTimer();
}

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
  clearCloseTimer();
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
    swipeX.value = window.innerWidth;
    closeTimer = setTimeout(() => {
      closeTimer = null;
      emit("close");
      swipeX.value = 0;
    }, SWIPE_CLOSE_DELAY);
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

useMobileBack(() => props.open, () => emit("close"));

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