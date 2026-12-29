<!-- src/components/ui/DialogShell.vue -->
<!--
  UI contract:
  - placement="center": all business record flows, forms and imports.
  - placement="right": legacy branch with no production callers; do not use for new work.
  Both share the same DialogRoot base, header/footer, ESC, focus and close semantics.
-->
<template>
  <DialogRoot
    :open="visible"
    :modal="isModal"
    @update:open="handleOpenChange"
  >
    <DialogPortal>
      <DialogOverlay
        v-if="showOverlay"
        :style="{ zIndex: overlayZ }"
        :class="[
          'dialog-overlay fixed inset-0',
          placement === 'center' ? 'z-[200]' : 'z-[99]',
          overlayClass || 'erp-modal-overlay',
        ]"
      />

      <DialogContent
        ref="contentRef"
        v-bind="$attrs"
        :style="{ zIndex: panelZ }"
        :class="[
          'dialog-panel erp-modal-content fixed flex flex-col overflow-hidden bg-surface text-primary border-line shadow-2xl focus:outline-none',
          placement === 'center'
            ? 'dialog-panel-center left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-[calc(100vw-2rem)] max-h-[90vh] rounded-xl border z-[201]'
            : 'dialog-panel-right right-0 top-0 h-full w-full border-l shadow-[-20px_0_40px_-10px_rgba(0,0,0,0.18)] z-[100]',
          placement === 'center' ? sizeClass : '',
          panelClass,
        ]"
        tabindex="-1"
        @open-auto-focus="handleOpenAutoFocus"
        @escape-key-down="handleEscapeKeyDown"
        @interact-outside="handleInteractOutside"
      >
        <DialogTitle v-if="hideHeader && title" class="sr-only">
          {{ title }}
        </DialogTitle>

        <header
          v-if="!hideHeader && (title || $slots.header)"
          :class="[
            'flex items-center justify-between gap-4 px-6 py-4 border-b border-line shrink-0',
            headerClass,
          ]"
        >
          <slot name="header">
            <div class="flex min-w-0 items-center gap-2">
              <component
                v-if="typeof icon !== 'string'"
                :is="icon"
                :size="20"
                class="text-accent shrink-0"
              />
              <span v-else-if="icon" class="shrink-0 text-xl">{{ icon }}</span>
              <DialogTitle class="truncate font-bold text-base text-primary">
                {{ title }}
              </DialogTitle>
            </div>
          </slot>

          <div class="flex shrink-0 items-center gap-2">
            <slot name="header-actions"></slot>
            <AppButton
              v-if="closable"
              :variant="closeVariant"
              size="sm"
              icon-only
              :icon="X"
              :tooltip="$tv('Cerrar')"
              @click="requestClose"
            />
          </div>
        </header>

        <DialogDescription class="sr-only">
          {{ description || title || "Dialog" }}
        </DialogDescription>

        <div :class="['min-h-0 flex-1 overflow-y-auto', bodyClass]">
          <slot></slot>
        </div>

        <footer v-if="$slots.footer" :class="footerClass">
          <div v-if="$slots['footer-meta']" class="min-w-0">
            <slot name="footer-meta"></slot>
          </div>
          <div class="flex min-w-0 flex-1 items-center justify-end gap-2">
            <slot name="footer"></slot>
          </div>
        </footer>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<script setup>
// 调用方写在 BaseModal / DialogShell 上的 data-testid 等属性，要落到可见的弹窗面板上。
defineOptions({ inheritAttrs: false });
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";
import { X } from "lucide-vue-next";
import AppButton from "./AppButton.vue";
import { useMobileBack } from "../../mobile/ui/overlay";
import { isMobileLayout } from "../../utils/layout";
import {
  acquireModalLayer,
  getModalLayerZ,
  releaseModalLayer,
} from "./modalStack";

