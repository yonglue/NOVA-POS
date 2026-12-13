<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Vista previa de recibo (80mm)')"
    size="md"
    @update:visible="$emit('update:visible', $event)"
    @close="$emit('close')"
  >
    <div
      data-testid="pos-thermal-preview-modal"
      class="bg-surface-muted/50 flex justify-center h-[60vh] overflow-y-auto"
    >
      <iframe
        :ref="setIframeRef"
        class="bg-surface shadow-xl rounded-sm w-[320px] h-full border-none"
        title="Thermal receipt preview"
      ></iframe>
    </div>
    <template #footer>
      <div class="flex gap-3 w-full">
        <AppButton
          variant="secondary"
          size="lg"
          block
          @click="$emit('close')"
        >
          {{ $tv('Cerrar') }}
        </AppButton>
        <AppButton
          variant="primary"
          size="lg"
          block
          :icon="Printer"
          @click="$emit('print')"
        >
          {{ $tv('Imprimir') }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { Printer } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";

defineProps({
  visible: { type: Boolean, default: false },
  iframeRef: { type: Object, default: null },
});

const emit = defineEmits(["update:visible", "close", "print", "iframe-ref"]);

function setIframeRef(element) {
  emit("iframe-ref", element);
}
</script>
