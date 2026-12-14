<!-- src/components/pos/QuotationHistoryModal.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Presupuestos')"
    size="xl"
    panel-class="!h-[589px] !w-[94vw] !max-w-[1180px] !max-h-[88vh]"
    body-class="p-0 overflow-hidden"
    data-testid="pos-quotation-history-modal"
    @update:visible="!loading && $emit('update:visible', $event)"
    @close="requestClose"
  >
    <div class="flex h-full min-h-0 flex-col">
      <!-- 工具栏：搜索 + 日期 -->
      <div
        class="p-4 border-b border-line/60 bg-surface/40 shrink-0 flex flex-wrap gap-4 items-center"
      >
        <div class="relative flex-1 min-w-[200px]">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            ref="searchInputRef"
            v-model="searchQuery"
            type="text"
            :placeholder="$tv('Buscar N° o cliente…')"
            class="h-10 w-full rounded-xl border border-line bg-surface pl-10 pr-4 text-xs font-bold text-primary outline-none transition-colors focus:border-accent"
          />
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <BaseDateRange
            v-model:start-date="startDate"
            v-model:end-date="endDate"
            size="md"
          />
        </div>
      </div>

      <!-- 列表 -->
      <div
        ref="listRef"
        class="flex-1 min-h-0 overflow-y-auto p-5 bg-surface/20 space-y-3 custom-scrollbar"
      >
        <div
          v-if="loading"
          class="h-48 flex flex-col items-center justify-center gap-3 text-muted"
        >
          <RefreshCw :size="20" class="animate-spin" />
          <span class="text-xs font-bold">{{ $tv("Cargando...") }}</span>
        </div>

        <div
          v-else-if="error"
          class="h-48 flex flex-col items-center justify-center gap-3 text-danger"
        >
          <span class="text-xs font-bold">{{ error }}</span>
          <AppButton variant="secondary" size="sm" :icon="RefreshCw" @click="load">{{ $tv("Reintentar") }}</AppButton>
        </div>

        <div
          v-else-if="filteredQuotations.length === 0"
          class="h-48 flex flex-col items-center justify-center gap-2 text-muted"
        >
          <FileText :size="28" class="opacity-40" />
          <span class="text-sm font-bold">
            {{
              searchQuery || startDate || endDate
                ? $tv("No hay cotizaciones con esos datos")
                : $tv("Aún no hay cotizaciones")
            }}
          </span>
          <span class="text-[11px] text-muted">
            {{ $tv("Las cotizaciones creadas en Mayor aparecerán aquí") }}
          </span>
        </div>

        <template v-else>
          <div
            v-for="(q, index) in filteredQuotations"
            :key="q.id || q.quotation_no"
            :data-active="activeIndex === index"
            :class="[
              'p-4 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-2xs bg-surface/90 border-line/80 hover:bg-surface',
              activeIndex === index ? 'border-accent bg-accent/5 ring-1 ring-accent/40' : '',
            ]"
            data-testid="pos-quotation-row"
          >
          <!-- 左侧：单号 / 客户 / 日期 / 操作员 -->
          <div class="flex-1 min-w-0 flex flex-col gap-1.5">
            <div class="flex items-center gap-2 flex-wrap">
              <span class="font-mono font-bold text-sm text-accent">
                {{ q.quotation_no }}
              </span>
              <span class="text-sm font-bold text-primary truncate">
                {{ ["Cliente general", "Consumidor final"].includes(q.client_name) ? $tv("Cliente general") : (q.client_name || $tv("Cliente general")) }}
              </span>
              <span
                v-if="isConverted(q)"
                class="px-2 py-0.5 bg-success/10 text-success   text-[10px] font-black rounded border border-success"
              >
                {{ $tv("Facturada") }}
              </span>
              <span
                v-else
                class="px-2 py-0.5 bg-warning/10 text-warning   text-[10px] font-black rounded border border-warning"
              >
                {{ $tv("Sin facturar") }}
              </span>
            </div>

            <div class="text-[11px] text-muted font-mono flex flex-wrap items-center gap-2">
              <span>{{ formatDate(q.created_at || q.timestamp) }}</span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>
                {{ $tv("Atendido por") }}:
                <span class="font-bold text-secondary">{{ q.operator || "Admin" }}</span>
              </span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>
                <span class="font-bold text-secondary">{{ itemCount(q) }}</span>
                {{ itemCount(q) === 1 ? $tv("artículo") : $tv("artículos") }}
              </span>
            </div>
          </div>

          <!-- 右侧：金额 / 状态 / 操作 -->
          <div
            class="flex flex-row md:flex-col items-center md:items-end justify-between md:justify-center gap-3 shrink-0 md:w-[280px]"
          >
            <div class="flex flex-col items-start md:items-end">
              <div class="text-base font-black font-mono text-success">
                {{ formatMoney(q.total_usd || 0) }}
              </div>
              <div class="text-[10px] text-muted font-mono font-bold">
                {{ formatBsAmount(q.total_bs || 0, { withSymbol: false }) }}
              </div>
            </div>

            <div class="flex items-center gap-2">
              <AppButton
                variant="ghost"
                size="sm"
                :icon="Eye"
                :tooltip="$tv('Ver A4')"
                :disabled="loading"
                data-testid="pos-quotation-preview-btn"
                @click.stop="$emit('preview', q)"
              >
                {{ $tv("Ver") }}
              </AppButton>
              <AppButton
                variant="secondary"
                size="sm"
                :icon="FileText"
                :tooltip="$tv('Imprimir A4')"
                :disabled="loading"
                data-testid="pos-quotation-print-btn"
                @click.stop="$emit('print', q)"
              >
                A4
              </AppButton>
            </div>
          </div>
          </div>
        </template>
      </div>
    </div>

      <template #footer>
        <div class="flex w-full items-center justify-between gap-6">
        <span class="text-xs text-muted font-bold">
          {{ $tv("Encontrados") }}
          <strong class="text-primary">{{ filteredQuotations.length }}</strong>
          <span class="hidden sm:inline-flex items-center gap-1 rounded-md border border-line bg-surface-raised px-2 py-0.5 text-[10px] font-semibold text-muted">
            {{ $tv("↑↓ elegir · Enter imprimir · F2 buscar") }}
          </span>
          {{ filteredQuotations.length === 1 ? $tv("cotización") : $tv("cotizaciones") }}
        </span>
        <AppButton variant="secondary" size="md" :disabled="loading" @click="requestClose">{{ $tv("Cerrar") }}</AppButton>
        </div>
      </template>
    </BaseModal>
