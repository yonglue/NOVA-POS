<template>
  <Teleport to="body">
    <Transition name="mobile-confirm">
      <div
        v-if="visible"
        class="fixed inset-0 z-[var(--mobile-z-confirm)] flex items-center justify-center bg-scrim p-4"
        :style="viewportFrame"
        role="presentation"
        @click.self="$emit('cancel')"
      >
        <div
          ref="panelEl"
          role="alertdialog"
          aria-modal="true"
          :aria-label="$tv(title)"
          tabindex="-1"
          class="w-full max-w-sm rounded-2xl border border-line bg-surface p-5 shadow-2xl outline-none"
          @keydown.esc.stop.prevent="$emit('cancel')"
        >
          <h2 class="text-base font-black text-primary">{{ $tv(title) }}</h2>
          <p v-if="message" class="mt-2 text-sm leading-relaxed text-secondary">{{ $tv(message) }}</p>
          <div class="mt-5 grid grid-cols-2 gap-2">
            <MobileButton variant="secondary" block @click="$emit('cancel')">{{ $tv(cancelText) }}</MobileButton>
            <MobileButton :variant="danger ? 'danger' : 'primary'" block @click="$emit('confirm')">
              {{ $tv(confirmText) }}
            </MobileButton>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { nextTick, onDeactivated, onUnmounted, ref, watch } from "vue";
import MobileButton from "./MobileButton.vue";
import { lockMobileScroll, useDialogFocusTrap, useMobileBack, useVisualViewportFrame } from "./overlay";

// 移动端轻量确认框：沿用移动端圆角卡片与 44px 主按钮，替代桌面居中弹窗。
const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  message: { type: String, default: "" },
  cancelText: { type: String, default: "Cancelar" },
  confirmText: { type: String, default: "Confirmar" },
  danger: { type: Boolean, default: false },
});
const emit = defineEmits(["cancel", "confirm"]);

const panelEl = ref(null);
const { frame: viewportFrame } = useVisualViewportFrame();
useDialogFocusTrap(panelEl, () => props.visible);
let releaseScrollLock = null;

watch(
  () => props.visible,
  (open) => {
    if (open) {
      if (!releaseScrollLock) releaseScrollLock = lockMobileScroll();
      nextTick(() => panelEl.value?.focus({ preventScroll: true }));
    } else if (releaseScrollLock) {
      releaseScrollLock();
      releaseScrollLock = null;
    }
  },
  { immediate: true },
);

useMobileBack(
  () => props.visible,
  () => emit("cancel"),
);

onDeactivated(() => {
  if (props.visible) emit("cancel");
});

onUnmounted(() => {
  if (releaseScrollLock) {
    releaseScrollLock();
    releaseScrollLock = null;
  }
});
</script>

<style scoped>
.mobile-confirm-enter-active,
.mobile-confirm-leave-active {
  transition: opacity 0.18s ease;
}
.mobile-confirm-enter-active .max-w-sm,
.mobile-confirm-leave-active .max-w-sm {
  transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.18s ease;
}
.mobile-confirm-enter-from,
.mobile-confirm-leave-to {
  opacity: 0;
}
.mobile-confirm-enter-from .max-w-sm,
.mobile-confirm-leave-to .max-w-sm {
  opacity: 0;
  transform: translateY(10px) scale(0.96);
}
</style>