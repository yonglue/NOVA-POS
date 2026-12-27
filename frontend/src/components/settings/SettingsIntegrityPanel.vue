<template>
<!-- Paquete de diagnóstico -->
<div v-if="canDb" class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4" data-testid="system-diagnostics-card">
  <div class="flex items-center gap-3 border-b border-line pb-4">
    <div class="w-10 h-10 rounded-xl bg-info/10 text-info flex items-center justify-center shadow-sm">
      <Stethoscope :size="20" />
    </div>
    <div>
      <h3 class="font-bold text-primary text-base">{{ $tv("Paquete de diagnóstico") }}</h3>
      <p class="text-xs text-muted mt-0.5">{{ $tv("Reúna registros y configuración para soporte remoto") }}</p>
    </div>
  </div>
  <p class="text-xs text-muted leading-relaxed">{{ $tv("Genera un archivo ZIP con los registros recientes, la configuración enmascarada (sin contraseñas) y la lista de impresoras. No incluye la base de datos ni archivos de ventas.") }}</p>
  <AppButton variant="secondary" size="md" :loading="isDownloadingDiagnostics" :disabled="isDownloadingDiagnostics" :icon="Download" data-testid="system-download-diagnostics" @click="$emit('download-diagnostics')">
    {{ $tv("Descargar paquete de diagnóstico") }}
  </AppButton>
</div>

