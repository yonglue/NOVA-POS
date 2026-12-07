<!-- src/components/InventoryAuditView.vue -->
<template>
  <!-- 复刻 Ajustes de Precios 的外层容器 -->
  <div class="w-full min-w-0 space-y-6 relative">

    <div data-testid="inventory-audit-count-only" class="rounded-xl border border-line bg-surface px-4 py-3">
      <h3 class="text-sm font-black text-primary">{{ $tv("Solo conteo") }}</h3>
      <p class="mt-0.5 text-[11px] text-muted">
        {{ $tv("El stock se ajusta al valor real contado. Para sumar o restar libremente, use Entradas y salidas > Individual.") }}
      </p>
    </div>
    
    <!-- 纯表格区域 -->
    <div class="bg-surface rounded-xl border border-line shadow-xs overflow-x-auto">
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
                class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-sm font-mono font-bold text-primary placeholder-muted placeholder:font-normal"
              />
              
              <!-- 下拉搜索结果 -->
              <div v-if="activeDropdownIndex === index && row.searchResults.length > 0" class="absolute z-50 left-0 right-0 mt-1 bg-surface border border-line rounded-lg shadow-xl overflow-hidden" style="top: 100%;">
                <ul class="max-h-[200px] overflow-y-auto">
                  <li v-for="(item, i) in row.searchResults" :key="item.id" @mousedown.prevent="selectPart(index, item)" :class="['px-3 py-2 cursor-pointer border-b border-line last:border-0 text-xs flex justify-between', row.highlightedIndex === i ? 'bg-accent/10' : 'hover:bg-surface-raised']">
                    <div>
                      <span class="font-bold text-primary block truncate max-w-[150px]">{{ item.name }}</span>
                      <span class="font-mono text-[10px] text-muted">{{ item.oem }}</span>
                    </div>
                    <span class="text-muted font-mono">Stock: {{ item.stock }}</span>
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
              <span v-if="row.part">{{ row.part.stock }}</span>
              <span v-else>-</span>
            </td>
            
            <!-- 4. 实际数量输入 -->
            <td class=" px-2">
              <input
                :ref="el => setQtyRef(el, index)"
                v-model.number="row.actual_qty"
                @keydown="handleQtyKeydown($event, index)"
                @focus="handleFocus(index)"
                type="number" min="0"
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
                +{{ getDiff(row) }}
              </span>
              <span v-else class="text-danger bg-danger/10 px-2 py-0.5 rounded border border-danger/20">
                {{ getDiff(row) }}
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
                :disabled="!row.part || row.actual_qty === null || row.actual_qty === '' || getDiff(row) === 0"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 底部右下角确认按钮 (完美对齐图3) -->
    <p class="mt-3 text-[11px] leading-relaxed text-muted">
      {{ $tv("Confirmar y enviar ajusta el stock al valor real. El motivo es obligatorio cuando hay diferencia.") }}
    </p>
    <div class="flex justify-end mt-4">
      <AppButton
        variant="primary"
        size="lg"
        write-action
        :loading="isSubmitting"
        :disabled="!hasChanges"
        @click="submitAudit"
      >
        {{ isSubmitting ? $tv('Enviando...') : localizeTemplate('Confirmar y Enviar Resultados ({count})', { count: validRowCount }) }}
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
import { useNotifications } from "../composables/useNotifications";
import AppButton from "./ui/AppButton.vue";

const { showToast } = useNotifications();
const submissionId = ref("");
const emit = defineEmits(["refresh-data"]);

const MAX_ROWS = 12;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);
const isSubmitting = ref(false);
let searchTimer;

// 初始化 12 行空白表格
const initRows = () => {
  const arr = [];
  for (let i = 0; i < MAX_ROWS; i++) {
    arr.push({ oemQuery: "", part: null, actual_qty: null, reason: "", searchResults: [], highlightedIndex: 0 });
  }
  return arr;
};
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
  
  const q = rows.value[index].oemQuery.trim().toLowerCase();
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

// 校验与提交状态
const validRowCount = computed(() => {
  return rows.value.filter(r => r.part && r.actual_qty !== null && r.actual_qty !== '' && getDiff(r) !== 0).length;
});
const hasChanges = computed(() => validRowCount.value > 0);

// 提交流程
const submitAudit = async () => {
  if (!hasChanges.value || isSubmitting.value) return;
  isSubmitting.value = true;
  
  const payload = rows.value
    .filter(r => r.part && r.actual_qty !== null && r.actual_qty !== '' && Number(r.actual_qty) >= 0)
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
      submissionId.value = "";
      showToast(localize("Inventario ajustado correctamente"), "success");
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
  const map = { oem: oemRefs, qty: qtyRefs, reason: reasonRefs };
  const refs = map[col];
  if (refs && refs.value[index]) {
    refs.value[index].focus();
    if (refs.value[index].select) refs.value[index].select();
  }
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
    focusCell('reason', index);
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
    if (index < MAX_ROWS - 1) focusCell('oem', index + 1);
  }
};

onMounted(() => {
  nextTick(() => oemRefs.value[0]?.focus());
});
</script>
