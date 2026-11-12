<!-- src/components/InventoryAuditView.vue -->
<template>
  <div class="max-w-[96rem] mx-auto pb-12 mt-2">
    <!-- 操作工具栏 -->
    <div
      class="bg-surface p-4 md:p-6 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-4"
    >
      <!-- 左侧：实时盈亏统计 -->
      <div
        class="flex items-center gap-4 bg-surface-raised px-4 py-2 rounded-xl border border-line"
      >
        <div class="text-center">
          <div class="text-[10px] text-muted font-bold uppercase tracking-wider">
            {{ $tv('Sobrante (Ganancia)') }}
          </div>
          <div class="text-sm font-black text-emerald-600 dark:text-emerald-400 font-mono">
            + ${{ totalProfitAmount.toFixed(2) }}
          </div>
        </div>
        <div class="w-px h-6 bg-slate-300"></div>
        <div class="text-center">
          <div class="text-[10px] text-muted font-bold uppercase tracking-wider">
            {{ $tv('Faltante (Pérdida)') }}
          </div>
          <div class="text-sm font-black text-rose-600 dark:text-rose-400 font-mono">
            - ${{ totalLossAmount.toFixed(2) }}
          </div>
        </div>
      </div>

      <!-- 右侧：搜索与操作按钮 -->
      <div class="flex items-center gap-3 flex-wrap">
        <select v-model="selectedCategory" class="bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm font-bold outline-none focus:border-accent">
          <option value="ALL">{{ $tv("Todas las Categorías") }}</option>
          <option v-for="c in categoriesList.filter(c => c.name !== 'General')" :key="c.id" :value="c.name">{{ c.name }}</option>
        </select>
        <div class="relative w-full sm:w-64">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="$tv('Buscar OEM o nombre...')"
            class="w-full bg-surface-raised border border-line text-sm rounded-xl pl-10 pr-4 py-2.5 outline-none focus:border-accent"
          />
        </div>

        <button
          @click="exportAuditDiff"
          :disabled="hasNoChanges"
          class="bg-emerald-500/10 hover:bg-emerald-100 disabled:bg-surface-muted disabled:text-muted text-emerald-700 dark:text-emerald-400 border px-5 py-2.5 rounded-xl font-bold transition-all cursor-pointer flex items-center gap-2"
        >
          <Download :size="16" />
          {{ $tv('Exportar diferencias') }}
        </button>

        <button
          @click="submitAudit"
          :disabled="hasNoChanges || isSubmitting"
          class="bg-accent hover:bg-accent-hover disabled:bg-slate-300 dark:disabled:bg-slate-700 text-white px-6 py-2.5 rounded-xl font-bold shadow-sm transition-all cursor-pointer flex items-center gap-2"
        >
          {{ isSubmitting ? $tv('Enviando...') : $tv('Enviar resultados') }}
        </button>
      </div>
    </div>

    <!-- 盘点明细表 -->
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden mt-4">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px] audit-table">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider">
              <th class="py-4 px-6">{{ $tv('Info Producto') }}</th>
              <th class="py-4 px-6 text-center">{{ $tv('Stock Sistema') }}</th>
              <th class="py-4 px-6 text-center">Cant. Real <span class="text-[10px] text-muted block">(Base Unit)</span></th>
              <th class="py-4 px-6 text-center">{{ $tv('Diferencia') }}</th>
              <th class="py-4 px-6">{{ $tv('Motivo (opcional)') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-700 text-sm">
            <tr v-for="item in paginatedParts" :key="item.id" class="hover:bg-surface-raised/50 transition-colors">
              <td class="py-4 px-6">
                <div class="font-bold text-primary">{{ item.name }}</div>
                <div class="text-xs font-mono text-accent dark:text-accent mt-1">
                  {{ item.oem }}
                  <span class="text-muted ml-1">| {{ item.brand }}</span>
                </div>
                <div class="text-[10px] text-muted mt-0.5">
                  {{ $tv('Costo') }}: ${{ (item.cost_price || 0).toFixed(2) }}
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
                  :placeholder="$tv('No auditado')"
                  class="w-24 text-center bg-surface border border-line-strong rounded-lg px-3 py-2 font-mono font-black text-primary outline-none focus:border-accent focus:ring-0 placeholder:text-muted"
                />
              </td>
              <td class="py-4 px-6 text-center font-mono font-black">
                <span v-if="auditForm[item.id] === null || auditForm[item.id] === ''" class="text-muted">-</span>
                <span v-else-if="getDiff(item) === 0" class="text-muted">0</span>
                <span v-else-if="getDiff(item) > 0" class="text-emerald-600 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-100">
                  +{{ getDiff(item) }}
                </span>
                <span v-else class="text-rose-600 bg-rose-500/10 px-2 py-0.5 rounded border border-rose-100">
                  {{ getDiff(item) }}
                </span>
              </td>
              <td class="py-4 px-6">
                <input
                  v-model="reasons[item.id]"
                  type="text"
                  :placeholder="$tv('Ej: Dañado, perdido...')"
                  class="w-full bg-surface-raised border border-line rounded-lg px-3 py-2 text-xs outline-none focus:border-accent disabled:opacity-50"
                  :disabled="auditForm[item.id] === null || auditForm[item.id] === '' || getDiff(item) === 0"
                />
              </td>
            </tr>
            <tr v-if="paginatedParts.length === 0">
              <td colspan="5" class="py-16 text-center text-muted text-sm font-bold">
                <ClipboardList :size="40" class="mx-auto text-muted mb-3" stroke-width="1.5" />
                {{ $tv('Sin productos coincidentes') }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页组件 -->
      <div v-if="totalPages > 1" class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs">
        <span class="text-muted font-medium">
          {{ $tv('Mostrando') }} <strong class="text-primary">{{ (currentPage - 1) * pageSize + 1 }}</strong>
          {{ $tv('a') }} <strong class="text-primary">{{ Math.min(currentPage * pageSize, filteredParts.length) }}</strong>
          {{ $tv('de') }} <strong class="text-primary">{{ filteredParts.length }}</strong> {{ $tv('productos') }}
        </span>

        <div class="flex items-center gap-3">
          <div class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs">
            <span class="text-muted text-[11px]">{{ $tv('Ir a') }}</span>
            <input
              type="number" min="1" :max="totalPages" v-model.number="jumpPageInput"
              @keyup.enter="handleJumpPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]">/ {{ totalPages }} {{ $tv('página') }}</span>
          </div>

          <div class="flex items-center gap-1.5">
            <button @click="currentPage--" :disabled="currentPage === 1" class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 hover:bg-surface-raised transition-colors">
              {{ $tv('Anterior') }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary">{{ currentPage }} / {{ totalPages }}</span>
            <button @click="currentPage++" :disabled="currentPage === totalPages" class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 hover:bg-surface-raised transition-colors">
              {{ $tv('Siguiente') }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  categoriesList: { type: Array, default: () => [] }
});
const selectedCategory = ref("ALL");
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ClipboardList, Search, Download } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const { t } = useI18n();
const { showToast } = useNotifications();

// 盘点专用字典
const tExt = computed(() => {
  return localize({
    csvHeader: "OEM,Nombre,Referencia,Stock_Sistema,Conteo_Real,Diferencia,Costo_USD,Monto_Dif_USD,Motivo",
    notFilled: "No especificado",
    noDiffToSubmit: "No hay diferencias para enviar",
    noDiffToExport: "No hay diferencias para exportar",
  });
});

const parts = ref([]);
const searchQuery = ref("");
const isSubmitting = ref(false);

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
  let result = parts.value;
  if (selectedCategory.value !== 'ALL') {
    result = result.filter(p => p.category === selectedCategory.value);
  }
  if (!searchQuery.value) return result;
  const q = searchQuery.value.toLowerCase();
  return result.filter(p => p.oem.toLowerCase().includes(q) || p.name.toLowerCase().includes(q));
});

