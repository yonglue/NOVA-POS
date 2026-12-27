<template>
  <div data-kb-ignore :class="embedded ? 'flex min-h-0 w-full flex-1 flex-col' : 'fixed inset-0 z-[80] flex items-center justify-center erp-modal-overlay p-3 md:p-6'" @click.self="!embedded && close()">
    <section :class="embedded ? 'flex min-h-0 w-full flex-1 flex-col' : 'flex max-h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-2xl'">
      
      <header v-if="!embedded" class="flex items-center justify-between border-b border-line bg-surface-raised/50 px-6 py-4">
        <div>
          <h2 class="text-lg font-black text-primary">{{ dialogTitle }}</h2>
          <p class="mt-1 text-xs text-muted">{{ $tv("Escanee el código o busque por producto y presione Enter.") }}</p>
        </div>
        <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="close" />
      </header>

      <div :class="embedded ? 'flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs' : 'flex min-h-0 flex-1 flex-col overflow-hidden'">

        <div :class="embedded ? 'flex min-h-0 flex-1 flex-col' : 'flex min-h-0 flex-1 flex-col overflow-hidden p-4 md:p-5'">
          <BaseTable
            fill
            embedded
            class="text-sm"
            :columns="batchColumns"
            :data="rows"
            row-key="__key"
            min-width="min-w-[1040px]"
            :sticky-first-column="false"
            :is-row-active="(row) => rows.indexOf(row) === activeRowIndex"
            :empty-text="$tv('Sin líneas')"
          >
            <template #cell-index="{ index }">
              <span class="font-mono text-muted">{{ index + 1 }}</span>
            </template>

            <!-- 1. Código 列 -->
            <template #cell-code="{ row, index }">
              <input
                :ref="el => setCodeRef(el, index)"
                v-model="row.codeQuery"
                @input="handleInput(index)"
                @keydown="handleCodeKeydown($event, index)"
                @focus="handleCodeFocus(index)"
                type="text"
                :placeholder="$tv('Buscar código o nombre')"
                class="erp-cell-input font-semibold"
              />

              <div v-if="activeDropdownIndex === index && (row.searchResults.length > 0 || row.searching || row.searchError || row.searchTouched)" class="fixed z-[70] bg-surface border border-line rounded-lg shadow-xl overflow-hidden" :style="dropdownStyle">
                <ul v-if="row.searchResults.length > 0" class="overflow-y-auto" :style="dropdownListStyle">
                  <li v-for="(item, i) in row.searchResults" :key="item.id" @mousedown.prevent="selectPart(index, item)" :class="['px-3 py-2 cursor-pointer border-b border-line last:border-0 text-xs flex items-center justify-between gap-3', row.highlightedIndex === i ? 'bg-accent/10' : 'hover:bg-surface-raised']"
                    :data-batch-row="index"
                    :data-idx="i">
                    <div class="min-w-0">
                      <span class="font-bold text-primary block truncate">{{ item.name }}</span>
                      <span class="font-mono text-[10px] text-muted">{{ item.code }}</span>
                    </div>
                    <span class="shrink-0 font-mono text-[10px] text-muted">{{ $tv('Stock') }}: {{ formatQty(item.stock) }}</span>
                  </li>
                </ul>
                <p v-else-if="row.searching" class="px-3 py-3 text-xs text-muted">{{ $tv('Buscando...') }}</p>
                <p v-else-if="row.searchError" class="px-3 py-3 text-xs text-danger">{{ $tv('No se pudo buscar. Intente de nuevo.') }}</p>
                <p v-else class="px-3 py-3 text-xs text-muted">{{ $tv('Sin resultados') }}</p>
                <p v-if="row.searchResults.length > 0" class="border-t border-line px-3 py-1.5 text-[10px] text-muted">
                  {{ row.searchResults.length }} / {{ row.searchTotal }} {{ $tv('resultados') }} · {{ $tv('Use ↑↓ y Enter') }}
                </p>
              </div>
            </template>

            <!-- 2. Producto -->
            <template #cell-product="{ row }">
              <div class="erp-cell-input flex items-center truncate font-semibold" :class="row.part ? 'text-primary' : 'text-muted'" :title="row.part?.name || ''">{{ row.part?.name || '—' }}</div>
            </template>

            <!-- 3. 库存只读 -->
            <template #cell-stock="{ row }">
              <div class="erp-cell-input flex items-center justify-center font-mono" :class="row.part && isInsufficient(row) ? 'text-danger font-bold' : 'text-muted'">
                {{ row.part ? formatQty(row.part.stock) : '-' }}
              </div>
            </template>

            <!-- 4. 数量列 -->
            <template #cell-quantity="{ row, index }">
              <input
                :ref="el => setQtyRef(el, index)"
                v-model.number="row.quantity"
                @keydown="handleQtyKeydown($event, index)"
                @focus="handleFocus(index)"
                type="number"
                :min="allowDecimalForRow(row) ? '0.001' : '1'"
                :step="qtyStep(allowDecimalForRow(row))"
                :inputmode="allowDecimalForRow(row) ? 'decimal' : 'numeric'"
                placeholder="0"
                class="erp-cell-input text-center font-bold"
                :disabled="!row.part"
                @change="normalizeRowQty(row)"
              />
            </template>

            <!-- 5. 单位列 -->
            <template #cell-unit="{ row, index }">
              <select
                :ref="el => setUnitRef(el, index)"
                v-model="row.unit"
                @change="normalizeRowQty(row)"
                @keydown="handleUnitKeydown($event, index)"
                @focus="handleFocus(index)"
                class="erp-cell-input font-bold text-secondary"
                :disabled="!row.part"
              >
                <option value="base">{{ $tv('Unidad') }}</option>
                <option v-if="row.part?.packaging_qty > 1" value="packaging">{{ localizeTemplate("Empaque (x{qty})", { qty: row.part.packaging_qty }) }}</option>
              </select>
            </template>

            <!-- 6. 价格列 -->
            <template #cell-unit_price="{ row, index }">
              <input
                :ref="el => setPriceRef(el, index)"
                v-model.number="row.unit_price"
                @keydown="handlePriceKeydown($event, index)"
                @focus="handleFocus(index)"
                type="number" step="0.01" placeholder="0.00"
                class="erp-cell-input text-right font-bold text-secondary"
                :disabled="!row.part"
              />
            </template>

            <!-- 7. 小计 -->
            <template #cell-subtotal="{ row }">
              <div class="erp-cell-input flex items-center justify-end font-mono font-bold text-accent">
                <span v-if="row.part">${{ formatMoney(lineTotal(row), { withSymbol: false }) }}</span>
                <span v-else>-</span>
              </div>
            </template>

            <!-- 8. 删除 -->
            <template #cell-remove="{ row, index }">
              <AppButton
                v-if="row.part"
                variant="danger-soft"
                size="xs"
                icon-only
                :icon="Trash2"
                :tooltip="$tv('Eliminar')"
                @click.stop="clearRow(index)"
              />
            </template>
          </BaseTable>
        </div>

        <div class="grid shrink-0 grid-cols-1 gap-3 border-t border-line bg-surface-raised/30 px-4 py-3 md:grid-cols-3">
          <div>
            <label class="mb-1 block text-[11px] font-bold uppercase text-secondary">{{ $tv('Motivo') }}</label>
            <select v-model="reason" class="h-9 w-full rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
              <option v-for="opt in reasonOptions" :key="opt.value" :value="opt.value">{{ $tv(opt.label) }}</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-[11px] font-bold uppercase text-secondary">{{ $tv('Proveedor / Nota') }}</label>
            <input v-model="reference" type="text" :placeholder="$tv('Referencia o comentario')" class="h-9 w-full rounded-lg border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent" />
          </div>
          <div>
            <label class="mb-1 block text-[11px] font-bold uppercase text-secondary">{{ $tv('Autorizado por') }}</label>
            <input v-model="authorizedBy" type="text" :placeholder="$tv('Ej: Gerente')" class="h-9 w-full rounded-lg border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent" />
          </div>
        </div>

        <footer class="flex shrink-0 flex-wrap items-center justify-between gap-4 border-t border-line bg-surface px-4 py-3">
          <div class="flex items-center">
            <span class="mr-3 text-sm font-bold text-secondary">{{ $tv('Total del movimiento') }}</span>
            <strong class="font-mono text-xl text-primary">${{ formatMoney(totalAmount, { withSymbol: false }) }}</strong>
          </div>
          <div class="flex gap-2">
            <AppButton v-if="!embedded" variant="secondary" size="lg" :disabled="isSubmitting" @click="close">
              {{ $tv("Cancelar") }}
            </AppButton>
            <AppButton variant="primary" size="lg" write-action :loading="isSubmitting" :disabled="!canSubmit" @click="submit">
              {{ isSubmitting ? 'Procesando...' : submitLabel }}
            </AppButton>
          </div>
        </footer>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch, nextTick } from "vue";
