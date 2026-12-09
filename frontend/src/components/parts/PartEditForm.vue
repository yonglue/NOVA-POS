<script setup>
import AppButton from "../ui/AppButton.vue";
import { computed, ref, watch } from "vue";
import { useI18n, localize } from "../../composables/useI18n";
import { markupPct, formatMarkupPct } from "../../utils/margin";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import { ImagePlus, X, Tag, Boxes, DollarSign, Warehouse } from "lucide-vue-next";
import { apiUrl } from "../../utils/api";

const props = defineProps({
  part: { type: Object, required: true },
  fieldErrors: { type: Object, required: true },
  showCost: { type: Boolean, default: false },
  showProfit: { type: Boolean, default: false },
  categoriesList: { type: Array, default: () => [] },
  unitsList: { type: Array, default: () => [] },
  existingImages: { type: Array, default: () => [] },
  newPreviews: { type: Array, default: () => [] },
  maxImages: { type: Number, default: 5 },
});

const emit = defineEmits([
  "add-files",
  "remove-existing",
  "remove-new",
]);

const { t } = useI18n();




const packagingUnitOptions = computed(() => {
  return unitOptions.value.filter(u => u.value !== props.part.base_unit);
});

watch(() => props.part.base_unit, (newVal) => {
  if (props.part.packaging_unit === newVal) {
    props.part.packaging_unit = "";
    props.part.packaging_qty = 1;
  }
});

const unitOptions = computed(() => {
  const list = props.unitsList || [];
  const options = list.map(u => ({ label: u.name, value: u.name }));
  if (props.part?.base_unit && !options.find(o => o.value === props.part.base_unit)) {
    options.unshift({ label: props.part.base_unit, value: props.part.base_unit });
  }
  if (props.part?.packaging_unit && !options.find(o => o.value === props.part.packaging_unit)) {
    options.unshift({ label: props.part.packaging_unit, value: props.part.packaging_unit });
  }
  return options;
});

const categoryOptions = computed(() => {
  const list = props.categoriesList || [];
  const options = list.map(c => ({ label: c.name, value: c.name }));
  
  // 如果当前 part.category 有值，但不在列表里（比如历史脏数据），加上去防止下拉框为空
  if (props.part?.category && !options.find(o => o.value === props.part.category)) {
    options.unshift({ label: props.part.category, value: props.part.category });
  }
  
  // 确保至少有个默认的 General
  if (options.length === 0) {
    options.push({ label: localize('General'), value: 'General' });
  }
  return options;
});

// 静态对象不会跟着语言切换刷新，必须用 computed 包一层（P1-1）
const tExt = computed(() =>
  localize({
    labelTaxRate: "Tasa de IVA",
    taxRateStd: "16% (Estándar)",
    taxRateReduced: "8% (Reducido)",
    taxRateExempt: "0% (Exento)",
  }),
);

// 销售形态：unit = 只按最小单位卖；pack = 同时按整包装卖（对话式二选一，避免术语）
const salesMode = ref(Number(props.part?.packaging_qty) > 1 ? "pack" : "unit");
watch(
  () => props.part?.packaging_qty,
  (qty) => { if (Number(qty) > 1) salesMode.value = "pack"; },
);
const setSalesMode = (mode) => {
  salesMode.value = mode;
  if (mode === "unit") {
    props.part.packaging_qty = 1;
  } else if (Number(props.part.packaging_qty) <= 1) {
    props.part.packaging_qty = 12;
  }
};

// 成本加成：输入百分比即刻按成本反算售价；售价/成本变动时回写百分比。
const marginValue = computed(() =>
  markupPct(props.part?.price, props.part?.cost_price),
);
const marginPctInput = ref(null);
const marginFocused = ref(false);
const roundPrice = (value) => Math.round((Number(value) || 0) * 100) / 100;

const syncMarginInput = () => {
  const value = markupPct(props.part?.price, props.part?.cost_price);
  marginPctInput.value = value == null ? null : Number(value.toFixed(1));
};

watch(
  [() => props.part?.price, () => props.part?.cost_price],
  () => {
    if (!marginFocused.value) syncMarginInput();
  },
  { immediate: true },
);

const applyMarginToPrice = () => {
  const cost = Number(props.part?.cost_price) || 0;
  const pct = Number(marginPctInput.value);
  if (cost <= 0 || marginPctInput.value === "" || !Number.isFinite(pct)) return;
  props.part.price = roundPrice(cost * (1 + pct / 100));
};

const onMarginFocus = () => { marginFocused.value = true; };
const onMarginBlur = () => {
  marginFocused.value = false;
  syncMarginInput();
};

