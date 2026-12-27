<template>
  <div data-kb-ignore class="flex h-[calc(100vh-180px)] min-h-[460px] w-full min-w-0 flex-col gap-5">
    <!-- 顶部工具栏：与 Productos、库存其他页签统一 -->
    <div class="shrink-0 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4">
      <AppSegmented
        :model-value="activeTab"
        :items="adjustTabs"
        size="sm"
        :aria-label="$tv('Ajustes de precios')"
        @update:model-value="activeTab = $event"
      />
      <p class="max-w-[620px] text-[11px] leading-relaxed text-muted">
        {{ $tv('Los ajustes de precio solo modifican el precio de lista; mayorista y especial no se recalculan.') }}
      </p>
    </div>

    <!-- ========================================== -->
    <!-- Tab 1: Excel 极速录入 -->
    <!-- ========================================== -->
    <div v-if="activeTab === 'seleccion'" class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
      <div class="flex min-h-0 flex-1 flex-col">
        <BaseTable
          fill
          embedded
          class="text-sm"
          :columns="adjustColumns"
          :data="rows"
          row-key="__key"
          min-width="min-w-[900px]"
          :sticky-first-column="false"
          :is-row-active="(row) => rows.indexOf(row) === activeRowIndex"
          :empty-text="localize('Sin líneas')"
        >
          <template #cell-index="{ index }">
            <span class="font-mono text-muted">{{ index + 1 }}</span>
          </template>

          <!-- Código 输入框（带下拉预览） -->
          <template #cell-code="{ row, index }">
            <input
              :ref="el => setCodeRef(el, index)"
              v-model="row.codeQuery"
              @input="handleInput(index)"
              @keydown="handleCodeKeydown($event, index)"
              @focus="handleFocus(index)"
              type="text"
              :placeholder="$tv('Buscar código...')"
              class="erp-cell-input font-bold"
            />

            <div v-if="activeDropdownIndex === index && row.searchResults.length > 0" class="fixed z-[70] bg-surface border border-line rounded-lg shadow-xl overflow-hidden" :style="dropdownStyle">
              <ul class="overflow-y-auto" :style="dropdownListStyle">
                <li
                  v-for="(item, i) in row.searchResults"
                  :key="item.id"
                  @mousedown.prevent="selectPart(index, item)"
                  :class="['px-3 py-2 cursor-pointer border-b border-line last:border-0 text-xs flex justify-between', row.highlightedIndex === i ? 'bg-accent/10' : 'hover:bg-surface-raised']"
                >
                  <div class="min-w-0">
                    <span class="font-bold text-primary block truncate">{{ item.name }}</span>
                    <span class="font-mono text-[10px] text-muted">{{ item.code }}</span>
                  </div>
                  <span class="shrink-0 text-accent font-mono">${{ formatMoney(item.price, { withSymbol: false }) }}</span>
                </li>
              </ul>
            </div>
          </template>

          <template #cell-product="{ row }">
            <div class="erp-cell-input flex items-center truncate" :class="row.part ? 'text-primary font-semibold' : 'text-muted'" :title="row.part?.name || ''">{{ row.part ? row.part.name : '—' }}</div>
          </template>

          <template #cell-current_price="{ row }">
            <div class="erp-cell-input flex items-center justify-end font-mono text-muted">
              <span v-if="row.part">${{ formatMoney(row.part.price, { withSymbol: false }) }}</span>
              <span v-else>-</span>
            </div>
          </template>

          <template #cell-percent="{ row }">
            <div class="relative">
              <input
                v-model.number="row.percent"
                type="number"
                step="0.1"
                placeholder="0"
                :disabled="!row.part"
                class="erp-cell-input text-right font-bold text-accent"
                style="padding-right: 20px; -moz-appearance: textfield;"
                @input="applyRowPercent(row)"
              />
              <span class="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[11px] font-bold text-muted">%</span>
            </div>
          </template>

          <template #cell-new_price="{ row, index }">
            <input
              :ref="el => setPriceRef(el, index)"
              v-model.number="row.newPrice"
              @keydown="handlePriceKeydown($event, index)"
              @focus="handleFocus(index)"
              type="number"
              placeholder="0.00"
              class="erp-cell-input text-right font-bold text-success"
              :disabled="!row.part"
            />
          </template>
        </BaseTable>
      </div>

      <div class="flex shrink-0 justify-end border-t border-line bg-surface px-4 py-3">
        <AppButton variant="primary" size="lg" write-action :loading="isProcessing" :disabled="validRowCount === 0" @click="askConfirm('seleccion')">
          {{ isProcessing ? $tv('Aplicando...') : localizeTemplate('Confirmar y Aplicar Precios ({count})', { count: validRowCount }) }}
        </AppButton>
      </div>
    </div>

    <!-- ========================================== -->
    <!-- Tab 2: 批量分类调价 -->
    <!-- ========================================== -->
    <div v-if="activeTab === 'masivo'" class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
      <BaseTable
        embedded
        class="text-sm"
        :columns="masivoColumns"
        :data="masivoRows"
        row-key="id"
        min-width="min-w-[760px]"
        :sticky-first-column="false"
        :empty-text="localize('Sin datos')"
      >
        <template #cell-index>
          <span class="font-mono text-muted">1</span>
        </template>
        <template #cell-category>
          <select v-model="masivoForm.category" class="erp-cell-input font-bold">
            <option v-for="opt in categoryOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
          </select>
        </template>
        <template #cell-type>
          <select v-model="masivoForm.type" class="erp-cell-input font-bold text-secondary">
            <option value="percent">{{ $tv('% Porcentaje') }}</option>
            <option value="fixed">{{ $tv('$ Monto Fijo') }}</option>
          </select>
        </template>
        <template #cell-value>
          <input
            v-model.number="masivoForm.value"
            type="number"
            placeholder="0"
            class="erp-cell-input text-right font-bold text-success"
            style="-moz-appearance: textfield;"
            @keydown.enter.prevent="askConfirm('masivo')"
          />
        </template>
        <template #cell-affected>
          <span class="font-mono font-bold text-primary">{{ masivoAffectedCount }} items</span>
        </template>
      </BaseTable>

      <div class="flex shrink-0 justify-end border-t border-line bg-surface px-4 py-3">
        <AppButton variant="primary" size="lg" write-action :loading="isProcessing" :disabled="masivoAffectedCount === 0 || masivoForm.value === 0" @click="askConfirm('masivo')">
          {{ isProcessing ? $tv('Aplicando...') : $tv('Aplicar a toda la Categoría') + ' (' + masivoAffectedCount + ')' }}
        </AppButton>
      </div>
    </div>

    <!-- 确认弹窗 -->
    <ConfirmDialog
      write-action
      :visible="confirmVisible"
      :title="$tv('Confirmar Ajuste de Precios')"
      :message="confirmMessage"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Aplicar')"
      :is-danger="true"
      @cancel="confirmVisible = false"
      @confirm="executeAdjustment"
    />
  </div>
