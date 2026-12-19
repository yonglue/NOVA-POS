<template>
  <div class="relative flex min-h-0 w-full flex-1 flex-col overflow-hidden rounded-xl border border-line bg-surface">
    <div
      ref="containerRef"
      @scroll.passive="handleScroll"
      :class="{ 'is-scrolling': isScrolling }"
      class="flex-1 flex flex-col overflow-y-auto overflow-x-auto relative custom-scrollbar w-full min-h-0"
    >
    <!--
      成品行为像一张“可编辑的发票明细纸”：
      空白行永远铺满可视区，每行第一列就是扫码/搜索入口。
    -->
    <table
      data-testid="cart-table"
      class="w-full text-left border-collapse table-fixed"
      style="min-width: 1200px"
    >
      <thead class="sticky top-0 bg-surface-muted z-20">
        <tr class="border-b border-line text-secondary text-[11px] font-extrabold uppercase tracking-wider h-[40px]">
          <th class="w-[48px] px-1 text-center">#</th>
          <th class="w-[156px] px-2 text-left">{{ $tv('Código') }}</th>
          <th class="px-2 text-left">{{ $tv('Producto') }}</th>
          <th class="w-[176px] px-2 text-center">{{ $tv('Cant.') }}</th>
          <th class="w-[184px] px-2 text-center">{{ $tv('Unidad') }}</th>
          <th class="w-[140px] px-2 text-center">
            <span class="inline-flex items-center justify-center gap-1">{{ $tv('Precio') }}<span v-if="!isRetail" class="pos-keycap rounded border border-line bg-surface-raised px-1 font-mono text-[9px] font-black leading-[12px] text-muted">F4</span></span>
          </th>
          <th v-if="!isRetail" class="w-[104px] px-1 text-center">{{ $tv('Tarifa') }}</th>
          <th class="w-[176px] px-3 text-right">{{ $tv('Subtotal') }}</th>
          <th class="w-[48px] px-1 text-center">
            <span class="sr-only">{{ $tv('Acciones') }}</span>
          </th>
        </tr>
      </thead>
      <tbody class="text-sm font-medium">
        <tr
          v-for="(row, index) in displayRows"
          :key="row._key"
          :data-row-index="index"
          :class="[
            'pos-line-row border-b border-line/40 transition-colors',
            index % 2 === 1 ? 'pos-line-even' : '',
            row.oem && cartIndexFor(row) === selectedCartIndex
              ? 'pos-line-selected'
              : 'hover:bg-accent/[0.03]',
          ]"
          @click="handleRowClick(row, index)"
        >
          <td class="px-2 text-center text-muted text-[12px] font-mono">
            {{ index + 1 }}
          </td>

          <!-- 商品号码：独立输入框 -->
          <td class="px-2">
            <button
              v-if="row.oem"
              :ref="(el) => setCodeButtonRef(row._key, el)"
              type="button"
              class="field-box h-[34px] w-full text-left outline-none px-2 font-mono font-bold uppercase text-primary truncate"
              @click.stop="selectFilledRow(row)"
              @keydown="handleFilledCodeKeydown($event, row)"
            >
              {{ row.oem }}
            </button>
            <div v-else class="relative">
              <Search :size="14" class="absolute left-2 top-1/2 -translate-y-1/2 text-muted pointer-events-none" />
              <input
                :ref="(el) => setCodeInputRef(row._key, el)"
                v-model="row._codeQuery"
                type="text"
                :data-testid="index === firstEmptyIndex ? 'pos-search-input' : null"
                :placeholder="$tv('Buscar código...')"
                autocomplete="off"
                spellcheck="false"
                class="field-box h-[34px] w-full outline-none pl-7 pr-2 text-[13px] font-semibold text-primary placeholder:text-muted placeholder:font-medium"
                @focus="handleSearchFocus(row, 'code', $event)"
                @input="handleSearchInput(row, 'code', $event)"
                @blur="handleSearchBlur(row, 'code')"
                @keydown="handleSearchKeydown($event, row, index, 'code')"
              />
            </div>
          </td>

          <!-- 商品介绍：独立输入框 -->
          <td class="px-2">
            <div v-if="row.oem" class="group relative">
              <button
                type="button"
                class="field-box h-[34px] w-full text-left outline-none px-2 flex items-center text-[13px] font-semibold leading-[16px] text-primary"
                :title="row.name"
                @click.stop="selectFilledRow(row)"
                @keydown="handleFilledCodeKeydown($event, row)"
              >
                <span class="line-clamp-2 w-full">{{ row.name }}</span>
              </button>
            </div>
            <div v-else class="relative">
              <input
                :ref="(el) => setDescInputRef(row._key, el)"
                v-model="row._descQuery"
                type="text"
                autocomplete="off"
                spellcheck="false"
                class="field-box h-[34px] w-full outline-none px-2 text-[13px] text-primary placeholder:text-muted placeholder:font-medium"
                @focus="handleSearchFocus(row, 'desc', $event)"
                @input="handleSearchInput(row, 'desc', $event)"
                @blur="handleSearchBlur(row, 'desc')"
                @keydown="handleSearchKeydown($event, row, index, 'desc')"
              />
            </div>
          </td>

          <td class="px-2 text-center">
            <!-- 数量与库存不足提示收进同一个容器，与 Unidad 的水平样式对齐。 -->
            <div
              v-if="row.oem"
              class="qty-combo h-[34px] w-full"
              :class="{ 'is-low': isLowStock(row) }"
            >
              <input
                :ref="(el) => setCellRef(`${row._key}:qty`, el)"
                v-model.number="row.quantity"
                @focusin="emitSelect(row)"
                @focus="$event.target.select()"
                @change="commitRow(row)"
                @keydown="handleCellKeydown($event, row, 'qty')"
                type="number"
                :min="row.unit_code === 'base' && row.base_unit_allows_decimal ? '0.001' : '1'"
                :step="qtyStep(row.unit_code === 'base' && row.base_unit_allows_decimal)"
                :inputmode="row.unit_code === 'base' && row.base_unit_allows_decimal ? 'decimal' : 'numeric'"
                class="qty-combo-input h-full min-w-0 flex-1 px-1 text-center font-mono font-black outline-none text-sm no-spinner"
                :class="isLowStock(row) ? 'text-danger' : 'text-primary'"
                :title="isLowStock(row) ? $tv('Stock insuficiente') : ''"
              />
              <span
                v-if="isLowStock(row)"
                class="qty-combo-warn shrink-0 px-1.5"
                data-testid="pos-line-low-stock"
              >
                {{ $tv('Stock insuficiente') }}
              </span>
            </div>
            <span v-else class="font-mono text-sm text-muted/60">1</span>
          </td>

          <td class="px-2 text-center">
            <!-- 单位选择 + 换算收进同一个容器，水平排布，避免行高被撑开。 -->
            <div
              v-if="row.oem && hasPackagingUnit(row)"
              class="unit-combo h-[34px] w-full"
            >
              <div class="relative w-1/2 shrink-0">
                <select
                  :ref="(el) => setCellRef(`${row._key}:unit`, el)"
                  v-model="row.unit_code"
                  @focusin="emitSelect(row)"
                  @change="changeUnit(row)"
                  @keydown="handleCellKeydown($event, row, 'unit')"
                  class="unit-combo-select h-full w-full pl-2 pr-5 text-center font-bold text-sm text-primary outline-none cursor-pointer appearance-none"
                >
                  <option
                    v-for="opt in unitOptions(row)"
                    :key="opt.value"
                    :value="opt.value"
                    class="bg-surface text-primary"
                  >
                    {{ opt.label }}
                  </option>
                </select>
                <ChevronDown :size="15" class="absolute right-1 top-1/2 -translate-y-1/2 text-muted pointer-events-none" />
              </div>
              <span
                v-if="row.unit_code !== 'base'"
                class="unit-combo-conv min-w-0 flex-1 px-1.5"
                :title="`${formatQty(rowBaseQty(row))} ${baseUnitLabel(row)}`"
                data-testid="pos-line-unit-conversion"
              >
                <span class="unit-combo-conv-text">{{ formatQty(rowBaseQty(row)) }} {{ baseUnitLabel(row) }}</span>
              </span>
            </div>
            <span v-else-if="row.oem" class="cell-readonly text-xs font-bold text-primary">
              {{ baseUnitLabel(row) }}
            </span>
            <span v-else class="inline-flex items-center justify-center text-xs font-semibold text-muted">
              {{ $tv('Unidad') }}
            </span>
          </td>

          <td class="px-2 text-center">
            <span
              v-if="row.oem && isRetail"
              class="cell-readonly font-mono text-sm font-bold text-primary"
              :title="$tv('Precio fijado por la tarifa Detal')"
            >
              {{ formatMoney(row.price, { withSymbol: false }) }}
            </span>
            <input
              v-else-if="row.oem"
              :ref="(el) => setCellRef(`${row._key}:price`, el)"
              v-model.number="row.price"
              @focusin="emitSelect(row)"
              @focus="$event.target.select()"
              @change="commitRow(row)"
              @keydown="handleCellKeydown($event, row, 'price')"
              type="number"
              min="0"
              step="0.01"
              class="cell-input h-[34px] w-full px-1 text-center font-mono font-bold text-primary outline-none text-sm no-spinner"
            />
            <span v-else class="font-mono text-sm text-muted/60">0</span>
          </td>

          <td v-if="!isRetail" class="px-1 text-center">
            <div v-if="row.oem" class="relative">
              <select
                v-model="row.price_tier"
                :data-testid="`pos-line-tier-${index}`"
                @focusin="emitSelect(row)"
                @change="applyRowTier(row)"
                class="cell-input h-[34px] w-full pl-1 pr-4 text-center font-bold text-[11px] text-primary outline-none cursor-pointer appearance-none"
              >
                <option v-for="tier in PRICE_TIERS" :key="tier" :value="tier" class="bg-surface text-primary">
                  {{ tier }}
                </option>
              </select>
              <ChevronDown :size="12" class="absolute right-1 top-1/2 -translate-y-1/2 text-muted pointer-events-none" />
            </div>
            <span v-else class="text-xs text-muted/50">–</span>
          </td>

          <td class="px-3 text-right">
            <span
              v-if="row.oem"
              class="block font-mono font-bold text-primary text-[13px] leading-tight"
              :title="props.discountPercent > 0
                ? `${$tv('Precio lista')}: $${formatMoney(Number(row.price) * Number(row.quantity), { withSymbol: false })} · ${$tv('Descuento')} ${formatNumber(Number(props.discountPercent), 2)}%`
                : ''"
            >
              {{ formatBs(lineTotal(row), props.bcvRate) }}
              <span class="block text-[10px] font-bold text-muted">
                {{ formatMoney(lineTotal(row), { withSymbol: false }) }}
              </span>
            </span>
            <span v-else class="font-mono text-sm text-muted/50">–</span>
          </td>

          <!-- 行操作：固定在最右侧 -->
          <td class="px-1 text-center">
            <button
              v-if="row.oem"
              type="button"
              data-testid="pos-line-delete"
              class="inline-flex h-8 w-8 items-center justify-center rounded-md text-danger transition-colors hover:bg-danger/15 hover:text-danger focus:outline-none focus-visible:ring-2 focus-visible:ring-danger/50"
              :title="$tv('Quitar producto') + ' · Ctrl + Delete'"
              :aria-label="$tv('Quitar producto')"
              @click.stop="clearRow(row)"
            >
              <Trash2 :size="16" />
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <!-- 搜索候选：Teleport 到 body，避免被表格滚动容器裁切 -->
    <Teleport to="body">
      <div
        v-if="activeSearchKey && activeSearchQuery"
        ref="dropdownListRef"
        :style="dropdownStyle"
        data-testid="pos-search-results"
        class="fixed z-[95] max-h-[320px] overflow-y-auto rounded-xl border border-line bg-surface shadow-2xl custom-scrollbar"
      >
        <button
          v-for="(part, resultIndex) in searchResults"
          :key="part.id ?? `${part.oem}-${resultIndex}`"
          type="button"
          class="search-item min-h-[52px] w-full px-4 py-3 text-left flex items-start justify-between gap-4 border-b border-line/40 last:border-b-0 transition-colors"
          :class="resultIndex === activeSearchIndex ? 'bg-accent/10' : 'hover:bg-accent/5'"
          @mousedown.prevent
          @click="choosePart(part, 'qty')"
          @mouseenter="activeSearchIndex = resultIndex"
        >
          <span class="min-w-0">
            <span class="block font-mono font-bold text-[12px] text-primary truncate">{{ part.oem }}</span>
            <span class="block text-[14px] font-semibold text-secondary truncate mt-0.5">{{ part.name }}</span>
          </span>
          <span class="shrink-0 text-right">
            <span class="block font-mono text-[12px] font-bold text-primary">
              {{ formatBs(searchUnitPrice(part), props.bcvRate) }}
              <span class="text-[9px] font-semibold text-muted">/ {{ suggestedUnit(part).label }}</span>
              <span v-if="Number(props.discountPercent) > 0" class="ml-1 text-[9px] text-accent">-{{ formatNumber(Number(props.discountPercent), 2) }}%</span>
            </span>
            <span class="block text-[11px] font-semibold mt-0.5" :class="Number(part.stock) > 0 ? 'text-muted' : 'text-danger'">
              Stock {{ formatStockBreakdown(part) }}
            </span>
          </span>
        </button>
        <div v-if="!searchResults.length" class="px-3 py-3 text-xs text-muted">
          {{ $tv('Sin resultados') }}
        </div>
        <div class="px-3 py-1.5 text-[10px] font-semibold text-muted border-t border-line/40 bg-surface-raised/60">
          ↑↓ {{ $tv('Seleccionar') }} · Enter {{ $tv('Agregar') }} · Tab {{ $tv('Cantidad') }}
        </div>
      </div>
    </Teleport>
    </div>

    <!-- 主内容大框左下角：整单行数与总单位数 -->
    <div
      v-if="cartItemCount > 0"
      data-testid="pos-cart-counts"
      class="pointer-events-none absolute bottom-2.5 left-3 z-30 inline-flex items-center rounded-lg border border-line bg-surface-raised/95 px-2.5 py-1.5 font-mono text-[13px] font-black leading-none text-primary shadow-sm backdrop-blur-sm"
    >
      {{ cartItemCount }} {{ $tv("Productos") }} · {{ formatQty(cartTotalUnits) }} {{ $tv("Unidades") }}
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { ChevronDown, Search, Trash2 } from "lucide-vue-next";
import { formatBs, formatMoney, formatNumber, toMoney } from "../../utils/money";
import { pickPrice, normalizeTier, PRICE_TIERS } from "../../utils/pricing";
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS } from "../../utils/searchUtils";
import { lineAmountCents } from "../../utils/pos/calc";
import { qtyStep, normalizeQty, formatQty } from "../../utils/quantity";
import {
  formatStockBreakdown,
  getEffectivePackQty,
  getFmcgPackUnit,
  getPackUnits,
  resolveUnitLabel,
  resolveUnitQtyPerBase,
} from "../../utils/packaging";

