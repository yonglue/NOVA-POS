<!-- src/components/InventoryAuditView.vue -->
<template>
  <div data-kb-ignore class="flex h-[calc(100vh-180px)] min-h-[460px] w-full min-w-0 flex-col gap-5">

    <div data-testid="inventory-audit-count-only" class="shrink-0 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4">
      <h3 class="text-sm font-black text-primary">{{ $tv("Solo conteo") }}</h3>
      <p class="mt-0.5 text-[11px] text-muted">
        {{ $tv("El stock se ajusta al valor real contado. Para sumar o restar libremente, use Cargar y descargar > Individual.") }}
      </p>
      <p class="mt-0.5 text-[11px] text-muted">
        {{ $tv("Confirmar y enviar ajusta el stock al valor real. El motivo es obligatorio cuando hay diferencia.") }}
      </p>
    </div>
    
    <!-- 纯表格区域：滚到底自动补行（审计 4.12 P1-3） -->
    <div class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
      <div data-testid="audit-table-scroll" class="flex min-h-0 flex-1 flex-col">
        <BaseTable
          fill
          embedded
          class="text-sm"
          :columns="auditColumns"
          :data="rows"
          row-key="__key"
          min-width="min-w-[1040px]"
          :sticky-first-column="false"
          :is-row-active="(row) => rows.indexOf(row) === activeRowIndex"
          :empty-text="localize('Sin líneas')"
        >
          <template #cell-index="{ index }">
            <span class="font-mono text-muted">{{ index + 1 }}</span>
          </template>
          <template #cell-code="{ row, index }">
            <div class="relative">
              <input
                :ref="el => setCodeRef(el, index)"
                v-model="row.codeQuery"
                @input="handleInput(index)"
                @keydown="handleCodeKeydown($event, index)"
                @focus="handleFocus(index)"
                type="text"
                :placeholder="$tv('Buscar código...')"
                class="erp-cell-input font-semibold"
              />
              <!-- 下拉搜索结果 -->
              <div v-if="activeDropdownIndex === index && row.searchResults.length > 0" class="fixed z-[70] bg-surface border border-line rounded-lg shadow-xl overflow-hidden" :style="dropdownStyle">
                <ul class="overflow-y-auto" :style="dropdownListStyle">
                  <li v-for="(item, i) in row.searchResults" :key="item.id" @mousedown.prevent="selectPart(index, item)" :class="['px-3 py-2 cursor-pointer border-b border-line last:border-0 text-xs flex justify-between', row.highlightedIndex === i ? 'bg-accent/10' : 'hover:bg-surface-raised']">
                    <div class="min-w-0">
                      <span class="font-bold text-primary block truncate">{{ item.name }}</span>
                      <span class="font-mono text-[10px] text-muted">{{ item.code }}</span>
                    </div>
                    <span class="shrink-0 text-muted font-mono">Stock: {{ formatQty(item.stock) }}</span>
                  </li>
                </ul>
              </div>
            </div>
          </template>
          <template #cell-product="{ row }">
            <div class="erp-cell-input flex items-center truncate" :class="row.part ? 'text-primary font-semibold' : 'text-muted'" :title="row.part?.name || ''">{{ row.part ? row.part.name : '—' }}</div>
          </template>
          <template #cell-system_stock="{ row }">
            <div class="erp-cell-input flex items-center justify-center font-mono text-muted">
              {{ row.part ? formatQty(row.part.stock) : '-' }}
            </div>
          </template>
          <template #cell-actual_qty="{ row, index }">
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
              class="erp-cell-input text-center font-bold"
              :disabled="!row.part"
            />
          </template>
          <template #cell-diff="{ row }">
            <div
              class="erp-cell-input flex items-center justify-center font-mono font-black"
              :class="
                !row.part || row.actual_qty === null || row.actual_qty === '' || getDiff(row) === 0
                  ? 'text-muted'
                  : getDiff(row) > 0
                    ? 'text-success'
                    : 'text-danger'
              "
            >
              <span v-if="!row.part || row.actual_qty === null || row.actual_qty === ''">-</span>
              <span v-else-if="getDiff(row) === 0">0</span>
              <span v-else-if="getDiff(row) > 0">+{{ formatQty(getDiff(row)) }}</span>
              <span v-else>{{ formatQty(getDiff(row)) }}</span>
            </div>
          </template>
          <template #cell-reason="{ row, index }">
            <input
              :ref="el => setReasonRef(el, index)"
              v-model="row.reason"
              @keydown="handleReasonKeydown($event, index)"
              @focus="handleFocus(index)"
              type="text"
              :placeholder="$tv('Ej: Producto dañado...')"
              class="erp-cell-input text-secondary"
              :disabled="!row.part || row.actual_qty === null || row.actual_qty === ''"
            />
          </template>
          <template #cell-remove="{ index }">
            <AppButton
              variant="danger-soft"
              size="xs"
              icon-only
              :icon="Trash2"
              :tooltip="$tv('Eliminar fila')"
              :data-testid="'audit-remove-row-' + index"
              @click.stop="removeRow(index)"
            />
          </template>
        </BaseTable>
      </div>

      <!-- 上一笔盘点结果：batch_no 可追溯（审计 4.12 P2） -->
      <div
        v-if="lastResult"
        class="shrink-0 border-t border-success/30 bg-success/10 px-4 py-2.5 text-sm"
        data-testid="audit-last-result"
      >
        <span class="font-black text-primary">{{ $tv('Conteo enviado') }}</span>
        <span class="ml-2 font-mono text-primary">{{ lastResult.batchNo }}</span>
        <span class="ml-2 text-secondary">
          {{ localizeTemplate('{changed} ajustados, {unchanged} sin diferencia', { changed: lastResult.changed, unchanged: lastResult.unchanged }) }}
        </span>
      </div>

      <!-- 底部：补行 + 计数 + 确认（审计 4.12 P1-3 / P0-2） -->
      <div class="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-line bg-surface px-4 py-3">
        <div class="flex flex-wrap items-center gap-3 text-[11px] leading-relaxed text-muted">
          <button
            type="button"
            class="h-8 rounded-lg border border-line bg-surface px-3 text-[12px] font-black text-secondary transition hover:bg-surface-raised"
            data-testid="audit-add-rows"
            @click="addRows(5)"
          >＋ {{ $tv('Agregar filas') }}</button>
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
import { ref, computed, onMounted, nextTick, watch } from "vue";
import { Trash2 } from "lucide-vue-next";
import { apiFetch, formatApiError } from "../utils/api";
import { formatQty, qtyStep, qtyInputMode, roundQty } from "../utils/quantity";
import { useNotifications } from "../composables/useNotifications";
import { useFixedDropdown } from "../composables/useFixedDropdown";
import { notifyInventoryChanged } from "../composables/useInventorySync";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";

