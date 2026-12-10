<!-- src/components/SideDrawer.vue -->
<!--
  Legacy right-side wrapper. Do not use for new work: business details, forms and imports use BaseModal.
  Kept only for UsersView and the old TransactionsView until those two entries migrate.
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