</template>

<script setup>
import { ref, computed, watch } from "vue";
import {
  Eye,
  FileText,
  RefreshCw,
  Search,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { localize } from "../../composables/useI18n";
import { localeDateTime } from "../../utils/date";
import { formatMoney, formatBsAmount } from "../../utils/money";
import BaseDateRange from "../ui/BaseDateRange.vue";
import { useListKeyboardNav } from "../../composables/useListKeyboardNav";

const props = defineProps({
  visible: { type: Boolean, default: false },
});

const emit = defineEmits(["close", "print", "preview"]);

const quotations = ref([]);
const loading = ref(false);
const error = ref("");
const searchQuery = ref("");
const searchInputRef = ref(null);

const _VE_DATE = { timeZone: "America/Caracas" };
const _todayVE = () => new Date().toLocaleDateString("en-CA", _VE_DATE);
const startDate = ref("");
const endDate = ref("");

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

const itemCount = (q) => {
  try {
    const items = JSON.parse(q?.items_json || "[]");
    return Array.isArray(items) ? items.length : 0;
  } catch {
    return 0;
  }
};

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

// 与 Pendientes 同口径：↑↓ 选行、Enter 打印当前报价、F2 回搜索框。
const { activeIndex, listRef } = useListKeyboardNav({
  isOpen: computed(() => props.visible),
  rows: filteredQuotations,
  onEnter: (row) => emit("print", row),
  searchRef: searchInputRef,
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
