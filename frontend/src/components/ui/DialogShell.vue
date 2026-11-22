<!-- src/components/ui/DialogShell.vue -->
<!--
  UI contract:
  - placement="center": blocking decisions, previews and short flows.
  - placement="right": long forms, record details, imports that need vertical space.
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
        :class="[
          'dialog-overlay fixed inset-0',
          placement === 'center' ? 'z-[200]' : 'z-[99]',
          overlayClass || 'erp-modal-overlay',
        ]"
      />

      <DialogContent
        ref="contentRef"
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
        @interact-outside="handleInteractOutside"
      >
        <header
          v-if="title || $slots.header"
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
              variant="ghost"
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
import { computed, nextTick, ref } from "vue";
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
  size: { type: String, default: "md" }, // sm | md | lg | xl | 2xl | 3xl | compact | form | reference | workspace
  icon: { type: [String, Object, Function], default: "" },
  overlay: { type: Boolean, default: true },
  closable: { type: Boolean, default: true },
  overlayClass: { type: String, default: "" },
  bodyClass: { type: String, default: "p-6" },
  footerClass: {
    type: String,
    default: "flex items-center gap-3 px-6 py-3 min-h-16 border-t border-line shrink-0",
  },
  panelClass: { type: String, default: "" },
  headerClass: { type: String, default: "" },
});

const emit = defineEmits(["update:visible", "close"]);

const isModal = computed(() => props.placement === "center" || props.overlay);
const showOverlay = computed(() => isModal.value);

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
      form: "max-w-[40rem]",
      reference: "max-w-[50rem]",
      workspace: "max-w-[64rem]",
    })[props.size] || "max-w-lg",
);

function handleOpenAutoFocus(event) {
  // Reka would focus the first tabbable element (the header X button).
  // Focus the panel instead so the close icon never looks like the primary action.
  event.preventDefault();
  nextTick(() => {
    const panel = contentRef.value?.$el || contentRef.value;
    const target = panel?.querySelector?.("[data-autofocus]") || panel;
    target?.focus?.({ preventScroll: true });
  });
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

