<script setup>
import { useI18n } from "../../composables/useI18n";
import { autoGenerateBarcode, isValidEan13 } from "../../utils/barcode";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";

const props = defineProps({
  part: { type: Object, required: true },
  fieldErrors: { type: Object, required: true },
  marginPct: { type: [Number, String, null], default: null },
});

const emit = defineEmits(["update:marginPct"]);

const { t } = useI18n();

const tExt = {
  labelTierTaller: "Precio Taller ($)",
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
    <BaseInput
      v-model="part.category"
      :label="t.inventory.colCategory"
    />
    <BaseInput
      v-model="part.brand"
      :label="t.inventory.colBrand"
    />
    <BaseInput
      v-model="part.base_unit"
      :label="$tv('Unidad base')"
      :placeholder="'个'"
    />
    <BaseInput
      v-model="part.packaging_unit"
      :label="$tv('Unidad de empaque')"
      :placeholder="'箱'"
    />
    <BaseInput
      v-model.number="part.packaging_qty"
      type="number"
      min="1"
      step="1"
      :label="$tv('Cantidad por empaque')"
    />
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
      v-model.number="part.taller_price"
      type="number"
      :allow-calc="true"
      :label="tExt.labelTierTaller"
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