</template>

<script setup>
import AppButton from "../ui/AppButton.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import { ref, computed, onMounted, nextTick, watch } from "vue";
import BaseLabel from "../ui/BaseLabel.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import BaseInput from "../ui/BaseInput.vue";
import ConfirmDialog from "../ConfirmDialog.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS } from "../../utils/searchUtils";
import { List, Settings } from "lucide-vue-next";
import { useNotifications } from "../../composables/useNotifications";
import { localize, localizeTemplate } from "../../composables/useI18n";
import { useFixedDropdown } from "../../composables/useFixedDropdown";

const props = defineProps({
  partsList: { type: Array, default: () => [] },
});

const { showToast } = useNotifications();

const activeTab = ref("seleccion");
const adjustTabs = computed(() => [
  { value: "seleccion", label: localize("Modificar Selección"), icon: List },
  { value: "masivo", label: localize("Aplicar Ajuste Masivo"), icon: Settings },
]);

const isProcessing = ref(false);


const MAX_ROWS = 12;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);

let rowSeq = 0;
const initRows = () => {
  const arr = [];
  for (let i = 0; i < MAX_ROWS; i++) {
    arr.push({ __key: ++rowSeq, codeQuery: "", part: null, newPrice: null, percent: null, searchResults: [], highlightedIndex: 0 });
  }
  return arr;
};
const rows = ref(initRows());

