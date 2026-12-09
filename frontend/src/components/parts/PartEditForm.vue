<script setup>
import { computed, ref, watch } from "vue";
import { useI18n, localize } from "../../composables/useI18n";
import { markupPct, formatMarkupPct } from "../../utils/margin";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import { ImagePlus, X, Tag, DollarSign, Warehouse } from "lucide-vue-next";
import { apiUrl } from "../../utils/api";
import {
  formatQty,
  qtyStep,
  qtyMin,
  qtyInputMode,
  roundQty,
} from "../../utils/quantity";
import {
  getFmcgPackUnit,
  getEffectivePackQty,
  getEffectivePackUnit,
  getEffectiveBaseUnit,
} from "../../utils/packaging";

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

const emit = defineEmits(["add-files", "remove-existing", "remove-new"]);

const { t } = useI18n();

// FMCG ProductUnit 存在时，POS 以非 base 单位的 qty_per_base 为准；
// 没有 FMCG 单位时才回退到 Product.packaging_qty（老商品）。
const fmcgPackUnit = computed(() => getFmcgPackUnit(props.part));
const hasFmcgPackaging = computed(() => Boolean(fmcgPackUnit.value));
const effectivePackQty = computed(() => getEffectivePackQty(props.part));
const effectivePackUnit = computed(() => getEffectivePackUnit(props.part));
const effectiveBaseUnit = computed(() => getEffectiveBaseUnit(props.part));
const baseAllowsDecimal = computed(() => {
  const name = String(effectiveBaseUnit.value || "").trim().toLowerCase();
  const unit = (props.unitsList || []).find(
    (row) => String(row?.name || "").trim().toLowerCase() === name,
  );
  return unit ? Boolean(unit.allows_decimal) : Boolean(props.part?.base_unit_allows_decimal);
});
const stockStep = computed(() => qtyStep(baseAllowsDecimal.value));
const stockMin = computed(() => qtyMin(baseAllowsDecimal.value, true));
const stockInputMode = computed(() => qtyInputMode(baseAllowsDecimal.value));

const unitOptions = computed(() => {
  const list = props.unitsList || [];
  const options = list.map((u) => ({ label: u.name, value: u.name }));
  if (effectiveBaseUnit.value && !options.find((o) => o.value === effectiveBaseUnit.value)) {
    options.unshift({ label: effectiveBaseUnit.value, value: effectiveBaseUnit.value });
  }
  if (
    effectivePackQty.value > 1 &&
    effectivePackUnit.value &&
    !options.find((o) => o.value === effectivePackUnit.value)
  ) {
    options.unshift({ label: effectivePackUnit.value, value: effectivePackUnit.value });
  }
  return options;
});

const packagingUnitOptions = computed(() =>
  unitOptions.value.filter((u) => u.value !== effectiveBaseUnit.value),
);

watch(
  () => props.part.base_unit,
  (newVal) => {
    if (hasFmcgPackaging.value) return;
    if (Number(props.part.packaging_qty) <= 1) {
      props.part.packaging_unit = newVal || "";
      props.part.packaging_qty = 1;
      return;
    }
    if (props.part.packaging_unit === newVal) {
      props.part.packaging_unit = "";
      props.part.packaging_qty = 1;
    }
  },
);

const categoryOptions = computed(() => {
  const list = props.categoriesList || [];
  const options = list.map((c) => ({ label: c.name, value: c.name }));

  if (props.part?.category && !options.find((o) => o.value === props.part.category)) {
    options.unshift({ label: props.part.category, value: props.part.category });
  }

  if (!options.find((o) => o.value === "General")) {
    options.unshift({ label: localize("General"), value: "General" });
  }
  return options;
});

const tExt = computed(() =>
  localize({
    labelTaxRate: "Tasa de IVA",
    taxRateStd: "16% (Estándar)",
    taxRateReduced: "8% (Reducido)",
    taxRateExempt: "0% (Exento)",
  }),
);

// La unidad de venta es la unidad mínima que descuenta inventario.
// El empaque solo agrupa unidades; no es un modo de venta separado.
const hasPackaging = computed(() => effectivePackQty.value > 1);
const baseUnitLabel = computed(() => effectiveBaseUnit.value);
const packUnitLabel = computed(() => effectivePackUnit.value);

