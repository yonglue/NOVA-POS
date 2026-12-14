<!-- src/components/ui/PdfPreviewModal.vue -->
<script setup>
/**
 * 单据 PDF 内嵌预览：先看清版式再打印。
 * 传入 blob URL，本组件负责 iframe 展示、打印、下载与 URL 释放。
 */
import { computed, ref, watch, onBeforeUnmount } from "vue";
import { Printer, Download } from "lucide-vue-next";
import BaseModal from "./BaseModal.vue";
import AppButton from "./AppButton.vue";
import { localize } from "../../composables/useI18n";
import { printPdfInDesktop, saveBlob } from "../../utils/print/pdf";

const props = defineProps({
  visible: { type: Boolean, default: false },
  src: { type: String, default: "" },
  title: { type: String, default: "" },
  filename: { type: String, default: "documento.pdf" },
  // 可选：由调用方接管打印（报价单等走本地打印代理）；不传则沿用旧逻辑。
  printHandler: { type: Function, default: null },
});
const emit = defineEmits(["update:visible"]);

const frameRef = ref(null);

/**
 * 桌面安装包用 pywebview(WebView2) 承载界面，内嵌 PDF 插件不渲染，
 * iframe 会是一片空白。这种环境直接把「下载/系统阅读器」作为主路径。
 */
const isEmbeddedShell = computed(() => {
  if (typeof window === "undefined") return false;
  return Boolean(window.pywebview) || /WebView2/i.test(navigator.userAgent || "");
});

const close = () => emit("update:visible", false);

const print = () => {
  if (typeof props.printHandler === "function") {
    props.printHandler({ src: props.src, filename: props.filename });
    return;
  }
  const frame = frameRef.value;
  try {
    frame?.contentWindow?.focus();
    frame?.contentWindow?.print();
  } catch (_) {
    if (!props.src) return;
    if (isEmbeddedShell.value) printPdfInDesktop(props.src);
    else window.open(props.src, "_blank");
  }
};

const download = async () => {
  if (!props.src) return;
  try {
    const res = await fetch(props.src);
    if (!res.ok) return;
    await saveBlob(await res.blob(), props.filename || "documento.pdf");
  } catch (_) {
    /* 用户取消或保存失败：保持弹窗不打断 */
  }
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

    <div
      v-if="src && isEmbeddedShell"
      class="flex h-[46vh] flex-col items-center justify-center gap-3 rounded-lg border border-line bg-surface px-6 text-center"
    >
      <p class="text-sm font-semibold text-primary">
        {{ localize("La vista previa no está disponible en esta ventana") }}
      </p>
      <p class="max-w-md text-xs leading-relaxed text-muted">
        {{ localize("Descargue el PDF para verlo e imprimirlo con el lector del sistema. El archivo se guarda igual que siempre.") }}
      </p>
      <div class="flex flex-wrap items-center justify-center gap-2">
        <AppButton variant="primary" size="sm" :icon="Download" @click="download">
          {{ localize("Descargar PDF") }}
        </AppButton>
      </div>
    </div>
    <iframe
      v-else-if="src"
      ref="frameRef"
      :src="src"
      :title="title"
      class="w-full h-[72vh] rounded-lg border border-line bg-surface"
    />
    <p v-else class="p-8 text-center text-sm text-muted">{{ localize("Cargando documento...") }}</p>
  </BaseModal>
</template>
