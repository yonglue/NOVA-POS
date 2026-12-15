<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
      :style="{
        transform: `translateX(${swipeX}px)`,
        transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)',
        boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0, 0, 0, 0.1)' : 'none',
      }"
    >
      <header class="flex shrink-0 items-center gap-2 border-b border-line bg-surface px-3 py-3">
        <MobileIconButton :aria-label="$tv('Volver')" @click="$emit('close')">
          <ArrowLeft :size="20" />
        </MobileIconButton>
        <h2 class="min-w-0 flex-1 truncate text-sm font-bold text-primary">{{ title }}</h2>
        <div v-if="$slots.actions" class="flex shrink-0 items-center gap-1.5">
          <slot name="actions" />
        </div>
      </header>

      <div class="flex flex-1 flex-col overflow-y-auto bg-surface-raised" :class="bodyClass">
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
import { ref, watch, onMounted, onUnmounted } from "vue";
import { ArrowLeft } from "lucide-vue-next";
import MobileIconButton from "./MobileIconButton.vue";

// 移动端全屏详情壳：统一返回头、右滑返回手势、头部操作插槽和固定底栏
const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  bodyClass: { type: String, default: "" },
});
const emit = defineEmits(["close"]);

const swipeX = ref(0);
const isSwiping = ref(false);
let startX = 0;
let startY = 0;

const onTouchStart = (event) => {
  if (!props.open) return;
  startX = event.touches[0].clientX;
  startY = event.touches[0].clientY;
  isSwiping.value = true;
};

const onTouchMove = (event) => {
  if (!isSwiping.value) return;
  const deltaX = event.touches[0].clientX - startX;
  const deltaY = event.touches[0].clientY - startY;
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY) && startX < 50) {
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};

const onTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) {
    swipeX.value = window.innerWidth;
    setTimeout(() => {
      emit("close");
      swipeX.value = 0;
    }, 250);
  } else {
    swipeX.value = 0;
  }
};

watch(
  () => props.open,
  (open) => {
    if (open) {
      swipeX.value = 0;
      isSwiping.value = false;
    }
  },
);

onMounted(() => {
  window.addEventListener("touchstart", onTouchStart, { passive: true });
  window.addEventListener("touchmove", onTouchMove, { passive: false });
  window.addEventListener("touchend", onTouchEnd, { passive: true });
});

onUnmounted(() => {
  window.removeEventListener("touchstart", onTouchStart);
  window.removeEventListener("touchmove", onTouchMove);
  window.removeEventListener("touchend", onTouchEnd);
});
</script>