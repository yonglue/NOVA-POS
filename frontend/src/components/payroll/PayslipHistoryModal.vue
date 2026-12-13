<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Recibos emitidos')"
    size="md"
    @close="$emit('close')"
  >
    <div v-if="row" class="space-y-3" data-testid="payslip-issues-modal">
      <p class="text-xs text-muted">
        {{ row.employee_name || row.staff_full_name || row.staff_username }} ·
        {{ row.employee_code || '—' }} · {{ $tv('A4 original + copia') }}
      </p>
      <div class="overflow-x-auto">
        <table class="w-full text-[11px] min-w-[560px]">
          <thead>
            <tr class="border-b border-line text-[10px] uppercase tracking-wider text-muted">
              <th class="text-right py-2 pr-2 font-black">#</th>
              <th class="text-left py-2 px-2 font-black">{{ $tv('Fecha') }}</th>
              <th class="text-left py-2 px-2 font-black">{{ $tv('Documento') }}</th>
              <th class="text-left py-2 px-2 font-black">{{ $tv('Operador') }}</th>
              <th class="text-left py-2 pl-2 font-black">SHA256</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="issue in issues" :key="issue.id" class="border-b border-line/60">
              <td class="py-2 pr-2 text-right font-mono font-bold text-primary">{{ issue.copy_no }}</td>
              <td class="py-2 px-2 font-mono text-muted">{{ issue.issued_at }}</td>
              <td class="py-2 px-2 font-mono text-secondary">{{ issue.doc_no }}</td>
              <td class="py-2 px-2">{{ issue.issued_by || '—' }}</td>
              <td class="py-2 pl-2 font-mono text-[10px] text-muted" :title="issue.pdf_sha256">
                {{ (issue.pdf_sha256 || '').slice(0, 12) }}…
              </td>
            </tr>
            <tr v-if="!busy && !issues.length">
              <td colspan="5" class="py-6 text-center text-muted">{{ $tv('Sin recibos emitidos') }}</td>
            </tr>
            <tr v-if="busy">
              <td colspan="5" class="py-6 text-center text-muted">{{ $tv('Cargando...') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="text-[10px] text-muted">
        {{ $tv('Cada descarga genera un recibo completo: ORIGINAL del trabajador y COPIA de la empresa. El SHA256 permite verificar el archivo entregado.') }}
      </p>
    </div>
    <template #footer>
      <div class="flex items-center justify-end w-full">
        <AppButton variant="secondary" size="sm" @click="$emit('close')">{{ $tv('Cerrar') }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";

defineProps({
  visible: { type: Boolean, default: false },
  row: { type: Object, default: null },
  issues: { type: Array, default: () => [] },
  busy: { type: Boolean, default: false },
});

defineEmits(["close"]);
</script>
