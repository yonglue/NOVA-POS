<template>
    <!-- 新增：客户历史对账单弹窗 -->
    <div
      v-if="visible"
      class="fixed inset-0 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center z-[100] p-4"
      @click.self="$emit('update:visible', false)"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-3xl w-full overflow-hidden border border-line flex flex-col max-h-[90vh]"
      >
        <!-- 头部 -->
        <div
          class="p-5 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <div>
            <h3 class="font-extrabold text-base text-primary">
              {{ $tv('Estado de cuenta histórico') }}
            </h3>
            <p class="text-xs text-muted mt-0.5">
              Cliente: {{ client?.store_name || client?.name }} |
              RIF: {{ client?.rif_or_cedula || "Ninguno" }}
            </p>
          </div>
          <div class="flex items-center gap-2">
            <button
              @click="$emit('download-pdf')"
              class="text-xs bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 rounded-lg font-bold shadow-md transition-colors cursor-pointer mr-2"
            > {{ $tv('Descargar PDF') }} </button>
            <button
              @click="$emit('print')"
              class="text-xs bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded-lg font-bold shadow-md transition-colors cursor-pointer"
            >
              {{ $tv('Imprimir estado') }}
            </button>
            <button
              @click="$emit('update:visible', false)"
              class="text-muted hover:text-primary dark:hover:text-slate-200 text-lg font-bold p-1 cursor-pointer"
            >
              ×
            </button>
          </div>
        </div>

        <!-- 对账单内容区 -->
        <div class="flex-1 overflow-y-auto p-6" id="statement-print-area">
          <div class="text-center pb-4 border-b border-line mb-4">
            <h2 class="text-xl font-black text-primary">
              {{ $tv('TOS ERP - Estado de Cuenta') }}
            </h2>
            <p class="text-xs text-muted mt-1">
              {{ tExt.generatedTime }} {{ localeDateTime(new Date()) }}
            </p>
          </div>

          <table class="w-full text-left border-collapse text-sm table-fixed w-full">
            <thead>
              <tr
                class="bg-surface-muted border-b border-line text-xs font-bold text-secondary"
              >
                <th class="py-2 px-3">{{ $tv('Fecha') }}</th>
                <th class="py-2 px-3">{{ "Nro." }}</th>
                <th class="py-2 px-3">{{ tExt.payMethodHeader }}</th>
                <th class="py-2 px-3 text-right">{{ $tv('Monto') }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
              <tr
                v-for="tx in statementList"
                :key="tx.orderId || tx.dbId"
                class="hover:bg-surface-raised hover:bg-surface-raised/50"
              >
                <td class="py-2 px-3 font-mono text-xs text-muted">
                  {{ tx.time ? tx.time.split(" ")[0] : "-" }}
                </td>
                <td
                  class="py-2 px-3 font-mono font-bold text-accent dark:text-accent dark:text-accent"
                >
                  {{ tx.orderId || tx.dbId }}
                </td>
                <td class="py-2 px-3 text-xs">{{ tx.paymentMethod }}</td>
                <td
                  class="py-2 px-3 text-right font-mono font-bold"
                  :class="
                    tx.paymentMethod.includes('Fiado')
                      ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400 '
                      : 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 '
                  "
                >
                  $ {{ Number(tx.totalUsd || 0).toFixed(2) }}
                </td>
              </tr>
              <tr v-if="statementList.length === 0">
                <td
                  colspan="4"
                  class="py-10 text-center text-muted text-xs"
                >
                  {{ "Sin historial de transacciones" }}
                </td>
              </tr>
            </tbody>
          </table>

          <!-- 底部汇总 -->
          <div
            class="mt-6 pt-4 border-t-2 border-dashed border-line-strong flex justify-end"
          >
            <div class="text-right space-y-2">
              <p class="text-sm text-secondary">
                {{ $tv('Deuda actual:')
                }}<span class="font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 text-lg font-mono"
                  >$ {{ (client?.debt || 0).toFixed(2) }}</span
                >
              </p>
              <p class="text-xs text-muted font-mono">
                {{ tExt.bcvEquivalent }}: Bs.
                {{ ((client?.debt || 0) * bcvRate).toFixed(2) }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

</template>

<script setup>
import { localeDateTime } from "../utils/date";
import { Download, X } from 'lucide-vue-next'; // 假设你可能用到图标，没用到没关系



const emit = defineEmits(['update:visible', 'download-pdf', 'print']);

import { onMounted, onUnmounted } from 'vue';

const props = defineProps({
  visible: Boolean,
  client: Object,
  bcvRate: Number,
  statementList: Array,
  tExt: Object
});

const handleKeydown = (e) => {
  if (e.key === 'Escape' && props.visible) {
    emit('update:visible', false);
  }
};

onMounted(() => {
  window.addEventListener('keydown', handleKeydown);
});

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown);
});
</script>
