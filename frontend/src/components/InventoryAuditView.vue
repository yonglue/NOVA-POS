<!-- src/components/InventoryAuditView.vue -->
<template>
  <div class="max-w-[96rem] mx-auto pb-12 mt-2">
    <!-- ==================== 第一层：页面大标题与 Tab 切换 ==================== -->
    <!-- 二级导航 Tabs -->
    <div
      class="inline-flex items-center gap-1 bg-surface-muted rounded-xl p-1 mt-2 mb-4"
    >
      <button
        @click="activeTab = 'audit'"
        :class="[
          'px-4 py-2 rounded-lg text-sm font-bold transition-all cursor-pointer',
          activeTab === 'audit'
            ? 'bg-surface  text-accent dark:text-accent shadow-sm'
            : 'text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Operación
      </button>
      <button
        @click="
          activeTab = 'history';
          fetchHistory();
        "
        :class="[
          'px-4 py-2 rounded-lg text-sm font-bold transition-all cursor-pointer',
          activeTab === 'history'
            ? 'bg-surface  text-accent dark:text-accent shadow-sm'
            : 'text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Historial
      </button>
    </div>

    <!-- ==================== 第二层：操作工具栏（根据 Tab 切换） ==================== -->
    <div
      class="bg-surface p-4 md:p-6 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-4"
    >
      <!-- 盘点操作 Tab 的工具栏 -->
      <template v-if="activeTab === 'audit'">
        <!-- 左侧：实时盈亏统计 -->
        <div
          class="flex items-center gap-4 bg-surface-raised px-4 py-2 rounded-xl border border-line"
        >
          <div class="text-center">
            <div
              class="text-[10px] text-muted dark:text-muted font-bold uppercase tracking-wider"
            >
              {{ "Sobrante (Ganancia)" }}
            </div>
            <div class="text-sm font-black text-emerald-600 dark:text-emerald-400 font-mono">
              + ${{ totalProfitAmount.toFixed(2) }}
            </div>
          </div>
          <div class="w-px h-6 bg-slate-300"></div>
          <div class="text-center">
            <div
              class="text-[10px] text-muted dark:text-muted font-bold uppercase tracking-wider"
            >
              {{ "Faltante (Pérdida)" }}
            </div>
            <div class="text-sm font-black text-rose-600 dark:text-rose-400 font-mono">
              - ${{ totalLossAmount.toFixed(2) }}
            </div>
          </div>
        </div>

        <!-- 右侧：搜索与操作按钮 -->
        <div class="flex items-center gap-3 flex-wrap">
          <div class="relative w-full sm:w-64">
            <Search
              class="absolute left-3.5 top-3 text-muted dark:text-muted"
              :size="16"
            />
            <input
              v-model="searchQuery"
              type="text"
              :placeholder="'Buscar OEM o nombre...'"
              class="w-full bg-surface-raised border border-line text-sm rounded-xl pl-10 pr-4 py-2.5 outline-none focus:border-accent"
            />
          </div>

          <button
            @click="exportAuditDiff"
            :disabled="hasNoChanges"
            class="bg-emerald-50 dark:bg-emerald-950/30 /30 hover:bg-emerald-100 disabled:bg-surface-muted dark:disabled:bg-slate-800 disabled:text-muted text-emerald-700 dark:text-emerald-400 border border-emerald-200 px-5 py-2.5 rounded-xl font-bold transition-all cursor-pointer flex items-center gap-2"
          >
            <span></span>{{ "Exportar diferencias" }}
          </button>

          <button
            @click="submitAudit"
            :disabled="hasNoChanges || isSubmitting"
            class="bg-accent hover:bg-accent-hover disabled:bg-slate-300 dark:disabled:bg-slate-700 text-white px-6 py-2.5 rounded-xl font-bold shadow-sm transition-all cursor-pointer flex items-center gap-2"
          >
            {{ isSubmitting ? tExt.submitting : tExt.submitBtn }}
          </button>
        </div>
      </template>

      <!-- 历史记录 Tab 的工具栏 -->
      <template v-if="activeTab === 'history'">
        <div>
          <h3 class="font-bold text-primary">{{ "Docs Historial" }}</h3>
          <p class="text-xs text-muted mt-1">
            {{ "Flujo automático de inventario" }}
          </p>
        </div>
        <button
          @click="fetchHistory"
          class="px-4 py-2 bg-surface-muted hover:bg-slate-200 hover:bg-surface-raised rounded-xl text-xs font-bold text-secondary transition-colors cursor-pointer flex items-center gap-1.5"
        >
          {{ "Actualizar" }}
        </button>
      </template>
    </div>

    <!-- ==================== 第三层：数据主体区 ==================== -->

    <!-- 盘点明细表 -->
    <div
      v-if="activeTab === 'audit'"
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <div class="overflow-x-auto">
        <table
          data-testid="audit-table"
          class="w-full text-left border-collapse min-w-[900px] audit-table"
        >
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
            >
              <th class="py-4 px-6">{{ "Info Producto" }}</th>
              <th class="py-4 px-6 text-center">{{ "Stock Sistema" }}</th>
              <th class="py-4 px-6 text-center">{{ "Cant. Real" }}</th>
              <th class="py-4 px-6 text-center">{{ "Diferencia" }}</th>
              <th class="py-4 px-6">{{ "Motivo (opcional)" }}</th>
            </tr>
          </thead>
          <tbody
            class="divide-y divide-slate-100 dark:divide-slate-700 text-sm"
          >
            <tr
              v-for="item in paginatedParts"
              :key="item.id"
              class="hover:bg-accent/10 dark:bg-accent/20 hover:bg-surface-raised/50 transition-colors"
            >
              <td class="py-4 px-6">
                <div class="font-bold text-primary">{{ item.name }}</div>
                <div
                  class="text-xs font-mono text-accent dark:text-accent dark:text-accent mt-1"
                >
                  {{ item.oem }}
                  <span class="text-muted dark:text-muted ml-1"
                    >| {{ item.brand }}</span
                  >
                </div>
                <div class="text-[10px] text-muted dark:text-muted mt-0.5">
                  {{ tExt.costPriceLabel }}: ${{
                    (item.cost_price || 0).toFixed(2)
                  }}
                </div>
              </td>
              <td class="py-4 px-6 text-center font-mono font-bold text-muted">
                {{ item.stock }}
              </td>
              <td class="py-4 px-6 text-center">
                <input
                  v-model.number="auditForm[item.id]"
                  type="number"
                  min="0"
                  :placeholder="'No auditado'"
                  class="w-24 text-center bg-surface border border-line-strong rounded-lg px-3 py-2 font-mono font-black text-primary outline-none focus:border-accent focus:ring-0 placeholder:text-slate-300 dark:placeholder:text-secondary"
                />
              </td>
              <td class="py-4 px-6 text-center font-mono font-black">
                <span
                  v-if="
                    auditForm[item.id] === null || auditForm[item.id] === ''
                  "
                  class="text-slate-300"
                  >-</span
                >
                <span
                  v-else-if="getDiff(item) === 0"
                  class="text-muted dark:text-muted"
                  >0</span
                >
                <span
                  v-else-if="getDiff(item) > 0"
                  class="text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/30 /30 px-2 py-0.5 rounded border border-emerald-100"
                  >+{{ getDiff(item) }}</span
                >
                <span
                  v-else
                  class="text-rose-600 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/30 /30 px-2 py-0.5 rounded border border-rose-100"
                  >{{ getDiff(item) }}</span
                >
              </td>
              <td class="py-4 px-6">
                <input
                  v-model="reasons[item.id]"
                  type="text"
                  :placeholder="'Ej: Dañado, perdido...'"
                  class="w-full bg-surface-raised border border-line rounded-lg px-3 py-2 text-xs outline-none focus:border-accent disabled:opacity-50 dark:disabled:bg-slate-800"
                  :disabled="
                    auditForm[item.id] === null ||
                    auditForm[item.id] === '' ||
                    getDiff(item) === 0
                  "
                />
              </td>
            </tr>
            <tr v-if="paginatedParts.length === 0">
              <td
                colspan="5"
                class="py-16 text-center text-muted dark:text-muted text-sm font-bold"
              >
                <ClipboardList
                  :size="40"
                  class="mx-auto text-slate-300 mb-3"
                  stroke-width="1.5"
                />{{ "Sin productos coincidentes" }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 新增：分页组件 -->
      <div
        v-if="totalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs"
      >
        <span class="text-muted font-medium">
          {{ tExt.showingPrefix }}
          <strong class="text-primary">{{
            (currentPage - 1) * pageSize + 1
          }}</strong>
          {{ tExt.toWord }}
          <strong class="text-primary">{{
            Math.min(currentPage * pageSize, filteredParts.length)
          }}</strong>
          {{ tExt.ofWord }}
          <strong class="text-primary">{{ filteredParts.length }}</strong>
          {{ tExt.productsWord }}</span
        >

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ "Ir a" }}</span>
            <input
              type="number"
              min="1"
              :max="totalPages"
              v-model.number="jumpPageInput"
              @keyup.enter="handleJumpPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ totalPages }} {{ tExt.pageSuffix }}</span
            >
            <button
              @click="handleJumpPage"
              class="bg-accent/10 dark:bg-accent/20 /30 hover:bg-blue-100 dark:hover:bg-blue-800 text-accent dark:text-accent dark:text-accent px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ "Ir" }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="currentPage--"
              :disabled="currentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ "Anterior" }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary">
              {{ currentPage }} / {{ totalPages }}
            </span>
            <button
              @click="currentPage++"
              :disabled="currentPage === totalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ "Siguiente" }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 历史盘点表 -->
    <div
      v-if="activeTab === 'history'"
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <div class="overflow-x-auto">
        <table
          data-testid="history-table"
          class="w-full text-left border-collapse min-w-[800px] audit-table"
        >
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
            >
              <th class="py-4 px-6">{{ "Fecha / Lote / Op." }}</th>
              <th class="py-4 px-6">{{ "Info Producto" }}</th>
              <th class="py-4 px-6 text-center">{{ "Tipo Cambio" }}</th>
              <th class="py-4 px-6 text-center">{{ "Cant. Cambio" }}</th>
              <th class="py-4 px-6 text-right">{{ "Monto al costo" }}</th>
            </tr>
          </thead>
          <tbody
            class="divide-y divide-slate-100 dark:divide-slate-700 text-sm"
          >
            <tr v-if="isFetchingHistory" class="text-center">
              <td colspan="5" class="py-10 text-muted text-xs">
                {{ "Cargando..." }}
              </td>
            </tr>
            <tr v-else-if="historyList.length === 0" class="text-center">
              <td colspan="5" class="py-16 text-muted text-xs font-bold">
                <ClipboardList
                  :size="40"
                  class="mx-auto text-slate-300 mb-3"
                  stroke-width="1.5"
                />{{ "Sin historial de inventario" }}
              </td>
            </tr>
            <tr
              v-for="tx in historyList"
              :key="tx.id"
              class="hover:bg-accent/10 dark:bg-accent/20 hover:bg-surface-raised/50 transition-colors"
            >
              <td class="py-4 px-6">
                <div class="font-mono text-xs text-secondary">
                  {{ tx.timestamp }}
                </div>
                <div
                  class="text-[10px] text-accent dark:text-accent dark:text-accent font-bold mt-1"
                >
                  {{ tExt.batchLabel }}:
                  {{ parseTxInfo(tx.customer_or_supplier).batch }}
                </div>
                <div class="text-[10px] text-muted mt-0.5">
                  {{ tExt.operatorLabel }}:
                  {{ parseTxInfo(tx.customer_or_supplier).operator }}
                </div>
              </td>
              <td class="py-4 px-6">
                <div class="font-bold text-primary">{{ tx.part_name }}</div>
                <div
                  class="text-xs font-mono text-muted dark:text-muted mt-0.5"
                >
                  {{ tx.part_oem }}
                </div>
              </td>
              <td class="py-4 px-6 text-center">
                <span
                  v-if="tx.type === 'IN'"
                  class="bg-emerald-50 dark:bg-emerald-950/30 /30 text-emerald-700 dark:text-emerald-400 border border-emerald-200 px-2.5 py-1 rounded-md text-xs font-bold"
                  >{{ "Sobrante (IN)" }}</span
                >
                <span
                  v-else
                  class="bg-rose-50 dark:bg-rose-950/30 /30 text-rose-700 border border-rose-200 px-2.5 py-1 rounded-md text-xs font-bold"
                  >{{ "Faltante (OUT)" }}</span
                >
              </td>
              <td
                class="py-4 px-6 text-center font-mono font-black"
                :class="
                  tx.type === 'IN' ? 'text-emerald-600 dark:text-emerald-400 ' : 'text-rose-600 dark:text-rose-400 '
                "
              >
                {{ tx.type === "IN" ? "+" : "-" }}{{ tx.quantity }}
              </td>
              <td class="py-4 px-6 text-right font-mono font-bold text-primary">
                $ {{ Number(tx.total_amount || 0).toFixed(2) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import PageHeader from "./ui/PageHeader.vue";
import {
  ClipboardList,
  Search,
  AlertTriangle,
  Download,
  XCircle,
  CheckCircle2,
  RefreshCw,
  ClipboardCheck,
} from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const { t } = useI18n();

// 本组件专属三语字典（inventory audit 专用）
const tExt = computed(() => {
  return {
    submitting: "Enviando...",
    submitBtn: "Enviar resultados",
    costPriceLabel: "Costo",
    showingPrefix: "Mostrando",
    toWord: "a",
    ofWord: "de",
    productsWord: "productos",
    pageSuffix: "página",
    batchLabel: "Lote",
    operatorLabel: "Operador",
    noDiffToSubmit: "No hay diferencias para enviar",
    submitFailed: "Error al enviar auditoría",
    noDiffToExport: "No hay diferencias para exportar",
    csvHeader:
      "OEM,Nombre,Compatibilidad,Stock_Sistema,Conteo_Real,Diferencia,Costo_USD,Monto_Dif_USD,Motivo",
    notFilled: "No especificado",
    fetchHistoryFailed: "Error al obtener historial",
    historyFallback: "Historial",
  };
});

const { showSuccessModal } = useNotifications();

const activeTab = ref("audit");
const parts = ref([]);
const searchQuery = ref("");
const isSubmitting = ref(false);

// 分页状态
const currentPage = ref(1);
const pageSize = 10;
const jumpPageInput = ref(1);

const auditForm = reactive({});
const reasons = reactive({});

const fetchParts = async () => {
  try {
    const res = await apiFetch("/api/parts");
    if (res.ok) {
      parts.value = await res.json();
      parts.value.forEach((p) => {
        auditForm[p.id] = null;
        reasons[p.id] = "";
      });
    }
  } catch (e) {
    console.error(e);
  }
};

const filteredParts = computed(() => {
  if (!searchQuery.value) return parts.value;
  const q = searchQuery.value.toLowerCase();
  return parts.value.filter(
    (p) => p.oem.toLowerCase().includes(q) || p.name.toLowerCase().includes(q),
  );
});

// 分页计算属性
const totalPages = computed(() => {
  return Math.ceil(filteredParts.value.length / pageSize) || 1;
});

const paginatedParts = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredParts.value.slice(start, start + pageSize);
});