const { showToast } = useNotifications();
const submissionId = ref("");
const emit = defineEmits(["refresh-data"]);

// 审计 4.12 P1-3：默认 12 行，滚到底/按需自动补 5 行，可删除单行。
const INITIAL_ROWS = 12;
const ADD_ROWS = 5;
const MAX_ROWS = 50;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);
const isSubmitting = ref(false);
const lastResult = ref(null);
let searchTimer;

let rowSeq = 0;
const emptyRow = () => ({
  __key: ++rowSeq,
  codeQuery: "",
  part: null,
  actual_qty: null,
  reason: "",
  searchResults: [],
  highlightedIndex: 0,
});

const initRows = () => Array.from({ length: INITIAL_ROWS }, emptyRow);
const rows = ref(initRows());

const auditColumns = computed(() => [
  { key: "index", label: "#", align: "center", headerClass: "px-4 w-12", cellClass: "px-4" },
  { key: "code", label: localize("Código"), headerClass: "px-2 w-56", cellClass: "px-2" },
  { key: "product", label: localize("Producto"), headerClass: "px-2", cellClass: "px-2" },
  { key: "system_stock", label: localize("Stock Sistema"), align: "center", headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "actual_qty", label: localize("Cant. Real"), align: "center", headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "diff", label: localize("Diferencia"), align: "center", headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "reason", label: localize("Motivo (si hay diferencia)"), headerClass: "px-2 w-56", cellClass: "px-2" },
  { key: "remove", label: "", align: "center", headerClass: "px-2 w-10", cellClass: "px-2 text-center" },
]);

