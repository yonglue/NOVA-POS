<template>
  <BaseModal
    :visible="visible"
    :title="title"
    size="lg"
    body-class="p-6 space-y-4"
    @update:visible="(v) => { if (!v) $emit('close') }"
  >
    <template #header>
      <div>
        <h3 class="font-extrabold text-base text-primary flex items-center gap-2">
          <ClipboardList :size="20" class="text-accent" />
          {{ title }}
        </h3>
        <p class="text-xs text-muted mt-1">
          {{ supplier?.name }} · {{ tExt.paymentTerms }} {{ supplier?.payment_terms || 0 }} {{ tExt.days }}
          <span v-if="data?.as_of" class="ml-1 font-mono">· {{ tExt.asOf }} {{ data.as_of }}</span>
        </p>
      </div>
    </template>

      <!-- Loading -->
      <div v-if="loading" class="text-center py-10 text-sm text-muted">
        {{ tExt.loading }}
      </div>

      <!-- 明细 -->
      <template v-else-if="data && data.details && data.details.length > 0">
        <!-- 三色账龄块 -->
        <div class="grid grid-cols-3 gap-3">
          <div
            class="bg-success/10  border p-3 rounded-xl"
          >
            <div
              class="text-[10px] font-bold text-success  uppercase tracking-wider mb-1"
            >
              {{ tExt.bucketCurrent }}
            </div>
            <div class="font-mono font-black text-success  text-lg">
              {{ formatMoney(data.current_due) }}
            </div>
          </div>
          <div
            class="bg-warning/10  border p-3 rounded-xl"
          >
            <div
              class="text-[10px] font-bold text-warning  uppercase tracking-wider mb-1"
            >
              {{ tExt.bucket1to30 }}
            </div>
            <div class="font-mono font-black text-warning  text-lg">
              {{ formatMoney(data.overdue_1_30) }}
            </div>
          </div>
          <div
            class="bg-danger/10  border p-3 rounded-xl"
          >
            <div
              class="text-[10px] font-bold text-danger  uppercase tracking-wider mb-1"
            >
              {{ tExt.bucket30plus }}
            </div>
            <div class="font-mono font-black text-danger  text-lg">
              {{ formatMoney(data.overdue_31_plus) }}
            </div>
          </div>
        </div>

        <!-- 明细表 -->
        <div
          class="bg-surface rounded-xl border border-line overflow-hidden"
        >
          <div class="overflow-x-auto">
            <BaseTable
              :columns="detailColumns"
              :data="data.details"
              row-key="po_no"
              embedded
              min-width="min-w-[720px]"
              :empty-text="tExt.colPoNo"
              :empty-icon="FileText"
            >
              <template #cell-po_no="{ row: d }">
                <span class="font-mono font-bold text-primary">{{ d.po_no }}</span>
              </template>
              <template #cell-due_date="{ row: d }">
                <div class="text-primary text-xs">{{ d.due_date }}</div>
                <div
                  v-if="d.overdue_days > 0"
                  class="text-[10px] font-bold mt-0.5"
                  :class="d.overdue_days > 30 ? 'text-danger' : 'text-warning'"
                >
                  {{ tExt.overduePrefix }} {{ d.overdue_days }} {{ tExt.days }}
                </div>
                <div v-else class="text-[10px] text-success font-bold mt-0.5">
                  {{ tExt.notOverdue }}
                </div>
              </template>
              <template #cell-total="{ row: d }">
                <span class="font-mono text-primary">{{ formatMoney(d.total) }}</span>
              </template>
              <template #cell-paid="{ row: d }">
                <span class="font-mono text-muted">{{ formatMoney(d.paid) }}</span>
              </template>
              <template #cell-unpaid="{ row: d }">
                <span
                  class="font-mono font-bold"
                  :class="(d.unpaid || 0) > 0 ? 'text-danger' : 'text-muted'"
                >{{ formatMoney(d.unpaid) }}</span>
              </template>
            </BaseTable>
          </div>
        </div>
      </template>

      <!-- 空状态 -->
      <div v-else class="text-center py-10">
        <PackageX :size="48" class="mx-auto text-white/70 mb-3" />
        <p class="text-sm text-muted">
          {{ tExt.noUnpaidDocs }}
        </p>
      </div>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="secondary" size="md" @click="$emit('close')">{{ tExt.closeBtn }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>
<script setup>
import { computed } from "vue";
import { ClipboardList, XCircle, PackageX, FileText } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import { useI18n, localize } from "../composables/useI18n";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import { formatMoney } from "../utils/money";

const props = defineProps({
  visible: { type: Boolean, default: false },
  supplier: { type: Object, default: null },
  data: { type: Object, default: null },
  loading: { type: Boolean, default: false },
});
defineEmits(["close"]);

const { t } = useI18n();

const title = computed(() => localize("Documentos Pendientes"));

const detailColumns = computed(() => [
  { key: "po_no", label: tExt.value.colPoNo, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { key: "due_date", label: tExt.value.colDueDate, headerClass: "px-3", cellClass: "px-3" },
  { key: "total", label: tExt.value.colPoTotal, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "paid", label: tExt.value.colPoPaid, align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "unpaid", label: tExt.value.colPoUnpaid, align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const tExt = computed(() => (localize({
  paymentTerms: "Plazo",
  days: "días",
  asOf: "Al",
  loading: "Cargando...",
  bucketCurrent: "No Vencido",
  bucket1to30: "Vencido 1-30d",
  bucket30plus: "Vencido 30+d",
  colPoNo: "Nro. Orden",
  colDueDate: "Vencimiento",
  colPoTotal: "Total",
  colPoPaid: "Pagado",
  colPoUnpaid: "Pendiente",
  overduePrefix: "Vencido",
  notOverdue: "Al día",
  noUnpaidDocs: "Sin documentos pendientes",
  closeBtn: "Cerrar",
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
