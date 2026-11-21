<!-- src/components/SideDrawer.vue -->
<!--
  Use for long forms, record details and imports.
  overlay=false keeps the page interactive (non-modal side panel); overlay=true blocks the page.
-->
<template>
  <DialogShell
    :visible="visible"
    placement="right"
    :title="title"
    :icon="icon"
    :overlay="overlay"
    :panel-class="widthClass"
    body-class="p-0 relative"
    footer-class=""
    @update:visible="$emit('update:visible', $event)"
    @close="$emit('close')"
  >
    <template v-if="$slots['header-actions']" #header-actions>
      <slot name="header-actions"></slot>
    </template>

    <slot></slot>

    <template v-if="$slots.footer" #footer>
      <slot name="footer"></slot>
    </template>
  </DialogShell>
</template>

<script setup>
import DialogShell from "./ui/DialogShell.vue";

defineProps({
  visible: {
    type: Boolean,
    required: true,
  },
  title: {
    type: String,
    required: true,
  },
  icon: {
    type: [String, Object, Function],
    default: "",
  },
  widthClass: {
    type: String,
    default: "max-w-[560px]", // 默认宽度，可通过 props 覆盖
  },
  overlay: {
    type: Boolean,
    default: true, // 默认显示遮罩
  },
});

defineEmits(["close", "update:visible"]);
</script>
