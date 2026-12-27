<template>
<div v-if="activeTab === 'impresora'" class="grid gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
  <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
    <div class="flex items-center gap-3 border-b border-line pb-4">
      <div class="w-10 h-10 rounded-xl bg-success/10 text-success flex items-center justify-center font-bold text-lg shadow-sm">
        <Printer :size="20" />
      </div>
      <div>
        <h3 class="font-bold text-primary text-base">{{ $tv("Diagnóstico de Impresora") }}</h3>
        <p class="text-xs text-muted mt-0.5">{{ $tv("Verifique el estado del agente de impresión") }}</p>
      </div>
      <span
        class="ml-auto rounded-lg px-3 py-1.5 text-[11px] font-black uppercase tracking-wider"
        :class="printerReady || pdfPrinterReady ? 'bg-success/10 text-success' : (printAgentConnected ? 'bg-warning/10 text-warning' : 'bg-surface border border-line text-muted')"
      >
        {{ printerBadge }}
      </span>
    </div>

    <div class="grid gap-4 md:grid-cols-2">
      <div class="rounded-xl border border-line bg-surface-raised p-5 flex flex-col gap-4">
        <div>
          <p class="font-bold text-primary text-sm">{{ $tv("Estado del Servicio") }}</p>
          <p class="text-xs text-muted mt-1">{{ $tv("Prueba de conexión con el servicio de impresión") }}</p>
        </div>
        <AppButton variant="secondary" size="md" block :loading="isCheckingPrinter" @click="checkPrinterStatus">
          {{ isCheckingPrinter ? $tv('Verificando...') : $tv('Verificar Estado') }}
        </AppButton>
      </div>

      <div class="rounded-xl border border-line bg-surface-raised p-5 flex flex-col gap-4">
        <div>
          <p class="font-bold text-primary text-sm">{{ $tv("Prueba de Impresión") }}</p>
          <p class="text-xs text-muted mt-1">{{ $tv("Envía un ticket de prueba a la impresora") }}</p>
        </div>
        <AppButton variant="primary" size="md" block :loading="isTestingPrint" @click="testPrint">
          {{ isTestingPrint ? $tv('Imprimiendo...') : $tv('Test de Impresión (80mm)') }}
        </AppButton>
        <AppButton variant="secondary" size="md" block :loading="isTestingA4" @click="testPrintA4">
          {{ isTestingA4 ? $tv('Imprimiendo...') : $tv('Test de Impresión A4') }}
        </AppButton>
        <p class="text-[11px] leading-relaxed text-muted">
          {{ $tv("El test A4 usa la misma plantilla que las facturas: revise que el pie y los totales salgan completos.") }}
        </p>
      </div>
    </div>

    <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <div class="rounded-lg border border-line bg-surface px-4 py-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Servicio de impresión") }}</p>
        <p class="mt-1 font-mono text-sm font-black" :class="printerReady || pdfPrinterReady ? 'text-success' : (printAgentConnected ? 'text-warning' : 'text-danger')">{{ printerBadge }}</p>
      </div>
      <div class="rounded-lg border border-line bg-surface px-4 py-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">80 mm</p>
        <p class="mt-1 text-sm font-black" :class="printerReady ? 'text-success' : 'text-warning'">{{ printerName || "—" }}</p>
      </div>
      <div class="rounded-lg border border-line bg-surface px-4 py-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">A4 PDF</p>
        <p class="mt-1 text-sm font-black" :class="pdfPrinterReady ? 'text-success' : 'text-warning'">{{ pdfPrinterName || "—" }}</p>
      </div>
      <div class="rounded-lg border border-line bg-surface px-4 py-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Puerto local") }}</p>
        <p class="mt-1 font-mono text-sm font-black text-primary">127.0.0.1:8899</p>
      </div>
    </div>

    <div class="bg-warning/10 p-4 rounded-xl border border-warning/20">
      <p class="text-xs text-warning leading-relaxed font-medium flex items-start gap-2">
        <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ $tv('Si la impresora no funciona, asegúrese de que NOVA POS Print Agent esté ejecutándose en esta computadora.') }}
      </p>
    </div>
  </div>

  <div class="space-y-6">
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
      <h3 class="font-bold text-primary text-base">{{ $tv("Guía rápida") }}</h3>
      <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Compruebe que el servicio de impresión esté iniciado.") }}</span></li>
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Verifique la conexión y el estado de la cola.") }}</span></li>
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Envíe una prueba antes de cobrar.") }}</span></li>
      </ol>
    </div>
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
      <h3 class="font-bold text-primary text-base">{{ $tv("Si no imprime") }}</h3>
      <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
        <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Confirme que la impresora esté encendida y con papel.") }}</span></li>
        <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Revise el cable USB y la cola predeterminada.") }}</span></li>
        <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Reinicie el servicio de impresión si el estado sigue sin conexión.") }}</span></li>
      </ul>
    </div>
  </div>
</div>
</template>

<script setup>
import { Printer, AlertTriangle } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

defineProps({
  printerReady: { type: Boolean, default: false },
  pdfPrinterReady: { type: Boolean, default: false },
  printAgentConnected: { type: Boolean, default: false },
  printerBadge: { type: String, default: "" },
  printerName: { type: String, default: "" },
  pdfPrinterName: { type: String, default: "" },
  isCheckingPrinter: { type: Boolean, default: false },
  isTestingPrint: { type: Boolean, default: false },
  isTestingA4: { type: Boolean, default: false },
});

defineEmits(["check-printer", "test-print", "test-a4"]);
</script>