import { Trash2, X } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { localize, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import { formatMoney } from "../utils/money";
import { formatQty, qtyStep, normalizeQty } from "../utils/quantity";
import { useFixedDropdown } from "../composables/useFixedDropdown";

const props = defineProps({
  embedded: { type: Boolean, default: false },
  direction: { type: String, required: true, validator: (value) => ["IN", "OUT"].includes(value) },
});

const emit = defineEmits(["close", "submitted"]);
const { showToast } = useNotifications();

const MAX_ROWS = 12;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);

let rowSeq = 0;
const initRows = () => {
  const arr = [];
  for (let i = 0; i < MAX_ROWS; i++) {
    arr.push({
      __key: ++rowSeq,
      codeQuery: "",
      part: null,
      quantity: 1,
      unit: "base",
      unit_price: 0,
      searchResults: [],
      highlightedIndex: 0,
      searching: false,
      searchTouched: false,
      searchError: false,
      searchTotal: 0,
    });
  }
  return arr;
};
const rows = ref(initRows());

const batchColumns = computed(() => [
  { key: "index", label: "#", align: "center", headerClass: "px-4 w-12", cellClass: "px-4" },
  { key: "code", label: localize("Código"), headerClass: "px-2 w-56", cellClass: "px-2" },
  { key: "product", label: localize("Producto"), headerClass: "px-2 min-w-[220px]", cellClass: "px-2" },
  { key: "stock", label: localize("Stock"), align: "center", headerClass: "px-2 w-24", cellClass: "px-2" },
  { key: "quantity", label: localize("Cant."), align: "center", headerClass: "px-2 w-28", cellClass: "px-2" },
  { key: "unit", label: localize("Unidad"), headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "unit_price", label: localize("Precio"), align: "right", headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "subtotal", label: localize("Subtotal"), align: "right", headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "remove", label: "", align: "center", headerClass: "px-2 w-12", cellClass: "px-2" },
]);