const totalPages = computed(() => Math.ceil(filteredParts.value.length / pageSize) || 1);
const paginatedParts = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredParts.value.slice(start, start + pageSize);
});

const handleJumpPage = () => {
  let target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > totalPages.value) target = totalPages.value;
  currentPage.value = target;
  jumpPageInput.value = target;
};

watch(searchQuery, () => { currentPage.value = 1; jumpPageInput.value = 1; });
watch(currentPage, (val) => { jumpPageInput.value = val; });

const getDiff = (item) => {
  const rawVal = auditForm[item.id];
  if (rawVal === null || rawVal === undefined || rawVal === "") return 0;
  const actual = Number(rawVal);
  return isNaN(actual) ? 0 : actual - item.stock;
};

const totalProfitAmount = computed(() => parts.value.reduce((sum, p) => {
  const diff = getDiff(p);
  return diff > 0 ? sum + diff * (p.cost_price || 0) : sum;
}, 0));

const totalLossAmount = computed(() => parts.value.reduce((sum, p) => {
  const diff = getDiff(p);
  return diff < 0 ? sum + Math.abs(diff) * (p.cost_price || 0) : sum;
}, 0));

const hasNoChanges = computed(() => parts.value.every((p) => {
  const rawVal = auditForm[p.id];
  if (rawVal === null || rawVal === undefined || rawVal === "") return true;
  return getDiff(p) === 0;
}));

const submitAudit = async () => {
  if (hasNoChanges.value) return;

  const diffItems = parts.value
    .filter((p) => {
      const rawVal = auditForm[p.id];
      if (rawVal === null || rawVal === undefined || rawVal === "") return false;
      return getDiff(p) !== 0;
    })
    .map((p) => ({
      part_id: p.id,
      actual_stock: Number(auditForm[p.id]),
      reason: reasons[p.id] || "",
    }));

  if (diffItems.length === 0) {
    showToast(tExt.value.noDiffToSubmit);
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
      showToast(`${data.message}`, "success");
      fetchParts();
    } else {
      showToast(tExt.value.submitFailed + ": " + (await readApiError(res)), "error");
    }
  } catch (e) {
    showToast(t.value.common.error, "error");
  } finally {
    isSubmitting.value = false;
  }
};

const exportAuditDiff = () => {
  const diffItems = parts.value.filter((p) => {
    const rawVal = auditForm[p.id];
    if (rawVal === null || rawVal === undefined || rawVal === "") return false;
    return getDiff(p) !== 0;
  });

  if (diffItems.length === 0) {
    showToast(tExt.value.noDiffToExport, "warning");
    return;
  }

  let csvContent = "\uFEFF" + tExt.value.csvHeader + "\r\n";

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
  link.download = `Diferencias_Auditoria_${dateStr}_${timeStr}.csv`;

  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
};

onMounted(() => {
  fetchParts();
});
</script>