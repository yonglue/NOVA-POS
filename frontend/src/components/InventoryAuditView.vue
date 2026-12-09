<!-- src/components/InventoryAuditView.vue -->
<template>
  <!-- 复刻 Ajustes de Precios 的外层容器 -->
  <div data-kb-ignore class="w-full min-w-0 space-y-6 relative">

    <div data-testid="inventory-audit-count-only" class="rounded-xl border border-line bg-surface px-4 py-3">
      <h3 class="text-sm font-black text-primary">{{ $tv("Solo conteo") }}</h3>
      <p class="mt-0.5 text-[11px] text-muted">
        {{ $tv("El stock se ajusta al valor real contado. Para sumar o restar libremente, use Entradas y salidas > Individual.") }}
      </p>
    </div>
    
    <!-- 纯表格区域：滚到底自动补行（审计 4.12 P1-3） -->
    <div
      class="bg-surface rounded-xl border border-line shadow-xs overflow-x-auto overflow-y-auto max-h-[65vh]"
      data-testid="audit-table-scroll"
      @scroll.passive="onTableScroll"
    >
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="bg-surface-raised text-xs text-muted uppercase">
            <th class=" px-4 w-12 text-center">#</th>
            <th class=" px-4 w-56">{{ $tv('Código') }}</th>
            <th class=" px-4">{{ $tv('Producto') }}</th>
            <th class=" px-4 text-center w-32">{{ $tv('Stock Sistema') }}</th>
            <th class=" px-4 text-center w-32">{{ $tv('Cant. Real') }}</th>
            <th class=" px-4 text-center w-32">{{ $tv('Diferencia') }}</th>
            <th class=" px-4 w-56">{{ $tv('Motivo (si hay diferencia)') }}</th>
            <th class=" w-10" aria-label="remove"></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line text-sm">
          <tr v-for="(row, index) in rows" :key="index" :class="index === activeRowIndex ? 'bg-accent/5' : ''">
            <td class=" px-4 text-center font-mono text-muted">{{ index + 1 }}</td>
            
            <!-- 1. OEM 搜索输入框 -->
            <td class=" px-2 relative">
              <input
                :ref="el => setOemRef(el, index)"
                v-model="row.oemQuery"
                @input="handleInput(index)"
                @keydown="handleOemKeydown($event, index)"
                @focus="handleFocus(index)"
                type="text"
                :placeholder="$tv('Buscar código...')"
                class="w-full h-[34px] bg-transparent border-none outline-none focus:ring-0 text-[13px] font-semibold text-primary placeholder-muted placeholder:font-medium"
              />
              
              <!-- 下拉搜索结果 -->
              <div v-if="activeDropdownIndex === index && row.searchResults.length > 0" class="absolute z-50 left-0 right-0 mt-1 bg-surface border border-line rounded-lg shadow-xl overflow-hidden" style="top: 100%;">
                <ul class="max-h-[200px] overflow-y-auto">
                  <li v-for="(item, i) in row.searchResults" :key="item.id" @mousedown.prevent="selectPart(index, item)" :class="['px-3 py-2 cursor-pointer border-b border-line last:border-0 text-xs flex justify-between', row.highlightedIndex === i ? 'bg-accent/10' : 'hover:bg-surface-raised']">
                    <div>
                      <span class="font-bold text-primary block truncate max-w-[150px]">{{ item.name }}</span>
                      <span class="font-mono text-[10px] text-muted">{{ item.oem }}</span>
                    </div>
                    <span class="text-muted font-mono">Stock: {{ formatQty(item.stock) }}</span>
                  </li>
                </ul>
              </div>
            </td>
            
            <!-- 2. 产品名称 -->
            <td class=" px-4 text-secondary truncate max-w-[200px]">
              <span v-if="row.part">{{ row.part.name }}</span>
              <span v-else class="text-muted italic text-xs">{{ $tv('Esperando...') }}</span>
            </td>
            
            <!-- 3. 系统库存 -->
            <td class=" px-4 text-center font-mono text-muted">
              <span v-if="row.part">{{ formatQty(row.part.stock) }}</span>
              <span v-else>-</span>
            </td>
            
            <!-- 4. 实际数量输入 -->
            <td class=" px-2">
              <input
                :ref="el => setQtyRef(el, index)"
                v-model.number="row.actual_qty"
                @keydown="handleQtyKeydown($event, index)"
                @input="onQtyInput(index)"
                @focus="handleFocus(index)"
                type="number"
                min="0"
                :step="qtyStep(Boolean(row.part?.base_unit_allows_decimal))"
                :inputmode="qtyInputMode(Boolean(row.part?.base_unit_allows_decimal))"
                placeholder="0"
                class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-center text-sm font-mono font-bold text-primary placeholder-muted placeholder:font-normal"
                :disabled="!row.part"
              />
            </td>
            
            <!-- 5. 差异计算 -->
            <td class=" px-4 text-center font-mono font-black">
              <span v-if="!row.part || row.actual_qty === null || row.actual_qty === ''" class="text-muted">-</span>
              <span v-else-if="getDiff(row) === 0" class="text-muted">0</span>
              <span v-else-if="getDiff(row) > 0" class="text-success bg-success/10 px-2 py-0.5 rounded border border-success/20">
                +{{ formatQty(getDiff(row)) }}
              </span>
              <span v-else class="text-danger bg-danger/10 px-2 py-0.5 rounded border border-danger/20">
                {{ formatQty(getDiff(row)) }}
              </span>
            </td>
            
            <!-- 6. 原因输入 -->
            <td class=" px-2">
              <input
                :ref="el => setReasonRef(el, index)"
                v-model="row.reason"
                @keydown="handleReasonKeydown($event, index)"
                @focus="handleFocus(index)"
                type="text"
                :placeholder="$tv('Ej: Producto dañado...')"
                class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-xs text-secondary placeholder-muted placeholder:font-normal"
                :disabled="!row.part || row.actual_qty === null || row.actual_qty === ''"
              />
            </td>

            <!-- 7. 删除行（审计 4.12 P1-3：选错商品可清掉，不再只能覆盖） -->
            <td class="px-1 text-center">
              <button
                type="button"
                class="h-6 w-6 rounded text-muted transition hover:bg-danger/10 hover:text-danger"
                :title="$tv('Eliminar fila')"
                :data-testid="'audit-remove-row-' + index"
                @click="removeRow(index)"
              >×</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 上一笔盘点结果：batch_no 可追溯（审计 4.12 P2） -->
    <div
      v-if="lastResult"
      class="rounded-xl border border-success/30 bg-success/10 px-4 py-3 text-sm"
      data-testid="audit-last-result"
    >
      <span class="font-black text-primary">{{ $tv('Conteo enviado') }}</span>
      <span class="ml-2 font-mono text-primary">{{ lastResult.batchNo }}</span>
      <span class="ml-2 text-secondary">
        {{ localizeTemplate('{changed} ajustados, {unchanged} sin diferencia', { changed: lastResult.changed, unchanged: lastResult.unchanged }) }}
      </span>
    </div>

    <!-- 底部：补行 + 计数 + 确认（审计 4.12 P1-3 / P0-2） -->
    <div class="mt-3 flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 text-[11px] leading-relaxed text-muted">
        <button
          type="button"
          class="h-8 rounded-lg border border-line bg-surface px-3 text-[12px] font-black text-secondary transition hover:bg-surface-raised"
          data-testid="audit-add-rows"
          @click="addRows(5)"
        >＋ {{ $tv('Agregar filas') }}</button>
        <span>{{ $tv("Confirmar y enviar ajusta el stock al valor real. El motivo es obligatorio cuando hay diferencia.") }}</span>
        <span class="font-mono">{{ filledRowCount }} {{ $tv('contados') }} · {{ diffRowCount }} {{ $tv('con diferencia') }}</span>
      </div>
      <AppButton
        variant="primary"
        size="lg"
        write-action
        :loading="isSubmitting"
        :disabled="!hasChanges"
        @click="submitAudit"
      >
        {{ isSubmitting ? $tv('Enviando...') : localizeTemplate('Confirmar y Enviar Resultados ({count})', { count: filledRowCount }) }}
      </AppButton>
    </div>
  </div>