const props = defineProps({
  cartItems: { type: Array, required: true },
  partsList: { type: Array, required: true },
  clientType: { type: String, default: "Regular" },
  // Mayor 收银台即使客户是 Normal，也要保留 Tarifa 手选列；
  // 不能只靠 clientType 判断，否则 Normal 客户会被当成 Detal 锁死。
  forceWholesale: { type: Boolean, default: false },
  discountPercent: { type: Number, default: 0 },
  selectedCartIndex: { type: Number, default: -1 },
  // 兼容旧调用；新版网格按图去掉折扣列，折扣值仍原样保留在购物车里。
  showDiscount: { type: Boolean, default: false },
  // 主币种 Bs：行金额默认显示 Bs，USD 只作辅助小字。
  bcvRate: { type: Number, default: 0 },
});

const isRetail = computed(
  () => !props.forceWholesale && normalizeTier(props.clientType) === "Normal",
);

const emit = defineEmits([
  "select-item",
  "update-cart",
  "duplicate-error",
  "stock-error",
  "request-search",
  "request-checkout",
  "line-added",
  "scan-not-found",
  "unit-rounded",
]);

const MIN_ROWS = 0;
const MAX_ROWS = 0;
const ROW_HEIGHT = 52;
const HEADER_HEIGHT = 40;

