<template>
  <!-- 悬浮窗口操作：不占用画布高度，普通模式浮在右栏上方，仅画布模式浮在画布右上角 -->
  <div
    class="absolute right-3 top-2 z-50 flex max-w-[calc(100%-1.5rem)] flex-wrap items-center justify-end gap-1.5"
    data-testid="print-editor-window-controls"
  >
    <button
      type="button"
      class="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-xs font-bold shadow-sm backdrop-blur transition-colors"
      :class="focusCanvas ? 'border-accent bg-accent text-white' : 'border-line bg-surface/95 text-muted hover:border-accent hover:text-primary'"
      :title="focusCanvas ? $tv('Mostrar paneles') : $tv('Solo lienzo')"
      :aria-pressed="focusCanvas"
      data-testid="print-focus-toggle"
      @click="$emit('toggle-focus')"
    >
      <Minimize2 v-if="focusCanvas" class="h-3.5 w-3.5" />
      <Maximize2 v-else class="h-3.5 w-3.5" />
      <span class="hidden lg:inline">{{ focusCanvas ? $tv("Mostrar paneles") : $tv("Solo lienzo") }}</span>
    </button>
    <div class="flex items-center gap-0.5 rounded-lg border border-line bg-surface/95 p-0.5 shadow-sm backdrop-blur" data-testid="print-template-history">
      <button
        type="button"
        class="flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-muted transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:bg-transparent"
        :disabled="!canUndo || saving"
        :title="$tv('Deshacer (Ctrl+Z)')"
        :aria-label="$tv('Deshacer')"
        data-testid="print-template-undo"
        @click="$emit('undo')"
      >
        <Undo2 class="h-3.5 w-3.5" />
        <span class="hidden sm:inline">{{ $tv("Deshacer") }}</span>
      </button>
      <button
        type="button"
        class="flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-muted transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:bg-transparent"
        :disabled="!canRedo || saving"
        :title="$tv('Rehacer (Ctrl+Shift+Z)')"
        :aria-label="$tv('Rehacer')"
        data-testid="print-template-redo"
        @click="$emit('redo')"
      >
        <Redo2 class="h-3.5 w-3.5" />
        <span class="hidden sm:inline">{{ $tv("Rehacer") }}</span>
      </button>
    </div>
    <span v-if="dirty" class="rounded-full border border-warning/30 bg-warning/15 px-2 py-0.5 text-[11px] font-bold text-warning shadow-sm backdrop-blur">{{ $tv("Cambios sin guardar") }}</span>
    <button
      type="button"
      class="inline-flex h-7 items-center gap-1 rounded-lg border px-2 text-xs font-bold shadow-sm backdrop-blur transition-colors"
      :class="preflightErrorCount ? 'border-danger/40 bg-danger/10 text-danger' : preflightIssues.length ? 'border-warning/40 bg-warning/10 text-warning' : 'border-line bg-surface/95 text-muted hover:border-accent hover:text-primary'"
      :title="$tv('Revisión previa')"
      :aria-label="$tv('Revisión previa')"
      :aria-expanded="preflightOpen"
      data-testid="print-preflight-toggle"
      @click="$emit('toggle-preflight')"
    >
      <ClipboardList class="h-3.5 w-3.5" />
      <span class="hidden xl:inline">{{ $tv("Revisión") }}</span>
      <span v-if="preflightIssues.length" class="inline-flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[9px] font-black text-white" :class="preflightErrorCount ? 'bg-danger' : 'bg-warning'">{{ preflightIssues.length }}</span>
      <Check v-else class="h-3 w-3" />
    </button>
    <button
      type="button"
      class="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface/95 text-muted shadow-sm backdrop-blur hover:border-accent hover:text-primary"
      :title="$tv('Atajos de teclado')"
      :aria-label="$tv('Atajos de teclado')"
      :aria-expanded="shortcutsOpen"
      data-testid="print-shortcuts-toggle"
      @click="$emit('toggle-shortcuts')"
    ><Keyboard class="h-3.5 w-3.5" /></button>
    <button
      type="button"
      class="rounded-lg border border-line bg-surface/95 px-2 py-0.5 text-lg leading-none text-muted shadow-sm backdrop-blur hover:bg-surface-raised"
      :aria-label="$tv('Cerrar')"
      data-testid="print-editor-close"
      @click="$emit('close')"
    >×</button>
  </div>
</template>

<script setup>
import { Check, ClipboardList, Keyboard, Maximize2, Minimize2, Redo2, Undo2 } from "lucide-vue-next";

defineProps({
  focusCanvas: { type: Boolean, default: false },
  canUndo: { type: Boolean, default: false },
  canRedo: { type: Boolean, default: false },
  saving: { type: Boolean, default: false },
  dirty: { type: Boolean, default: false },
  preflightOpen: { type: Boolean, default: false },
  preflightIssues: { type: Array, default: () => [] },
  preflightErrorCount: { type: Number, default: 0 },
  shortcutsOpen: { type: Boolean, default: false },
});

defineEmits(["toggle-focus", "undo", "redo", "toggle-preflight", "toggle-shortcuts", "close"]);
</script>