// Refs 用于键盘导航
const codeRefs = ref([]);
const qtyRefs = ref([]);
const reasonRefs = ref([]);
const setCodeRef = (el, index) => { if (el) codeRefs.value[index] = el; };
const setQtyRef = (el, index) => { if (el) qtyRefs.value[index] = el; };
const setReasonRef = (el, index) => { if (el) reasonRefs.value[index] = el; };

const {
  panelStyle: dropdownStyle,
  listStyle: dropdownListStyle,
  update: updateDropdownPosition,
} = useFixedDropdown(() => {
  const idx = activeDropdownIndex.value;
  return idx >= 0 ? codeRefs.value[idx] || null : null;
});

const syncDropdownPosition = (index) => {
  nextTick(() => updateDropdownPosition(codeRefs.value[index] || null));
};

watch(activeDropdownIndex, (idx) => {
  if (idx >= 0) syncDropdownPosition(idx);
});

const handleFocus = (index) => { activeRowIndex.value = index; };

// 搜索逻辑
const handleInput = (index) => {
  activeDropdownIndex.value = index;
  syncDropdownPosition(index);
  rows.value[index].highlightedIndex = 0;

  // 审计 4.12 P1-2：编码框内容与已选商品不一致时清空选中，
  // 避免「界面编码已改、提交却按旧 part_id 盘」把差异记到错误商品上。
  const row = rows.value[index];
  const typed = String(row.codeQuery || "").trim();
  if (row.part && typed !== String(row.part.code || "").trim()) {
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
      const res = await apiFetch(`/api/products/search?q=${encodeURIComponent(q)}`);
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
  rows.value[index].codeQuery = part.code;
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
  codeRefs.value = [];
  qtyRefs.value = [];
  reasonRefs.value = [];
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
      nextTick(() => codeRefs.value[0]?.focus());
      notifyInventoryChanged({ source: "desktop-audit" });
      emit("refresh-data");
    } else {
      const errorPayload = await res.json().catch(() => null);
      const detail = errorPayload?.detail;
      if (res.status === 409 && detail?.code === "AUDIT_STOCK_CONFLICT") {
        // 并发销售/收货已经改过库存：只更新系统库存，清空实际数与原因，
        // 强制重新盘点受影响的行，避免把旧的实际数拿去覆盖新库存。
        let firstAffected = null;
        for (const conflict of detail.conflicts || []) {
          const row = rows.value.find((item) => item.part?.id === conflict.part_id);
          if (!row?.part) continue;
          row.part.stock = Number(conflict.current_stock);
          row.actual_qty = null;
          row.reason = "";
          if (!firstAffected) firstAffected = row;
        }
        submissionId.value = "";
        if (firstAffected) {
          const index = rows.value.indexOf(firstAffected);
          nextTick(() => focusCell("qty", index));
        }
        showToast(
          detail.message || localize("El stock cambió durante el conteo; vuelva a contar los productos marcados."),
          "error",
        );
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
    const map = { code: codeRefs, qty: qtyRefs, reason: reasonRefs };
    const refs = map[col];
    if (refs && refs.value[index]) {
      refs.value[index].focus();
      if (refs.value[index].select) refs.value[index].select();
    }
  });
};

// 1. Código 列键盘逻辑
const handleCodeKeydown = (e, index) => {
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
      focusCell('code', index + 1);
    }
  } else if (e.key === "ArrowUp") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex > 0) rows.value[index].highlightedIndex--;
    } else {
      e.preventDefault();
      focusCell('code', index - 1);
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
    if (getDiff(rows.value[index]) === 0) focusCell('code', index + 1);
    else focusCell('reason', index);
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    focusCell('code', index);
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
    focusCell('code', index + 1);
  }
};

onMounted(() => {
  nextTick(() => codeRefs.value[0]?.focus());
});
</script>