const containerRef = ref(null);
const viewportRows = ref(MIN_ROWS);
const displayRows = ref([]);
const codeInputs = new Map();
const descInputs = new Map();
const codeButtons = new Map();
const cellRefs = new Map();
const activeSearchKey = ref(null);
const activeSearchField = ref("code");
const activeSearchIndex = ref(0);
const searchFocusToken = ref(0);
const dropdownPos = ref({ top: 0, left: 0, width: 560 });
const dropdownListRef = ref(null);
const isScrolling = ref(false);

let scrollTimer = null;
let suppressSync = false;
let suppressTimer = null;

const randomKey = () =>
  `line-${Date.now()}-${Math.random().toString(16).slice(2, 9)}`;

const blankRow = (key = randomKey()) => ({
  _key: key,
  _codeQuery: "",
  _descQuery: "",
  oem: "",
  id: null,
  name: "",
  brand: "GENERAL",
  stock: 0,
  price: 0,
  base_price: 0,
  packaging_price: 0,
  cost_price: 0,
  image_url: "",
  tax_rate: 0.16,
  quantity: 1,
  base_unit_allows_decimal: false,
  unit_code: "base",
  base_quantity: 1,
  base_unit: "Unidad",
  packaging_unit: "",
  packaging_qty: 1,
  units: [],
  has_any_units: false,
  discount_percent: 0,
});

const rowFromItem = (item) => ({
  ...blankRow(),
  ...item,
  _key: randomKey(),
  _codeQuery: "",
  _descQuery: "",
  quantity: normalizeQty(item.quantity, {
    allowDecimal:
      (item.unit_code || "base") === "base" &&
      Boolean(item.base_unit_allows_decimal),
    min:
      (item.unit_code || "base") === "base" &&
      Boolean(item.base_unit_allows_decimal)
        ? 0.001
        : 1,
  }),
  price: Number(item.price) || 0,
  price_tier: normalizeTier(item.price_tier || props.clientType),
  discount_percent: Number(item.discount_percent) || 0,
});

const actualRows = computed(() => displayRows.value.filter((row) => row.oem));
const firstEmptyIndex = computed(() =>
  displayRows.value.findIndex((row) => !row.oem),
);
const activeRow = computed(() =>
  displayRows.value.find((row) => row._key === activeSearchKey.value) || null,
);
const activeSearchQuery = computed(() => {
  const row = activeRow.value;
  if (!row) return "";
  return String(
    activeSearchField.value === "desc" ? row._descQuery : row._codeQuery
  ).trim();
});

