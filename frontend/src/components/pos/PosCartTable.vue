<template>
  <div ref="containerRef" @scroll.passive="handleScroll" :class="{ 'is-scrolling': isScrolling }" class="flex-1 flex flex-col overflow-y-auto overflow-x-hidden bg-surface rounded-xl border border-line relative custom-scrollbar w-full">
    <table class="w-full text-left border-collapse table-fixed" style="min-width: 800px;">
      <thead class="sticky top-0 bg-surface-muted z-10 shadow-sm">
        <tr class="border-b border-line text-secondary text-[11px] font-extrabold uppercase tracking-wider">
          <th class=" px-1 w-[40px] text-center">#</th>
          <th class=" px-1 w-[180px] text-left">OEM</th>
          <th class=" px-1 text-left">{{ $tv('PRODUCTO') }}</th>
          <th v-if="showDiscount" class=" px-1 w-[72px] text-center">%</th>
          <th class=" px-1 w-[100px] text-center">{{ $tv('PRECIO') }}</th>
          <th class=" px-1 w-[80px] text-center">{{ $tv('CANT.') }}</th>
          <th class=" px-1 w-[80px] text-center">{{ $tv('UNIDAD') }}</th>
          <th class=" px-1 w-[100px] text-right pr-4">{{ $tv('SUBTOTAL') }}</th>
          <th class=" pl-1 pr-3 w-[56px] text-center">{{ $tv('ACCIÓN') }}</th>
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
          
          <!-- OEM 搜索框 -->
          <td class=" px-1 relative">
            <input
              :ref="el => setInputRef(el, index)"
              v-model="row.oem"
              @input="handleOemInput(index)"
              @keydown="handleKeyDown($event, index)"
              @focus="activeRowIndex = index"
              type="text"
              class="w-full bg-transparent text-left font-mono font-bold text-primary outline-none uppercase text-sm placeholder:text-muted/30 py-1 px-2 rounded hover:bg-surface-raised focus:bg-surface-raised transition-colors border-0"
              :placeholder="$tv('Buscar OEM...')"
            />
            <!-- 下拉预览 -->
            <div v-if="activeRowIndex === index && showDropdown && filteredParts.length > 0" class="absolute left-1 top-full mt-1 w-80 bg-surface rounded-lg shadow-xl border border-line overflow-hidden z-50">
              <div
                v-for="(part, idx) in filteredParts.slice(0, 5)"
                :key="part.id"
                @click.stop="selectPart(index, part)"
                :class="[
                  'px-3 py-2 cursor-pointer flex justify-between items-center border-b border-line/50 last:border-0 text-xs',
                  idx === highlightedIndex ? 'bg-accent/10 border-l-2 border-accent' : 'hover:bg-surface-raised'
                ]"
              >
                <div>
                  <span class="font-mono font-bold text-accent">{{ part.oem }}</span>
                  <span class="ml-2 text-primary">{{ part.name }}</span>
                </div>
                <div class="font-mono text-muted">$ {{ part.price.toFixed(2) }}</div>
              </div>
            </div>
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
              :ref="el => setQtyRef(el, index)"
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
            {{ row.price ? `$ ${(row.price * row.quantity).toFixed(2)}` : '-' }}
          </td>
          
          <!-- 删除 -->
          <td class=" px-1 text-center">
            <AppButton
              v-if="row.oem"
              variant="ghost"
              size="sm"
              icon-only
              class="text-danger hover:bg-danger/10"
              :icon="Trash2"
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
      <p class="text-xs text-muted font-medium mt-1 max-w-md">{{ $tv('Escriba el OEM o nombre en la primera fila. También puede escanear el código de barras.') }}</p>
      <div class="flex flex-wrap items-center justify-center gap-2 mt-4">
        <span class="px-2.5 py-1 rounded-md bg-surface-raised border border-line text-[10px] font-bold text-secondary">↑↓ {{ $tv('Navegar') }}</span>
        <span class="px-2.5 py-1 rounded-md bg-surface-raised border border-line text-[10px] font-bold text-secondary">Enter {{ $tv('Agregar') }}</span>
        <span class="px-2.5 py-1 rounded-md bg-surface-raised border border-line text-[10px] font-bold text-secondary">Esc {{ $tv('Limpiar') }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, watch, onUnmounted } from "vue";
import { ScanLine, Trash2 } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { pickPrice } from "../../utils/pricing";

const props = defineProps({
  cartItems: { type: Array, required: true },
  partsList: { type: Array, required: true },
  clientType: { type: String, default: "Regular" },
  selectedCartIndex: { type: Number, default: -1 },
  // 批发开单：显示行折扣列（POS 快速收银保持不显示）
  showDiscount: { type: Boolean, default: false },
});

const emit = defineEmits(["select-item", "update-cart", "duplicate-error"]);

const displayRows = ref([]);
const activeRowIndex = ref(0);
const showDropdown = ref(false);
const highlightedIndex = ref(0);
const inputRefs = ref({});
const qtyInputRefs = ref({});
const containerRef = ref(null);

const setInputRef = (el, index) => { if (el) inputRefs.value[index] = el; };
const setQtyRef = (el, index) => { if (el) qtyInputRefs.value[index] = el; };

const blankRow = () => ({ _key: Date.now() + Math.random(), oem: "", name: "", price: 0, quantity: 1, id: null });

