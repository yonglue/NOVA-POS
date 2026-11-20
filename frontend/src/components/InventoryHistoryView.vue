<template>
  <div class="space-y-4 pb-24">
    <section class="bg-surface p-6 rounded-xl border border-line shadow-xs space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        
        <div class="flex flex-wrap items-center gap-2">
          <select
            v-model="selectedType"
            class="h-9 min-w-44 rounded-lg border border-line bg-surface px-3 text-xs text-primary outline-none focus:border-accent"
          >
            <option value="all">{{ $tv('Todos los tipos') }}</option>
            <option value="products">{{ $tv("Productos") }}</option>
            <option value="stocktake">{{ $tv('Ajustes de Cantidad') }}</option>
            <option value="prices">{{ $tv('Ajustes de Precios') }}</option>
            <option value="categories">{{ $tv('Departamentos') }}</option>
            <option value="units">{{ $tv('Unidades') }}</option>
            <option value="pos">POS / Ventas</option>
            <option value="other">{{ $tv('Otros') }}</option>
          </select>
          <BaseDateRange
            v-model:start-date="historyStart"
            v-model:end-date="historyEnd"
            test-id="inventory-history-date"
            @change="onDateChange"
          />
          <AppButton
            type="button"
            variant="secondary"
            size="sm"
            :icon="RefreshCw"
            :loading="loading"
            @click="fetchHistory"
          >
            {{ loading ? $tv('Actualizando...') : $tv('Actualizar') }}
          </AppButton>
        </div>
      </div>

      <p v-if="errorMessage" role="alert" class="rounded-lg bg-danger/15 px-4 py-3 text-sm text-danger">
        {{ errorMessage }}
      </p>

      <BaseTable
        :columns="historyColumns"
        :data="paginatedLogs"
        embedded
        min-width="min-w-[850px]"
        :empty-text="loading ? 'Cargando historial...' : $tv('No hay historial registrado')"
        :empty-icon="History"
      >
        <template #cell-created_at="{ row: log }">
          <span class="font-mono text-xs text-secondary whitespace-nowrap">
            {{ formatDate(log.created_at) }}
          </span>
        </template>

        <template #cell-username="{ row: log }">
          <span class="font-bold text-primary">{{ log.username || "—" }}</span>
        </template>

        <template #cell-module="{ row: log }">
          <span :class="getModuleBadge(log.action)">{{ getModule(log.action) }}</span>
        </template>

        <template #cell-action="{ row: log }">
          <span class="font-bold text-primary">{{ log.action }}</span>
        </template>

        <template #cell-details="{ row: log }">
          <AppButton
            v-if="log.details"
            size="xs"
            variant="ghost"
            @click.stop="openDetails(log)"
          >{{ $tv('Ver detalles') }}</AppButton>
          <span v-else class="text-muted">—</span>
        </template>
      </BaseTable>

      <!-- 简化的分页器 (避免依赖 BasePagination 传参错误) -->
      <div v-if="totalPages > 1" class="flex items-center justify-between pt-4">
        <span class="text-sm text-muted">
          {{ localizeTemplate('Mostrando {start} a {end} de {total} registros', { start: (currentPage - 1) * pageSize + 1, end: Math.min(currentPage * pageSize, filteredLogs.length), total: filteredLogs.length }) }}<span class="hidden">
          {{ Math.min(currentPage * pageSize, filteredLogs.length) }} 
          </span>
        </span>
        <div class="flex gap-2">
          <AppButton variant="secondary" size="xs" :disabled="currentPage === 1" @click="currentPage--">{{ $tv('Anterior') }}</AppButton>
          <AppButton variant="secondary" size="xs" :disabled="currentPage === totalPages" @click="currentPage++">{{ $tv('Siguiente') }}</AppButton>
        </div>
      </div>
    </section>

    <BaseModal
      :visible="detailsVisible"
      :title="$tv('Detalles de la operación')"
      size="lg"
      @close="detailsVisible = false"
    >
      <div v-if="selectedLog" class="space-y-4 p-6">
        <div class="grid gap-3 text-sm sm:grid-cols-2">
          <p><span class="text-muted">{{ $tv("Operador") }}:</span> <strong class="text-primary">{{ selectedLog.username || "—" }}</strong></p>
          <p><span class="text-muted">{{ $tv("Fecha") }}:</span> <strong class="text-primary">{{ formatDate(selectedLog.created_at) }}</strong></p>
          <p><span class="text-muted">{{ $tv("Módulo") }}:</span> <strong class="text-primary">{{ $tv(getModule(selectedLog.action)) }}</strong></p>
          <p><span class="text-muted">{{ $tv("Acción") }}:</span> <strong class="text-primary">{{ selectedLog.action }}</strong></p>
        </div>
        <pre class="max-h-[55vh] overflow-auto rounded-lg bg-surface-raised p-4 text-xs text-secondary whitespace-pre-wrap break-words">{{ selectedLog.details }}</pre>
      </div>
    </BaseModal>
  </div>