const searchResults = computed(() => {
  if (!activeSearchQuery.value) return [];
  const fields =
    activeSearchField.value === "desc"
      ? ["name", "brand", "oem"]
      : PRODUCT_SEARCH_FIELDS;
  return filterBySmartSearch(props.partsList, activeSearchQuery.value, fields, 12);
});

const dropdownStyle = computed(() => ({
  top: `${dropdownPos.value.top}px`,
  left: `${dropdownPos.value.left}px`,
  width: `${dropdownPos.value.width}px`,
}));

// 与 PosGridFooter 的汇总口径保持一致：整单商品行数 + 基础单位总数。
const cartItemCount = computed(() => (props.cartItems || []).length);
const cartTotalUnits = computed(() =>
  (props.cartItems || []).reduce(
    (sum, item) =>
      sum + (Number(item.base_quantity) || Number(item.quantity) || 0),
    0,
  ),
);

const FMCG_BASE_FALLBACK = "Unidad";
const FMCG_BOX_FALLBACK = "Caja";

const fmcgUnit = (row, isBase) => {
  const units = Array.isArray(row?.units) ? row.units : [];
  return units.find((unit) => Boolean(unit.is_base) === isBase);
};

const baseUnitLabel = (row) => {
  const fmcgBase = fmcgUnit(row, true);
  const raw = String(fmcgBase?.name || row?.base_unit || "").trim();
  // 自定义基础单位名原样展示；只有空值/占位符才回退。
  if (!raw || raw === "↑") return FMCG_BASE_FALLBACK;
  return raw;
};

const packagingUnitLabel = (row) => {
  const fmcgBox = fmcgUnit(row, false);
  const raw = String(fmcgBox?.name || row?.packaging_unit || "").trim();
  if (!raw || raw === "↑") return FMCG_BOX_FALLBACK;
  return raw;
};

const hasPackagingUnit = (row) =>
  (Number(row?.packaging_qty) > 1 &&
    Boolean(row?.packaging_unit && row.packaging_unit !== "↑")) ||
  (Array.isArray(row?.units) &&
    row.units.some((unit) => !unit.is_base && Number(unit.qty_per_base) > 0));

/** 单位下拉的全部选项：基础单位 + 所有包装单位（按换算系数升序）。 */
const unitOptions = (row) => {
  const packs = getPackUnits(row);
  const options = [
    { value: "base", label: baseUnitLabel(row) },
    ...packs.map((unit) => ({
      value: unit.code,
      label: String(unit.name || unit.code || "").trim() || unit.code,
    })),
  ];
  // 老数据没有 FMCG units 表，只配了 Product.packaging_qty：仍需保留一个包装选项，
  // 否则历史草稿/挂单里的 unit_code="box" 在下拉框里会变成空白。
  if (packs.length === 0 && hasPackagingUnit(row)) {
    const legacyCode =
      row.unit_code && row.unit_code !== "base" ? row.unit_code : "box";
    options.push({ value: legacyCode, label: packagingUnitLabel(row) });
  }
  return options;
};

const partForRow = (row) =>
  (props.partsList || []).find(
    (candidate) =>
      candidate?.oem === row?.oem &&
      (candidate?.brand || "GENERAL") === (row?.brand || "GENERAL"),
  ) || null;

const unitsPerLineFor = (source, unitCode) => {
  if (!unitCode || unitCode === "base") return 1;
  const qty = resolveUnitQtyPerBase(source, unitCode);
  return Number.isFinite(qty) && qty > 0 ? qty : 1;
};

const defaultPackQtyFor = (source) => getEffectivePackQty(source);

// 搜索下拉：Mayor 默认按包装单位加购，价格/库存口径也跟着用默认包装单位；
// Detal 仍按基础单位。库存统一用「N Caja + M Unidad」拆解。
const suggestedUnit = (part) => {
  if (props.forceWholesale) {
    const packQty = getEffectivePackQty(part);
    const pack = getFmcgPackUnit(part);
    const packLabel = String(pack?.name || part?.packaging_unit || "").trim();
    if (packQty > 1 && packLabel && (pack || part?.packaging_unit)) {
      return {
        code: pack?.code || "box",
        qty: packQty,
        label: packLabel,
        isBase: false,
      };
    }
  }
  return { code: "base", qty: 1, label: baseUnitLabel(part), isBase: true };
};

const rowBaseQty = (row) =>
  Number(((Number(row?.quantity) || 0) * unitsPerLineFor(row, row?.unit_code)).toFixed(4));

const isLowStock = (row) => {
  const available = Number(row?.stock ?? 0);
  const needed = rowBaseQty(row);
  return needed > 0 && needed > available;
};

const lineTotal = (row) => lineAmountCents(row, props.discountPercent) / 100;
const listPrice = (part) => {
  const price = Number(pickPrice(part, props.clientType) || 0);
  return price * (1 - Math.min(100, Math.max(0, Number(props.discountPercent) || 0)) / 100);
};
const searchUnitPrice = (part) => listPrice(part) * suggestedUnit(part).qty;

const setCodeInputRef = (key, el) => {
  if (el) codeInputs.set(key, el);
  else codeInputs.delete(key);
};
const setDescInputRef = (key, el) => {
  if (el) descInputs.set(key, el);
  else descInputs.delete(key);
};
const setCodeButtonRef = (key, el) => {
  if (el) codeButtons.set(key, el);
  else codeButtons.delete(key);
};
const setCellRef = (key, el) => {
  if (el) cellRefs.set(key, el);
  else cellRefs.delete(key);
};

const cartIndexFor = (row) => actualRows.value.indexOf(row);

const emitSelect = (row) => {
  emit("select-item", cartIndexFor(row));
};

const cleanRow = (row) => {
  const { _key, _codeQuery, _descQuery, ...rest } = row;
  return rest;
};

const emitCart = () => {
  suppressSync = true;
  emit("update-cart", actualRows.value.map(cleanRow));
  if (suppressTimer) clearTimeout(suppressTimer);
  suppressTimer = setTimeout(() => {
    suppressSync = false;
    suppressTimer = null;
  }, 0);
};

const ensureBlankRows = () => {
  // The scan input is a standalone bar now; the table only shows real cart lines.
  const target = actualRows.value.length;
  if (displayRows.value.length > target) {
    displayRows.value = displayRows.value.filter((row) => row.oem);
  }
};

