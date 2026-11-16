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
            <option value="products">Productos</option>
            <option value="stocktake">{{ $tv('Ajustes de Cantidad') }}</option>
            <option value="prices">{{ $tv('Ajustes de Precios') }}</option>
            <option value="categories">{{ $tv('Departamentos') }}</option>
            <option value="units">{{ $tv('Unidades') }}</option>
            <option value="pos">POS / Ventas</option>
            <option value="other">{{ $tv('Otros') }}</option>
          </select>
          <button
            type="button"
            :disabled="loading"
            @click="fetchHistory"
            class="h-9 px-4 text-xs font-bold text-accent bg-accent/10 rounded-lg hover:bg-accent/20 disabled:opacity-50 transition-colors"
          >
            {{ loading ? $tv('Actualizando...') : $tv('Actualizar') }}
          </button>
        </div>
      </div>

      <p v-if="errorMessage" role="alert" class="rounded-lg bg-rose-50 px-4 py-3 text-sm text-rose-700">
        {{ errorMessage }}
      </p>

      <div class="overflow-x-auto">
        <table class="w-full min-w-[850px] text-left border-collapse text-sm">
          <thead>
            <tr class="bg-surface-raised text-xs text-muted uppercase">
              <th class="py-3 px-4 font-semibold">{{ $tv('Fecha') }}</th>
              <th class="py-3 px-4 font-semibold">{{ $tv('Operador') }}</th>
              <th class="py-3 px-4 font-semibold">{{ $tv('Módulo') }}</th>
              <th class="py-3 px-4 font-semibold">{{ $tv('Acción') }}</th>
              <th class="py-3 px-4 text-right font-semibold">{{ $tv('Detalles') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="log in paginatedLogs"
              :key="log.id"
              class="hover:bg-surface-raised/50 transition-colors"
            >
              <td class="py-3 px-4 font-mono text-xs text-secondary whitespace-nowrap">
                {{ formatDate(log.created_at) }}
              </td>
              <td class="py-3 px-4 font-bold text-primary">
                {{ log.username || "—" }}
              </td>
              <td class="py-3 px-4 text-secondary">
                <span :class="getModuleBadge(log.action)">
                  {{ getModule(log.action) }}
                </span>
              </td>
              <td class="py-3 px-4 text-primary font-bold">
                {{ log.action }}
              </td>
              <td class="py-3 px-4 text-right">
                <button
                  v-if="log.details"
                  type="button"
                  @click="openDetails(log)"
                  class="text-[11px] bg-surface-muted text-secondary font-bold px-3 py-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors"
                >{{ $tv('Ver detalles') }}</button>
                <span v-else class="text-muted">—</span>
              </td>
            </tr>
            <tr v-if="paginatedLogs.length === 0 && !loading">
              <td colspan="5" class="py-10 text-center text-muted">{{ $tv('No hay historial registrado') }}</td>
            </tr>
            <tr v-if="loading && paginatedLogs.length === 0">
              <td colspan="5" class="py-10 text-center text-muted">
                Cargando historial...
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 简化的分页器 (避免依赖 BasePagination 传参错误) -->
      <div v-if="totalPages > 1" class="flex items-center justify-between pt-4">
        <span class="text-sm text-muted">
          {{ localizeTemplate('Mostrando {start} a {end} de {total} registros', { start: (currentPage - 1) * pageSize + 1, end: Math.min(currentPage * pageSize, filteredLogs.length), total: filteredLogs.length }) }}<span class="hidden">
          {{ Math.min(currentPage * pageSize, filteredLogs.length) }} 
          </span>
        </span>
        <div class="flex gap-2">
          <button 
            :disabled="currentPage === 1" 
            @click="currentPage--"
            class="px-3 py-1 border border-line rounded-md text-sm disabled:opacity-50"
          > {{ $tv('Anterior') }} </button>
          <button 
            :disabled="currentPage === totalPages" 
            @click="currentPage++"
            class="px-3 py-1 border border-line rounded-md text-sm disabled:opacity-50"
          > {{ $tv('Siguiente') }} </button>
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
          <p><span class="text-muted">Operador:</span> <strong class="text-primary">{{ selectedLog.username || "—" }}</strong></p>
          <p><span class="text-muted">Fecha:</span> <strong class="text-primary">{{ formatDate(selectedLog.created_at) }}</strong></p>
          <p><span class="text-muted">Módulo:</span> <strong class="text-primary">{{ getModule(selectedLog.action) }}</strong></p>
          <p><span class="text-muted">Acción:</span> <strong class="text-primary">{{ selectedLog.action }}</strong></p>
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
import { apiFetch, readApiError } from "../utils/api";

const logs = ref([]);
const loading = ref(false);
const errorMessage = ref("");
const selectedType = ref("all");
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
  if (mod === "Ajustes de Cantidad") return "px-2 py-1 rounded text-emerald-600 bg-emerald-50 dark:bg-emerald-500/10";
  if (mod === "Ajustes de Precios") return "px-2 py-1 rounded text-amber-600 bg-amber-50 dark:bg-amber-500/10";
  if (mod === "Productos") return "px-2 py-1 rounded text-blue-600 bg-blue-50 dark:bg-blue-500/10";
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

const paginatedLogs = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredLogs.value.slice(start, start + pageSize);
});

const fetchHistory = async () => {
  loading.value = true;
  errorMessage.value = "";
  try {
    // 拉取最近 500 条记录
    const response = await apiFetch("/api/audit-logs?skip=0&limit=500");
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

watch(selectedType, () => {
  currentPage.value = 1;
});

onMounted(fetchHistory);
</script>
