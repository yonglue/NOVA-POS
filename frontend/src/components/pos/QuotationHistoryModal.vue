<!-- src/components/pos/QuotationHistoryModal.vue -->
<template>
  <div
    v-if="visible"
    @click.self="requestClose"
    data-testid="pos-quotation-history-modal"
    class="fixed inset-0 bg-slate-900/40 backdrop-blur-md flex items-center justify-center z-[60] p-6 cursor-pointer"
  >
    <div
      class="bg-surface/95 backdrop-blur-2xl rounded-xl shadow-2xl max-w-5xl w-full h-[88vh] max-h-[900px] overflow-hidden border border-white/80 flex flex-col cursor-default"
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

      <!-- 工具栏：搜索 + 日期 -->
      <div
        class="p-4 border-b border-line/60 bg-surface/40 shrink-0 flex flex-wrap gap-4 items-center"
      >
        <div class="relative flex-1 min-w-[200px]">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="$tv('Buscar Nro. / Cliente...')"
            class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-2.5 text-xs outline-none focus:border-accent font-bold text-primary transition-colors"
          />
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <BaseDateRange
            v-model:start-date="startDate"
            v-model:end-date="endDate"
          />
          <button
            @click="setDateToday"
            class="px-3 py-2 bg-surface-muted hover:bg-slate-200 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ $tv("Hoy") }}
          </button>
          <button
            @click="setDateAll"
            class="px-3 py-2 bg-surface-muted hover:bg-slate-200 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ $tv("Todo el Historial") }}
          </button>
          <button
            @click="load"
            :disabled="loading"
            class="px-3 py-2 bg-surface-raised hover:bg-surface-muted text-primary rounded-xl text-xs font-bold border border-line transition-colors cursor-pointer disabled:opacity-50 flex items-center gap-1.5"
          >
            <RefreshCw :size="14" :class="{ 'animate-spin': loading }" />
            {{ $tv("Actualizar") }}
          </button>
        </div>
      </div>

      <!-- 列表 -->
      <div
        class="flex-1 overflow-y-auto p-5 bg-surface/20 space-y-3 custom-scrollbar"
      >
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
          v-else-if="filteredQuotations.length === 0"
          class="h-48 flex flex-col items-center justify-center gap-2 text-muted"
        >
          <FileText :size="26" class="opacity-40" />
          <span class="text-sm font-bold">
            {{
              searchQuery || startDate || endDate
                ? "No se encontraron cotizaciones"
                : "Sin cotizaciones"
            }}
          </span>
          <span class="text-[11px] text-muted">
            {{ $tv("Las cotizaciones generadas en Caja aparecerán aquí") }}
          </span>
        </div>

        <template v-else>
          <div
            v-for="q in filteredQuotations"
            :key="q.id || q.quotation_no"
            class="p-4 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-2xs bg-surface/90 border-line/80 hover:bg-surface"
            data-testid="pos-quotation-row"
          >
          <!-- 左侧：单号 / 客户 / 日期 / 操作员 -->
          <div class="flex-1 min-w-0 flex flex-col gap-1.5">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="font-mono font-bold text-sm text-accent">
                {{ q.quotation_no }}
              </span>
              <span class="text-sm font-bold text-primary truncate">
                {{ q.client_name || $tv("Cliente General") }}
              </span>
              <span
                v-if="isConverted(q)"
                class="px-2 py-0.5 bg-emerald-100/60 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400 text-[10px] font-black rounded border border-emerald-200/60"
              >
                {{ $tv("Convertida") }}
              </span>
              <span
                v-else
                class="px-2 py-0.5 bg-amber-100/60 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400 text-[10px] font-black rounded border border-amber-200/60"
              >
                {{ $tv("Pendiente") }}
              </span>
            </div>

            <div class="text-[11px] text-muted font-mono flex items-center gap-2">
              <span>{{ formatDate(q.created_at || q.timestamp) }}</span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>
                {{ $tv("Operador") }}:
                <span class="font-bold text-secondary">{{ q.operator || "Admin" }}</span>
              </span>
            </div>
          </div>

          <!-- 右侧：金额 / 状态 / 操作 -->
          <div
            class="flex flex-row md:flex-col items-center md:items-end justify-between md:justify-center gap-3 shrink-0 md:w-[280px]"
          >
            <div class="flex flex-col items-start md:items-end">
              <div class="text-base font-black font-mono text-emerald-600">
                $ {{ Number(q.total_usd || 0).toFixed(2) }}
              </div>
              <div class="text-[10px] text-muted font-mono font-bold">
                Bs. {{ Number(q.total_bs || 0).toFixed(2) }}
              </div>
            </div>

            <div class="flex items-center gap-2">
              <button
                @click.stop="$emit('print', q)"
                class="p-2 bg-surface-raised hover:bg-surface-muted text-primary rounded-lg transition-colors border border-line shadow-sm"
                :title="$tv('Ver A4')"
                :disabled="loading"
                data-testid="pos-quotation-preview-btn"
              >
                <FileText :size="16" />
              </button>
              <button
                @click.stop="$emit('print', q)"
                class="p-2 bg-surface-raised hover:bg-surface-muted text-primary rounded-lg transition-colors border border-line shadow-sm"
                :title="$tv('Imprimir A4')"
                :disabled="loading"
                data-testid="pos-quotation-print-btn"
              >
                <Printer :size="16" />
              </button>
            </div>
          </div>
          </div>
        </template>
      </div>

      <!-- 底部 -->
      <div
        class="p-5 border-t border-line/60 bg-surface/80 flex items-center justify-between shrink-0"
      >
        <span class="text-xs text-muted font-bold">
          {{ $tv("Encontrados") }}
          <strong class="text-primary">{{ filteredQuotations.length }}</strong>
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
import { ref, computed, watch } from "vue";
import {
  FileText,
  Printer,
  RefreshCw,
  Search,
} from "lucide-vue-next";
import { apiFetch, readApiError } from "../../utils/api";
import { localize } from "../../composables/useI18n";
import { localeDateTime } from "../../utils/date";
import BaseDateRange from "../ui/BaseDateRange.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
});

