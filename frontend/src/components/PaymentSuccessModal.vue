<template>
  <BaseModal
    :visible="visible"
    :title="title"
    size="lg"
    header-class="bg-success/10"
    body-class="p-6 space-y-4"
    @update:visible="(v) => { if (!v) $emit('close') }"
  >
    <template #header>
      <div>
        <h3 class="font-extrabold text-base text-primary flex items-center gap-2">
          <CheckCircle2 :size="20" class="text-success" />
          {{ title }}
        </h3>
        <p class="text-xs text-muted mt-1">{{ supplier?.name || "" }}</p>
      </div>
    </template>

      <!-- 本次付款 -->
      <div
        class="bg-success/10 border border-line p-4 rounded-xl"
      >
        <div
          class="text-[10px] font-bold text-success uppercase tracking-wider mb-1"
        >
          {{ tExt.paidAmount }}
        </div>
        <div class="font-mono font-black text-success text-2xl">
          $ {{ formatNumber(data?.amount_usd) }}
        </div>
      </div>

      <!-- 已核销单据 -->
      <div
        v-if="data?.allocations && data.allocations.length > 0"
        class="space-y-2"
      >
        <h4 class="text-sm font-bold text-primary flex items-center gap-2">
          <ClipboardList :size="16" class="text-accent dark:text-accent" />
          {{ tExt.allocationsTitle }}
        </h4>
        <div
          class="bg-surface rounded-xl border border-line overflow-hidden"
        >
          <div class="overflow-x-auto">
            <BaseTable
              :columns="allocationColumns"
              :data="data.allocations"
              row-key="po_no"
              embedded
              min-width="min-w-[420px]"
              :empty-text="tExt.allocationsTitle"
              :empty-icon="ClipboardList"
            >
              <template #cell-po_no="{ row: a }">
                <span class="font-mono font-bold text-primary">{{ a.po_no }}</span>
              </template>
              <template #cell-amount="{ row: a }">
                <span class="font-mono font-bold text-success">${{ formatNumber(a.amount) }}</span>
              </template>
              <template #cell-status="{ row: a }">
                <span
                  v-if="a.status === 'PAID'"
                  class="inline-flex items-center gap-1 text-[10px] font-bold text-success bg-success/10 px-2 py-0.5 rounded-md"
                >
                  <CheckCircle2 :size="10" /> {{ tExt.fullPaid }}
                </span>
                <span
                  v-else
                  class="inline-flex items-center gap-1 text-[10px] font-bold text-warning bg-warning/10 px-2 py-0.5 rounded-md"
                >
                  <Clock :size="10" /> {{ tExt.partialPaid }}
                </span>
                <span
                  v-if="a.status === 'PARTIAL' && a.unpaid_remaining > 0"
                  class="block text-[10px] text-muted mt-0.5"
                >
                  {{ tExt.remaining }} ${{ formatNumber(a.unpaid_remaining) }}
                </span>
              </template>
            </BaseTable>
          </div>
        </div>
      </div>

      <div
        v-else
        class="text-center py-4 text-xs text-muted"
      >
        {{ tExt.noAllocations }}
      </div>

      <!-- 剩余未付 -->
      <div
        v-if="(data?.remaining_debt || 0) > 0"
        class="bg-surface-raised/50 border border-line p-4 rounded-xl"
      >
        <div
          class="text-[10px] font-bold text-secondary uppercase tracking-wider mb-1"
        >
          {{ tExt.remainingDebt }}
        </div>
        <div class="font-mono font-black text-primary text-xl">
          $ {{ formatNumber(data.remaining_debt) }}
        </div>
      </div>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="primary" size="md" @click="$emit('close')">{{ tExt.closeBtn }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed } from "vue";
import { CheckCircle2, XCircle, ClipboardList, Clock } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import { useI18n, localize } from "../composables/useI18n";
import BaseTable from "./ui/BaseTable.vue";
import { formatNumber, formatMoney } from "../utils/money";

defineProps({
  visible: { type: Boolean, default: false },
  data: { type: Object, default: null },
  supplier: { type: Object, default: null },
});
defineEmits(["close"]);

const title = computed(() => localize("Pago Exitoso"));

const allocationColumns = computed(() => [
  { key: "po_no", label: tExt.value.colPoNo, headerClass: "px-3", cellClass: "px-3" },
  { key: "amount", label: tExt.value.colAmount, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: tExt.value.colStatus, headerClass: "px-3", cellClass: "px-3" },
]);

const tExt = computed(() => (localize({
  paidAmount: "Monto Pagado",
  allocationsTitle: "Documentos Asignados (FIFO)",
  colPoNo: "Nro. Orden",
  colAmount: "Monto Asignado",
  colStatus: "Estado",
  fullPaid: "Pagado",
  partialPaid: "Parcial",
  remaining: "Resta",
  remainingDebt: "Saldo Pendiente",
  noAllocations: "Este pago no se asignó a documentos",
  closeBtn: "Aceptar",
})));
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
