<template>
  <div
    class="absolute inset-x-0 bottom-14 z-40 mx-auto flex w-fit max-w-[calc(100%-1rem)] flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-accent/40 bg-surface/95 px-3 py-2 shadow-2xl backdrop-blur"
    data-testid="print-calibration-bar"
  >
    <div class="min-w-0 flex-1">
      <p class="text-xs font-bold text-primary">{{ $tv("Calibrar posición de impresión") }}</p>
      <p class="text-[11px] text-muted">{{ $tv("Arrastre la vista previa o use la cruceta (0.5 mm) · doble clic = centrar") }}</p>
    </div>
    <div class="flex items-center gap-2">
      <span class="font-mono text-xs font-bold text-primary" data-testid="print-calibration-value">X {{ formatValue(x) }} · Y {{ formatValue(y) }} mm</span>
      <div class="grid grid-cols-3 gap-0.5" data-testid="print-calibration-pad">
        <span></span>
        <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover arriba')" :title="$tv('Mover arriba')" data-testid="print-calibration-up" @click="$emit('nudge', 0, -0.5)"><ArrowUp class="h-3.5 w-3.5" /></button>
        <span></span>
        <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover izquierda')" :title="$tv('Mover izquierda')" data-testid="print-calibration-left" @click="$emit('nudge', -0.5, 0)"><ArrowLeft class="h-3.5 w-3.5" /></button>
        <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Restablecer a 0,0')" :title="$tv('Restablecer a 0,0')" data-testid="print-calibration-reset" @click="$emit('reset')"><RotateCcw class="h-3.5 w-3.5" /></button>
        <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover derecha')" :title="$tv('Mover derecha')" data-testid="print-calibration-right" @click="$emit('nudge', 0.5, 0)"><ArrowRight class="h-3.5 w-3.5" /></button>
        <span></span>
        <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover abajo')" :title="$tv('Mover abajo')" data-testid="print-calibration-down" @click="$emit('nudge', 0, 0.5)"><ArrowDown class="h-3.5 w-3.5" /></button>
        <span></span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, RotateCcw } from "lucide-vue-next";

defineProps({
  x: { type: Number, required: true },
  y: { type: Number, required: true },
  formatValue: { type: Function, required: true },
});

defineEmits(["nudge", "reset"]);
</script>