const initRows = () => {
  const rows = props.cartItems.map(item => ({ ...item, _key: Date.now() + Math.random() }));
  // 只保留一条空录入行，避免空购物车被 20 条占位行撑满。
  rows.push(blankRow());
  displayRows.value = rows;
  nextTick(() => { inputRefs.value[0]?.focus(); });
};

onMounted(() => initRows());

watch(() => props.cartItems.length, (newLen) => {
  if (newLen === 0) {
    displayRows.value = [];
    initRows();
    activeRowIndex.value = 0;
  }
});

const filteredParts = computed(() => {
  const q = displayRows.value[activeRowIndex.value]?.oem?.toLowerCase().trim();
  if (!q) return [];
  return props.partsList.filter(p => p.oem.toLowerCase().includes(q) || p.name.toLowerCase().includes(q));
});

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

const handleOemInput = (index) => {
  showDropdown.value = true;
  highlightedIndex.value = 0;
  if (!displayRows.value[index].oem) {
    displayRows.value[index].name = "";
    displayRows.value[index].price = 0;
    displayRows.value[index].id = null;
    emit("update-cart", displayRows.value.filter(r => r.oem));
  }
};

const handleKeyDown = (e, index) => {
  if (showDropdown.value && filteredParts.value.length > 0) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      highlightedIndex.value = (highlightedIndex.value + 1) % Math.min(filteredParts.value.length, 5);
      return;
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      highlightedIndex.value = (highlightedIndex.value - 1 + Math.min(filteredParts.value.length, 5)) % Math.min(filteredParts.value.length, 5);
      return;
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (filteredParts.value[highlightedIndex.value]) {
        selectPart(index, filteredParts.value[highlightedIndex.value]);
      }
      return;
    } else if (e.key === "Escape") {
      showDropdown.value = false;
      return;
    }
  } else {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (index + 1 < displayRows.value.length) inputRefs.value[index + 1]?.focus();
      return;
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (index > 0) inputRefs.value[index - 1]?.focus();
      return;
    } else if (e.key === "Enter") {
       e.preventDefault();
       if (displayRows.value[index].id) {
          if (index + 1 < displayRows.value.length) inputRefs.value[index + 1]?.focus();
       }
       return;
    }
  }
  if (e.key === "ArrowRight" && index !== -1) {
    e.preventDefault();
    qtyInputRefs.value[index]?.focus();
  }
};

const selectPart = (index, part) => {
  // 1. 全局查重：只要购物车里已经有这个商品，直接拦死！
  const existingRowIndex = displayRows.value.findIndex(
    (r) =>
      r.oem &&
      ((r.id != null && part.id != null && r.id === part.id) ||
        (r.oem === part.oem &&
          (r.brand || "GENERAL") === (part.brand || "GENERAL"))),
  );
  
  if (existingRowIndex !== -1) {
    emit("duplicate-error", part.name);
    
    // 暴力清空当前输入
    const row = displayRows.value[index];
    row.oem = "";
    row.name = "";
    row.price = 0;
    row.id = null;
    showDropdown.value = false;
    
    // 重新获取焦点，不准留下任何脏数据
    nextTick(() => {
      if (inputRefs.value[index]) {
        inputRefs.value[index].value = ""; // 强制 DOM 清空
        inputRefs.value[index].focus();
      }
    });
    return;
  }

  // 2. 正常填入
  const row = displayRows.value[index];
  row.oem = part.oem;
  row.name = part.name;
  row.id = part.id;
  row.quantity = 1;
  row.unit_code = "base";
  row.discount_percent = 0;
  const basePrice = pickPrice(part, props.clientType);
  row.base_price = basePrice;
  row.packaging_qty = packagingQtyFor(part);
  row.units = Array.isArray(part.units) ? part.units : [];
  row.has_any_units = row.units.length > 0 || Boolean(part.has_any_units);
  
  // 容错处理那个该死的 ↑ 符号
  row.base_unit = (part.base_unit && part.base_unit !== '↑') ? part.base_unit : '个';
  row.packaging_unit = part.packaging_unit || null;
  
  // 箱价 = 客户等级基础价 × 换算率（mayorista_price 是单价，不是箱价）
  row.packaging_price = basePrice * row.packaging_qty;
  row.price = basePrice;
  row.cost_price = part.cost_price || 0;
  row.tax_rate = part.tax_rate ?? 0.16;
  // 右侧预览需要首图与库存（否则只有占位图标 / "Stock: pcs"）
  row.image_url = part.image_url || "";
  row.stock = part.stock;
  
  showDropdown.value = false;
  emit("update-cart", displayRows.value.filter(r => r.oem));
  emit("select-item", index);
  
  nextTick(() => {
    if (index + 1 >= displayRows.value.length) {
      displayRows.value.push(blankRow());
    }
    activeRowIndex.value = index + 1;
    setTimeout(() => { inputRefs.value[index + 1]?.focus(); }, 10);
  });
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
  row.price = Number((base * (1 - pct / 100)).toFixed(2));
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
  const last = displayRows.value[displayRows.value.length - 1];
  if (!last || last.oem) displayRows.value.push(blankRow());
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
  focusFirstEmptyRow: () => {
    const idx = displayRows.value.findIndex(r => !r.id);
    if (idx !== -1) inputRefs.value[idx]?.focus();
  }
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