</template>

<style scoped>
input[type=number]::-webkit-inner-spin-button, 
input[type=number]::-webkit-outer-spin-button { 
  -webkit-appearance: none; 
  margin: 0; 
}
</style>

<script setup>
import { localize, localizeTemplate } from "../composables/useI18n";
import { ref, computed, onMounted, nextTick } from "vue";
import { apiFetch, formatApiError } from "../utils/api";
import { formatQty, qtyStep, qtyInputMode, roundQty } from "../utils/quantity";
import { useNotifications } from "../composables/useNotifications";
import AppButton from "./ui/AppButton.vue";

const { showToast } = useNotifications();
const submissionId = ref("");
const emit = defineEmits(["refresh-data"]);

// 审计 4.12 P1-3：默认 12 行，滚到底/按需自动补 5 行，可删除单行。
const INITIAL_ROWS = 12;
const ADD_ROWS = 5;
const MAX_ROWS = 500;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);
const isSubmitting = ref(false);
const lastResult = ref(null);
let searchTimer;

const emptyRow = () => ({
  oemQuery: "",
  part: null,
  actual_qty: null,
  reason: "",
  searchResults: [],
  highlightedIndex: 0,
});

const initRows = () => Array.from({ length: INITIAL_ROWS }, emptyRow);
const rows = ref(initRows());

