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
        @click.self="requestClose"
        @keydown.esc.stop.prevent="requestClose"
      >
        <div
          class="mobile-bottom-sheet-panel relative z-10 flex w-full flex-col overflow-hidden rounded-t-3xl bg-surface shadow-2xl"
          :class="panelClass"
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
import { lockMobileScroll, useMobileBack } from "./overlay";

// 移动端底部弹层统一壳：遮罩 token、层级、滚动锁、焦点、返回键和底部安全区只在这里维护。
const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  ariaLabel: { type: String, default: "" },
  panelClass: { type: String, default: "max-h-[92dvh]" },
  bodyClass: { type: String, default: "" },
  closeDisabled: { type: Boolean, default: false },
});
const emit = defineEmits(["close"]);

const sheetEl = ref(null);
let releaseScrollLock = null;

function requestClose() {
  if (props.closeDisabled) return;
  emit("close");
}

function releaseLock() {
  if (!releaseScrollLock) return;
  releaseScrollLock();
  releaseScrollLock = null;
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      const root = sheetEl.value;
      if (root && root.contains(document.activeElement)) {
        document.activeElement.blur?.();
      }
      releaseLock();
      return;
    }
    if (!releaseScrollLock) releaseScrollLock = lockMobileScroll();
    nextTick(() => sheetEl.value?.focus({ preventScroll: true }));
  },
  { immediate: true },
);

useMobileBack(
  () => props.open,
  () => {
    if (props.closeDisabled) return false;
    emit("close");
    return true;
  },
);

onDeactivated(() => {
  if (props.open) emit("close");
});

onUnmounted(releaseLock);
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