<!-- src/components/ui/BaseModal.vue -->
<script setup>
import {
  DialogRoot,
  DialogPortal,
  DialogOverlay,
  DialogContent,
  DialogTitle,
  DialogDescription,
  DialogClose,
} from "reka-ui";
import { computed } from "vue";
import { X } from "lucide-vue-next";
import AppButton from "./AppButton.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  size: { type: String, default: "md" }, // sm | md | lg | xl
  closable: { type: Boolean, default: true },
  overlayClass: { type: String, default: "" }, // 自定义遮罩类，留空则用 erp-modal-overlay
  bodyClass: { type: String, default: "p-6" }, // 内容区默认内边距，页面可覆盖
  panelClass: { type: String, default: "" }, // 面板额外类（宽度/结构例外时用）
  headerClass: { type: String, default: "" }, // 头部额外背景/颜色（如成功态 bg-success/10）
});
const emit = defineEmits(["update:visible", "close"]);

const sizeClass = computed(
  () =>
    ({ sm: "max-w-sm", md: "max-w-lg", lg: "max-w-2xl", xl: "max-w-4xl" })[
      props.size
    ] || "max-w-lg",
);

function setOpen(v) {
  emit("update:visible", v);
  if (!v) {
    emit("close");
    // 通知页面层：刚刚有弹窗因 ESC/点击关闭，避免同一次 ESC 又触发"退出确认"
    if (typeof document !== "undefined") {
      document.dispatchEvent(new CustomEvent("erp:modal-closed"));
    }
  }
}
</script>

<template>
  <DialogRoot :open="visible" @update:open="setOpen">
    <DialogPortal>
      <DialogOverlay
        :class="['fixed inset-0 z-[200]', overlayClass || 'erp-modal-overlay']"
      />
      <DialogContent
        :class="[
          'fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-[201]',
          'w-[calc(100vw-2rem)] max-h-[90vh] flex flex-col',
          'bg-surface text-primary rounded-xl border border-line shadow-2xl erp-modal-content',
          sizeClass,
          panelClass,
        ]"
      >
        <header
          v-if="title || $slots.header"
          :class="['flex items-center justify-between gap-4 px-6 py-4 border-b border-line shrink-0', headerClass]"
        >
          <slot name="header">
            <DialogTitle class="font-extrabold text-base">{{
              title
            }}</DialogTitle>
          </slot>
          <div class="flex items-center gap-2 shrink-0">
            <slot name="header-actions" />
            <DialogClose v-if="closable" as-child>
              <AppButton variant="ghost" size="sm" icon-only :icon="X" tooltip="Cerrar" />
            </DialogClose>
          </div>
        </header>

        <DialogDescription class="sr-only">{{
          title || "Dialog"
        }}</DialogDescription>

        <div :class="['overflow-y-auto flex-1', bodyClass]">
          <slot />
        </div>

        <footer
          v-if="$slots.footer"
          class="px-6 py-4 border-t border-line shrink-0"
        >
          <slot name="footer" />
        </footer>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