const rebuildFromCart = () => {
  closeSearch();
  displayRows.value = (props.cartItems || []).map(rowFromItem);
};

const cartSignature = computed(() =>
  (props.cartItems || [])
    .map(
      (item) =>
        `${item.id ?? ""}|${item.oem}|${item.brand || ""}|${item.quantity}|${item.price}|${item.unit_code}|${item.base_quantity}|${item.discount_percent}|${item.price_tier || ""}`,
    )
    .join(";"),
);

watch(cartSignature, () => {
  if (suppressSync) return;
  rebuildFromCart();
});

const updateViewportRows = () => {
  const height = Number(containerRef.value?.clientHeight || 0);
  const usable = Math.max(0, height - HEADER_HEIGHT);
  viewportRows.value = Math.min(
    MAX_ROWS,
    Math.max(MIN_ROWS, Math.floor(usable / ROW_HEIGHT) || MIN_ROWS),
  );
  ensureBlankRows();
};

/* ───────── 行内商品搜索 ───────── */

const positionDropdown = (inputEl) => {
  const rect = inputEl?.getBoundingClientRect?.();
  if (!rect) return;
  const width = Math.min(Math.max(rect.width, 560), 760, window.innerWidth - 24);
  const left = Math.min(Math.max(12, rect.left), window.innerWidth - width - 12);
  let top = rect.bottom + 4;
  if (top + 320 > window.innerHeight) {
    top = Math.max(12, rect.top - 324);
  }
  dropdownPos.value = { top, left, width };
};

const activeSearchInput = () => {
  const row = activeRow.value;
  if (!row) return null;
  return activeSearchField.value === "desc"
    ? descInputs.get(row._key)
    : codeInputs.get(row._key);
};

// 搜索结果使用 fixed 定位；表格滚动/横向拖动时要跟着当前输入框一起移动，
// 而不是固定在视口某处。输入框滚出表格可视区时直接收起。
const syncDropdownToInput = () => {
  if (!activeSearchKey.value) return;
  const input = activeSearchInput();
  const container = containerRef.value;
  if (!input || !container) {
    closeSearch();
    return;
  }
  const inputRect = input.getBoundingClientRect();
  const containerRect = container.getBoundingClientRect();
  const visibleTop = containerRect.top + HEADER_HEIGHT;
  if (inputRect.top < visibleTop || inputRect.top > containerRect.bottom) {
    closeSearch();
    return;
  }
  positionDropdown(input);
};

const closeSearch = () => {
  activeSearchKey.value = null;
  activeSearchIndex.value = 0;
  activeSearchField.value = "code";
};

const scrollActiveResultIntoView = () => {
  nextTick(() => {
    const list = dropdownListRef.value;
    const item = list?.querySelectorAll(".search-item")[activeSearchIndex.value];
    if (!list || !item) return;
    const itemTop = item.offsetTop;
    const itemBottom = itemTop + item.offsetHeight;
    const viewTop = list.scrollTop;
    const viewBottom = viewTop + list.clientHeight;
    if (itemTop < viewTop) list.scrollTop = itemTop;
    else if (itemBottom > viewBottom) list.scrollTop = itemBottom - list.clientHeight;
  });
};

const handleSearchFocus = (row, field, event) => {
  searchFocusToken.value += 1;
  activeSearchKey.value = row._key;
  activeSearchField.value = field;
  activeSearchIndex.value = 0;
  if (String(field === "desc" ? row._descQuery : row._codeQuery).trim()) {
    positionDropdown(event.target);
  }
};

const handleSearchInput = (row, field, event) => {
  if (field === "desc") row._descQuery = event.target.value;
  else row._codeQuery = event.target.value;
  activeSearchKey.value = row._key;
  activeSearchField.value = field;
  activeSearchIndex.value = 0;
  positionDropdown(event.target);
  scrollActiveResultIntoView();
};

const handleSearchBlur = (row, field) => {
  const token = searchFocusToken.value;
  setTimeout(() => {
    if (
      token === searchFocusToken.value &&
      activeSearchKey.value === row._key &&
      activeSearchField.value === field
    ) {
      closeSearch();
    }
  }, 120);
};

const fillRowFromPart = (row, part) => {
  const basePrice = Number(pickPrice(part, props.clientType)) || 0;
  const packageQty = getEffectivePackQty(part);
  // 同屏扫码栏与行内搜索默认单位统一：Mayor 按包装单位，Detal 按基础单位。
  const suggested = suggestedUnit(part);
  const unitsPerLine = suggested.isBase ? 1 : suggested.qty;
  Object.assign(row, {
    id: part.id ?? null,
    oem: part.oem || "",
    name: part.name || "",
    brand: part.brand || "GENERAL",
    stock: Number(part.stock) || 0,
    price: suggested.isBase ? basePrice : toMoney(basePrice * unitsPerLine),
    base_price: basePrice,
    packaging_price: toMoney(basePrice * packageQty),
    cost_price: Number(part.cost_price) || 0,
    image_url: part.image_url || "",
    tax_rate: part.tax_rate ?? 0.16,
    quantity: 1,
    base_unit_allows_decimal: Boolean(part.base_unit_allows_decimal),
    unit_code: suggested.code,
    base_quantity: unitsPerLine,
    base_unit: part.base_unit || "Unidad",
    packaging_unit: part.packaging_unit || "",
    packaging_qty: packageQty,
    units: Array.isArray(part.units) ? part.units : [],
    has_any_units:
      (Array.isArray(part.units) && part.units.length > 0) ||
      Boolean(part.has_any_units),
    discount_percent: 0,
    _codeQuery: "",
    _descQuery: "",
  });
};

const partMatchesRow = (row, part) =>
  row.oem &&
  ((row.id != null && part.id != null && String(row.id) === String(part.id)) ||
    (row.oem === part.oem &&
      (row.brand || "GENERAL") === (part.brand || "GENERAL")));

const focusNextBlankAfter = (row) => {
  const currentIndex = displayRows.value.indexOf(row);
  let nextIndex = displayRows.value.findIndex(
    (candidate, index) => index > currentIndex && !candidate.oem,
  );
  if (nextIndex === -1) {
    displayRows.value.push(blankRow());
    nextIndex = displayRows.value.length - 1;
  }
  ensureBlankRows();
  return nextIndex;
};