// 定义所有输入框的 Ref
const codeRefs = ref([]);
const qtyRefs = ref([]);
const unitRefs = ref([]);
const priceRefs = ref([]);

const setCodeRef = (el, index) => { if (el) codeRefs.value[index] = el; };
const setQtyRef = (el, index) => { if (el) qtyRefs.value[index] = el; };
const setUnitRef = (el, index) => { if (el) unitRefs.value[index] = el; };
const setPriceRef = (el, index) => { if (el) priceRefs.value[index] = el; };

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

const authorizedBy = ref("");
const reason = ref("");
const reference = ref("");
const isSubmitting = ref(false);
// 每行独立防抖：共用一个 timer 会让后输入的行取消前一行的请求。
const searchTimers = new Map();
const SEARCH_LIMIT = 12;
const SEARCH_DEBOUNCE_MS = 250;

const inboundReasons = [
  { value: "MANUAL_RECEIPT", label: "Reposición manual" },
  { value: "CUSTOMER_RETURN", label: "Devolución de cliente" },
];
const outboundReasons = [
  { value: "DAMAGE", label: "Producto dañado" },
  { value: "INVENTORY_LOSS", label: "Pérdida de inventario" },
  { value: "SUPPLIER_RETURN", label: "Devolución a proveedor" },
];
const reasonOptions = computed(() => props.direction === "IN" ? inboundReasons : outboundReasons);
const dialogTitle = computed(() => props.direction === "IN" ? localize("Entrada por lote") : localize("Salida por lote"));
const submitLabel = computed(() => props.direction === "IN" ? localize("Confirmar entrada") : localize("Confirmar salida"));

