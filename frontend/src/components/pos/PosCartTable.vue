<template>
  <div ref="containerRef" @scroll.passive="handleScroll" :class="{ 'is-scrolling': isScrolling }" class="flex-1 flex flex-col overflow-y-auto overflow-x-hidden bg-surface rounded-xl border border-line relative custom-scrollbar w-full">
    <table v-if="displayRows.length" data-testid="cart-table" class="w-full text-left border-collapse table-fixed" style="min-width: 720px;">
      <thead class="sticky top-0 bg-surface-muted z-10 shadow-sm">
        <tr class="border-b border-line text-secondary text-[11px] font-extrabold uppercase tracking-wider">
          <th class="px-1 w-[36px] text-center">#</th>
          <th class="px-1 w-[150px] text-left">{{ $tv('Código') }}</th>
          <th class=" px-1 text-left">{{ $tv('PRODUCTO') }}</th>
          <th v-if="showDiscount" class="px-1 w-[64px] text-center">%</th>
          <th class="px-1 w-[90px] text-center">{{ $tv('PRECIO') }}</th>
          <th class="px-1 w-[70px] text-center">{{ $tv('CANT.') }}</th>
          <th class="px-1 w-[72px] text-center">{{ $tv('UNIDAD') }}</th>
          <th class="px-1 w-[90px] text-right pr-3">{{ $tv('SUBTOTAL') }}</th>
          <th class="pl-1 pr-2 w-[52px] text-center">{{ $tv('ACCIÓN') }}</th>
        </tr>
      </thead>
      <tbody class="text-sm font-medium">
        <tr
          v-for="(row, index) in displayRows"
          :key="row._key"
          @click="selectRow(index)"
          @focusin="selectRow(index)"
          :class="[
            'border-b border-line/40 transition-colors cursor-pointer h-[48px]',
            selectedCartIndex === index ? 'bg-accent/5 border-l-2 border-accent' : 'hover:bg-surface-raised/50 border-l-2 border-transparent'
          ]"
        >
          <td class=" px-1 text-center text-muted text-xs font-mono">{{ index + 1 }}</td>
          
          <!-- OEM -->
          <td class="px-1">
            <span class="block truncate px-2 font-mono font-bold uppercase text-primary" :title="row.oem">
              {{ row.oem }}
            </span>
          </td>

          <!-- 产品名称 -->
          <td class=" px-1 text-primary truncate text-sm" :title="row.name">
            {{ row.name }}
          </td>

          <!-- 折扣 %（批发） -->
          <td v-if="showDiscount" class=" px-1 text-center">
            <input
              v-if="row.oem"
              v-model.number="row.discount_percent"
              @change="applyDiscount(index)"
              type="number"
              min="0"
              max="100"
              step="1"
              class="w-full bg-transparent text-center font-mono text-xs text-warning outline-none border-0 focus:ring-0 p-0 no-spinner"
              :title="$tv('Descuento por línea')"
            />
            <span v-else class="text-muted font-mono text-xs">-</span>
          </td>

          <!-- 单价 -->
          <td class=" px-1 text-center">
            <input
              v-if="row.oem"
              v-model.number="row.price"
              @change="updatePrice(index)"
              type="number"
              step="0.01"
              class="w-full bg-transparent text-center font-mono font-bold text-primary outline-none border-0 focus:ring-0 p-0 text-sm"
            />
            <span v-else class="text-primary font-mono text-sm opacity-50">-</span>
          </td>
          
          <!-- 数量 -->
          <td class=" px-1 text-center">
            <input
              v-if="row.oem"
              v-model.number="row.quantity"
              @change="updateQty(index)"
              type="number"
              min="1"
              class="w-full bg-transparent text-center font-mono font-bold text-primary outline-none border-0 focus:ring-0 p-0 text-sm no-spinner"
            />
            <span v-else class="text-primary font-mono text-sm opacity-50">-</span>
          </td>
          
          <!-- 单位 -->
          <td class=" px-1 text-center relative" @click.stop>
            <!-- 下拉选择框（隐藏原生箭头，纯文字展示） -->
            <select
              v-if="row.oem && hasPackagingUnit(row)"
              v-model="row.unit_code"
              @change="changeUnit(index)"
              class="w-full bg-transparent text-center font-bold text-xs text-primary outline-none cursor-pointer appearance-none hover:text-accent transition-colors"
            >
              <option value="base" class="bg-surface text-primary">{{ baseUnitLabel(row) }}</option>
              <option :value="boxUnitCode(row)" class="bg-surface text-primary">{{ packagingUnitLabel(row) }}</option>
            </select>
            
            <!-- 基础单位（不可选） -->
            <span v-else-if="row.oem" class="text-xs font-bold text-primary">
              {{ baseUnitLabel(row) }}
            </span>
            
            <!-- 空行 -->
            <span v-else class="text-primary font-mono text-sm opacity-50">-</span>
          </td>
          
          <!-- 小计 -->
          <td class=" px-1 text-right font-mono font-bold text-primary text-sm pr-4">
            {{ row.price ? `$ ${formatMoney(row.price * row.quantity, { withSymbol: false })}` : '-' }}
          </td>
          
          <!-- 删除 -->
          <td class=" px-1 text-center">
            <AppButton
              v-if="row.oem"
              variant="danger-soft"
              size="sm"
              icon-only
              :icon="Trash2"
              :tooltip="$tv('Quitar producto')"
              @click.stop="removeRow(index)"
            />
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="!cartItems.length" class="flex-1 px-6 py-8 flex flex-col items-center justify-center text-center select-none">
      <div class="w-14 h-14 rounded-2xl bg-accent/10 text-accent flex items-center justify-center mb-4">
        <ScanLine :size="28" />
      </div>
      <p class="text-sm font-black text-primary">{{ $tv('Busque un producto para comenzar') }}</p>
      <p class="text-xs text-muted font-medium mt-1 max-w-md">{{ $tv('Use el buscador de arriba o escanee el código de barras.') }}</p>
      <div class="flex flex-wrap items-center justify-center gap-2 mt-4">
        <span class="px-2.5 py-1 rounded-md bg-surface-raised border border-line text-[10px] font-bold text-secondary">F2 / {{ $tv('Buscar') }}</span>
        <span class="px-2.5 py-1 rounded-md bg-surface-raised border border-line text-[10px] font-bold text-secondary">Enter {{ $tv('Agregar') }}</span>
        <span class="px-2.5 py-1 rounded-md bg-surface-raised border border-line text-[10px] font-bold text-secondary">F3 {{ $tv('Cliente') }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onUnmounted } from "vue";
