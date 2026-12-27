<script setup>
import { computed, watch } from "vue";
import { useI18n, localize } from "../../composables/useI18n";
import PriceMarginInput from "./PriceMarginInput.vue";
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

const emit = defineEmits(["add-files", "remove-existing", "remove-new", "update-field"]);

// 表单字段统一通过 update-field 回传，由父级写入正在编辑的 part 对象，避免子组件直接改 prop。
const setField = (key, value) => emit("update-field", key, value);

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
      setField("packaging_unit", newVal || "");
      setField("packaging_qty", 1);
      return;
    }
    if (props.part.packaging_unit === newVal) {
      setField("packaging_unit", "");
      setField("packaging_qty", 1);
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
    labelTaxRate: "IVA",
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
      setField("packaging_qty", 1);
      setField("packaging_unit", props.part.base_unit || "");
      return;
    }
    setField("packaging_unit", value);
    if (Number(props.part.packaging_qty) <= 1) setField("packaging_qty", 12);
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
  setField("packaging_qty", Math.max(2, Math.trunc(Number(props.part.packaging_qty) || 2)));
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
  if (Number(props.part?.mayor2_price) > 0 && Number(props.part.mayor2_price) < cost) {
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
  <div class="product-form-draft grid grid-cols-1 items-stretch gap-[var(--part-form-gap)] xl:grid-cols-12">
    <!-- Identificación -->
    <section class="min-w-0 xl:col-span-6" data-testid="part-card-identificacion">
      <div class="flex h-full flex-col rounded-xl border border-line bg-surface-raised p-[var(--part-card-pad)]">
        <div class="mb-[var(--part-card-header-gap)] flex items-center gap-2.5">
          <Tag :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Identificación') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>

        <div class="grid grid-cols-2 gap-x-3 gap-y-2.5">
          <div :class="part.id ? 'col-span-1' : 'col-span-2'">
            <BaseInput
              :model-value="part.code"
              @update:model-value="setField('code', $event)"
              data-testid="part-input-code"
              :data-autofocus="!part.id ? 'true' : undefined"
              size="sm"
              :label="$tv('Código *')"
              :error="fieldErrors.code"
            />
          </div>
          <div v-if="part.id" class="col-span-1">
            <BaseLabel>{{ $tv('Cód. interno') }}</BaseLabel>
            <div
              data-testid="part-internal-code-display"
              class="flex h-[34px] items-center truncate rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-secondary"
            >
              {{ part.internal_code || $tv('Se asigna automáticamente') }}
            </div>
          </div>
          <div class="col-span-2">
            <BaseInput
              :model-value="part.name"
              @update:model-value="setField('name', $event)"
              data-kb-longtext
              size="sm"
              :label="$tv('Descripción *')"
              :error="fieldErrors.name"
            />
          </div>

          <div class="col-span-1">
            <BaseInput :model-value="part.brand" @update:model-value="setField('brand', $event)" size="sm" :label="$tv('Marca')" />
          </div>
          <div class="col-span-1">
            <BaseSelect :model-value="part.category" @update:model-value="setField('category', $event)" data-testid="part-category-select" size="sm" :label="$tv('Categoría')" :options="categoryOptions" />
          </div>
          <div class="col-span-2">
            <BaseInput :model-value="part.cross_references" @update:model-value="setField('cross_references', $event)" data-kb-longtext size="sm" :label="$tv('Referencia')" />
          </div>
        </div>
      </div>
    </section>

    <!-- Precios -->
    <section class="min-w-0 xl:col-span-6" data-testid="part-card-precios">
      <div class="flex h-full flex-col rounded-xl border border-line bg-surface-raised p-[var(--part-card-pad)]">
        <div class="mb-[var(--part-card-header-gap)] flex items-center gap-2.5">
          <DollarSign :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Precios') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>

        <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
          <BaseInput
            v-if="showCost"
            :model-value="part.cost_price"
            @update:model-value="setField('cost_price', $event)"
            data-testid="part-input-cost"
            type="number"
            size="sm"
            :allow-calc="true"
            :label="$tv('Costo')"
          />
          <PriceMarginInput
            :model-value="part.price"
            @update:model-value="setField('price', $event)"
            :cost="part.cost_price"
            testid="part-input-price"
            :show-margin="showProfit"
            :error="fieldErrors.price"
            :label="$tv('Precio regular')"
          />
          <PriceMarginInput
            :model-value="part.mayorista_price"
            @update:model-value="setField('mayorista_price', $event)"
            :cost="part.cost_price"
            testid="part-input-mayor1"
            :show-margin="showProfit"
            :label="$tv('Precio Mayor 1')"
          />
          <PriceMarginInput
            :model-value="part.mayor2_price"
            @update:model-value="setField('mayor2_price', $event)"
            :cost="part.cost_price"
            testid="part-input-mayor2"
            :show-margin="showProfit"
            :label="$tv('Precio Mayor 2')"
          />
          <PriceMarginInput
            :model-value="part.mayor3_price"
            @update:model-value="setField('mayor3_price', $event)"
            :cost="part.cost_price"
            testid="part-input-mayor3"
            :show-margin="showProfit"
            :label="$tv('Precio Mayor 3')"
          />
        </div>

        <p v-if="belowCostTiers.length" class="mt-2 text-[11px] font-semibold text-danger">
          {{ $tv('Precio por debajo del costo') }}:
          {{ belowCostTiers.map((tier) => $tv(tier)).join(' / ') }}
        </p>
      </div>
    </section>

    <!-- Inventario y empaque -->
    <section class="min-w-0 xl:col-span-12" data-testid="part-card-inventario">
      <div class="rounded-xl border border-line bg-surface-raised p-[var(--part-card-pad)]">
        <div class="mb-[var(--part-card-header-gap)] flex items-center gap-2.5">
          <Warehouse :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Inventario y empaque') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>

        <div class="grid grid-cols-1 items-end gap-3 xl:grid-cols-3">
          <div>
            <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Unidad de venta') }}</label>
            <BaseSelect :model-value="part.base_unit" @update:model-value="setField('base_unit', $event)" size="sm" :options="unitOptions" :disabled="hasFmcgPackaging" aria-label="Unidad de venta" />
          </div>

          <div>
            <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Empaque') }}</label>
            <div class="flex items-center gap-2">
              <div class="min-w-0 flex-[2]">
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
                <div class="min-w-0 flex-1">
                  <BaseInput
                    v-if="!hasFmcgPackaging"
                    :model-value="part.packaging_qty"
                    @update:model-value="setField('packaging_qty', $event)"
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
                  :model-value="part.stock"
                  @update:model-value="setField('stock', $event)"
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
                  class="flex h-[34px] items-center rounded-lg border border-accent/25 bg-accent/5 px-3 font-mono text-sm font-black text-primary tabular-nums shadow-xs"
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
          <BaseInput :model-value="part.bin_location" @update:model-value="setField('bin_location', $event)" data-testid="part-input-bin" size="sm" :label="t.inventory.colBin" />
          <BaseInput
            :model-value="part.min_stock"
            @update:model-value="setField('min_stock', $event)"
            data-testid="part-input-min-stock"
            type="number"
            :min="stockMin"
            :step="stockStep"
            :inputmode="stockInputMode"
            size="sm"
            class="pr-12"
            :label="$tv('Punto de reposición')"
          >
            <template #suffix>
              <span class="text-[10px] font-bold text-muted">{{ baseUnitLabel }}</span>
            </template>
          </BaseInput>
          <BaseSelect
            :model-value="normalizedTaxRate"
            data-testid="part-iva-select"
            size="sm"
            :label="tExt.labelTaxRate"
            :options="[
              { label: tExt.taxRateStd, value: 0.16 },
              { label: tExt.taxRateReduced, value: 0.08 },
              { label: tExt.taxRateExempt, value: 0 },
            ]"
            @update:model-value="setField('tax_rate', $event)"
          />
        </div>
      </div>
    </section>

    <!-- Imágenes -->
    <section class="xl:col-span-12" data-testid="part-card-imagenes">
      <div class="rounded-xl border border-line bg-surface-raised p-[var(--part-card-pad)]">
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
              class="group relative h-[var(--part-image-h)] w-full overflow-hidden rounded-lg border border-line bg-surface-muted"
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
              class="relative h-[var(--part-image-h)] w-full overflow-hidden rounded-lg border border-accent/50 bg-surface-muted"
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
              class="flex h-[var(--part-image-h)] w-full cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-line text-muted/60 transition-colors hover:border-accent hover:bg-accent/5 hover:text-accent"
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
