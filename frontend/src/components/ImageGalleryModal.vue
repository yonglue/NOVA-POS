<!-- src/components/ImageGalleryModal.vue -->
<template>
  <!-- Teleport 到 body：详情弹窗是 z-[201] 的独立堆叠层，预览必须跳出它才能盖在上层。 -->
  <Teleport to="body">
    <div
      v-if="visible"
      @click.self="close"
      class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-[260] p-4 select-none pointer-events-auto"
      data-erp-image-gallery
      data-erp-floating-layer
    >
    <!-- 顶部控制工具栏 -->
    <div class="absolute top-6 right-6 flex items-center gap-3 z-10">
      <!-- 缩放控制按钮组 -->
      <div
        class="flex items-center bg-surface-sunken/80 border border-line-strong/80 rounded-xl px-3 py-1.5 backdrop-blur-md text-white text-xs gap-2 shadow-lg"
      >
        <AppButton
          variant="ghost"
          size="xs"
          icon-only
          class="text-white hover:bg-white/10"
          :icon="Minus"
          :tooltip="tExt.zoomOut"
          @click="zoomOut"
        />
        <span class="font-mono text-white/70 w-12 text-center font-bold"
          >{{ Math.round(scale * 100) }}%</span
        >
        <AppButton
          variant="ghost"
          size="xs"
          icon-only
          class="text-white hover:bg-white/10"
          :icon="Plus"
          :tooltip="tExt.zoomIn"
          @click="zoomIn"
        />
        <AppButton
          variant="ghost"
          size="xs"
          class="text-white bg-white/10 hover:bg-white/20 font-mono ml-1"
          :tooltip="tExt.reset"
          @click="resetZoom"
        >1:1</AppButton>
      </div>

      <!-- 关闭按钮 -->
      <AppButton
        variant="ghost"
        size="sm"
        icon-only
        class="text-white bg-white/10 hover:bg-white/20"
        :icon="X"
        :tooltip="tExt.close"
        @click="close"
      />
    </div>

    <!-- 主图显示区域 -->
    <div
      class="relative max-w-5xl max-h-[85vh] w-full h-full flex items-center justify-center overflow-hidden"
      @wheel.prevent="handleWheel"
    >
      <img
        v-if="images && images.length > 0"
        :src="images[index]"
        :style="{ transform: `scale(${scale})` }"
        class="max-w-full max-h-[80vh] object-contain transition-transform duration-150 ease-out rounded-xl shadow-2xl border border-line-strong/60"
        :alt="tExt.previewAlt"
      />
    </div>

    <!-- 底部切图指示器与左右切换按钮 -->
    <template v-if="images && images.length > 1">
      <AppButton
        variant="ghost"
        size="md"
        icon-only
        class="absolute left-6 top-1/2 -translate-y-1/2 !w-12 !h-12 rounded-lg text-white bg-white/10 hover:bg-accent"
        :icon="ChevronLeft"
        :tooltip="$tv('Anterior imagen')"
        @click="prev"
      />

      <AppButton
        variant="ghost"
        size="md"
        icon-only
        class="absolute right-6 top-1/2 -translate-y-1/2 !w-12 !h-12 rounded-lg text-white bg-white/10 hover:bg-accent"
        :icon="ChevronRight"
        :tooltip="$tv('Siguiente imagen')"
        @click="next"
      />

      <div
        class="absolute bottom-6 left-1/2 -translate-x-1/2 bg-surface-sunken/80 border border-line-strong/80 px-4 py-1.5 rounded-full text-xs font-mono text-white/70 backdrop-blur-md"
      >
        {{ index + 1 }} / {{ images.length }}
      </div>
    </template>
    </div>
  </Teleport>
</template>

<script setup>
import { Plus, Minus, X, ChevronLeft, ChevronRight } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import { toMoney } from "../utils/money";

import { ref, watch, onMounted, onUnmounted, computed } from "vue";
import { useI18n, localize } from "../composables/useI18n";

const props = defineProps({
  visible: Boolean,
  images: Array,
  index: Number,
});

const emit = defineEmits(["close", "prev", "next"]);

const tExt = computed(() => {
  return localize({
    zoomIn: "Acercar (+)",
    zoomOut: "Alejar (-)",
    reset: "Restablecer 100%",
    close: "Cerrar",
    previewAlt: "Vista previa de imagen",
  });
});

// 缩放状态管理 (1.0 = 100%)
const scale = ref(1.0);

// 切换图片或打开弹窗时重置缩放比例
watch([() => props.index, () => props.visible], () => {
  resetZoom();
});

const zoomIn = () => {
  if (scale.value < 4.0) {
    scale.value = Math.min(4.0, toMoney(scale.value + 0.25));
  }
};

const zoomOut = () => {
  if (scale.value > 0.5) {
    scale.value = Math.max(0.5, toMoney(scale.value - 0.25));
  }
};

const resetZoom = () => {
  scale.value = 1.0;
};

// 鼠标滚轮缩放
const handleWheel = (e) => {
  if (e.deltaY < 0) {
    zoomIn();
  } else {
    zoomOut();
  }
};

const close = () => {
  resetZoom();
  emit("close");
};

const prev = () => {
  resetZoom();
  emit("prev");
};

const next = () => {
  resetZoom();
  emit("next");
};

// 键盘：←/→ 切图，Esc 关闭，+/- 缩放，0 复位
const handleKeydown = (e) => {
  if (!props.visible) return;
  if (e.key === "Escape") {
    // 图片预览是叠在详情弹窗上的独立层：只关预览，不关下面的详情。
    e.preventDefault();
    e.stopImmediatePropagation();
    close();
  } else if (e.key === "ArrowLeft") {
    if (props.images && props.images.length > 1) {
      e.preventDefault();
      prev();
    }
  } else if (e.key === "ArrowRight") {
    if (props.images && props.images.length > 1) {
      e.preventDefault();
      next();
    }
  } else if (e.key === "+" || e.key === "=") {
    zoomIn();
  } else if (e.key === "-" || e.key === "_") {
    zoomOut();
  } else if (e.key === "0") {
    resetZoom();
  }
};

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
});
</script>