// 跳转处理
const handleJumpPage = () => {
  let target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > totalPages.value) target = totalPages.value;
  currentPage.value = target;
  jumpPageInput.value = target;
};

// 监听搜索和页码变化
watch(searchQuery, () => {
  currentPage.value = 1;
  jumpPageInput.value = 1;
});

watch(currentPage, (val) => {
  jumpPageInput.value = val;
});

const getDiff = (item) => {
  const rawVal = auditForm[item.id];
  if (rawVal === null || rawVal === undefined || rawVal === "") return 0;
  const actual = Number(rawVal);
  return isNaN(actual) ? 0 : actual - item.stock;
};

const totalProfitAmount = computed(() => {
  return parts.value.reduce((sum, p) => {
    const diff = getDiff(p);
    return diff > 0 ? sum + diff * (p.cost_price || 0) : sum;
  }, 0);
});

const totalLossAmount = computed(() => {
  return parts.value.reduce((sum, p) => {
    const diff = getDiff(p);
    return diff < 0 ? sum + Math.abs(diff) * (p.cost_price || 0) : sum;
  }, 0);
});

const hasNoChanges = computed(() => {
  return parts.value.every((p) => {
    const rawVal = auditForm[p.id];
    if (rawVal === null || rawVal === undefined || rawVal === "") return true;
    return getDiff(p) === 0;
  });
});