const adjustColumns = computed(() => [
  { key: "index", label: "#", align: "center", headerClass: "px-4 w-12", cellClass: "px-4" },
  { key: "code", label: localize("Código"), headerClass: "px-2 w-56", cellClass: "px-2" },
  { key: "product", label: localize("Producto"), headerClass: "px-2", cellClass: "px-2" },
  { key: "current_price", label: localize("Precio de lista actual"), align: "right", headerClass: "px-2 w-32", cellClass: "px-2" },
  { key: "percent", label: localize("% Ajuste"), align: "right", headerClass: "px-2 w-28", cellClass: "px-2" },
  { key: "new_price", label: localize("Nuevo precio de lista"), align: "right", headerClass: "px-2 w-40 text-accent", cellClass: "px-2" },
]);

const masivoColumns = computed(() => [
  { key: "index", label: "#", align: "center", headerClass: "px-4 w-12", cellClass: "px-4" },
  { key: "category", label: localize("Categoría"), headerClass: "px-2 w-64", cellClass: "px-2" },
  { key: "type", label: localize("Tipo de Ajuste"), headerClass: "px-2 w-48", cellClass: "px-2" },
  { key: "value", label: localize("Valor"), headerClass: "px-2 w-40 text-accent", cellClass: "px-2" },
  { key: "affected", label: localize("Afectados"), align: "center", headerClass: "px-4", cellClass: "px-4" },
]);

const masivoRows = computed(() => [{ id: "masivo" }]);

const codeRefs = ref([]);
const priceRefs = ref([]);

const setCodeRef = (el, index) => { if (el) codeRefs.value[index] = el; };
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

const applyRowPercent = (row) => {
  if (!row.part || row.percent === "" || row.percent === null) return;
  const pct = Number(row.percent);
  if (!Number.isFinite(pct)) return;
  row.newPrice = Math.round((Number(row.part.price) || 0) * (1 + pct / 100) * 100) / 100;
};

const handleInput = (index) => {
  activeDropdownIndex.value = index;
  syncDropdownPosition(index);
  rows.value[index].highlightedIndex = 0;
  
  const q = rows.value[index].codeQuery.trim().toLowerCase();
  if (!q) {
    rows.value[index].searchResults = [];
    return;
  }
  
  rows.value[index].searchResults = filterBySmartSearch(
    props.partsList,
    q,
    PRODUCT_SEARCH_FIELDS,
    5,
  );
};

const handleFocus = (index) => {
  activeRowIndex.value = index;
};

const selectPart = (index, part) => {
  const isDuplicate = rows.value.some((r, i) => i !== index && r.part?.id === part.id);
  if (isDuplicate) {
    showToast(localize("Este producto ya está en la lista"), "warning");
    return;
  }
  rows.value[index].part = part;
  rows.value[index].codeQuery = part.code;
  rows.value[index].percent = null;
  rows.value[index].newPrice = null;
  rows.value[index].searchResults = [];
  activeDropdownIndex.value = -1;
  
  nextTick(() => {
    priceRefs.value[index]?.focus();
    priceRefs.value[index]?.select();
  });
};

const handleCodeKeydown = (e, index) => {
  const hasResults = rows.value[index].searchResults.length > 0;
  const isDropdownOpen = activeDropdownIndex.value === index;

  if (e.key === "Enter") {
    e.preventDefault();
    if (isDropdownOpen && hasResults) {
      selectPart(index, rows.value[index].searchResults[rows.value[index].highlightedIndex]);
    } else if (rows.value[index].part) {
      priceRefs.value[index]?.focus();
      priceRefs.value[index]?.select();
    }
  } else if (e.key === "ArrowDown") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex < rows.value[index].searchResults.length - 1) rows.value[index].highlightedIndex++;
    } else {
      e.preventDefault();
      if (index < MAX_ROWS - 1) codeRefs.value[index + 1]?.focus();
    }
  } else if (e.key === "ArrowUp") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex > 0) rows.value[index].highlightedIndex--;
    } else {
      e.preventDefault();
      if (index > 0) codeRefs.value[index - 1]?.focus();
    }
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    if (rows.value[index].part) {
      priceRefs.value[index]?.focus();
      priceRefs.value[index]?.select();
    }
  } else if (e.key === "Escape") {
    activeDropdownIndex.value = -1;
  }
};