const packagingSelection = computed({
  get: () => (hasPackaging.value ? effectivePackUnit.value : ""),
  set: (value) => {
    if (hasFmcgPackaging.value) return;
    if (!value) {
      props.part.packaging_qty = 1;
      props.part.packaging_unit = props.part.base_unit || "";
      return;
    }
    props.part.packaging_unit = value;
    if (Number(props.part.packaging_qty) <= 1) props.part.packaging_qty = 12;
  },
});

const packagingOptions = computed(() => [
  { label: localize("Sin empaque"), value: "" },
  ...packagingUnitOptions.value,
]);

const stockQty = computed(() => roundQty(Math.max(0, Number(props.part?.stock) || 0)));
const packQty = computed(() => {
  const qty = Number(effectivePackQty.value);
  return Number.isFinite(qty) && qty > 0 ? Math.trunc(qty) : 1;
});

const stockBoxText = computed(() => {
  if (!hasPackaging.value) return "";
  const boxes = Math.floor(stockQty.value / packQty.value);
  const remainder = roundQty(stockQty.value - boxes * packQty.value);
  return (
    `${formatQty(boxes)} ${packUnitLabel.value}` +
    (remainder > 0 ? ` + ${formatQty(remainder)} ${baseUnitLabel.value}` : "")
  );
});

const normalizePackagingQty = () => {
  if (hasFmcgPackaging.value) return;
  props.part.packaging_qty = Math.max(2, Math.trunc(Number(props.part.packaging_qty) || 2));
};

// Costo + margen: el porcentaje se calcula sobre el costo y escribe el precio regular.
const marginValue = computed(() => markupPct(props.part?.price, props.part?.cost_price));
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

const onMarginFocus = () => {
  marginFocused.value = true;
};
const onMarginBlur = () => {
  marginFocused.value = false;
  syncMarginInput();
};

const normalizedTaxRate = computed(() => {
  const rate = Number(props.part?.tax_rate ?? 0.16);
  return rate > 1 ? rate / 100 : rate;
});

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

const totalImages = computed(() => props.existingImages.length + props.newPreviews.length);
const emptySlots = computed(() => Math.max(0, props.maxImages - totalImages.value));
</script>

