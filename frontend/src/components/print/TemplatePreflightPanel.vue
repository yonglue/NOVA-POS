<script setup>
import { AlertTriangle, Check, ChevronRight, ClipboardList } from "lucide-vue-next";

defineProps({
  visible: { type: Boolean, default: false },
  issues: { type: Array, default: () => [] },
  errorCount: { type: Number, default: 0 },
  warningCount: { type: Number, default: 0 },
});

const emit = defineEmits(["close", "focus-issue"]);
</script>

<template>
  <div
    v-if="visible"
    class="absolute right-3 top-12 z-[70] flex max-h-[calc(100%-4.5rem)] w-[min(380px,calc(100%-1.5rem))] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
    data-testid="print-preflight-panel"
    role="dialog"
    aria-modal="false"
    :aria-label="$tv('Revisión previa')"
  >
    <div class="flex items-start justify-between gap-3 border-b border-line p-3">
      <div class="min-w-0">
        <p class="flex items-center gap-1.5 text-sm font-bold text-primary"><ClipboardList class="h-4 w-4 shrink-0 text-accent" />{{ $tv("Revisión previa") }}</p>
        <p class="mt-1 text-[11px] leading-relaxed text-muted">{{ $tv("Comprueba el borrador antes de guardar o publicar.") }}</p>
      </div>
      <button
        type="button"
        class="shrink-0 rounded-lg border border-line bg-surface-raised px-2 py-1 text-xs font-bold text-muted hover:border-accent hover:text-primary"
        data-testid="print-preflight-close"
        @click="emit('close')"
      >{{ $tv("Cerrar") }}</button>
    </div>
    <div class="min-h-0 flex-1 overflow-y-auto p-3">
      <div v-if="!issues.length" class="flex items-start gap-2 rounded-xl border border-success/30 bg-success/10 p-3 text-xs leading-relaxed text-success" data-testid="print-preflight-empty">
        <Check class="mt-0.5 h-4 w-4 shrink-0" />
        <span>{{ $tv("No se encontraron problemas en el borrador.") }}</span>
      </div>
      <template v-else>
        <div class="mb-2 flex flex-wrap items-center gap-2 text-[11px] font-bold">
          <span v-if="errorCount" class="rounded-full bg-danger/10 px-2 py-0.5 text-danger">{{ $tv("Errores") }}: {{ errorCount }}</span>
          <span v-if="warningCount" class="rounded-full bg-warning/10 px-2 py-0.5 text-warning">{{ $tv("Avisos") }}: {{ warningCount }}</span>
        </div>
        <div class="space-y-1.5">
          <button
            v-for="(issue, idx) in issues"
            :key="issue.id"
            type="button"
            class="flex w-full items-start gap-2 rounded-xl border px-2.5 py-2 text-left transition-colors"
            :class="issue.severity === 'error' ? 'border-danger/25 bg-danger/5 hover:border-danger/55' : 'border-warning/20 bg-warning/5 hover:border-warning/50'"
            :data-testid="`print-preflight-issue-${idx}`"
            @click="emit('focus-issue', issue)"
          >
            <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0" :class="issue.severity === 'error' ? 'text-danger' : 'text-warning'" />
            <span class="min-w-0 flex-1">
              <span class="block text-[11px] font-bold leading-snug text-primary">{{ $tv(issue.messageKey) }}</span>
              <span v-if="issue.detail || issue.meta" class="mt-0.5 block truncate text-[10px] text-muted">
                <template v-if="issue.detail">{{ issue.detail }}</template>
                <template v-if="issue.detail && issue.meta"> · </template>
                <template v-if="issue.meta">{{ issue.meta }}</template>
              </span>
            </span>
            <ChevronRight class="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted" />
          </button>
        </div>
        <p class="mt-2.5 px-1 text-[10px] leading-relaxed text-muted">{{ $tv("Haga clic en un problema para localizar y seleccionar el elemento.") }}</p>
      </template>
    </div>
  </div>
</template>
