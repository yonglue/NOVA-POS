<script setup>
import { computed, watch } from "vue";
import { useI18n } from "../../composables/useI18n";
import { autoGenerateBarcode, isValidEan13 } from "../../utils/barcode";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";

const props = defineProps({
  part: { type: Object, required: true },
  fieldErrors: { type: Object, required: true },
  marginPct: { type: [Number, String, null], default: null },
  categoriesList: { type: Array, default: () => [] },
  unitsList: { type: Array, default: () => [] },
});

const emit = defineEmits(["update:marginPct"]);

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
    options.push({ label: 'General', value: 'General' });
  }
  return options;
});

const tExt = {
  labelTierMayorista: "Precio Mayorista ($)",
  labelTaxRate: "Tasa de IVA",
  taxRateStd: "16% (Estándar)",
  taxRateReduced: "8% (Reducido)",
  taxRateExempt: "0% (Exento)",
};

const onMarginInput = (raw) => {
  emit("update:marginPct", raw);
};
</script>

<template>
  <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
    <BaseInput
      v-model="part.oem"
      data-testid="part-input-oem"
      :label="t.inventory.colOem + ' *'"
      :placeholder="$tv('Ingrese OEM...')"
      :error="fieldErrors.oem"
    />
    <BaseInput
      v-model="part.name"
      :label="t.inventory.colName + ' *'"
      :placeholder="$tv('Ingrese nombre...')"
      :error="fieldErrors.name"
    />
    <div>
      <BaseInput
        v-model="part.barcode"
        :label="$tv('Código de barras')"
        :placeholder="'Ej. 7591234567890 (opcional)'"
      />
      <div class="flex items-center gap-2 mt-1.5">
        <button
          type="button"
          @click="
            part.barcode = autoGenerateBarcode(
              part.oem || part.name,
            )
          "
          class="text-xs bg-accent/10 dark:bg-accent/20 hover:bg-accent/20 text-accent dark:text-accent px-3 py-1 rounded-lg font-bold  cursor-pointer"
        >
          {{ "Generar" }}
        </button>
        <span
          v-if="
            part.barcode && !isValidEan13(part.barcode)
          "
          class="text-xs text-rose-600 dark:text-rose-400 dark:text-rose-400 font-bold"
          >{{ $tv("EAN-13 inválido") }}</span
        >
        <span
          v-else-if="part.barcode"
          class="text-xs text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 font-bold"
          >{{ $tv("EAN-13 válido") }}</span
        >
      </div>
    </div>
    <div>
      <BaseLabel>{{ t.inventory.colCategory }}</BaseLabel>
      <BaseSelect
        v-model="part.category"
        :options="categoryOptions"
      />
    </div>
    <BaseInput
      v-model="part.brand"
      :label="t.inventory.colBrand"
    />
    <div>
      <BaseLabel>{{ $tv('Unidad base') }}</BaseLabel>
      <BaseSelect v-model="part.base_unit" :options="unitOptions" />
    </div>
    <div>
      <BaseLabel>{{ $tv('Unidad de empaque') }}</BaseLabel>
      <BaseSelect v-model="part.packaging_unit" :options="packagingUnitOptions" />
    </div>
    <div>
      <BaseInput
        v-model.number="part.packaging_qty"
        type="number"
        min="1"
        step="1"
        :label="$tv('Cantidad por empaque')"
      />
      <p v-if="part.packaging_unit && part.base_unit" class="text-[11px] text-accent mt-1 font-bold">
        1 {{ part.packaging_unit }} = {{ part.packaging_qty || 1 }} {{ part.base_unit }}
      </p>
    </div>
    <BaseInput
      v-model.number="part.cost_price"
      data-testid="part-input-cost"
      type="number"
      :allow-calc="true"
      :label="t.inventory.costPrice"
    />
    <BaseInput
      :model-value="marginPct ?? ''"
      data-testid="part-input-margin"
      @update:model-value="onMarginInput"
      type="number"
      :label="t.inventory.profitMargin"
      :hint="'Ej: 30 → calcula precio'"
    />
    <BaseInput
      v-model.number="part.price"
      data-testid="part-input-price"
      type="number"
      :allow-calc="true"
      :label="t.inventory.colPriceUsd"
    />
    
    <BaseInput
      v-model.number="part.mayorista_price"
      type="number"
      :allow-calc="true"
      :label="tExt.labelTierMayorista"
    />
    <BaseInput
      v-model.number="part.stock"
      type="number"
      :allow-calc="true"
      :label="t.inventory.colStock"
    />
    <BaseSelect
      v-model.number="part.tax_rate"
      :label="tExt.labelTaxRate"
      :options="[
        { label: tExt.taxRateStd, value: 0.16 },
        { label: tExt.taxRateReduced, value: 0.08 },
        { label: tExt.taxRateExempt, value: 0 },
      ]"
    />
    <BaseInput
      v-model="part.bin_location"
      :label="t.inventory.colBin"
      :placeholder="'Ej. A-01'"
    />
  </div>
</template>
