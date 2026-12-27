<template>
  <aside class="min-w-0 space-y-6" data-testid="print-guide">
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
      <h3 class="font-bold text-primary text-base">{{ $tv("Guía rápida") }}</h3>
      <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Elija el documento que desea configurar. Cada documento guarda su propio formato para cada papel y motor de impresión.") }}</span></li>
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("En el editor, active los bloques y ajuste sus opciones a la izquierda; la vista previa se actualiza al instante.") }}</span></li>
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Use «Probar muestra» para revisar el resultado y luego «Guardar y publicar» para aplicar el formato en la caja.") }}</span></li>
      </ol>
    </div>
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
      <h3 class="font-bold text-primary text-base">{{ $tv("Qué tener en cuenta") }}</h3>
      <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
        <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("Guardar borrador solo guarda un cambio temporal: la caja sigue usando la versión publicada.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Al publicar, la caja actualiza el formato al instante; si tiene otra ventana de caja abierta, actualícela para ver el cambio.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Puede comparar, cargar o eliminar versiones desde el historial de versiones del editor.") }}</span></li>
        <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("En A4, use «Diseño libre» para mover y redimensionar bloques; «Ajustar a la página» le muestra el resultado completo.") }}</span></li>
      </ul>
    </div>
    <div class="bg-warning/10 p-4 rounded-xl border border-warning/20">
      <p class="text-xs text-warning leading-relaxed font-medium flex items-start gap-2">
        <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ $tv("Los cambios sin publicar no afectan los tickets ni los documentos de la caja.") }}
      </p>
    </div>
  </aside>
</template>

<script setup>
import { AlertTriangle } from "lucide-vue-next";
</script>