const choosePart = (part, focusMode = "next") => {
  let row = activeRow.value;
  if (!part || !row) return;
  const scannedCode = String(row._codeQuery || row._descQuery || "").trim();
  if (Number(part.stock) <= 0) {
    emit("stock-error", part);
    return;
  }

  // 不允许隔行录入：如果当前空白行前面还有空行，商品统一落到第一空白行
  if (!row.oem) {
    const firstEmpty = displayRows.value.findIndex((candidate) => !candidate.oem);
    const currentIndex = displayRows.value.indexOf(row);
    if (firstEmpty !== -1 && firstEmpty !== currentIndex) {
      const codeQuery = row._codeQuery;
      const descQuery = row._descQuery;
      row._codeQuery = "";
      row._descQuery = "";
      row = displayRows.value[firstEmpty];
      if (activeSearchField.value === "desc") row._descQuery = descQuery;
      else row._codeQuery = codeQuery;
      activeSearchKey.value = row._key;
    }
  }

  const existing = displayRows.value.find((candidate) => partMatchesRow(candidate, part));
  if (existing && existing !== row) {
    existing.quantity = normalizeQty(Number(existing.quantity || 1) + 1, {
      allowDecimal:
        (existing.unit_code || "base") === "base" &&
        Boolean(existing.base_unit_allows_decimal),
      min:
        (existing.unit_code || "base") === "base" &&
        Boolean(existing.base_unit_allows_decimal)
          ? 0.001
          : 1,
    });
    commitRow(existing);
    closeSearch();
    emitSelect(existing);
    emit("line-added", {
      part,
      code: scannedCode || part.oem,
      quantity: existing.quantity,
    });
    const existingIndex = displayRows.value.indexOf(existing);
    nextTick(() => {
      if (focusMode === "qty") {
        focusCell(existingIndex, "qty");
        return;
      }
      const nextIndex = focusNextBlankAfter(existing);
      focusCode(nextIndex);
    });
    return;
  }

  fillRowFromPart(row, part);
  closeSearch();
  emitCart();
  emitSelect(row);
  emit("line-added", {
    part,
    code: scannedCode || part.oem,
    quantity: Number(row.quantity) || 1,
  });
  const rowIndex = displayRows.value.indexOf(row);
  nextTick(() => {
    if (focusMode === "qty") {
      focusCell(rowIndex, "qty");
      return;
    }
    const nextIndex = focusNextBlankAfter(row);
    focusCode(nextIndex);
  });
};

const handleSearchKeydown = (event, row, index, field) => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    emit("request-checkout");
    return;
  }
  if (event.ctrlKey && event.key === "Delete") {
    event.preventDefault();
    event.stopPropagation();
    clearRow(row);
    return;
  }

  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    event.stopPropagation();
    if (searchResults.value.length) {
      const step = event.key === "ArrowDown" ? 1 : -1;
      activeSearchIndex.value =
        (activeSearchIndex.value + step + searchResults.value.length) %
        searchResults.value.length;
      scrollActiveResultIntoView();
    } else if (field === "code") {
      focusCode(index + (event.key === "ArrowDown" ? 1 : -1));
    } else {
      focusDesc(index + (event.key === "ArrowDown" ? 1 : -1));
    }
    return;
  }

  if (event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    const part = searchResults.value[activeSearchIndex.value] || searchResults.value[0];
    if (part) choosePart(part, "qty");
    else if (field === "code") {
      const code = String(row._codeQuery || "").trim();
      if (code.length >= 4 && /^[0-9A-Za-z._-]+$/.test(code)) {
        emit("scan-not-found", code);
        row._codeQuery = "";
        // Unknown scan stays on the code column, ready for the next item.
        nextTick(() => focusCode(index));
        return;
      }
      focusDesc(index);
    }
    return;
  }

  if (event.key === "Tab") {
    event.preventDefault();
    event.stopPropagation();
    if (activeSearchQuery.value && searchResults.value.length) {
      const part = searchResults.value[activeSearchIndex.value] || searchResults.value[0];
      choosePart(part, "qty");
      return;
    }
    if (field === "code") {
      if (event.shiftKey) focusCode(index - 1);
      else focusDesc(index);
    } else {
      if (event.shiftKey) focusCode(index);
      else focusCode(index + 1);
    }
    return;
  }

  if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    if (field === "desc") row._descQuery = "";
    else row._codeQuery = "";
    closeSearch();
  }
};

/* ───────── 单元格操作 ───────── */

const focusCode = (index) => {
  if (index < 0) index = 0;
  // 只保留当前商品行 + 1 行空白输入行
  if (index >= displayRows.value.length) index = 0;
  const row = displayRows.value[index];
  if (!row) return;
  nextTick(() => {
    const el = row.oem ? codeButtons.get(row._key) : codeInputs.get(row._key);
    el?.focus?.();
    if (!row.oem && typeof el?.select === "function") el.select();
  });
};

const focusDesc = (index) => {
  if (index < 0) index = 0;
  if (index >= displayRows.value.length) index = 0;
  const row = displayRows.value[index];
  if (!row) return;
  if (row.oem) {
    focusCode(index);
    return;
  }
  nextTick(() => {
    const el = descInputs.get(row._key);
    el?.focus?.();
    if (typeof el?.select === "function") el.select();
  });
};

const focusCell = (rowIndex, col) => {
  const row = displayRows.value[rowIndex];
  if (!row) return;
  if (!row.oem || col === "code") {
    focusCode(rowIndex);
    return;
  }
  const el = cellRefs.get(`${row._key}:${col}`);
  if (!el) {
    focusCode(rowIndex);
    return;
  }
  nextTick(() => {
    el.focus?.();
    if (typeof el.select === "function") el.select();
  });
};

const focusCellByRow = (row, col) => {
  const index = displayRows.value.indexOf(row);
  if (index === -1) return;
  focusCell(index, col);
};

const focusFirstEmptyCode = () => {
  // Route legacy callers to the standalone scan bar.
  emit("request-search");
};

const focusNextEmptyCode = () => {
  emit("request-search");
};

const moveForwardFrom = (row, col) => {
  const columns = hasPackagingUnit(row) ? ["qty", "unit", "price"] : ["qty", "price"];
  const index = columns.indexOf(col);
  if (index >= 0 && index < columns.length - 1) {
    focusCellByRow(row, columns[index + 1]);
    return;
  }
  const nextIndex = (displayRows.value.indexOf(row) + 1) % displayRows.value.length;
  focusCode(nextIndex);
};

