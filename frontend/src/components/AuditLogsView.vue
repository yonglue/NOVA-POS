<!-- src/components/AuditLogsView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 第一层：页面大标题 -->

    <!-- 第二层：统一操作栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <BaseSearchInput
            v-model="filterUsername"
            :placeholder="$tv('Buscar usuario...')"
          />
        </div>
        <!-- 角色和动作筛选保留 -->
        <div class="w-44 shrink-0">
          <BaseSelect
            v-model="filterRole"
            :options="[
              { label: tExt.allRoles, value: '' },
              { label: getRoleLabel('super_admin'), value: 'super_admin' },
              { label: getRoleLabel('admin'), value: 'admin' },
              { label: getRoleLabel('manager'), value: 'manager' },
              { label: getRoleLabel('accountant'), value: 'accountant' },
              { label: getRoleLabel('staff'), value: 'staff' },
              { label: getRoleLabel('cashier'), value: 'cashier' },
              { label: getRoleLabel('warehouse'), value: 'warehouse' },
            ]"
          />
        </div>
        <BaseDateRange
          v-model:start-date="filterStart"
          v-model:end-date="filterEnd"
          :show-presets="true"
          test-id="audit-date-range"
        />
        <div class="w-44 shrink-0">
          <BaseSelect
            v-model="filterAction"
            :options="[
              { label: tExt.allActions, value: '' },
              ...actionOptions.map((act) => ({
                label: getActionLabel(act),
                value: act,
              })),
            ]"
          />
        </div>
      </div>

      <div class="flex items-center gap-3 shrink-0">
        <AppButton variant="ghost" size="md" :icon="XCircle" @click="resetFilters">
          {{ tExt.resetBtn }}
        </AppButton>
        <AppButton variant="secondary" size="md" :icon="Download" :loading="exporting" @click="exportAuditLogsCsv">
          {{ tExt.exportBtn }}
        </AppButton>
      </div>
    </div>

    <!-- 日志表格 -->
    <div
      class="bg-surface rounded-xl shadow-xs border border-line/80 overflow-hidden"
    >
      <div
        class="px-6 py-3 bg-surface-raised/50 border-b border-line flex items-center justify-between text-xs text-muted"
      >
        <span
          >{{ tExt.showing }}
          <strong class="text-primary">{{ rangeStart }}–{{ rangeEnd }}</strong> /
          {{ tExt.total }} {{ totalCount }} {{ tExt.records }}</span
        >
      </div>
      <div class="overflow-x-auto">
        <BaseTable
          :columns="logColumns"
          :data="paginatedLogs"
          :emptyText="tExt.emptyData"
          minWidth="min-w-[1120px]"
        >
          <template #cell-id="{ row: log }">
            <span class="font-mono text-muted">#{{ log.id }}</span>
          </template>
          <template #cell-username="{ row: log }">
            <div class="font-bold text-primary flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-accent"></span>
              {{ log.username }}
            </div>
          </template>
          <template #cell-role="{ row: log }">
            <span class="whitespace-nowrap px-2 py-0.5 rounded-sm font-bold text-[11px] border tracking-wide uppercase" :class="getRoleColorClass(log.role)">
              {{ getRoleLabel(log.role) }}
            </span>
          </template>
          <template #cell-action="{ row: log }">
            <span class="whitespace-nowrap font-mono font-semibold text-primary px-2 py-0.5 rounded-sm text-[11px] border" :class="getActionColorClass(log.action)">
              {{ getActionLabel(log.action) }}
            </span>
          </template>
          <template #cell-details="{ row: log }">
            <!-- 有前后值的行可点开详情：审计的价值在于「改成了什么」，不是一句摘要 -->
            <button
              type="button"
              class="inline-flex max-w-[420px] items-center gap-1.5 text-left align-middle text-secondary transition-colors hover:text-accent"
              :title="formatAuditDetails(log.details)"
              :data-testid="`audit-open-${log.id}`"
              @click="openLogDetail(log)"
            >
              <span class="truncate">{{ formatAuditDetails(log.details) }}</span>
              <ChevronRight v-if="hasSnapshot(log)" :size="13" class="shrink-0 text-accent" />
            </button>
          </template>
          <template #cell-created_at="{ row: log }">
            <span class="block font-mono text-muted leading-tight">
              <span class="block">{{ stampText(log.created_at).date }}</span>
              <span class="block text-[10px] text-muted/70">{{ stampText(log.created_at).time }}</span>
            </span>
          </template>
        </BaseTable>
      </div>

      <!-- 分页 -->
      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="totalCount"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total} registros', {
              start: rangeStart,
              end: rangeEnd,
              total: totalCount,
            })
          "
          @change-page="changePage"
        />
      </div>
    </div>

    <!-- 提示弹窗 -->
    <BaseModal
      :visible="warningModalVisible"
      :title="tExt.tipTitle"
      size="sm"
      body-class="p-6 space-y-4 text-center"
      @update:visible="warningModalVisible = $event"
    >
      <div class="w-10 h-10 rounded-lg bg-warning/10 text-warning mx-auto flex items-center justify-center">
        <AlertTriangle :size="20" />
      </div>
      <p class="text-xs text-muted leading-relaxed">{{ warningMessage }}</p>
      <template #footer>
        <div class="flex justify-end">
          <AppButton variant="primary" size="md" @click="warningModalVisible = false">
            {{ t.common.confirm }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 审计详情：变更前 / 变更后 -->
    <BaseModal
      :visible="detailVisible"
      :title="tExt.detailTitle"
      size="2xl"
      body-class="p-0"
      panel-class="max-h-[92vh]"
      @close="detailVisible = false"
    >
      <div v-if="detailLog" class="space-y-4 p-5">
        <div class="grid grid-cols-2 gap-3 text-xs">
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colUser }}</div>
            <div class="mt-0.5 font-bold text-primary">{{ detailLog.username }}</div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colTime }}</div>
            <div class="mt-0.5 font-mono text-primary">{{ detailLog.created_at }}</div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colAction }}</div>
            <div class="mt-0.5 font-mono text-[11px] font-bold text-primary">
              {{ detailLog.action }} · {{ getActionLabel(detailLog.action) }}
            </div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colRole }}</div>
            <div class="mt-0.5 font-bold text-primary">{{ getRoleLabel(detailLog.role) }}</div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colIp }}</div>
            <div class="mt-0.5 font-mono text-primary">{{ detailLog.ip_address || "—" }}</div>
          </div>
        </div>

        <div class="rounded-lg border border-line/70 px-3 py-2 text-xs leading-relaxed text-secondary">
          {{ formatAuditDetails(detailLog.details) }}
        </div>

        <div v-if="detailRows.length" class="overflow-hidden rounded-lg border border-line/80">
          <BaseTable
            embedded
            fixed
            :columns="detailColumns"
            :data="detailRows"
            row-key="field"
            min-width="min-w-0"
            :sticky-first-column="false"
            :empty-text="tExt.noSnapshot"
          >
            <template #cell-field="{ row }">
              <span class="font-mono text-[11px] text-muted">{{ row.field }}</span>
            </template>
            <template #cell-before="{ row }">
              <span class="break-words text-secondary line-through decoration-danger/40">{{ row.before }}</span>
            </template>
            <template #cell-after="{ row }">
              <span class="break-words font-semibold text-primary">{{ row.after }}</span>
            </template>
          </BaseTable>
        </div>
        <div v-else class="rounded-lg border border-dashed border-line px-3 py-6 text-center text-xs text-muted">
          {{ tExt.noSnapshot }}
        </div>
      </div>
    </BaseModal>
  </div>