const allowDecimalForRow = (row) =>
  row?.unit === "base" && Boolean(row?.part?.base_unit_allows_decimal);
const rowQtyMin = (row) => (allowDecimalForRow(row) ? 0.001 : 1);
const normalizeRowQty = (row) => {
  if (!row?.part) return;
  row.quantity = normalizeQty(row.quantity, {
    allowDecimal: allowDecimalForRow(row),
    min: rowQtyMin(row),
  });
};
const baseQuantity = (row) => {
  if (!row.part) return 0;
  const qty = normalizeQty(row.quantity, {
    allowDecimal: allowDecimalForRow(row),
    min: rowQtyMin(row),
  });
  return qty * (row.unit === "packaging" ? Number(row.part.packaging_qty) || 1 : 1);
};
const lineTotal = (row) => baseQuantity(row) * (Number(row.unit_price) || 0);
const isInsufficient = (row) => props.direction === "OUT" && row.part && baseQuantity(row) > Number(row.part.stock);

const totalAmount = computed(() => rows.value.reduce((sum, row) => sum + lineTotal(row), 0));
const hasInsufficientStock = computed(() => rows.value.some(isInsufficient));
const hasInvalidItem = computed(() =>
  rows.value.some((row) => {
    if (!row.part) return false;
    const qty = Number(row.quantity);
    const decimalOk = allowDecimalForRow(row) || Number.isInteger(qty);
    return !Number.isFinite(qty) || qty <= 0 || !decimalOk || Number(row.unit_price) < 0;
  }),
);

const canSubmit = computed(() => {
  const validRows = rows.value.filter(r => r.part);
  return validRows.length > 0 && !!reason.value && !hasInvalidItem.value && !hasInsufficientStock.value && !isSubmitting.value;
});

const close = () => { if (!isSubmitting.value) emit("close"); };

// 通用聚焦工具
const focusCell = (col, row) => {
  if (row < 0 || row >= MAX_ROWS) return;
  const map = { code: codeRefs, qty: qtyRefs, unit: unitRefs, price: priceRefs };
  const refs = map[col];
  if (refs && refs.value[row]) {
    refs.value[row].focus();
    if (refs.value[row].select) refs.value[row].select();
  }
};

const handleInput = (index) => {
  activeDropdownIndex.value = index;
  syncDropdownPosition(index);
  const row = rows.value[index];
  row.highlightedIndex = 0;
  row.searchTouched = true;
  row.searchError = false;

  const q = row.codeQuery.trim().toLowerCase();
  clearTimeout(searchTimers.get(index));
  if (!q) {
    row.searchResults = [];
    row.searching = false;
    row.searchTotal = 0;
    return;
  }

  row.searching = true;
  row.searchResults = [];
  searchTimers.set(
    index,
    setTimeout(async () => {
      try {
        const res = await apiFetch(`/api/products/search?q=${encodeURIComponent(q)}`);
        if (!res.ok) throw new Error(await readApiError(res));
        const data = await res.json();
        const list = Array.isArray(data) ? data : [];
        row.searchTotal = list.length;
        row.searchResults = list.slice(0, SEARCH_LIMIT);
      } catch (e) {
        console.error(e);
        row.searchResults = [];
        row.searchTotal = 0;
        row.searchError = true;
      } finally {
        row.searching = false;
        searchTimers.delete(index);
      }
    }, SEARCH_DEBOUNCE_MS),
  );
};

