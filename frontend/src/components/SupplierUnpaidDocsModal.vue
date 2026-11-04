<!-- src/components/SupplierUnpaidDocsModal.vue -->
<template>
  <Transition name="fade">
    <div
      v-if="visible"
      class="fixed inset-0 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center z-[100] p-4"
      @click.self="$emit('close')"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-3xl w-full max-h-[90vh] overflow-hidden border border-line flex flex-col"
      >
        <!-- 头部 -->
        <div
          class="p-5 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <div>
            <h3
              class="font-extrabold text-base text-primary flex items-center gap-2"
            >
              <ClipboardList :size="20" class="text-accent dark:text-accent" />
              {{ title }}
            </h3>
            <p class="text-xs text-muted mt-1">
              {{ supplier?.name }} · {{ tExt.paymentTerms }}
              {{ supplier?.payment_terms || 0 }} {{ tExt.days }}
            </p>
          </div>
          <button
            @click="$emit('close')"
            class="text-muted hover:text-primary dark:hover:text-slate-200 text-lg font-bold p-1 cursor-pointer"
          >
            <XCircle :size="20" />
          </button>
        </div>

        <!-- 内容区 -->
        <div class="flex-1 overflow-y-auto p-6 space-y-4">
          <!-- Loading -->
          <div v-if="loading" class="text-center py-10 text-sm text-muted">
            {{ tExt.loading }}
          </div>

          <!-- 明细 -->
          <template v-else-if="data && data.details && data.details.length > 0">
            <!-- 三色账龄块 -->
            <div class="grid grid-cols-3 gap-3">
              <div
                class="bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 /20 border border-emerald-200/60 p-3 rounded-xl"
              >
                <div
                  class="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 uppercase tracking-wider mb-1"
                >
                  {{ tExt.bucketCurrent }}
                </div>
                <div class="font-mono font-black text-emerald-700 dark:text-emerald-400 text-lg">
                  ${{ (data.current_due || 0).toFixed(2) }}
                </div>
              </div>
              <div
                class="bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 /20 border border-amber-200/60 p-3 rounded-xl"
              >
                <div
                  class="text-[10px] font-bold text-amber-700 uppercase tracking-wider mb-1"
                >
                  {{ tExt.bucket1to30 }}
                </div>
                <div class="font-mono font-black text-amber-700 text-lg">
                  ${{ (data.overdue_1_30 || 0).toFixed(2) }}
                </div>
              </div>
              <div
                class="bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 /20 border border-rose-200/60 p-3 rounded-xl"
              >
                <div
                  class="text-[10px] font-bold text-rose-700 uppercase tracking-wider mb-1"
                >
                  {{ tExt.bucket30plus }}
                </div>
                <div class="font-mono font-black text-rose-700 text-lg">
                  ${{ (data.overdue_31_plus || 0).toFixed(2) }}
                </div>
              </div>
            </div>

            <!-- 明细表 -->
            <div
              class="bg-surface rounded-xl border border-line overflow-hidden"
            >
              <div class="overflow-x-auto">
                <table class="w-full text-left border-collapse">
                  <thead>
                    <tr
                      class="bg-surface-raised border-b border-line text-[10px] font-bold text-secondary uppercase tracking-wider"
                    >
                      <th class="py-3 px-3">{{ tExt.colPoNo }}</th>
                      <th class="py-3 px-3">{{ tExt.colDueDate }}</th>
                      <th class="py-3 px-3 text-right">
                        {{ tExt.colPoTotal }}
                      </th>
                      <th class="py-3 px-3 text-right">{{ tExt.colPoPaid }}</th>
                      <th class="py-3 px-3 text-right">
                        {{ tExt.colPoUnpaid }}
                      </th>
                    </tr>
                  </thead>
                  <tbody
                    class="divide-y divide-slate-100 dark:divide-slate-700 text-sm"
                  >
                    <tr
                      v-for="d in data.details"
                      :key="d.po_no"
                      class="hover:bg-surface-raised/80 hover:bg-surface-raised/50 transition-colors"
                    >
                      <td class="py-3 px-3 font-mono font-bold text-primary">
                        {{ d.po_no }}
                      </td>
                      <td class="py-3 px-3">
                        <div class="text-primary text-xs">{{ d.due_date }}</div>
                        <div
                          v-if="d.overdue_days > 0"
                          class="text-[10px] font-bold mt-0.5"
                          :class="
                            d.overdue_days > 30
                              ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400 '
                              : 'text-amber-600 dark:text-amber-500 dark:text-amber-500 '
                          "
                        >
                          {{ tExt.overduePrefix }} {{ d.overdue_days }}
                          {{ tExt.days }}
                        </div>
                        <div
                          v-else
                          class="text-[10px] text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 font-bold mt-0.5"
                        >
                          {{ tExt.notOverdue }}
                        </div>
                      </td>
                      <td class="py-3 px-3 text-right font-mono text-primary">
                        ${{ (d.total || 0).toFixed(2) }}
                      </td>
                      <td class="py-3 px-3 text-right font-mono text-muted">
                        ${{ (d.paid || 0).toFixed(2) }}
                      </td>
                      <td
                        class="py-3 px-3 text-right font-mono font-bold"
                        :class="
                          (d.unpaid || 0) > 0 ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400 ' : 'text-muted'
                        "
                      >
                        ${{ (d.unpaid || 0).toFixed(2) }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </template>

          <!-- 空状态 -->
          <div v-else class="text-center py-10">
            <PackageX :size="48" class="mx-auto text-slate-300 mb-3" />
            <p class="text-sm text-muted">
              {{ tExt.noUnpaidDocs }}
            </p>
          </div>
        </div>

        <!-- 底部 -->
        <div
          class="px-6 py-4 border-t border-line flex justify-end gap-3 shrink-0 bg-surface-raised/50"
        >
          <button
            @click="$emit('close')"
            class="px-5 py-2.5 bg-surface-muted hover:bg-slate-200 hover:bg-surface-raised text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ tExt.closeBtn }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { computed } from "vue";
import { ClipboardList, XCircle, PackageX } from "lucide-vue-next";
import { useI18n } from "../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  supplier: { type: Object, default: null },
  data: { type: Object, default: null },
  loading: { type: Boolean, default: false },
});
defineEmits(["close"]);

const { t } = useI18n();

const title = computed(() => "Documentos Pendientes");

const tExt = computed(() => ({
  paymentTerms: "Plazo",
  days: "días",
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
}));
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