import { ScanLine, Trash2 } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { formatMoney, toMoney } from "../../utils/money";

const props = defineProps({
  cartItems: { type: Array, required: true },
  partsList: { type: Array, required: true },
  clientType: { type: String, default: "Regular" },
  selectedCartIndex: { type: Number, default: -1 },
  // 批发开单：显示行折扣列（POS 快速收银保持不显示）
  showDiscount: { type: Boolean, default: false },
});

const emit = defineEmits(["select-item", "update-cart", "duplicate-error"]);

const rowFromItem = (item) => ({
  ...item,
  discount_percent: Number(item.discount_percent) || 0,
  _key: Date.now() + Math.random(),
});

const displayRows = ref(props.cartItems.map(rowFromItem));
const containerRef = ref(null);

const rowMatchesItem = (row, item) =>
  row.oem &&
  ((row.id != null && item.id != null && row.id === item.id) ||
    (row.oem === item.oem && (row.brand || "GENERAL") === (item.brand || "GENERAL")));

const syncRowsFromCart = () => {
  const cart = props.cartItems || [];
  const rows = displayRows.value;
  // 更新已存在行的数量 / 价格 / 单位，不打断正在输入的行。
  for (const item of cart) {
    const row = rows.find((r) => rowMatchesItem(r, item));
    if (!row) continue;
    row.quantity = item.quantity;
    row.price = item.price;
    row.unit_code = item.unit_code;
    row.base_quantity = item.base_quantity;
    row.discount_percent = Number(item.discount_percent) || 0;
  }
  // 外部（顶部搜索、恢复挂单等）新增的商品补进表格。
  for (const item of cart) {
    if (rows.some((r) => rowMatchesItem(r, item))) continue;
    rows.push(rowFromItem(item));
  }
};

watch(() => props.cartItems.length, (newLen) => {
  if (newLen === 0) {
    displayRows.value = [];
    return;
  }
  syncRowsFromCart();
});

watch(
  () => props.cartItems.map((i) => `${i.oem}|${i.quantity}|${i.price}|${i.unit_code}|${i.base_quantity}`).join(";"),
  () => syncRowsFromCart(),
);

const FMCG_BASE_FALLBACK = "Unidad";
const FMCG_BOX_FALLBACK = "Caja";

const fmcgUnit = (row, isBase) => {
  const units = Array.isArray(row?.units) ? row.units : [];
  return units.find((unit) => Boolean(unit.is_base) === isBase);
};

const packagingQtyFor = (part) => {
  const boxUnit = Array.isArray(part?.units)
    ? part.units.find((unit) => !unit.is_base)
    : null;
  return Math.max(
    1,
    Math.trunc(Number(boxUnit?.qty_per_base ?? part?.packaging_qty) || 1),
  );
};