const contentRef = ref(null);

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  description: { type: String, default: "" },
  placement: {
    type: String,
    default: "center",
    validator: (value) => ["center", "right"].includes(value),
  },
  size: { type: String, default: "md" }, // sm | md | lg | xl | 2xl | 3xl | compact | standard
  icon: { type: [String, Object, Function], default: "" },
  overlay: { type: Boolean, default: true },
  closable: { type: Boolean, default: true },
  closeVariant: { type: String, default: "ghost" },
  overlayClass: { type: String, default: "" },
  bodyClass: { type: String, default: "p-6" },
  footerClass: {
    type: String,
    default: "flex items-center gap-3 px-6 py-3 min-h-16 border-t border-line shrink-0",
  },
  panelClass: { type: String, default: "" },
  headerClass: { type: String, default: "" },
  hideHeader: { type: Boolean, default: false },
  autoFocus: { type: Boolean, default: true },
  escapeCloses: { type: Boolean, default: true },
  zIndex: { type: Number, default: 200 }, // 最低层级；嵌套弹窗打开时由 modalStack 自动继续抬高
});

const emit = defineEmits(["update:visible", "close"]);

// 后打开的弹窗自动压在先打开的弹窗之上（含通过父弹窗按钮再打开的子弹窗）。
const layerToken = ref(null);

watch(
  () => props.visible,
  (open) => {
    if (open) {
      layerToken.value = acquireModalLayer(props.zIndex);
      return;
    }
    releaseModalLayer(layerToken.value);
    layerToken.value = null;
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  releaseModalLayer(layerToken.value);
  layerToken.value = null;
});

const effectiveZ = computed(() =>
  Math.max(props.zIndex, getModalLayerZ(layerToken.value)),
);
const isModal = computed(() => props.placement === "center" || props.overlay);
const showOverlay = computed(() => isModal.value);
const overlayZ = computed(() =>
  props.placement === "center" ? effectiveZ.value : effectiveZ.value - 101,
);
const panelZ = computed(() =>
  props.placement === "center" ? effectiveZ.value + 1 : effectiveZ.value - 100,
);

const sizeClass = computed(
  () =>
    ({
      sm: "max-w-sm",
      md: "max-w-lg",
      lg: "max-w-2xl",
      xl: "max-w-4xl",
      "2xl": "max-w-6xl",
      "3xl": "max-w-7xl",
      compact: "max-w-[30rem]",
      standard: "max-w-[60rem]",
    })[props.size] || "max-w-lg",
);

function handleOpenAutoFocus(event) {
  // 面板自带头部/焦点逻辑时（如 POS 收款面板），不抢它的初始焦点。
  if (!props.autoFocus) {
    event.preventDefault();
    return;
  }
  // Reka would focus the first tabbable element (the header X button).
  // Focus the panel instead so the close icon never looks like the primary action.
  event.preventDefault();
  nextTick(() => {
    const panel = contentRef.value?.$el || contentRef.value;
    const target = panel?.querySelector?.("[data-autofocus]") || panel;
    target?.focus?.({ preventScroll: true });
  });
}

function handleEscapeKeyDown(event) {
  // 只关闭最上层弹窗；阻止同一 ESC 继续冒泡到页面级 window 监听。
  event.stopPropagation();
  if (!props.escapeCloses) {
    // 面板自己接管 ESC（如标签弹窗要压住下面的商品详情）时，不让 Reka 先关。
    event.preventDefault();
  }
}

function requestClose() {
  if (!props.visible) return;
  emit("update:visible", false);
  emit("close");
}

function handleOpenChange(value) {
  if (value) {
    emit("update:visible", true);
    return;
  }
  requestClose();
}

// 移动端按系统返回键先关闭当前弹窗，而不是离开页面。
useMobileBack(
  () => props.visible && isMobileLayout(),
  () => requestClose(),
);

function handleInteractOutside(event) {
  // The date picker is teleported to body, so Reka sees its panel as "outside".
  // It is a nested floating layer; clicks/focus there must not close the parent dialog.
  if (event.target?.closest?.("[data-erp-floating-layer]")) {
    event.preventDefault();
    return;
  }
  // A right-side drawer without overlay is a non-modal panel:
  // clicking the page behind it keeps the working context and must not close it.
  if (!isModal.value) event.preventDefault();
}
</script>