const emit = defineEmits(["close", "print"]);

const quotations = ref([]);
const loading = ref(false);
const error = ref("");
const searchQuery = ref("");

const _VE_DATE = { timeZone: "America/Caracas" };
const _todayVE = () => new Date().toLocaleDateString("en-CA", _VE_DATE);
const startDate = ref(_todayVE());
const endDate = ref(_todayVE());

const setDateToday = () => {
  const today = _todayVE();
  startDate.value = today;
  endDate.value = today;
};

const setDateAll = () => {
  startDate.value = "";
  endDate.value = "";
};

const dateOf = (q) => {
  const raw = q?.created_at || q?.timestamp;
  return raw ? String(raw).slice(0, 10) : "";
};

const isConverted = (q) =>
  Boolean(q?.converted_order_id) || q?.status === "CONVERTED";

const formatDate = (value) => {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return String(value).replace("T", " ").slice(0, 16);
  }
  return localeDateTime(date);
};

const filteredQuotations = computed(() => {
  let result = quotations.value || [];

  const q = searchQuery.value.trim().toLowerCase();
  if (q) {
    result = result.filter(
      (item) =>
        String(item.quotation_no || "").toLowerCase().includes(q) ||
        String(item.client_name || "").toLowerCase().includes(q),
    );
  }

  if (startDate.value) {
    result = result.filter((item) => dateOf(item) >= startDate.value);
  }
  if (endDate.value) {
    result = result.filter((item) => dateOf(item) <= endDate.value);
  }

  return result;
});

const requestClose = () => {
  // 加载中禁止点遮罩关闭，避免请求回来时弹窗已消失
  if (loading.value) return;
  emit("close");
};

const load = async () => {
  loading.value = true;
  error.value = "";
  try {
    // 必须使用统一 apiFetch（自动带 Bearer Token）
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
