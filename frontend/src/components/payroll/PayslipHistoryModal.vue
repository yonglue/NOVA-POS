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
      <BaseTable
        embedded
        class="text-[11px]"
        :columns="columns"
        :data="issues"
        row-key="id"
        min-width="min-w-[560px]"
        :sticky-first-column="false"
        :empty-text="emptyText"
      >
        <template #cell-copy_no="{ row: issue }">
          <span class="font-mono font-bold text-primary">{{ issue.copy_no }}</span>
        </template>
        <template #cell-issued_at="{ row: issue }">
          <span class="font-mono text-muted">{{ issue.issued_at }}</span>
        </template>
        <template #cell-doc_no="{ row: issue }">
          <span class="font-mono text-secondary">{{ issue.doc_no }}</span>
        </template>
        <template #cell-issued_by="{ row: issue }">
          {{ issue.issued_by || '—' }}
        </template>
        <template #cell-pdf_sha256="{ row: issue }">
          <span class="font-mono text-[10px] text-muted" :title="issue.pdf_sha256">
            {{ (issue.pdf_sha256 || '').slice(0, 12) }}…
          </span>
        </template>
      </BaseTable>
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
import { computed } from "vue";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  row: { type: Object, default: null },
  issues: { type: Array, default: () => [] },
  busy: { type: Boolean, default: false },
});

defineEmits(["close"]);

const columns = computed(() => [
  { key: "copy_no", label: "#", align: "right", headerClass: "px-2", cellClass: "px-2" },
  { key: "issued_at", label: localize("Fecha"), headerClass: "px-2", cellClass: "px-2" },
  { key: "doc_no", label: localize("Documento"), headerClass: "px-2", cellClass: "px-2" },
  { key: "issued_by", label: localize("Operador"), headerClass: "px-2", cellClass: "px-2" },
  { key: "pdf_sha256", label: "SHA256", headerClass: "px-2", cellClass: "px-2" },
]);

const emptyText = computed(() =>
  props.busy ? localize("Cargando...") : localize("Sin recibos emitidos"),
);
</script>