// Refs 用于键盘导航
const oemRefs = ref([]);
const qtyRefs = ref([]);
const reasonRefs = ref([]);
const setOemRef = (el, index) => { if (el) oemRefs.value[index] = el; };
const setQtyRef = (el, index) => { if (el) qtyRefs.value[index] = el; };
const setReasonRef = (el, index) => { if (el) reasonRefs.value[index] = el; };

const handleFocus = (index) => { activeRowIndex.value = index; };

// 搜索逻辑
const handleInput = (index) => {
  activeDropdownIndex.value = index;
  rows.value[index].highlightedIndex = 0;

  // 审计 4.12 P1-2：编码框内容与已选商品不一致时清空选中，
  // 避免「界面编码已改、提交却按旧 part_id 盘」把差异记到错误商品上。
  const row = rows.value[index];
  const typed = String(row.oemQuery || "").trim();
  if (row.part && typed !== String(row.part.oem || "").trim()) {
    row.part = null;
    row.actual_qty = null;
    row.reason = "";
  }

  const q = typed.toLowerCase();
  if (!q) {
    rows.value[index].searchResults = [];
    return;
  }
  
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    try {
      const res = await apiFetch(`/api/parts/search?q=${encodeURIComponent(q)}`);
      if (res.ok) {
        const data = await res.json();
        rows.value[index].searchResults = (Array.isArray(data) ? data : []).slice(0, 5);
      }
    } catch (e) {
      console.error(e);
    }
  }, 250);
};

// 选中商品
const selectPart = (index, part) => {
  const isDuplicate = rows.value.some((r, i) => i !== index && r.part?.id === part.id);
  if (isDuplicate) {
    showToast(localize("Este producto ya está en la lista"), "warning");
    return;
  }
  rows.value[index].part = part;
  rows.value[index].oemQuery = part.oem;
  rows.value[index].searchResults = [];
  activeDropdownIndex.value = -1;
  rows.value[index].actual_qty = part.stock; // 默认填入系统库存，方便直接改
  
  nextTick(() => {
    qtyRefs.value[index]?.focus();
    qtyRefs.value[index]?.select();
  });
};

// 计算差异
const getDiff = (row) => {
  if (!row.part || row.actual_qty === null || row.actual_qty === '') return 0;
  return Number(row.actual_qty) - Number(row.part.stock);
};

// 校验与提交状态（审计 4.12 P0-2：0 差异也可以提交盘点）
const isFilled = (r) =>
  Boolean(r.part) && r.actual_qty !== null && r.actual_qty !== '' && Number(r.actual_qty) >= 0;