const handleFocus = (index) => { activeRowIndex.value = index; };

// 重新聚焦已输入过的编码框时，把结果重新弹出来（例如刚点过别处又点回来）。
const handleCodeFocus = (index) => {
  handleFocus(index);
  const row = rows.value[index];
  if (!row.part && row.codeQuery.trim()) handleInput(index);
};

const scrollHighlightIntoView = (index) => {
  nextTick(() => {
    const el = document.querySelector(
      `[data-batch-row="${index}"][data-idx="${rows.value[index].highlightedIndex}"]`,
    );
    if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
  });
};

const selectPart = (index, part) => {
  const isDuplicate = rows.value.some((r, i) => i !== index && r.part?.id === part.id);
  if (isDuplicate) {
    showToast(localize("Este producto ya está en la lista"), "warning");
    return;
  }
  rows.value[index].part = part;
  rows.value[index].codeQuery = part.code;
  rows.value[index].searchResults = [];
  rows.value[index].searching = false;
  rows.value[index].searchTouched = false;
  rows.value[index].searchError = false;
  rows.value[index].searchTotal = 0;
  activeDropdownIndex.value = -1;
  rows.value[index].unit_price = Number(part.cost_price) || 0;
  rows.value[index].quantity = 1;
  rows.value[index].unit = "base";
  
  nextTick(() => focusCell('qty', index));
};

const clearRow = (index) => {
  rows.value[index] = {
    __key: rows.value[index]?.__key ?? ++rowSeq,
    codeQuery: "",
    part: null,
    quantity: 1,
    unit: "base",
    unit_price: 0,
    searchResults: [],
    highlightedIndex: 0,
    searching: false,
    searchTouched: false,
    searchError: false,
    searchTotal: 0,
  };
  nextTick(() => focusCell('code', index));
};

// 1. Código 列按键逻辑
const handleCodeKeydown = (e, index) => {
  const hasResults = rows.value[index].searchResults.length > 0;
  const isDropdownOpen = activeDropdownIndex.value === index;

  if (e.key === "Enter") {
    e.preventDefault();
    if (isDropdownOpen && hasResults) {
      selectPart(index, rows.value[index].searchResults[rows.value[index].highlightedIndex]);
    } else {
      focusCell('qty', index);
    }
  } else if (e.key === "ArrowDown") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex < rows.value[index].searchResults.length - 1) {
        rows.value[index].highlightedIndex++;
        scrollHighlightIntoView(index);
      }
    } else {
      e.preventDefault();
      focusCell('code', index + 1);
    }
  } else if (e.key === "ArrowUp") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex > 0) {
        rows.value[index].highlightedIndex--;
        scrollHighlightIntoView(index);
      }
    } else {
      e.preventDefault();
      focusCell('code', index - 1);
    }
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    focusCell('qty', index);
  } else if (e.key === "ArrowLeft") {
    e.preventDefault(); // 最左侧，不动
  } else if (e.key === "Escape") {
    activeDropdownIndex.value = -1;
  }
};