// 历史数据可能把 IVA 存成 16 而不是 0.16；下拉当前值统一按小数匹配
const normalizedTaxRate = computed(() => {
  const rate = Number(props.part?.tax_rate ?? 0.16);
  return rate > 1 ? rate / 100 : rate;
});

// 多级价低于成本提示：只提示已填写的价格层，0 视为未设置
const belowCostTiers = computed(() => {
  const cost = Number(props.part?.cost_price) || 0;
  if (cost <= 0) return [];
  const tiers = [];
  if (Number(props.part?.mayorista_price) > 0 && Number(props.part.mayorista_price) < cost) {
    tiers.push("Mayor 1");
  }
  if (Number(props.part?.taller_price) > 0 && Number(props.part.taller_price) < cost) {
    tiers.push("Mayor 2");
  }
  if (Number(props.part?.mayor3_price) > 0 && Number(props.part.mayor3_price) < cost) {
    tiers.push("Mayor 3");
  }
  return tiers;
});

const totalImages = computed(
  () => props.existingImages.length + props.newPreviews.length,
);

// 固定渲染 maxImages 个格子：空位也占位，既交代上限，又避免图片区下半截空一大块
const emptySlots = computed(() => Math.max(0, props.maxImages - totalImages.value));

</script>

<template>
  <div class="grid grid-cols-1 items-start gap-4 xl:grid-cols-12">

    <!-- 识别信息 -->
    <section class="xl:col-span-12">
      <div class="flex items-center gap-3 mb-2.5">
        <Tag :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">{{ $tv('Identificación') }}</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-2 gap-x-4 gap-y-3">
        <div class="col-span-2">
          <BaseInput
            v-model="part.oem"
            data-testid="part-input-oem"
            :label="$tv('Código *')"
            :placeholder="$tv('Ej. 17801-74060')"
            :error="fieldErrors.oem"
          />
        </div>
        <div class="col-span-2">
          <BaseInput
            v-model="part.internal_code"
            data-testid="part-input-internal-code"
            :label="$tv('Código interno (opcional)')"
            placeholder="NOVA-0001"
          />
        </div>
        <div class="col-span-2">
          <BaseInput
            v-model="part.name"
            :label="$tv('Descripción *')"
            :placeholder="$tv('Nombre del producto...')"
            :error="fieldErrors.name"
          />
        </div>
        <BaseInput v-model="part.brand" :label="$tv('Marca')" />

        <div>
          <BaseLabel>{{ $tv("Categoría") }}</BaseLabel>
          <BaseSelect v-model="part.category" :options="categoryOptions" />
        </div>
        <div class="col-span-2">
          <BaseInput
            v-model="part.cross_references"
            :label="$tv('Referencia')"
            :placeholder="$tv('Ej. WIX: 51348')"
          />
        </div>

      </div>
    </section>

    <!-- 价格 -->
    <section class="xl:col-span-7">
      <div class="flex items-center gap-3 mb-2.5">
        <DollarSign :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">{{ $tv('Precios') }}</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-3 gap-x-4 gap-y-3">
        <BaseInput
          v-if="showCost"
          v-model.number="part.cost_price"
          data-testid="part-input-cost"
          type="number"
          :allow-calc="true"
          :label="$tv('Costo')"
        />
        <BaseInput
          v-model.number="part.price"
          data-testid="part-input-price"
          type="number"
          :allow-calc="true"
          :label="$tv('Precio regular')"
          :error="fieldErrors.price"
        />
        <div v-if="showCost && showProfit">
          <BaseLabel>{{ $tv('Margen s/ costo (%)') }}</BaseLabel>
          <div class="relative">
            <input
              v-model.number="marginPctInput"
              data-testid="part-input-margin"
              type="number"
              step="0.1"
              :disabled="!Number(part.cost_price)"
              :placeholder="formatMarkupPct(marginValue)"
              class="erp-input h-[var(--erp-control-height)] w-full pr-7 text-right font-mono text-sm font-bold tabular-nums disabled:opacity-50"
              :class="marginValue == null ? 'text-muted' : marginValue < 0 ? 'text-danger' : 'text-primary'"
              @input="applyMarginToPrice"
              @focus="onMarginFocus"
              @blur="onMarginBlur"
            />
            <span class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs font-bold text-muted">%</span>
          </div>
          <p class="text-[11px] text-muted mt-1">{{ $tv('Al escribir un porcentaje, el precio se calcula sobre el costo.') }}</p>
        </div>
      </div>
      <div class="grid grid-cols-3 gap-x-4 gap-y-3 mt-3">
        <BaseInput
          v-model.number="part.mayorista_price"
          type="number"
          :allow-calc="true"
          :label="$tv('Precio Mayor 1')"
          :placeholder="$tv('Usa precio de lista')"
        />
        <BaseInput
          v-model.number="part.taller_price"
          type="number"
          :allow-calc="true"
          :label="$tv('Precio Mayor 2')"
          :placeholder="$tv('Usa precio de lista')"
        />
        <BaseInput
          v-model.number="part.mayor3_price"
          type="number"
          :allow-calc="true"
          :label="$tv('Precio Mayor 3')"
          :placeholder="$tv('Usa precio de lista')"
        />
      </div>
      <p class="text-[11px] text-muted mt-2">{{ $tv('Todos los precios incluyen IVA.') }}</p>
      <p v-if="belowCostTiers.length" class="text-[11px] text-danger mt-2">
        {{ $tv('Precio por debajo del costo') }}:
        {{ belowCostTiers.map((tier) => $tv(tier)).join(' / ') }}
      </p>
    </section>

    <!-- 库存与税 -->
    <section class="xl:col-span-5">
      <div class="flex items-center gap-3 mb-2.5">
        <Warehouse :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">{{ $tv('Inventario') }}</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-2 gap-x-4 gap-y-3">
        <div>
          <BaseInput
            v-if="!part.id"
            v-model.number="part.stock"
            data-testid="part-input-stock"
            type="number"
            min="0"
            step="1"
            :label="t.inventory.colStock"
            :hint="$tv('Se registra como carga inicial (IN), en unidades de venta.')"
          />
          <template v-else>
            <BaseLabel>{{ t.inventory.colStock }}</BaseLabel>
            <div class="h-[34px] flex items-center px-3 rounded-md border border-line bg-surface-muted text-sm font-bold text-primary tabular-nums">
              {{ Number(part.stock || 0) }}
            </div>
            <p class="text-[11px] text-muted mt-1">{{ $tv('Los ajustes se registran en Movimiento de inventario.') }}</p>
          </template>
        </div>
        <BaseInput
          v-model="part.bin_location"
          data-testid="part-input-bin"
          :label="t.inventory.colBin"
          :placeholder="$tv('Ej. A-01')"
        />
        <BaseInput
          v-model.number="part.min_stock"
          data-testid="part-input-min-stock"
          type="number"
          min="0"
          step="1"
          :label="$tv('Punto de reposición')"
        />
        <BaseInput
          v-model.number="part.max_stock"
          data-testid="part-input-max-stock"
          type="number"
          min="0"
          step="1"
          :label="$tv('Stock máximo')"
        />
        <div class="col-span-2">
          <BaseSelect
            :model-value="normalizedTaxRate"
            :label="tExt.labelTaxRate"
            :options="[
              { label: tExt.taxRateStd, value: 0.16 },
              { label: tExt.taxRateReduced, value: 0.08 },
              { label: tExt.taxRateExempt, value: 0 },
            ]"
            @update:model-value="(value) => (part.tax_rate = value)"
          />
        </div>
      </div>
    </section>

    <!-- 包装与单位 -->
    <section class="xl:col-span-12">
      <div class="flex items-center gap-3 mb-2.5">
        <Boxes :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">{{ $tv('Empaque y unidades') }}</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-3 gap-x-4 gap-y-3">
        <div class="col-span-3 rounded-lg border border-line bg-surface-muted px-3 py-2 text-[11px] leading-relaxed text-muted">
          {{ $tv('El inventario se cuenta en la Unidad de venta. El Empaque solo agrupa unidades; no tiene precio propio.') }}
        </div>
        <div class="col-span-3">
          <BaseLabel>{{ $tv('¿Cómo vendes este producto?') }}</BaseLabel>
          <div class="flex flex-wrap gap-2 mt-1">
            <button
              type="button"
              class="px-3 py-1.5 rounded-md text-xs font-bold border transition-colors"
              :class="salesMode === 'unit' ? 'border-accent text-accent bg-accent/10' : 'border-line text-muted hover:text-primary'"
              @click="setSalesMode('unit')"
            >
              {{ $tv('Solo por unidad de venta') }}
            </button>
            <button
              type="button"
              class="px-3 py-1.5 rounded-md text-xs font-bold border transition-colors"
              :class="salesMode === 'pack' ? 'border-accent text-accent bg-accent/10' : 'border-line text-muted hover:text-primary'"
              @click="setSalesMode('pack')"
            >
              {{ $tv('También por empaque') }}
            </button>
          </div>
        </div>
        <div>
          <BaseLabel>{{ $tv('Unidad de venta') }}</BaseLabel>
          <BaseSelect v-model="part.base_unit" :options="unitOptions" />
          <p class="text-[11px] text-muted mt-1">{{ $tv('Unidad mínima que descuenta inventario.') }}</p>
        </div>
        <div v-if="salesMode === 'pack'">
          <BaseLabel>{{ $tv('Empaque') }}</BaseLabel>
          <BaseSelect v-model="part.packaging_unit" :options="packagingUnitOptions" />
          <p class="text-[11px] text-muted mt-1">{{ $tv('El bulto que agrupa varias unidades de venta (Caja, Paquete…).') }}</p>
        </div>
        <BaseInput
          v-if="salesMode === 'pack'"
          v-model.number="part.packaging_qty"
          type="number"
          min="2"
          step="1"
          :label="$tv('Unidades por empaque')"
        />
        <p
          v-if="salesMode === 'pack' && part.packaging_unit && part.base_unit"
          class="col-span-3 -mt-1 text-[11px] font-bold"
          :class="Number(part.packaging_qty) > 1 ? 'text-accent' : 'text-danger'"
        >
          <template v-if="Number(part.packaging_qty) > 1">
            1 {{ part.packaging_unit }} = {{ part.packaging_qty }} {{ part.base_unit }}. El inventario y el precio se manejan por {{ part.base_unit }}; al vender un {{ part.packaging_unit }} se descuentan {{ part.packaging_qty }} {{ part.base_unit }} y se cobran {{ part.packaging_qty }} × precio regular.
          </template>
          <template v-else>
            {{ $tv('Debe ser 2 o más para tener empaque.') }}
          </template>
        </p>
      </div>
    </section>

    <!-- 图片：底部整行横排，5 个固定格子（空位也占位，交代上限） -->
    <section class="xl:col-span-12">
      <div class="flex items-center gap-3 mb-2.5">
        <ImagePlus :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">{{ $tv('Imágenes') }}</span>
        <span class="h-px flex-1 bg-line"></span>
        <span class="text-[11px] font-bold text-muted tabular-nums">{{ totalImages }}/{{ maxImages }}</span>
      </div>

      <div class="rounded-xl border border-line bg-surface-raised p-3 flex flex-col items-stretch gap-2">
        <div class="flex flex-wrap gap-2">
          <!-- 已有图片 -->
          <div
            v-for="(img, idx) in existingImages"
            :key="'old-' + idx"
            class="relative w-[72px] h-[72px] rounded-lg overflow-hidden border border-line bg-surface-muted group"
          >
            <img :src="apiUrl(img)" :alt="$tv('Imagen') + ' ' + (idx + 1)" class="w-full h-full object-cover" />
            <button
              type="button"
              class="absolute top-1 right-1 w-6 h-6 rounded-md bg-black/55 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-opacity"
              :aria-label="$tv('Eliminar imagen')"
              @click="emit('remove-existing', idx)"
            >
              <X :size="12" />
            </button>
          </div>

          <!-- 新增预览 -->
          <div
            v-for="(src, idx) in newPreviews"
            :key="'new-' + idx"
            class="relative w-[72px] h-[72px] rounded-lg overflow-hidden border border-accent/50 bg-surface-muted"
          >
            <img :src="src" :alt="$tv('Nueva imagen') + ' ' + (idx + 1)" class="w-full h-full object-cover" />
            <button
              type="button"
              class="absolute top-1 right-1 w-6 h-6 rounded-md bg-black/55 text-white flex items-center justify-center"
              :aria-label="$tv('Quitar imagen')"
              @click="emit('remove-new', idx)"
            >
              <X :size="12" />
            </button>
            <span class="absolute bottom-0 inset-x-0 bg-accent/85 text-white text-[9px] font-bold text-center py-0.5">{{ $tv("Nueva") }}</span>
          </div>

          <!-- 空位 = 添加入口 -->
          <label
            v-for="i in emptySlots"
            :key="'empty-' + i"
            class="w-[72px] h-[72px] rounded-lg border border-dashed border-line hover:border-accent hover:bg-accent/5 hover:text-accent text-muted/60 flex flex-col items-center justify-center gap-1 cursor-pointer transition-colors"
          >
            <ImagePlus :size="16" />
            <span v-if="i === 1" class="text-[10px] font-bold">{{ $tv('Añadir') }}</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              class="hidden"
              @change="(e) => { emit('add-files', Array.from(e.target.files || [])); e.target.value = ''; }"
            />
          </label>
        </div>

        <p class="text-[11px] text-muted leading-relaxed max-w-none">
          {{ $tv('Hasta 5 por producto · JPG / PNG / WEBP.') }}
        </p>
      </div>
    </section>
  </div>
</template>