const moveBackwardFrom = (row, col) => {
  const columns = hasPackagingUnit(row) ? ["qty", "unit", "price"] : ["qty", "price"];
  const index = columns.indexOf(col);
  if (index > 0) {
    focusCellByRow(row, columns[index - 1]);
    return;
  }
  focusCode(displayRows.value.indexOf(row));
};

const moveRow = (row, col, step) => {
  const currentIndex = displayRows.value.indexOf(row);
  let targetIndex = currentIndex + step;
  if (targetIndex < 0) return;
  if (targetIndex >= displayRows.value.length) targetIndex = 0;
  const targetRow = displayRows.value[targetIndex];
  if (!targetRow) return;
  if (targetRow.oem && cellRefs.get(`${targetRow._key}:${col}`)) {
    focusCellByRow(targetRow, col);
  } else {
    focusCode(targetIndex);
  }
};

const handleCellKeydown = (event, row, col) => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    emit("request-checkout");
    return;
  }
  if (event.ctrlKey && event.key === "Delete") {
    event.preventDefault();
    event.stopPropagation();
    clearRow(row);
    return;
  }

  if (event.key === "Tab") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    if (event.shiftKey) moveBackwardFrom(row, col);
    else moveForwardFrom(row, col);
    return;
  }

  // 数量格直接按 - / + 就加减，别让输入框把减号吃成空值再去校验。
  if (col === "qty" && (event.key === "-" || event.key === "+")) {
    event.preventDefault();
    event.stopPropagation();
    const allowDecimal =
      (row.unit_code || "base") === "base" &&
      Boolean(row.base_unit_allows_decimal);
    const step = event.key === "+" ? 1 : -1;
    row.quantity = Math.max(
      allowDecimal ? 0.001 : 1,
      Number(row.quantity || 1) + step,
    );
    commitRow(row);
    return;
  }

  if (event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    if (col === "qty") moveForwardFrom(row, "qty");
    else if (col === "unit") moveForwardFrom(row, "unit");
    else {
      const nextIndex = (displayRows.value.indexOf(row) + 1) % displayRows.value.length;
      focusCode(nextIndex);
    }
    return;
  }

  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    moveRow(row, col, event.key === "ArrowDown" ? 1 : -1);
    return;
  }

  if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    const index = displayRows.value.indexOf(row);
    emitSelect(row);
    focusCode(index);
  }
};

const handleFilledCodeKeydown = (event, row) => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    emit("request-checkout");
    return;
  }
  if (event.ctrlKey && event.key === "Delete") {
    event.preventDefault();
    event.stopPropagation();
    clearRow(row);
    return;
  }
  if (event.key === "Enter" || event.key === "Tab") {
    event.preventDefault();
    event.stopPropagation();
    if (event.shiftKey) moveBackwardFrom(row, "qty");
    else focusCellByRow(row, "qty");
    return;
  }
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    event.stopPropagation();
    moveRow(row, "code", event.key === "ArrowDown" ? 1 : -1);
    return;
  }
  if (event.key === "Escape") {
    event.preventDefault();
    focusFirstEmptyCode();
  }
};

const commitRow = (row) => {
  if (!row || !row.oem) return;
  const allowDecimal =
    (row.unit_code || "base") === "base" &&
    Boolean(row.base_unit_allows_decimal);
  row.quantity = normalizeQty(row.quantity, {
    allowDecimal,
    min: allowDecimal ? 0.001 : 1,
  });
  row.price = Math.max(0, Number(row.price) || 0);
  const unitsPerLine = unitsPerLineFor(row, row.unit_code);
  // 保留 4 位小数，避免 1.5kg/袋 之类小数系数出现浮点尾数。
  row.base_quantity = Number((row.quantity * unitsPerLine).toFixed(4));
  emitCart();
};

const changeUnit = (row) => {
  if (!row || !row.oem) return;
  const source = partForRow(row) || row;
  if (row.unit_code !== "base") {
    const beforeQty = Number(row.quantity) || 1;
    const nextQty = Math.max(1, Math.ceil(beforeQty));
    if (nextQty !== beforeQty) {
      // 向上取整不再静默：通知父级弹轻提示，避免 1.5 变 2 却没人看见。
      emit("unit-rounded", {
        oem: row.oem,
        name: row.name,
        fromQty: beforeQty,
        toQty: nextQty,
        unitLabel: resolveUnitLabel(source, row.unit_code),
      });
    }
    row.quantity = nextQty;
    const unitsPerLine = unitsPerLineFor(source, row.unit_code);
    row.packaging_qty = unitsPerLine;
    row.packaging_price = toMoney(Number(row.base_price || 0) * unitsPerLine);
    row.price = row.packaging_price;
  } else {
    row.price = Number(row.base_price || 0);
    row.packaging_qty = defaultPackQtyFor(source);
    row.packaging_price = toMoney(Number(row.base_price || 0) * row.packaging_qty);
  }
  commitRow(row);
  focusCellByRow(row, "price");
};

// 收银手选价格档：标记本行为手动档，按档位重算基础价/包装价与当前行价。
// 每次都从 partsList 的最新 units 重新取换算系数，避免商品改过包装后行内价停旧值。
const applyRowTier = (row) => {
  if (!row || !row.oem) return;
  row.tier_manual = true;
  const part = partForRow(row);
  const source = part || row;
  if (part) {
    row.units = Array.isArray(part.units) ? part.units : [];
    if (part.base_unit) row.base_unit = part.base_unit;
    if (part.packaging_unit) row.packaging_unit = part.packaging_unit;
  }
  const basePrice = part
    ? Number(pickPrice(part, row.price_tier) || 0)
    : Number(row.base_price) || 0;
  const defaultPackQty = defaultPackQtyFor(source);
  const unitsPerLine = unitsPerLineFor(source, row.unit_code);
  row.base_price = basePrice;
  row.packaging_qty = row.unit_code === "base" ? defaultPackQty : unitsPerLine;
  row.packaging_price = toMoney(basePrice * row.packaging_qty);
  row.price = row.unit_code === "base" ? basePrice : row.packaging_price;
  commitRow(row);
};

const clearRow = (row) => {
  if (!row) return;
  const index = displayRows.value.indexOf(row);
  if (row.oem) {
    displayRows.value.splice(index, 1);
    emitCart();
  }
  closeSearch();
  emit("select-item", -1);
  emit("request-search");
};