</template>

<script setup>
import {
  AlertTriangle,
  Download,
  XCircle,
  ChevronRight,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseModal from "./ui/BaseModal.vue";


import BaseSearchInput from "./ui/BaseSearchInput.vue";

import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";

import { ref, computed, onBeforeUnmount, watch } from "vue";
import { keepPreviousData, useQuery } from "@tanstack/vue-query";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { usePagedList } from "../composables/usePagedList";
import { useExports } from "../composables/useExports";
import { apiFetch } from "../utils/api";
import { ACTION_LABELS } from "./auditLogActionLabels";

const { t, currentLang } = useI18n();

const stampText = (raw) => {
  if (!raw) return { date: "—", time: "" };
  const d = new Date(String(raw).replace(" ", "T"));
  if (Number.isNaN(d.getTime())) return { date: String(raw), time: "" };
  const loc = currentLang.value === "zh" ? "zh-CN" : currentLang.value === "en" ? "en-US" : "es-VE";
  const datePart = d.toLocaleDateString(loc, { day: "2-digit", month: "2-digit", year: "numeric" });
  const timePart = d.toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit", hour12: false });
  return { date: datePart, time: timePart };
};
// 筛选条件状态
const filterUsername = ref("");
const debouncedUsername = ref("");
const filterRole = ref("");
const filterAction = ref("");
const filterStart = ref("");
const filterEnd = ref("");
// 导出状态
const exporting = ref(false);

// 现代提示弹窗状态
const warningModalVisible = ref(false);
const warningMessage = ref("");


const tExt = computed(() => {
  return localize({
    title: "Registros de Auditoría",
    subtitle: "Registre operaciones sensibles, garantice seguridad",
    exportBtn: "Exportar CSV",
    filterUser: "Usuario",
    phUser: "Buscar usuario...",
    filterRole: "Rol",
    allRoles: "Todos los Roles",
    filterAction: "Tipo de Acción",
    allActions: "Todas las Acciones",
    resetBtn: "Limpiar",
    showing: "Mostrando:",
    total: "Total",
    records: "registros",
    colId: "ID",
    colUser: "Usuario",
    colRole: "Rol",
    colAction: "Acción",
    colDetails: "Detalles",
    colIp: "IP",
    colTime: "Fecha",
    emptyData: "No hay registros de auditoría",
    tipTitle: "Aviso",
    unknownAction: "Acción Desconocida",
    pageSuffix: "página",
    emptyExport: "No hay datos para exportar",
    detailTitle: "Detalle de auditoría",
    beforeHeader: "Antes",
    afterHeader: "Después",
    fieldHeader: "Campo",
    noSnapshot: "Esta acción no registra cambios de campos (solo evento).",
  });
});

const actionOptions = Object.keys(ACTION_LABELS);

// 将动作代码翻译成业务术语
const getActionLabel = (code) => {
  if (!code) return "-";
  const item = ACTION_LABELS[code];
  if (item) return item[currentLang.value] || item.es;
  return code;
};

const getRoleLabel = (role) => {
  const labels = {
    super_admin: localize("Superadministrador"),
    admin: localize("Administrador"),
    manager: localize("Manager"),
    cashier: localize("Cashier"),
    warehouse: localize("Warehouse"),
    accountant: localize("Contador"),
    staff: localize("Staff"),
    system: localize("Sistema"),
    unknown: localize("Desconocido"),
  };
  return labels[role] || role || "-";
};

// ── 变更前后 ───────────────────────────────────────────────
const detailVisible = ref(false);
const detailLog = ref(null);

function parseSnapshot(raw) {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

function hasSnapshot(log) {
  return Boolean(parseSnapshot(log?.before_json) || parseSnapshot(log?.after_json));
}

function prettifyValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.length ? value.join(", ") : "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

const detailColumns = computed(() => [
  {
    key: "field",
    label: tExt.value.fieldHeader,
    headerClass: "w-1/4 px-3",
    cellClass: "px-3 align-top",
  },
  {
    key: "before",
    label: tExt.value.beforeHeader,
    headerClass: "w-[37.5%] px-3",
    cellClass: "px-3 align-top",
  },
  {
    key: "after",
    label: tExt.value.afterHeader,
    headerClass: "w-[37.5%] px-3",
    cellClass: "px-3 align-top",
  },
]);

const detailRows = computed(() => {
  const before = parseSnapshot(detailLog.value?.before_json) || {};
  const after = parseSnapshot(detailLog.value?.after_json) || {};
  const fields = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  return fields.map((field) => ({
    field,
    before: prettifyValue(before[field]),
    after: prettifyValue(after[field]),
  }));
});

function openLogDetail(log) {
  detailLog.value = log;
  detailVisible.value = true;
}

const formatAuditDetails = (details) => {
  if (!details) return "";
  return String(details).replace(
    "Exportó informe de ganancias",
    localize("Exportó informe de ganancias")
  );
};

// 动作标签配色
const getActionColorClass = (code) => {
  if (
    [
      "CREATE_QUOTATION",
      "RECEIVE_PURCHASE_ORDER",
      "CREATE_PURCHASE_ORDER",
      "CREATE_CLIENT",
      "CREATE_PART",
    ].includes(code)
  ) {
    return "bg-success/10 text-success  border-transparent";
  }
  if (
    [
      "DELETE_PART",
      "DELETE_CLIENT",
      "DELETE_STAFF",
      "DELETE_QUOTATION",
    ].includes(code)
  ) {
    return "bg-danger/10 text-danger  border-transparent";
  }
  if (code === "LOW_MARGIN_PRICE") {
    return "bg-warning/10 text-warning border-transparent";
  }
  if (code === "INITIAL_STOCK_CORRECTED") {
    return "bg-accent/10 text-accent border-transparent";
  }
  if (
    [
      "UPDATE_STOCK",
      "CLIENT_REPAYMENT",
      "UPDATE_CLIENT",
      "UPDATE_QUOTATION",
    ].includes(code)
  ) {
    return "bg-accent/10 text-accent  border-transparent";
  }
  return "bg-surface-muted text-secondary border-transparent";
};

// 角色标签配色
const getRoleColorClass = (role) => {
  if (role === "super_admin")
    return "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-transparent";
  if (role === "admin")
    return "bg-accent/10 text-accent  border-transparent";
  if (role === "cashier")
    return "bg-warning/10 text-warning  border-transparent";
  return "bg-surface-muted text-secondary border-transparent";
};

const showWarning = (msg) => {
  warningMessage.value = msg;
  warningModalVisible.value = true;
};

const logColumns = computed(() => [
  { key: 'id', label: tExt.value.colId, headerClass: 'px-3 w-16', cellClass: 'px-3' },
  { key: 'username', label: tExt.value.colUser, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'role', label: tExt.value.colRole, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'action', label: tExt.value.colAction, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'details', label: tExt.value.colDetails, headerClass: 'px-3', cellClass: 'px-3 max-w-[260px]' },
  { key: 'created_at', label: tExt.value.colTime, headerClass: 'px-3 text-right whitespace-nowrap', cellClass: 'px-3 min-w-[104px] text-right whitespace-nowrap', align: 'right' },
])

// 服务端分页：每页 10 条，筛选条件全部交给后端，总页数按 total 计算。
const logsList = ref([]);
const totalCount = ref(0);
const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedLogs,
  rangeStart,
  rangeEnd,
  goToPage,
} = usePagedList(logsList, { pageSize: 10, total: totalCount });

const { exportAuditLogs } = useExports();

let filterTimer = null;

const logsQuery = useQuery({
  queryKey: computed(() => [
    "desktop",
    "audit-logs",
    currentPage.value,
    pageSize,
    debouncedUsername.value.trim(),
    filterRole.value,
    filterAction.value,
    filterStart.value,
    filterEnd.value,
  ]),
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const params = new URLSearchParams({
      skip: String((currentPage.value - 1) * pageSize),
      limit: String(pageSize),
    });
    const q = debouncedUsername.value.trim();
    if (q) params.set("q", q);
    if (filterRole.value) params.set("role", filterRole.value);
    if (filterAction.value) params.set("action", filterAction.value);
    if (filterStart.value) params.set("start_date", filterStart.value);
    if (filterEnd.value) params.set("end_date", filterEnd.value);
    const res = await apiFetch(`/api/audit-logs?${params.toString()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const resData = await res.json();
    if (Array.isArray(resData)) {
      return { items: resData, total: resData.length };
    }
    if (resData && Array.isArray(resData.data)) {
      return {
        items: resData.data,
        total: Number(resData.total ?? resData.data.length) || 0,
      };
    }
    return { items: [], total: 0 };
  },
});

watch(
  () => logsQuery.data.value,
  (data) => {
    if (!data) return;
    logsList.value = data.items;
    totalCount.value = data.total;
    const maxPage = Math.max(1, Math.ceil(data.total / pageSize));
    if (currentPage.value > maxPage) {
      currentPage.value = maxPage;
    }
  },
  { immediate: true },
);

watch(
  () => logsQuery.error.value,
  (err) => {
    if (err) console.error("获取审计日志失败:", err);
  },
);

const changePage = (page) => {
  goToPage(page);
};

// 导出走后端 /api/export/audit-logs：由后端写 EXPORT_AUDIT_LOGS 留痕、做 CSV
// 公式注入防护，并导出当前筛选条件下的全部记录（不受列表每页 500 条限制）。
const exportAuditLogsCsv = async () => {
  if (totalCount.value === 0) {
    showWarning(t.value.messages?.exportEmptyError || tExt.value.emptyExport);
    return;
  }
  if (exporting.value) return;
  exporting.value = true;
  try {
    const ok = await exportAuditLogs({
      format: "csv",
      lang: currentLang.value,
      q: filterUsername.value.trim(),
      role: filterRole.value,
      action: filterAction.value,
      startDate: filterStart.value,
      endDate: filterEnd.value,
    });
    if (ok) await logsQuery.refetch();
  } finally {
    exporting.value = false;
  }
};

// 用户名搜索防抖 300ms；角色、动作、日期改完即回到第一页并触发查询。
watch(filterUsername, (val) => {
  if (filterTimer) clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    filterTimer = null;
    currentPage.value = 1;
    debouncedUsername.value = val;
  }, 300);
});
watch([filterRole, filterAction, filterStart, filterEnd], () => {
  currentPage.value = 1;
});

const resetFilters = () => {
  if (filterTimer) {
    clearTimeout(filterTimer);
    filterTimer = null;
  }
  filterUsername.value = "";
  debouncedUsername.value = "";
  filterRole.value = "";
  filterAction.value = "";
  filterStart.value = "";
  filterEnd.value = "";
  currentPage.value = 1;
};

onBeforeUnmount(() => {
  if (filterTimer) clearTimeout(filterTimer);
});
</script>