const filledRowCount = computed(() => rows.value.filter(isFilled).length);
const diffRowCount = computed(() => rows.value.filter((r) => isFilled(r) && getDiff(r) !== 0).length);
const missingReasonCount = computed(() =>
  rows.value.filter((r) => isFilled(r) && getDiff(r) !== 0 && !String(r.reason || "").trim()).length,
);
const hasChanges = computed(() => filledRowCount.value > 0);

// 数字框防脏输入：整数单位向下取整；Litro/Metro 等允许小数单位保留 3 位。
const onQtyInput = (index) => {
  const row = rows.value[index];
  if (row.actual_qty === null || row.actual_qty === '') return;
  const n = Number(row.actual_qty);
  if (!Number.isFinite(n)) {
    row.actual_qty = null;
    return;
  }
  if (n < 0) row.actual_qty = 0;
  else if (!row.part?.base_unit_allows_decimal) row.actual_qty = Math.trunc(n);
  else row.actual_qty = roundQty(n);
};

const addRows = (count = ADD_ROWS) => {
  const remaining = MAX_ROWS - rows.value.length;
  const n = Math.min(count, Math.max(0, remaining));
  for (let i = 0; i < n; i++) rows.value.push(emptyRow());
  return n;
};

const removeRow = (index) => {
  if (rows.value.length <= 1) {
    rows.value[0] = emptyRow();
  } else {
    rows.value.splice(index, 1);
  }
  oemRefs.value = [];
  qtyRefs.value = [];
  reasonRefs.value = [];
};

// 滚到底自动补行（审计 4.12 P1-3）
const onTableScroll = (e) => {
  const el = e.target;
  if (!el) return;
  if (el.scrollTop + el.clientHeight >= el.scrollHeight - 80) addRows(ADD_ROWS);
};

// 审计 4.12 P1-1：提交前按 part_id 拉一次最新库存当 expected_stock，
// 避免「选商品时的旧快照」在营业中盘点必然撞 409。
const refreshExpectedStocks = async () => {
  const filled = rows.value.filter(isFilled);
  const oems = [...new Set(filled.map((r) => String(r.part.oem || "").trim()).filter(Boolean))];
  await Promise.all(
    oems.map(async (oem) => {
      try {
        const res = await apiFetch(
          `/api/parts/search?q=${encodeURIComponent(oem)}`,
        );
        if (!res.ok) return;
        const list = await res.json();
        for (const row of filled) {
          if (!row.part || String(row.part.oem || "").trim() !== oem) continue;
          const fresh = (Array.isArray(list) ? list : []).find(
            (p) => p.id === row.part.id,
          );
          if (fresh && Number.isFinite(Number(fresh.stock))) {
            row.part.stock = Number(fresh.stock);
          }
        }
      } catch (e) {
        /* 拉不到就沿用旧快照，后端 409 会兜底 */
      }
    }),
  );
};

