<template>
  <div class="space-y-3">
    <button
      type="button"
      class="flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed border-line bg-surface px-4 py-6 text-center transition-transform active:scale-[0.99] disabled:opacity-50"
      :disabled="!online || parsing"
      data-testid="bulk-dropzone"
      @click="fileInput?.click()"
    >
      <span class="flex h-11 w-11 items-center justify-center rounded-xl bg-accent/10 text-accent">
        <Loader2 v-if="parsing" :size="22" class="animate-spin" />
        <Upload v-else :size="22" />
      </span>
      <span class="mt-2.5 text-sm font-bold text-primary">
        {{ parsing ? labels.reading : labels.uploadTitle }}
      </span>
      <span class="mt-1 text-[11px] text-muted">{{ labels.uploadHint }}</span>
      <span class="mt-2 flex flex-wrap justify-center gap-1.5">
        <span class="rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-secondary">.xlsx</span>
        <span class="rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-secondary">.csv</span>
        <span class="rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-secondary">{{ $tv("Máx. 5 MB") }}</span>
      </span>
    </button>
    <input
      ref="fileInput"
      data-testid="bulk-file-input"
      type="file"
      accept=".csv,.xlsx"
      class="hidden"
      @change="onFileChange"
    />

    <div class="flex items-center gap-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
      <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-muted text-secondary">
        <FileSpreadsheet :size="17" />
      </div>
      <div class="min-w-0 flex-1">
        <p class="line-clamp-2 text-xs font-bold leading-tight text-primary">{{ $tv("Plantilla de creación masiva") }}</p>
        <p class="mt-0.5 line-clamp-2 text-[10px] leading-relaxed text-muted">{{ labels.templateHint }}</p>
      </div>
      <MobileButton
        variant="secondary"
        size="sm"
        :disabled="!online"
        data-testid="bulk-template-download"
        @click="emit('download-template')"
      >
        <Download :size="14" />
        {{ labels.download }}
      </MobileButton>
    </div>

    <section class="space-y-2.5 rounded-2xl border border-line bg-surface p-3 shadow-sm">
      <div class="flex items-center justify-between gap-2">
        <p class="text-xs font-bold text-primary">{{ $tv("Pegar lista de productos") }}</p>
        <span class="text-[10px] text-muted">{{ $tv("Una línea por producto") }}</span>
      </div>
      <textarea
        :value="pasteText"
        data-testid="bulk-paste-input"
        rows="5"
        spellcheck="false"
        class="min-h-[120px] w-full resize-none rounded-xl border border-line bg-surface px-3 py-2 font-mono text-[11px] leading-relaxed text-primary outline-none transition-colors placeholder:text-muted/60 focus:border-accent"
        :placeholder="$tv('ABC-123, Producto de ejemplo\nDEF-456, Artículo de ejemplo, GENÉRICA, Varios')"
        @input="emit('update:pasteText', $event.target.value)"
      ></textarea>
      <p class="text-[10px] leading-relaxed text-muted">
        {{ $tv("Si pegas desde Excel, la primera fila puede incluir los encabezados.") }}
      </p>
      <MobileButton
        variant="secondary"
        size="sm"
        block
        :disabled="!pasteText.trim()"
        data-testid="bulk-paste-analyze"
        @click="emit('apply-paste')"
      >
        <ListPlus :size="14" />
        {{ labels.analyze }}
      </MobileButton>
      <button
        type="button"
        class="w-full py-1 text-center text-xs font-bold text-accent active:opacity-70"
        data-testid="bulk-start-manual"
        @click="emit('start-manual')"
      >
        {{ labels.manualStart }}
      </button>
    </section>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { Download, FileSpreadsheet, ListPlus, Loader2, Upload } from "lucide-vue-next";
import MobileButton from "./ui/MobileButton.vue";

defineProps({
  online: { type: Boolean, default: true },
  parsing: { type: Boolean, default: false },
  pasteText: { type: String, default: "" },
  labels: { type: Object, required: true },
});

const emit = defineEmits([
  "file-selected",
  "download-template",
  "update:pasteText",
  "apply-paste",
  "start-manual",
]);

const fileInput = ref(null);

function onFileChange(event) {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (file) emit("file-selected", file);
}
</script>
