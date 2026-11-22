<!-- src/components/ui/BaseModal.vue -->
<!-- Use for blocking flows: short decisions, previews, confirmations and wide two-column forms. Drawers stay for row-level side detail only. -->
<script setup>
import DialogShell from "./DialogShell.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  size: { type: String, default: "md" }, // sm | md | lg | xl | 2xl | 3xl | compact | form | reference | workspace
  closable: { type: Boolean, default: true },
  overlayClass: { type: String, default: "" }, // 自定义遮罩类，留空则用 erp-modal-overlay
  bodyClass: { type: String, default: "p-6" }, // 内容区默认内边距，页面可覆盖
  panelClass: { type: String, default: "" }, // 面板额外类（宽度/结构例外时用）
  headerClass: { type: String, default: "" }, // 头部额外背景/颜色（如成功态 bg-success/10）
});
const emit = defineEmits(["update:visible", "close"]);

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
  <DialogShell
    :visible="visible"
    placement="center"
    :title="title"
    :size="size"
    :closable="closable"
    :overlay-class="overlayClass"
    :body-class="bodyClass"
    :panel-class="panelClass"
    :header-class="headerClass"
    @update:visible="setOpen"
  >
    <template v-if="$slots.header" #header>
      <slot name="header"></slot>
    </template>
    <template v-if="$slots['header-actions']" #header-actions>
      <slot name="header-actions"></slot>
    </template>

    <slot></slot>

    <template v-if="$slots['footer-meta']" #footer-meta>
      <slot name="footer-meta"></slot>
    </template>
    <template v-if="$slots.footer" #footer>
      <slot name="footer"></slot>
    </template>
  </DialogShell>
</template>
