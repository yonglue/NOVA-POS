<!-- src/components/pos/QuotationHistoryModal.vue -->
<template>
  <div
    v-if="visible"
    @click.self="requestClose"
    data-testid="pos-quotation-history-modal"
    class="fixed inset-0 bg-slate-900/40 backdrop-blur-md flex items-center justify-center z-[60] p-6 cursor-pointer"
  >
    <div
      class="bg-surface/95 backdrop-blur-2xl rounded-xl shadow-2xl max-w-4xl w-full max-h-[85vh] overflow-hidden border border-white/80 flex flex-col cursor-default"
    >
      <!-- 头部 -->
      <div
        class="p-5 border-b border-line/60 flex items-center justify-between bg-surface/50 shrink-0"
      >
        <h3
          class="font-extrabold text-base text-primary flex items-center gap-2"
        >
          <FileText :size="18" class="text-amber-500" />
          <span>{{ $tv("Historial de Cotizaciones") }}</span>
        </h3>
        <button
          @click="requestClose"
          class="text-muted hover:text-primary text-base font-bold p-1 cursor-pointer"
          :aria-label="$tv('Cerrar')"
        >
          ×
        </button>
      </div>

      <!-- 工具栏 -->
      <div
        class="px-5 py-3 border-b border-line/60 bg-surface/30 flex items-center justify-between shrink-0"
      >
        <span class="text-xs text-muted font-bold">
          {{ $tv("Cotizaciones recientes") }}
        </span>
        <button
          @click="load"
          :disabled="loading"
          class="px-3 py-1.5 bg-surface-raised hover:bg-surface-muted text-primary rounded-xl text-xs font-bold border border-line transition-colors cursor-pointer disabled:opacity-50 flex items-center gap-1.5"
        >
          <RefreshCw :size="14" :class="{ 'animate-spin': loading }" />
          {{ $tv("Actualizar") }}
        </button>
      </div>

      <!-- 列表 -->
      <div class="flex-1 overflow-y-auto p-3 custom-scrollbar">
        <div
          v-if="loading"
          class="h-48 flex flex-col items-center justify-center gap-3 text-muted"
        >
          <RefreshCw :size="22" class="animate-spin" />
          <span class="text-xs font-bold">{{ $tv("Cargando...") }}</span>
        </div>

        <div
          v-else-if="error"
          class="h-48 flex flex-col items-center justify-center gap-3 text-rose-500"
        >
          <span class="text-xs font-bold">{{ error }}</span>
          <button
            @click="load"
            class="px-4 py-2 bg-surface-raised border border-line rounded-xl text-xs font-bold text-primary hover:bg-surface-muted"
          >
            {{ $tv("Reintentar") }}
          </button>
        </div>

        <div
          v-else-if="quotations.length === 0"
          class="h-48 flex flex-col items-center justify-center gap-2 text-muted"
        >
          <FileText :size="26" class="opacity-40" />
          <span class="text-xs font-bold">{{ $tv("Sin cotizaciones") }}</span>
        </div>

        <table v-else class="w-full text-left border-collapse">
          <thead class="sticky top-0 bg-surface-raised z-10">
            <tr class="border-b border-line text-secondary text-[11px] uppercase tracking-wider">
              <th class="py-2.5 px-3 text-left">{{ $tv("Nro.") }}</th>
              <th class="py-2.5 px-3 text-left">{{ $tv("Cliente") }}</th>
              <th class="py-2.5 px-3 text-left">{{ $tv("Fecha") }}</th>
              <th class="py-2.5 px-3 text-right">{{ $tv("Total USD") }}</th>
              <th class="py-2.5 px-3 text-right">{{ $tv("Total Bs") }}</th>
              <th class="py-2.5 px-3 text-center"></th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="q in quotations"
              :key="q.id || q.quotation_no"
              class="border-b border-line/40 hover:bg-surface-raised/60 transition-colors"
            >
              <td class="py-3 px-3 font-mono font-bold text-xs text-accent">
                {{ q.quotation_no }}
              </td>
              <td class="py-3 px-3 text-xs text-primary truncate max-w-[220px]">
                {{ q.client_name || $tv("Cliente General") }}
              </td>
              <td class="py-3 px-3 text-[11px] text-muted font-mono">
                {{ formatDate(q.timestamp) }}
              </td>
              <td class="py-3 px-3 text-right font-mono font-black text-xs text-emerald-600">
                $ {{ Number(q.total_usd || 0).toFixed(2) }}
              </td>
              <td class="py-3 px-3 text-right font-mono text-xs text-secondary">
                Bs. {{ Number(q.total_bs || 0).toFixed(2) }}
              </td>
              <td class="py-3 px-3 text-center">
                <button
                  @click.stop="$emit('print', q)"
                  class="p-2 bg-surface-raised hover:bg-surface-muted text-primary rounded-lg transition-colors border border-line shadow-sm"
                  :title="$tv('Imprimir A4')"
                  :disabled="loading"
                  data-testid="pos-quotation-print-btn"
                >
                  <Printer :size="16" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 底部 -->
      <div
        class="p-5 border-t border-line/60 bg-surface/80 flex items-center justify-between shrink-0"
      >
        <span class="text-xs text-muted font-bold">
          {{ $tv("Encontrados") }}
          <strong class="text-primary">{{ quotations.length }}</strong>
          {{ $tv("cotizaciones") }}
        </span>
        <button
          @click="requestClose"
          class="px-6 py-2 bg-slate-200 hover:bg-slate-300 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer disabled:opacity-50"
          :disabled="loading"
        >
          {{ $tv("Cerrar") }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from "vue";
import { FileText, Printer, RefreshCw } from "lucide-vue-next";
import { apiFetch, readApiError } from "../../utils/api";
import { localize } from "../../composables/useI18n";
import { localeDateTime } from "../../utils/date";

const props = defineProps({
  visible: { type: Boolean, default: false },
});

const emit = defineEmits(["close", "print"]);

const quotations = ref([]);
const loading = ref(false);
const error = ref("");

const requestClose = () => {
  // 加载中禁止点遮罩关闭，避免请求回来时弹窗已消失
  if (loading.value) return;
  emit("close");
};

const formatDate = (value) => {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value).replace("T", " ").slice(0, 16);
  return localeDateTime(date);
};

const load = async () => {
  loading.value = true;
  error.value = "";
  try {
    const res = await apiFetch("/api/quotations");
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    quotations.value = Array.isArray(data) ? data : data.items || [];
  } catch (e) {
    error.value = e?.message || localize("Error al cargar cotizaciones");
  } finally {
    loading.value = false;
  }
};

watch(
  () => props.visible,
  (visible) => {
    if (visible) load();
  },
  { immediate: true },
);
</script>