// 2. 数量列按键逻辑
const handleQtyKeydown = (e, index) => {
  if (["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault(); // 阻止数字框自增/自减
    focusCell('qty', e.key === "ArrowUp" ? index - 1 : index + 1);
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    focusCell('unit', index);
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    focusCell('code', index);
  } else if (e.key === "Enter") {
    e.preventDefault();
    focusCell('unit', index);
  }
};

// 3. 单位列按键逻辑 (Select 元素)
const handleUnitKeydown = (e, index) => {
  // Select 的上下键默认会切换选项，不能拦截，只能拦截左右和回车
  if (e.key === "ArrowRight") {
    e.preventDefault();
    focusCell('price', index);
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    focusCell('qty', index);
  } else if (e.key === "Enter") {
    e.preventDefault();
    focusCell('price', index);
  }
};

// 4. 价格列按键逻辑
const handlePriceKeydown = (e, index) => {
  if (["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault(); // 阻止数字框自增/自减
    focusCell('price', e.key === "ArrowUp" ? index - 1 : index + 1);
  } else if (e.key === "ArrowRight") {
    e.preventDefault(); // 最右侧输入框，不动
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    focusCell('unit', index);
  } else if (e.key === "Enter") {
    e.preventDefault();
    // 回车跳下一行第一个格
    if (index < MAX_ROWS - 1) focusCell('code', index + 1);
  }
};

const submissionId = ref("");
const ensureSubmissionId = () => {
  if (!submissionId.value) {
    submissionId.value = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : Date.now().toString(36) + Math.random().toString(36).slice(2);
  }
  return submissionId.value;
};

// 提交流程
const submit = async () => {
  if (!canSubmit.value) return;
  isSubmitting.value = true;
  
  const finalItems = rows.value.filter(r => r.part).map(r => ({
    part_id: r.part.id,
    quantity: normalizeQty(r.quantity, {
      allowDecimal: allowDecimalForRow(r),
      min: rowQtyMin(r),
    }),
    unit: r.unit,
    unit_price: Number(r.unit_price)
  }));

  try {
    const response = await apiFetch("/api/inventory/batch-movements", {
      method: "POST",
      requestId: ensureSubmissionId(),
      body: JSON.stringify({
        direction: props.direction,
        reason: reason.value,
        authorized_by: authorizedBy.value,
        reference: reference.value,
        items: finalItems,
      }),
    });
    if (!response.ok) {
      showToast(await readApiError(response), "error");
      return;
    }
    const result = await response.json();
    submissionId.value = "";
    showToast(`${localize("Movimiento de inventario guardado.")} ${result.batch_no || ""}`, "success");
    // 清空已提交的行，避免用旧快照继续出库造成超卖；保留 Motivo/Autorizado，
    // 清掉本次的 Referencia，方便连续录入下一批。
    rows.value = initRows();
    reference.value = "";
    activeRowIndex.value = 0;
    activeDropdownIndex.value = -1;
    nextTick(() => focusCell("code", 0));
    window.dispatchEvent(new Event("erp:inventory-changed"));
    emit("submitted", result);
    emit("close");
  } catch (error) {
    showToast(localize("No se pudo guardar el movimiento de inventario."), "error");
  } finally {
    isSubmitting.value = false;
  }
};

watch(() => props.direction, (direction) => {
  reason.value = direction === "IN" ? inboundReasons[0].value : outboundReasons[0].value;
}, { immediate: true });

onMounted(() => {
  const draft = localStorage.getItem('batch_inventory_draft');
  if (draft) {
    try {
      const parsed = JSON.parse(draft);
      if (Array.isArray(parsed) && parsed.length > 0) {
        parsed.forEach((item, i) => {
          if (i < MAX_ROWS) {
            rows.value[i] = {
              ...rows.value[i],
              ...item,
              codeQuery: item.part?.code || "",
              searchResults: [],
              highlightedIndex: 0,
              searching: false,
              searchTouched: false,
              searchError: false,
              searchTotal: 0,
            };
          }
        });
      }
    } catch (e) {
      console.error("Failed to parse draft", e);
    }
  }
  // 光标直接落在第一行编码框：扫码枪/键盘不用先点一下输入框。
  nextTick(() => codeRefs.value[0]?.focus());
});

onBeforeUnmount(() => {
  searchTimers.forEach((timer) => clearTimeout(timer));
  searchTimers.clear();
});
</script>
