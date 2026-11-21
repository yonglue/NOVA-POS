<!-- src/components/ui/PdfPreviewModal.vue -->
<script setup>
/**
 * 单据 PDF 内嵌预览：先看清版式再打印。
 * 传入 blob URL，本组件负责 iframe 展示、打印、下载与 URL 释放。
 */
import { ref, watch, onBeforeUnmount } from "vue";
import { Printer, Download } from "lucide-vue-next";
import BaseModal from "./BaseModal.vue";
import AppButton from "./AppButton.vue";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  src: { type: String, default: "" },
  title: { type: String, default: "" },
  filename: { type: String, default: "documento.pdf" },
});
const emit = defineEmits(["update:visible"]);

const frameRef = ref(null);

const close = () => emit("update:visible", false);

const print = () => {
  const frame = frameRef.value;
  try {
    frame?.contentWindow?.focus();
    frame?.contentWindow?.print();
  } catch (_) {
    if (props.src) window.open(props.src, "_blank");
  }
};

const download = () => {
  if (!props.src) return;
  const a = document.createElement("a");
  a.href = props.src;
  a.download = props.filename || "documento.pdf";
  document.body.appendChild(a);
  a.click();
  a.remove();
};

watch(
  () => props.visible,
  (open) => {
    if (open && frameRef.value) frameRef.value.focus();
  },
);

onBeforeUnmount(() => {
  /* URL 由调用方释放 */
});
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="title || localize('Vista previa del documento')"
    size="xl"
    body-class="p-3 bg-surface-raised"
    @update:visible="emit('update:visible', $event)"
  >
    <template #header-actions>
      <AppButton variant="secondary" size="sm" :icon="Download" @click="download">
        {{ localize("Descargar") }}
      </AppButton>
      <AppButton variant="primary" size="sm" :icon="Printer" @click="print">
        {{ localize("Imprimir") }}
      </AppButton>
    </template>

    <iframe
      v-if="src"
      ref="frameRef"
      :src="src"
      :title="title"
      class="w-full h-[72vh] rounded-lg border border-line bg-surface"
    />
    <p v-else class="p-8 text-center text-sm text-muted">{{ localize("Cargando documento...") }}</p>
  </BaseModal>
</template>