const submitAudit = async () => {
  if (hasNoChanges.value) return;

  const diffItems = parts.value
    .filter((p) => {
      const rawVal = auditForm[p.id];
      if (rawVal === null || rawVal === undefined || rawVal === "")
        return false;
      return getDiff(p) !== 0;
    })
    .map((p) => ({
      part_id: p.id,
      actual_stock: Number(auditForm[p.id]),
      reason: reasons[p.id] || "",
    }));

  if (diffItems.length === 0) {
    showSuccessModal(tExt.value.noDiffToSubmit);
    return;
  }

  isSubmitting.value = true;
  try {
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      body: JSON.stringify({ items: diffItems }),
    });

    if (res.ok) {
      const data = await res.json();
      showSuccessModal(`${data.message}`);
      fetchParts();
      if (activeTab.value === "history") fetchHistory();
    } else {
      const err = await res.json();
      showSuccessModal(tExt.value.submitFailed + ": " + err.detail);
    }
  } catch (e) {
    showSuccessModal(t.value.common.error);
  } finally {
    isSubmitting.value = false;
  }
};

// ==================== 导出盘点差异 CSV ====================
const exportAuditDiff = () => {
  const diffItems = parts.value.filter((p) => {
    const rawVal = auditForm[p.id];
    if (rawVal === null || rawVal === undefined || rawVal === "") return false;
    return getDiff(p) !== 0;
  });

  if (diffItems.length === 0) {
    showSuccessModal(tExt.value.noDiffToExport);
    return;
  }

  let csvContent = "\uFEFF";
  csvContent += tExt.value.csvHeader + "\r\n";

  diffItems.forEach((item) => {
    const diff = getDiff(item);
    const cost = Number(item.cost_price) || 0;
    const amount = Math.abs(diff) * cost;
    const reason = reasons[item.id] || tExt.value.notFilled;

    const row = [
      `"${item.oem}"`,
      `"${item.name}"`,
      `"${item.brand || ""}"`,
      item.stock,
      auditForm[item.id],
      diff > 0 ? `+${diff}` : diff,
      cost.toFixed(2),
      amount.toFixed(2),
      `"${reason}"`,
    ].join(",");

    csvContent += row + "\r\n";
  });

  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;

  const now = new Date();
  const dateStr = now.toISOString().slice(0, 10);
  const timeStr = now.toTimeString().slice(0, 5).replace(":", "");
  // 故意保留中文前缀：文件名不显示在 UI，用户可能用中文搜索，三语化风险 > 收益
  link.download = `Diferencias_Auditoria_${dateStr}_${timeStr}.csv`;

  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
};

// ==================== 历史盘点数据 ====================
const historyList = ref([]);
const isFetchingHistory = ref(false);

const fetchHistory = async () => {
  isFetchingHistory.value = true;
  try {
    const res = await apiFetch("/api/transactions");
    if (res.ok) {
      const data = await res.json();
      // 兼容后端分页结构 {items: [...]}
      const allTxs = Array.isArray(data) ? data : data.items || [];
      // 绝对不可翻译：'库存盘点调整' 是后端写库时固定标记，改了会导致盘点历史永远为空
      historyList.value = allTxs.filter((tx) =>
        tx.customer_or_supplier?.includes("库存盘点调整"),
      );
    }
  } catch (e) {
    console.error(e);
    showSuccessModal(tExt.value.fetchHistoryFailed);
  } finally {
    isFetchingHistory.value = false;
  }
};

const parseTxInfo = (infoStr) => {
  if (!infoStr) return { batch: "-", operator: "-" };
  const parts = infoStr.split("|");
  if (parts.length >= 3) {
    return { batch: parts[1], operator: parts[2] };
  }
  return { batch: tExt.value.historyFallback, operator: "-" };
};

onMounted(() => {
  fetchParts();
  fetchHistory();
});
</script>
