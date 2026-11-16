<!-- src/components/InventoryAuditView.vue -->
<template>
  <!-- 复刻 Ajustes de Precios 的外层容器 -->
  <div class="space-y-4 max-w-[96rem] mx-auto pb-24 relative">
    
    <!-- 纯表格区域 -->
    <div class="bg-surface rounded-xl border border-line shadow-xs overflow-x-auto">
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="bg-surface-raised text-xs text-muted uppercase">
            <th class="py-3 px-4 w-12 text-center border-r border-line">#</th>
            <th class="py-3 px-4 border-r border-line w-56">OEM</th>
            <th class="py-3 px-4 border-r border-line">{{ $tv('Producto') }}</th>
            <th class="py-3 px-4 text-center border-r border-line w-32">{{ $tv('Stock Sistema') }}</th>
            <th class="py-3 px-4 text-center border-r border-line w-32">{{ $tv('Cant. Real') }}</th>
            <th class="py-3 px-4 text-center border-r border-line w-32">{{ $tv('Diferencia') }}</th>
            <th class="py-3 px-4 w-56">{{ $tv('Motivo (Opcional)') }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line text-sm">
          <tr v-for="(row, index) in rows" :key="index" :class="index === activeRowIndex ? 'bg-accent/5' : ''">
            <td class="py-1 px-4 text-center font-mono text-muted border-r border-line">{{ index + 1 }}</td>
            
            <!-- 1. OEM 搜索输入框 -->
            <td class="py-1 px-2 border-r border-line relative">
              <input
                :ref="el => setOemRef(el, index)"
                v-model="row.oemQuery"
                @input="handleInput(index)"
                @keydown="handleOemKeydown($event, index)"
                @focus="handleFocus(index)"
                type="text"
                :placeholder="$tv('Buscar OEM...')"
                class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-sm font-mono font-bold text-primary placeholder-slate-300"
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
            <td class="py-1 px-4 border-r border-line text-secondary truncate max-w-[200px]">
              <span v-if="row.part">{{ row.part.name }}</span>
              <span v-else class="text-slate-300 italic text-xs">{{ $tv('Esperando...') }}</span>
            </td>
            
            <!-- 3. 系统库存 -->
            <td class="py-1 px-4 border-r border-line text-center font-mono text-muted">
              <span v-if="row.part">{{ row.part.stock }}</span>
              <span v-else>-</span>
            </td>
            
            <!-- 4. 实际数量输入 -->
            <td class="py-1 px-2 border-r border-line">
              <input
                :ref="el => setQtyRef(el, index)"
                v-model.number="row.actual_qty"
                @keydown="handleQtyKeydown($event, index)"
                @focus="handleFocus(index)"
                type="number" min="0"
                placeholder="0"
                class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-center text-sm font-mono font-bold text-primary placeholder-slate-300"
                :disabled="!row.part"
              />
            </td>
            
            <!-- 5. 差异计算 -->
            <td class="py-1 px-4 border-r border-line text-center font-mono font-black">
              <span v-if="!row.part || row.actual_qty === null || row.actual_qty === ''" class="text-muted">-</span>
              <span v-else-if="getDiff(row) === 0" class="text-muted">0</span>
              <span v-else-if="getDiff(row) > 0" class="text-emerald-600 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-100">
                +{{ getDiff(row) }}
              </span>
              <span v-else class="text-rose-600 bg-rose-500/10 px-2 py-0.5 rounded border border-rose-100">
                {{ getDiff(row) }}
              </span>
            </td>
            
            <!-- 6. 原因输入 -->
            <td class="py-1 px-2">
              <input
                :ref="el => setReasonRef(el, index)"
                v-model="row.reason"
                @keydown="handleReasonKeydown($event, index)"
                @focus="handleFocus(index)"
                type="text"
                :placeholder="$tv('Ej: Producto dañado...')"
                class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-xs text-secondary placeholder-slate-300"
                :disabled="!row.part || row.actual_qty === null || row.actual_qty === '' || getDiff(row) === 0"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 底部右下角确认按钮 (完美对齐图3) -->
    <div class="flex justify-end mt-4">
      <button @click="submitAudit" :disabled="!hasChanges || isSubmitting" class="px-8 py-3 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold text-sm shadow-sm transition-all disabled:opacity-50">
        {{ isSubmitting ? $tv('Enviando...') : localizeTemplate('Confirmar y Enviar Resultados ({count})', { count: validRowCount }) }}
      </button>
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
import { localizeTemplate } from "../composables/useI18n";
import { ref, computed, onMounted, nextTick } from "vue";
import { apiFetch, readApiError } from "../utils/api"; 
import { useNotifications } from "../composables/useNotifications";

const { showToast } = useNotifications();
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
    showToast("Este producto ya está en la lista", "warning");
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
    .filter(r => r.part && r.actual_qty !== null && r.actual_qty !== '' && getDiff(r) !== 0)
    .map(r => ({
      part_id: r.part.id,
      actual_stock: Number(r.actual_qty),
      reason: r.reason || ""
    }));

  try {
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      body: JSON.stringify({ items: payload })
    });
    if (res.ok) {
      showToast("Inventario ajustado correctamente", "success");
      rows.value = initRows(); // 提交成功后清空表格
      activeRowIndex.value = 0;
      nextTick(() => oemRefs.value[0]?.focus());
      emit("refresh-data");
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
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