</template>

<script setup>
import { localizeTemplate } from "../composables/useI18n";

import { computed, onMounted, ref, watch } from "vue";
import BaseModal from "./ui/BaseModal.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import AppButton from "./ui/AppButton.vue";
import { History, RefreshCw } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";

const logs = ref([]);
const loading = ref(false);
const errorMessage = ref("");
const selectedType = ref("all");
const historyStart = ref("");
const historyEnd = ref("");
const currentPage = ref(1);
const pageSize = 15;
const detailsVisible = ref(false);
const selectedLog = ref(null);

// 精确映射模块
const getModule = (action) => {
  const code = String(action || "").toUpperCase();
  if (code.includes("STOCK")) return "Ajustes de Cantidad";
  if (code.includes("PRICE")) return "Ajustes de Precios";
  if (code.includes("PART")) return "Productos";
  if (code.includes("CATEGOR")) return "Departamentos";
  if (code.includes("UNIT") || code.includes("UNIDAD")) return "Unidades";
  if (code.includes("POS") || code.includes("ORDER")) return "POS / Ventas";
  return "Otros";
};

// 映射筛选类型
const getType = (action) => {
  const code = String(action || "").toUpperCase();
  if (code.includes("STOCK")) return "stocktake";
  if (code.includes("PRICE")) return "prices";
  if (code.includes("PART")) return "products";
  if (code.includes("CATEGOR")) return "categories";
  if (code.includes("UNIT") || code.includes("UNIDAD")) return "units";
  if (code.includes("POS") || code.includes("ORDER")) return "pos";
  return "other";
};

// 给模块加点颜色
const getModuleBadge = (action) => {
  const mod = getModule(action);
  if (mod === "Ajustes de Cantidad") return "px-2 py-1 rounded text-success bg-success/15 ";
  if (mod === "Ajustes de Precios") return "px-2 py-1 rounded text-warning bg-warning/15 ";
  if (mod === "Productos") return "px-2 py-1 rounded text-accent bg-accent/15 ";
  return "px-2 py-1 rounded text-secondary bg-surface-raised";
};

// 安全的日期格式化，兼容 Safari
const formatDate = (dateStr) => {
  if (!dateStr) return "—";
  try {
    const safeStr = dateStr.replace(" ", "T");
    const d = new Date(safeStr);
    return isNaN(d.getTime()) ? dateStr : d.toLocaleString();
  } catch {
    return dateStr;
  }
};

const filteredLogs = computed(() => {
  let result = logs.value;
  if (selectedType.value !== "all") {
    result = result.filter((log) => getType(log.action) === selectedType.value);
  }
  // 按时间倒序
  return result.sort((a, b) => {
    const timeA = a.created_at ? new Date(a.created_at.replace(" ", "T")).getTime() : 0;
    const timeB = b.created_at ? new Date(b.created_at.replace(" ", "T")).getTime() : 0;
    return timeB - timeA;
  });
});

const totalPages = computed(() => Math.ceil(filteredLogs.value.length / pageSize) || 1);

const historyColumns = computed(() => [
  { key: "created_at", label: localizeTemplate("Fecha") },
  { key: "username", label: localizeTemplate("Operador") },
  { key: "module", label: localizeTemplate("Módulo") },
  { key: "action", label: localizeTemplate("Acción") },
  { key: "details", label: localizeTemplate("Detalles"), align: "right" },
]);

const paginatedLogs = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredLogs.value.slice(start, start + pageSize);
});

const fetchHistory = async () => {
  loading.value = true;
  errorMessage.value = "";
  try {
    const params = new URLSearchParams({ skip: "0", limit: "500" });
    if (historyStart.value) params.set("start_date", historyStart.value);
    if (historyEnd.value) params.set("end_date", historyEnd.value);
    const response = await apiFetch(`/api/audit-logs?${params.toString()}`);
    if (!response.ok) throw new Error(await readApiError(response));
    const result = await response.json();
    logs.value = Array.isArray(result) ? result : (result.data || []);
  } catch (error) {
    errorMessage.value = `No se pudo cargar el historial: ${error.message}`;
  } finally {
    loading.value = false;
  }
};

const openDetails = (log) => {
  selectedLog.value = log;
  detailsVisible.value = true;
};

const onDateChange = () => {
  currentPage.value = 1;
  fetchHistory();
};

watch(selectedType, () => {
  currentPage.value = 1;
});

onMounted(fetchHistory);
</script>