<template>
  <div class="product-form-draft grid grid-cols-1 items-stretch gap-2.5 xl:grid-cols-12">
    <!-- Identificación -->
    <section class="xl:col-span-5">
      <div class="flex h-full flex-col rounded-xl border border-line bg-surface-raised p-3.5">
        <div class="mb-2.5 flex items-center gap-2.5">
          <Tag :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Identificación') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>

        <div class="grid grid-cols-2 gap-x-3 gap-y-2.5 sm:grid-cols-4">
          <div class="col-span-2 sm:col-span-1">
            <BaseInput
              v-model="part.oem"
              data-testid="part-input-oem"
              size="sm"
              :label="$tv('Código *')"
              :error="fieldErrors.oem"
            />
          </div>
          <div v-if="part.id" class="col-span-2 sm:col-span-1">
            <BaseLabel>{{ $tv('Cód. interno') }}</BaseLabel>
            <div
              data-testid="part-internal-code-display"
              class="flex h-[34px] items-center truncate rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-secondary"
            >
              {{ part.internal_code || $tv('Se asigna automáticamente') }}
            </div>
          </div>
          <div :class="part.id ? 'col-span-2 sm:col-span-2' : 'col-span-2 sm:col-span-3'">
            <BaseInput
              v-model="part.name"
              size="sm"
              :label="$tv('Descripción *')"
              :error="fieldErrors.name"
            />
          </div>

          <div class="col-span-1">
            <BaseInput v-model="part.brand" size="sm" :label="$tv('Marca')" />
          </div>
          <div class="col-span-1 sm:col-span-2">
            <BaseSelect v-model="part.category" size="sm" :label="$tv('Categoría')" :options="categoryOptions" />
          </div>
          <div class="col-span-2 sm:col-span-1">
            <BaseInput v-model="part.cross_references" size="sm" :label="$tv('Referencia')" />
          </div>
        </div>
      </div>
    </section>

    <!-- Precios -->
    <section class="xl:col-span-7">
      <div class="flex h-full flex-col rounded-xl border border-line bg-surface-raised p-3.5">
        <div class="mb-2.5 flex items-center gap-2.5">
          <DollarSign :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Precios') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>

        <div class="grid grid-cols-3 gap-x-3 gap-y-2.5">
          <BaseInput
            v-if="showCost"
            v-model.number="part.cost_price"
            data-testid="part-input-cost"
            type="number"
            size="sm"
            :allow-calc="true"
            :label="$tv('Costo')"
          />
          <BaseInput
            v-model.number="part.price"
            data-testid="part-input-price"
            type="number"
            size="sm"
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
                class="erp-input h-[34px] w-full pr-7 text-right font-mono text-xs font-bold tabular-nums disabled:opacity-50"
                :class="marginValue == null ? 'text-muted' : marginValue < 0 ? 'text-danger' : 'text-primary'"
                @input="applyMarginToPrice"
                @focus="onMarginFocus"
                @blur="onMarginBlur"
              />
              <span class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs font-bold text-muted">%</span>
            </div>
          </div>
        </div>

        <div class="mt-2.5 grid grid-cols-3 gap-x-3 gap-y-2.5">
          <BaseInput v-model.number="part.mayorista_price" type="number" size="sm" :allow-calc="true" :label="$tv('Precio Mayor 1')" />
          <BaseInput v-model.number="part.taller_price" type="number" size="sm" :allow-calc="true" :label="$tv('Precio Mayor 2')" />
          <BaseInput v-model.number="part.mayor3_price" type="number" size="sm" :allow-calc="true" :label="$tv('Precio Mayor 3')" />
        </div>

        <p v-if="belowCostTiers.length" class="mt-2 text-[11px] font-semibold text-danger">
          {{ $tv('Precio por debajo del costo') }}:
          {{ belowCostTiers.map((tier) => $tv(tier)).join(' / ') }}
        </p>
      </div>
    </section>

    <!-- Inventario y empaque -->
    <section class="xl:col-span-12">
      <div class="rounded-xl border border-line bg-surface-raised p-3.5">
        <div class="mb-2.5 flex items-center gap-2.5">
          <Warehouse :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Inventario y empaque') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>

        <div class="grid grid-cols-1 items-end gap-3 xl:grid-cols-[.78fr_1.38fr_1fr]">
          <div>
            <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Unidad de venta') }}</label>
            <BaseSelect v-model="part.base_unit" size="sm" :options="unitOptions" :disabled="hasFmcgPackaging" aria-label="Unidad de venta" />
          </div>

          <div>
            <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Empaque') }}</label>
            <div class="flex items-center gap-2">
              <div class="min-w-0 flex-1">
                <BaseSelect
                  v-model="packagingSelection"
                  size="sm"
                  :options="packagingOptions"
                  :disabled="hasFmcgPackaging"
                  aria-label="Empaque"
                />
              </div>
              <template v-if="hasPackaging">
                <span class="shrink-0 text-xs font-bold text-muted">=</span>
                <div class="w-[92px] shrink-0">
                  <BaseInput
                    v-if="!hasFmcgPackaging"
                    v-model.number="part.packaging_qty"
                    type="number"
                    min="2"
                    step="1"
                    size="sm"
                    aria-label="Unidades por empaque"
                    @change="normalizePackagingQty"
                  />
                  <div
                    v-else
                    class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-2.5 font-mono text-xs font-bold text-secondary tabular-nums"
                  >
                    {{ effectivePackQty }}
                  </div>
                </div>
                <span class="shrink-0 text-xs font-bold text-secondary">{{ baseUnitLabel }}</span>
              </template>
            </div>
          </div>

          <div>
            <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ part.id ? t.inventory.colStock : $tv('Stock inicial') }}</label>
            <div class="flex items-end gap-2">
              <div class="relative min-w-0 flex-1">
                <BaseInput
                  v-if="!part.id"
                  v-model.number="part.stock"
                  data-testid="part-input-stock"
                  type="number"
                  :min="stockMin"
                  :step="stockStep"
                  :inputmode="stockInputMode"
                  size="sm"
                  class="pr-12"
                />
                <div
                  v-else
                  class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-secondary tabular-nums"
                >
                  {{ formatQty(stockQty) }}
                  <span class="ml-auto pl-2 font-sans text-[10px] font-bold text-muted">{{ baseUnitLabel }}</span>
                </div>
                <span
                  v-if="!part.id"
                  class="pointer-events-none absolute inset-y-0 right-2 flex items-center text-[10px] font-bold text-muted"
                >
                  {{ baseUnitLabel }}
                </span>
              </div>
              <span
                v-if="hasPackaging"
                class="mb-2 shrink-0 whitespace-nowrap rounded-md border border-accent/20 bg-accent/10 px-2 py-1 text-[11px] font-extrabold text-accent tabular-nums"
              >
                = {{ stockBoxText }}
              </span>
            </div>
          </div>
        </div>

        <div class="mt-3 grid grid-cols-1 gap-3 xl:grid-cols-3">
          <BaseInput v-model="part.bin_location" data-testid="part-input-bin" size="sm" :label="t.inventory.colBin" />
          <BaseInput
            v-model.number="part.min_stock"
            data-testid="part-input-min-stock"
            type="number"
            :min="stockMin"
            :step="stockStep"
            :inputmode="stockInputMode"
            size="sm"
            :label="$tv('Punto de reposición')"
          />
          <BaseSelect
            :model-value="normalizedTaxRate"
            size="sm"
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

    <!-- Imágenes -->
    <section class="xl:col-span-12">
      <div class="rounded-xl border border-line bg-surface-raised p-3.5">
        <div class="grid gap-3 xl:grid-cols-[200px_minmax(0,1fr)] xl:items-center">
          <div class="flex items-center gap-2.5">
            <ImagePlus :size="15" class="shrink-0 text-muted" />
            <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Imágenes') }}</span>
            <span class="h-px flex-1 bg-line"></span>
            <span class="text-[11px] font-bold text-muted tabular-nums">{{ totalImages }}/{{ maxImages }}</span>
          </div>

          <div class="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
            <div
              v-for="(img, idx) in existingImages"
              :key="'old-' + idx"
              class="group relative h-[64px] w-full overflow-hidden rounded-lg border border-line bg-surface-muted"
            >
              <img :src="apiUrl(img)" :alt="$tv('Imagen') + ' ' + (idx + 1)" class="h-full w-full object-cover" />
              <button
                type="button"
                class="absolute right-1 top-1 flex h-6 w-6 items-center justify-center rounded-md bg-black/55 text-white opacity-0 transition-opacity focus-visible:opacity-100 group-hover:opacity-100"
                :aria-label="$tv('Eliminar imagen')"
                @click="emit('remove-existing', idx)"
              >
                <X :size="12" />
              </button>
            </div>

            <div
              v-for="(src, idx) in newPreviews"
              :key="'new-' + idx"
              class="relative h-[64px] w-full overflow-hidden rounded-lg border border-accent/50 bg-surface-muted"
            >
              <img :src="src" :alt="$tv('Nueva imagen') + ' ' + (idx + 1)" class="h-full w-full object-cover" />
              <button
                type="button"
                class="absolute right-1 top-1 flex h-6 w-6 items-center justify-center rounded-md bg-black/55 text-white"
                :aria-label="$tv('Quitar imagen')"
                @click="emit('remove-new', idx)"
              >
                <X :size="12" />
              </button>
              <span class="absolute inset-x-0 bottom-0 bg-accent/85 py-0.5 text-center text-[9px] font-bold text-white">{{ $tv("Nueva") }}</span>
            </div>

            <label
              v-for="i in emptySlots"
              :key="'empty-' + i"
              class="flex h-[64px] w-full cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-line text-muted/60 transition-colors hover:border-accent hover:bg-accent/5 hover:text-accent"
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
        </div>
      </div>
    </section>
  </div>
</template>