<!-- 账实核对（只读体检） -->
<div v-if="canIntegrityCheck" class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4" data-testid="system-integrity-card">
  <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-xl bg-warning/10 text-warning flex items-center justify-center font-bold text-lg shadow-sm">
        <ClipboardCheck :size="20" />
      </div>
      <div>
        <h3 class="font-bold text-primary text-base">{{ $tv("Verificación de integridad") }}</h3>
        <p class="text-xs text-muted mt-0.5">{{ $tv("Solo lectura: cuentas por cobrar, cuentas por pagar, inventario, totales y pagos de órdenes") }}</p>
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <AppButton variant="secondary" size="sm" data-testid="system-integrity-run" :loading="isCheckingIntegrity" :icon="RefreshCw" @click="$emit('run-integrity')">
        {{ isCheckingIntegrity ? $tv("Verificando...") : $tv("Ejecutar verificación") }}
      </AppButton>
      <AppButton
        v-if="integrityResult && !integrityResult.healthy"
        variant="secondary"
        size="sm"
        :icon="Download"
        :loading="integrityExporting === 'all'"
        :disabled="Boolean(integrityExporting)"
        data-testid="system-integrity-export-all"
        @click="$emit('export-integrity', 'all')"
      >
        {{ $tv("Exportar todo (CSV)") }}
      </AppButton>
      <AppButton
        v-if="integrityResult"
        variant="ghost"
        size="sm"
        data-testid="system-integrity-toggle"
        @click="integrityExpanded = !integrityExpanded"
      >
        <ChevronDown :size="14" class="mr-1 transition-transform" :class="integrityExpanded ? 'rotate-180' : ''" />
        {{ integrityExpanded ? $tv("Contraer") : $tv("Expandir") }}
      </AppButton>
    </div>
  </div>

  <div v-if="!integrityResult" class="rounded-xl border border-line bg-surface-raised p-4 text-xs leading-relaxed text-muted">
    {{ $tv("Pulse una vez para revisar todos los libros. Es solo lectura y no modifica datos.") }}
  </div>

  <template v-else>
    <div class="flex flex-wrap items-center gap-2 text-xs">
      <span
        class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-bold"
        :class="integrityResult.healthy ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'"
        data-testid="system-integrity-status"
      >
        <CheckCircle2 v-if="integrityResult.healthy" :size="14" />
        <AlertTriangle v-else :size="14" />
        {{ integrityResult.healthy ? $tv("Libros cuadrados") : $tv("Se encontraron diferencias") }}
      </span>
      <span class="text-muted">{{ checkedAtLabel }}</span>
    </div>

    <template v-if="integrityExpanded">
    <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
      <div
        v-for="card in integrityCards"
        :key="card.key"
        class="rounded-xl border p-3"
        :class="card.anomaly_count > 0 ? 'border-danger/30 bg-danger/5' : 'border-line bg-surface-raised'"
      >
        <div class="flex items-center justify-between gap-2">
          <p class="text-[11px] font-bold text-muted">{{ card.label }}</p>
          <CheckCircle2 v-if="card.anomaly_count === 0" :size="14" class="text-success shrink-0" />
          <AlertTriangle v-else :size="14" class="text-danger shrink-0" />
        </div>
        <p class="mt-1 text-sm font-black" :class="card.anomaly_count > 0 ? 'text-danger' : 'text-success'">
          {{ card.anomaly_count > 0 ? integrityAnomalyLabel(card.anomaly_count) : $tv("Sin diferencias") }}
        </p>
        <p class="mt-0.5 text-[10px] text-muted">{{ card.checkedLabel }}</p>
        <p v-if="card.extraLabel" class="mt-0.5 text-[10px] text-danger">{{ card.extraLabel }}</p>
      </div>
    </div>

    <p v-if="integrityInventoryUnlinked > 0" class="rounded-lg border border-warning/20 bg-warning/5 px-3 py-2 text-[11px] text-warning">
      {{ integrityUnlinkedLabel }}
    </p>

    <div v-if="integrityDetailGroups.length" class="space-y-3">
      <p class="text-xs font-bold text-primary">{{ $tv("Detalles de diferencias") }}</p>
      <div v-for="group in integrityDetailGroups" :key="group.key" class="rounded-xl border border-line bg-surface-raised">
        <div class="flex items-center justify-between border-b border-line px-3 py-2">
          <p class="text-xs font-bold text-primary">{{ group.title }}</p>
          <span class="rounded-full bg-danger/10 px-2 py-0.5 text-[10px] font-bold text-danger">{{ group.count }}</span>
        </div>
        <div class="max-h-56 divide-y divide-line overflow-y-auto custom-scrollbar">
          <div v-for="row in group.rows" :key="row.key" class="flex items-center justify-between gap-3 px-3 py-2 text-xs">
            <div class="min-w-0">
              <p class="truncate font-semibold text-primary">{{ row.primary }}</p>
              <p class="mt-0.5 truncate text-[10px] text-muted">{{ row.meta }}</p>
            </div>
            <span class="shrink-0 font-mono font-bold" :class="group.tone === 'danger' ? 'text-danger' : 'text-warning'">{{ row.value }}</span>
          </div>
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2 border-t border-line px-3 py-2 text-[11px]">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-muted">{{ $tv("Mostrando") }} {{ group.displayed }} / {{ group.total }}</span>
            <AppButton
              variant="link"
              size="xs"
              :loading="integrityExporting === group.category"
              :disabled="Boolean(integrityExporting)"
              data-testid="system-integrity-export-group"
              @click="$emit('export-integrity', group.category)"
            >
              {{ $tv("Exportar CSV") }}
            </AppButton>
          </div>
          <div v-if="group.hasMore" class="flex flex-wrap items-center gap-2">
            <AppButton
              variant="link"
              size="xs"
              :loading="group.loading"
              :disabled="group.loading"
              data-testid="system-integrity-load-more"
              @click="$emit('load-more', group, group.total - group.displayed <= 200)"
            >
              {{ group.total - group.displayed <= 200
                ? `${$tv("Cargar todo")} (${group.total - group.displayed})`
                : `${$tv("Cargar más")} (200)` }}
            </AppButton>
            <AppButton
              v-if="group.total - group.displayed > 200"
              variant="link"
              size="xs"
              :disabled="group.loading"
              data-testid="system-integrity-load-all"
              @click="$emit('load-more', group, true)"
            >
              {{ $tv("Cargar todo") }} ({{ group.total - group.displayed }})
            </AppButton>
          </div>
          <span v-else class="font-bold text-success">{{ $tv("Todo mostrado") }}</span>
        </div>
      </div>
      <p class="text-[10px] text-muted">{{ $tv("Las diferencias se cargan por páginas de 200; use Cargar más o Cargar todo.") }}</p>
    </div>
    </template>
  </template>
</div>
</template>

<script setup>
import {
  Stethoscope, Download, ClipboardCheck, RefreshCw, ChevronDown,
  CheckCircle2, AlertTriangle,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

const integrityExpanded = defineModel("integrityExpanded", { type: Boolean, default: false });

defineProps({
  canDb: { type: Boolean, default: false },
  isDownloadingDiagnostics: { type: Boolean, default: false },
  canIntegrityCheck: { type: Boolean, default: false },
  isCheckingIntegrity: { type: Boolean, default: false },
  integrityResult: { type: Object, default: null },
  integrityExporting: { type: [String, Boolean], default: null },
  integrityCards: { type: Array, default: () => [] },
  integrityAnomalyLabel: { type: Function, required: true },
  integrityInventoryUnlinked: { type: Number, default: 0 },
  integrityUnlinkedLabel: { type: String, default: "" },
  integrityDetailGroups: { type: Array, default: () => [] },
  checkedAtLabel: { type: String, default: "" },
});

defineEmits(["download-diagnostics", "run-integrity", "export-integrity", "load-more"]);
</script>