// 提交流程
const submitAudit = async () => {
  if (!hasChanges.value || isSubmitting.value) return;
  // 有差异必须填理由（后端同样强制，这里先拦一次给出明确提示）。
  if (missingReasonCount.value > 0) {
    showToast(
      localizeTemplate("Indique el motivo en {count} línea(s) con diferencia.", {
        count: missingReasonCount.value,
      }),
      "error",
    );
    return;
  }
  isSubmitting.value = true;

  await refreshExpectedStocks();

  const payload = rows.value
    .filter(isFilled)
    .map(r => ({
      part_id: r.part.id,
      expected_stock: Number(r.part.stock),
      actual_stock: Number(r.actual_qty),
      reason: r.reason || ""
    }));

  if (!submissionId.value) {
    submissionId.value = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : Date.now().toString(36) + Math.random().toString(36).slice(2);
  }
  try {
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      requestId: submissionId.value,
      body: JSON.stringify({ items: payload, request_id: submissionId.value })
    });
    if (res.ok) {
      const data = await res.json().catch(() => ({}));
      submissionId.value = "";
      // 审计 4.12 P2：把 batch_no 留在页面上可追溯，不只弹一句 toast。
      lastResult.value = {
        batchNo: data.batch_no || "",
        changed: Number(data.changed_count || 0),
        unchanged: Number(data.unchanged_count || 0),
      };
      showToast(
        `${data.message || localize("Inventario ajustado correctamente")}${data.batch_no ? " · " + data.batch_no : ""}`,
        "success",
      );
      rows.value = initRows(); // 提交成功后清空表格
      activeRowIndex.value = 0;
      nextTick(() => oemRefs.value[0]?.focus());
      emit("refresh-data");
    } else {
      const errorPayload = await res.json().catch(() => null);
      const detail = errorPayload?.detail;
      if (res.status === 409 && detail?.code === "AUDIT_STOCK_CONFLICT") {
        // 把行内系统库存更新到最新值，用户能看到冲突后重新确认再提交。
        for (const conflict of detail.conflicts || []) {
          const row = rows.value.find((item) => item.part?.id === conflict.part_id);
          if (row?.part) row.part.stock = conflict.current_stock;
        }
        submissionId.value = "";
        showToast(detail.message || localize("El stock cambió durante el conteo"), "error");
      } else {
        showToast(formatApiError(errorPayload, res.status), "error");
      }
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isSubmitting.value = false;
  }
};

// --- 纯正 Excel 键盘流导航 ---
const focusCell = (col, index) => {
  if (index < 0 || index >= MAX_ROWS) return;
  // 审计 4.12 P1-3：焦点走到最后一行时自动补行，键盘流不会中断。
  if (index >= rows.value.length) {
    const added = addRows(index - rows.value.length + 1);
    if (!added) return;
  }
  nextTick(() => {
    const map = { oem: oemRefs, qty: qtyRefs, reason: reasonRefs };
    const refs = map[col];
    if (refs && refs.value[index]) {
      refs.value[index].focus();
      if (refs.value[index].select) refs.value[index].select();
    }
  });
};

// 1. OEM 列键盘逻辑
const handleOemKeydown = (e, index) => {
  const hasResults = rows.value[index].searchResults.length > 0;
  const isDropdownOpen = activeDropdownIndex.value === index;

  if (e.key === "Enter") {
    e.preventDefault();
    if (isDropdownOpen && hasResults) {
      selectPart(index, rows.value[index].searchResults[rows.value[index].highlightedIndex]);
    } else if (rows.value[index].part) {
      focusCell('qty', index);
    }
  } else if (e.key === "ArrowDown") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex < rows.value[index].searchResults.length - 1) rows.value[index].highlightedIndex++;
    } else {
      e.preventDefault();
      focusCell('oem', index + 1);
    }
  } else if (e.key === "ArrowUp") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex > 0) rows.value[index].highlightedIndex--;
    } else {
      e.preventDefault();
      focusCell('oem', index - 1);
    }
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    if (rows.value[index].part) focusCell('qty', index);
  } else if (e.key === "Escape") {
    activeDropdownIndex.value = -1;
  }
};

// 2. 数量列键盘逻辑
const handleQtyKeydown = (e, index) => {
  if (["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault();
    focusCell('qty', e.key === "ArrowUp" ? index - 1 : index + 1);
  } else if (e.key === "ArrowRight" || e.key === "Enter") {
    e.preventDefault();
    // 审计 4.12 P0-1：0 差异行不需要理由，直接跳到下一行编码；
    // 有差异才进理由列（理由框不再被 disable，聚焦一定生效）。
    if (getDiff(rows.value[index]) === 0) focusCell('oem', index + 1);
    else focusCell('reason', index);
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    focusCell('oem', index);
  }
};

// 3. 原因列键盘逻辑
const handleReasonKeydown = (e, index) => {
  if (["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault();
    focusCell('reason', e.key === "ArrowUp" ? index - 1 : index + 1);
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    focusCell('qty', index);
  } else if (e.key === "Enter") {
    e.preventDefault();
    focusCell('oem', index + 1);
  }
};

onMounted(() => {
  nextTick(() => oemRefs.value[0]?.focus());
});
</script>