const handlePriceKeydown = (e, index) => {
  if (["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault();
    if (e.key === "ArrowUp" && index > 0) {
      priceRefs.value[index - 1]?.focus();
      priceRefs.value[index - 1]?.select();
    } else if (e.key === "ArrowDown" && index < MAX_ROWS - 1) {
      priceRefs.value[index + 1]?.focus();
      priceRefs.value[index + 1]?.select();
    }
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    codeRefs.value[index]?.focus();
    codeRefs.value[index]?.select();
  } else if (e.key === "Enter") {
    e.preventDefault();
    // 回车自动跳下一行 Código
    if (index < MAX_ROWS - 1) codeRefs.value[index + 1]?.focus();
  }
};

const validRowCount = computed(() => {
  return rows.value.filter(r => r.part && r.newPrice !== null && r.newPrice !== "" && Number(r.newPrice) >= 0).length;
});

const masivoForm = ref({ category: "ALL", type: "percent", value: 0 });
const categoryOptions = computed(() => {
  const cats = Array.from(new Set(props.partsList.map(p => p.category || "General")));
  return [{ label: localize("Todas las Categorías"), value: "ALL" }, ...cats.map(c => ({ label: c, value: c }))];
});

const masivoAffectedCount = computed(() => {
  if (masivoForm.value.category === "ALL") return props.partsList.length;
  return props.partsList.filter(p => (p.category || "General") === masivoForm.value.category).length;
});

const getAdjustmentText = (formObj) => {
  if (formObj.value === 0) return "";
  return formObj.type === "percent" ? `${formObj.value > 0 ? '+' : ''}${formObj.value}%` : `${formObj.value > 0 ? '+' : ''}$${formObj.value}`;
};

const confirmVisible = ref(false);
const confirmMode = ref("");
const confirmMessage = computed(() => {
  if (confirmMode.value === "masivo") {
    return `¿Está seguro de aplicar un ajuste de ${getAdjustmentText(masivoForm.value)} a los ${masivoAffectedCount.value} productos de la categoría "${masivoForm.value.category}"?`;
  } else {
    return `¿Está seguro de guardar los nuevos precios para los ${validRowCount.value} productos seleccionados?`;
  }
});

const askConfirm = (mode) => {
  confirmMode.value = mode;
  confirmVisible.value = true;
};


const executeAdjustment = async () => {
  confirmVisible.value = false;
  isProcessing.value = true;
  const mode = confirmMode.value;
  
  try {
    let payload = {};
    if (mode === "masivo") {
      payload = { category: masivoForm.value.category, type: masivoForm.value.type, value: masivoForm.value.value };
    } else {
      const finalCustomPrices = {};
      rows.value.forEach(row => {
        if (row.part && row.newPrice !== null && row.newPrice !== "") {
          finalCustomPrices[row.part.id] = row.newPrice;
        }
      });
      payload = { custom_prices: finalCustomPrices, type: "custom", value: 0 };
    }

    const res = await apiFetch("/api/products/batch-price", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      const data = await res.json();
      showToast(localizeTemplate("Ajuste aplicado a {n} productos", { n: data.updated }), "success");
      if (mode === "masivo") {
        masivoForm.value.value = 0;
      } else {
        rows.value = initRows();
        activeRowIndex.value = 0;
        activeDropdownIndex.value = -1;
        nextTick(() => codeRefs.value[0]?.focus());
      }
        } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProcessing.value = false;
  }
};

onMounted(() => {
  nextTick(() => codeRefs.value[0]?.focus());
});
</script>
<style scoped>
input[type="number"]::-webkit-inner-spin-button,
input[type="number"]::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
input[type="number"] {
  -moz-appearance: textfield;
}
</style>