const baseUnitLabel = (row) => {
  const fmcgBase = fmcgUnit(row, true);
  const raw = String(fmcgBase?.name || row?.base_unit || "").trim();
  const packaging = String(
    fmcgUnit(row, false)?.name || row?.packaging_unit || "",
  ).trim();
  // 数据里 base_unit 和 packaging_unit 同为 "Caja" 时，两个 option 会重名；
  // 此时基础单位显示 Unidad，避免下拉框看起来只有包装单位。
  if (!raw || raw === "↑" || raw === packaging) return FMCG_BASE_FALLBACK;
  return raw;
};

const packagingUnitLabel = (row) => {
  const fmcgBox = fmcgUnit(row, false);
  const raw = String(fmcgBox?.name || row?.packaging_unit || "").trim();
  if (!raw || raw === "↑") return FMCG_BOX_FALLBACK;
  return raw;
};

const boxUnitCode = (row) => fmcgUnit(row, false)?.code || "box";

const hasPackagingUnit = (row) =>
  Boolean(row?.packaging_unit && row.packaging_unit !== "↑") ||
  (Array.isArray(row?.units) && row.units.some((unit) => !unit.is_base));

const selectRow = (index) => {
  if (displayRows.value[index]?.oem) emit("select-item", index);
};

const toggleUnit = (index) => {
  const row = displayRows.value[index];
  if (!row || !row.oem || !hasPackagingUnit(row)) return;

  row.unit_code = row.unit_code === "base" ? boxUnitCode(row) : "base";
  row.price =
    row.unit_code === "base" ? row.base_price : row.packaging_price;

  if (props.showDiscount) applyDiscount(index);
  emit("update-cart", displayRows.value.filter(r => r.oem));
};

const changeUnit = (index) => {
  const row = displayRows.value[index];
  if (!row) return;

  // 非 base 都视为包装单位（FMCG code 可能是 "box"/"caja" 等）
  row.price =
    row.unit_code === "base" ? row.base_price : row.packaging_price;

  if (props.showDiscount) applyDiscount(index);
};

/** 行折扣：按基础/包装价重算单价，折扣永远作用在标价上，不叠加。 */
const applyDiscount = (index) => {
  const row = displayRows.value[index];
  if (!row || !row.oem) return;
  const base = Number(row.unit_code === "base" ? row.base_price : row.packaging_price) || 0;
  const pct = Math.min(100, Math.max(0, Number(row.discount_percent) || 0));
  row.price = toMoney(base * (1 - pct / 100));
  // 折扣改了单价就必须同步父组件，否则合计仍是原价
  emit("update-cart", displayRows.value.filter(r => r.oem));
};

const updatePrice = (index) => {
  const row = displayRows.value[index];
  if (row && row.price < 0) row.price = 0;
  emit("update-cart", displayRows.value.filter(r => r.oem));
};

const updateQty = (index) => {
  emit("update-cart", displayRows.value.filter(r => r.oem));
};

const removeRow = (index) => {
  displayRows.value.splice(index, 1);
  emit("update-cart", displayRows.value.filter(r => r.oem));
};

const clearRows = () => {
  displayRows.value = [];
  emit("update-cart", []);
};

const adjustQty = (index, delta) => {
  const row = displayRows.value[index];
  if (!row || !row.oem) return;
  row.quantity = Math.max(1, Number(row.quantity || 1) + delta);
  emit("update-cart", displayRows.value.filter(r => r.oem));
};



const isScrolling = ref(false);
let scrollTimer = null;

const handleScroll = () => {
  isScrolling.value = true;
  if (scrollTimer) clearTimeout(scrollTimer);
  scrollTimer = setTimeout(() => {
    isScrolling.value = false;
  }, 800); // 停止滚动 800ms 后淡出
};

defineExpose({
  removeRow,
  clearRows,
  adjustQty,
});

onUnmounted(() => {
  if (scrollTimer) clearTimeout(scrollTimer);
});
</script>

<style scoped>
/* 极细滚动条宽度 */
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

/* 轨道透明 */
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}

/* 滑块默认隐藏，但加上过渡动画 */
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: transparent;
  border-radius: 4px;
  transition: background-color 0.5s ease; /* 0.5秒平滑淡出 */
}

/* 当 is-scrolling 类存在时，滑块显示（半透明灰） */
.custom-scrollbar.is-scrolling::-webkit-scrollbar-thumb {
  background: rgba(156, 163, 175, 0.5);
  transition: background-color 0s; /* 出现时不需要过渡，瞬间出现 */
}

/* 隐藏数字输入框的上下小箭头 */
.no-spinner::-webkit-inner-spin-button,
.no-spinner::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
.no-spinner {
  -moz-appearance: textfield;
}
</style>
