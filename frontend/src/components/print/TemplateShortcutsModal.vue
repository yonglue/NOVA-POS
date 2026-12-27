<script setup>
import { Keyboard } from "lucide-vue-next";

defineProps({
  visible: { type: Boolean, default: false },
});

const emit = defineEmits(["close"]);
</script>

<template>
  <div
    v-if="visible"
    class="absolute inset-0 z-[80] flex items-center justify-center bg-black/45 p-4"
    data-testid="print-shortcuts-overlay"
    @click.self="emit('close')"
  >
    <div
      class="max-h-[85vh] w-full max-w-[700px] overflow-y-auto rounded-2xl border border-line bg-surface p-4 shadow-2xl"
      role="dialog"
      aria-modal="true"
      :aria-label="$tv('Atajos de teclado')"
      data-testid="print-shortcuts-panel"
    >
      <div class="flex items-start justify-between gap-3">
        <div>
          <p class="flex items-center gap-1.5 text-sm font-bold text-primary"><Keyboard class="h-4 w-4 text-accent" />{{ $tv("Atajos de teclado") }}</p>
          <p class="mt-1 text-[11px] leading-relaxed text-muted">{{ $tv("Funcionan con el editor abierto; no se activan mientras escribe en un campo.") }}</p>
        </div>
        <button
          type="button"
          class="shrink-0 rounded-lg border border-line bg-surface-raised px-2.5 py-1 text-xs font-bold text-muted hover:border-accent hover:text-primary"
          data-testid="print-shortcuts-close"
          @click="emit('close')"
        >{{ $tv("Cerrar") }}</button>
      </div>
      <div class="mt-3 grid gap-3 sm:grid-cols-2">
        <section class="space-y-1 rounded-xl border border-line bg-surface-raised p-2.5">
          <p class="px-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Selección y lienzo") }}</p>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Seleccionar varios elementos") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Shift / Ctrl / Cmd + clic") }}</span>
          </div>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Seleccionar con recuadro en el lienzo") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Shift + arrastrar en el lienzo") }}</span>
          </div>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Desactivar imán temporalmente al arrastrar") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Alt + arrastrar") }}</span>
          </div>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Mover un elemento o ajustar su tamaño") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Arrastrar") }}</span>
          </div>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Restablecer posición del bloque") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Doble clic en el borde") }}</span>
          </div>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Desplazar el lienzo") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Espacio o botón central + arrastrar") }}</span>
          </div>
          <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
            <span class="text-[11px] text-muted">{{ $tv("Zoom de la vista previa") }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Ctrl / Cmd + rueda") }}</span>
          </div>
        </section>
        <div class="space-y-3">
          <section class="space-y-1 rounded-xl border border-line bg-surface-raised p-2.5">
            <p class="px-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Mover y editar") }}</p>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Mover 0.5 mm") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">↑ ↓ ← →</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Mover 2.5 mm") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Shift + ↑ ↓ ← →</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Duplicar selección") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + D</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Eliminar selección") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Delete / Backspace</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Cancelar selección") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Esc</span>
            </div>
          </section>
          <section class="space-y-1 rounded-xl border border-line bg-surface-raised p-2.5">
            <p class="px-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Historial y vista previa") }}</p>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Deshacer") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + Z</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Rehacer") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + Shift + Z / Y</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Zoom de la vista previa") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + + / -</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Restablecer zoom") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + 0</span>
            </div>
            <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
              <span class="text-[11px] text-muted">{{ $tv("Abrir o cerrar esta ayuda") }}</span>
              <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">?</span>
            </div>
          </section>
        </div>
      </div>
      <p class="mt-3 px-1 text-[10px] leading-relaxed text-muted">{{ $tv("Con varias páginas, use el selector de página de la barra inferior para editar cada una.") }}</p>
    </div>
  </div>
</template>
