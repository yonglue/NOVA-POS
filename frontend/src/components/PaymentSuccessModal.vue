<!-- src/components/PaymentSuccessModal.vue -->
<template>
  <Transition name="fade">
    <div
      v-if="visible"
      class="fixed inset-0 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center z-[100] p-4"
      @click.self="$emit('close')"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-xl w-full max-h-[90vh] overflow-hidden border border-line flex flex-col"
      >
        <!-- 头部 -->
        <div
          class="p-5 border-b border-line flex items-center justify-between bg-emerald-50/60 /20 shrink-0"
        >
          <div>
            <h3
              class="font-extrabold text-base text-primary flex items-center gap-2"
            >
              <CheckCircle2 :size="20" class="text-emerald-600 dark:text-emerald-400 dark:text-emerald-400" />
              {{ title }}
            </h3>
            <p class="text-xs text-muted mt-1">{{ supplier?.name || "" }}</p>
          </div>
          <button
            @click="$emit('close')"
            class="text-muted hover:text-primary dark:hover:text-slate-200 p-1 cursor-pointer"
          >
            <XCircle :size="20" />
          </button>
        </div>

        <!-- 内容 -->
        <div class="flex-1 overflow-y-auto p-6 space-y-4">
          <!-- 本次付款 -->
          <div
            class="bg-emerald-50/60 /20 border border-emerald-200/60 p-4 rounded-xl"
          >
            <div
              class="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 uppercase tracking-wider mb-1"
            >
              {{ tExt.paidAmount }}
            </div>
            <div class="font-mono font-black text-emerald-700 dark:text-emerald-400 text-2xl">
              $ {{ formatAmount(data?.amount_usd) }}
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
                <table class="w-full text-left border-collapse">
                  <thead>
                    <tr
                      class="bg-surface-raised border-b border-line text-[10px] font-bold text-secondary uppercase tracking-wider"
                    >
                      <th class="py-2.5 px-3">{{ tExt.colPoNo }}</th>
                      <th class="py-2.5 px-3 text-right">
                        {{ tExt.colAmount }}
                      </th>
                      <th class="py-2.5 px-3">{{ tExt.colStatus }}</th>
                    </tr>
                  </thead>
                  <tbody
                    class="divide-y divide-slate-100 dark:divide-slate-700 text-xs"
                  >
                    <tr
                      v-for="a in data.allocations"
                      :key="a.po_no"
                      class="hover:bg-surface-raised/80 hover:bg-surface-raised/50 transition-colors"
                    >
                      <td class="py-2.5 px-3 font-mono font-bold text-primary">
                        {{ a.po_no }}
                      </td>
                      <td
                        class="py-2.5 px-3 text-right font-mono text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 font-bold"
                      >
                        ${{ formatAmount(a.amount) }}
                      </td>
                      <td class="py-2.5 px-3">
                        <span
                          v-if="a.status === 'PAID'"
                          class="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 /30 px-2 py-0.5 rounded-md"
                        >
                          <CheckCircle2 :size="10" /> {{ tExt.fullPaid }}
                        </span>
                        <span
                          v-else
                          class="inline-flex items-center gap-1 text-[10px] font-bold text-amber-700 bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 /30 px-2 py-0.5 rounded-md"
                        >
                          <Clock :size="10" /> {{ tExt.partialPaid }}
                        </span>
                        <span
                          v-if="
                            a.status === 'PARTIAL' && a.unpaid_remaining > 0
                          "
                          class="block text-[10px] text-muted mt-0.5"
                        >
                          {{ tExt.remaining }} ${{
                            formatAmount(a.unpaid_remaining)
                          }}
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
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
            class="bg-surface-raised /50 border border-line p-4 rounded-xl"
          >
            <div
              class="text-[10px] font-bold text-secondary uppercase tracking-wider mb-1"
            >
              {{ tExt.remainingDebt }}
            </div>
            <div class="font-mono font-black text-primary text-xl">
              $ {{ formatAmount(data.remaining_debt) }}
            </div>
          </div>
        </div>

        <!-- 底部 -->
        <div
          class="px-6 py-4 border-t border-line flex justify-end gap-3 shrink-0 bg-surface-raised/50"
        >
          <button
            @click="$emit('close')"
            class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer"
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
import { CheckCircle2, XCircle, ClipboardList, Clock } from "lucide-vue-next";
import { useI18n } from "../composables/useI18n";

defineProps({
  visible: { type: Boolean, default: false },
  data: { type: Object, default: null },
  supplier: { type: Object, default: null },
});
defineEmits(["close"]);

const formatAmount = (val) => {
  const num = Number(val) || 0;
  return num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

const title = computed(() => "Pago Exitoso");

const tExt = computed(() => ({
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