const clearAllRows = () => {
  const cleared = displayRows.value.some((row) => row.oem);
  displayRows.value = [];
  closeSearch();
  if (cleared) emitCart();
  emit("select-item", -1);
  emit("request-search");
};

const clearRowByCartIndex = (cartIndex) => {
  const row = actualRows.value[cartIndex];
  if (row) clearRow(row);
};

const adjustQty = (cartIndex, delta) => {
  const row = actualRows.value[cartIndex];
  if (!row) return;
  const allowDecimal =
    (row.unit_code || "base") === "base" &&
    Boolean(row.base_unit_allows_decimal);
  row.quantity = normalizeQty(Number(row.quantity || 1) + delta, {
    allowDecimal,
    min: allowDecimal ? 0.001 : 1,
  });
  commitRow(row);
};

const selectFilledRow = (row) => {
  emitSelect(row);
};

const handleRowClick = (row, index) => {
  if (row.oem) {
    emitSelect(row);
  } else {
    emit("select-item", -1);
  }
  if (!row.oem) focusCode(index);
};

const handleScroll = () => {
  if (activeSearchKey.value) {
    requestAnimationFrame(syncDropdownToInput);
  }
  isScrolling.value = true;
  if (scrollTimer) clearTimeout(scrollTimer);
  scrollTimer = setTimeout(() => {
    isScrolling.value = false;
  }, 800);
};

onMounted(() => {
  rebuildFromCart();
  updateViewportRows();
});

onUnmounted(() => {
  if (scrollTimer) clearTimeout(scrollTimer);
  if (suppressTimer) clearTimeout(suppressTimer);
  codeInputs.clear();
  descInputs.clear();
  codeButtons.clear();
  cellRefs.clear();
});

const scrollToCartIndex = (cartIndex) => {
  nextTick(() => {
    const row = actualRows.value[cartIndex];
    const rowIndex = displayRows.value.indexOf(row);
    if (rowIndex < 0) return;
    const el = containerRef.value?.querySelector(`[data-row-index="${rowIndex}"]`);
    el?.scrollIntoView?.({ block: "nearest" });
  });
};

defineExpose({
  removeRow: clearRowByCartIndex,
  clearRows: clearAllRows,
  adjustQty,
  scrollToCartIndex,
  focusCell,
  focusQty: (index = 0) => {
    const target = actualRows.value[index];
    if (target) focusCell(displayRows.value.indexOf(target), "qty");
  },
  focusFirstQty: () => {
    const target = actualRows.value[0];
    if (target) focusCell(displayRows.value.indexOf(target), "qty");
    else focusFirstEmptyCode();
  },
  focusLastQty: () => {
    const target = actualRows.value[actualRows.value.length - 1];
    if (target) focusCell(displayRows.value.indexOf(target), "qty");
    else focusFirstEmptyCode();
  },
  /** 改价：直接把焦点放到指定行的单价格并全选，改完由现有审批流程接管。 */
  focusPrice: (index = 0) => {
    // Detal 的价格由商品主档决定，不允许从收银台改价。
    if (isRetail.value) return false;
    const rows = actualRows.value;
    if (!rows.length) return focusFirstEmptyCode();
    const clamped = Math.min(Math.max(Number(index) || 0, 0), rows.length - 1);
    focusCell(displayRows.value.indexOf(rows[clamped]), "price");
  },
  focusFirstEmptyCode,
  focusNextEmptyCode,
  focusCode,
});
</script>

<style scoped>
.pos-line-row {
  height: auto;
  min-height: 52px;
}

.pos-line-even {
  background: color-mix(in srgb, var(--color-primary) 2.5%, transparent);
}

.pos-line-selected {
  background: color-mix(in srgb, var(--color-accent) 11%, transparent);
  box-shadow: inset 3px 0 0 var(--color-accent);
}

.field-box,
.cell-input {
  border: 1px solid var(--color-line-strong);
  border-radius: 6px;
  background: var(--color-surface-raised);
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
}
.field-box:hover,
.cell-input:hover {
  border-color: color-mix(in srgb, var(--color-accent) 40%, var(--color-line-strong));
  background: var(--color-surface);
}
.field-box:focus,
.field-box:focus-within,
.cell-input:focus {
  background: var(--color-surface);
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-accent) 20%, transparent);
}

.cell-input {
  padding-top: 0;
  padding-bottom: 0;
  border-radius: 6px;
}

.unit-combo,
.qty-combo {
  display: flex;
  align-items: stretch;
  overflow: hidden;
  border: 1px solid var(--color-line-strong);
  border-radius: 6px;
  background: var(--color-surface-raised);
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
}
.unit-combo:hover,
.qty-combo:hover {
  border-color: color-mix(in srgb, var(--color-accent) 40%, var(--color-line-strong));
  background: var(--color-surface);
}
.unit-combo:focus-within,
.qty-combo:focus-within {
  background: var(--color-surface);
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-accent) 20%, transparent);
}
.qty-combo.is-low {
  border-color: color-mix(in srgb, var(--color-danger) 45%, var(--color-line-strong));
}
.unit-combo-select,
.qty-combo-input {
  border: 0;
  background: transparent;
}
.qty-combo-warn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
  border-left: 1px solid color-mix(in srgb, var(--color-danger) 30%, transparent);
  background: color-mix(in srgb, var(--color-danger) 10%, transparent);
  color: var(--color-danger);
  font-family: inherit;
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
}
.unit-combo-conv {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border-left: 1px solid var(--color-line);
  background: color-mix(in srgb, var(--color-surface-muted) 72%, transparent);
  font-family: inherit;
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  color: var(--color-secondary);
}
.unit-combo-conv-text {
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.cell-readonly {
  display: inline-flex;
  height: 34px;
  width: 100%;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: var(--color-surface-muted);
}

.custom-scrollbar {
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.38) transparent;
}
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: rgba(148, 163, 184, 0.38);
  border-radius: 4px;
  transition: background-color 0.5s ease;
}
.custom-scrollbar:hover::-webkit-scrollbar-thumb {
  background: rgba(148, 163, 184, 0.55);
}
.custom-scrollbar.is-scrolling::-webkit-scrollbar-thumb {
  background: rgba(100, 116, 139, 0.68);
  transition: background-color 0s;
}
.no-spinner::-webkit-inner-spin-button,
.no-spinner::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
.no-spinner {
  -moz-appearance: textfield;
}
</style>
