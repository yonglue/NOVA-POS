<script setup>
import AppButton from "../ui/AppButton.vue";
import { computed, watch } from "vue";
import { useI18n } from "../../composables/useI18n";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import CrossReferencesInput from "./CrossReferencesInput.vue";
import { ImagePlus, X, Tag, Boxes, DollarSign, Warehouse } from "lucide-vue-next";
import { apiUrl } from "../../utils/api";

const props = defineProps({
  part: { type: Object, required: true },
  fieldErrors: { type: Object, required: true },
  marginPct: { type: [Number, String, null], default: null },
  categoriesList: { type: Array, default: () => [] },
  unitsList: { type: Array, default: () => [] },
  existingImages: { type: Array, default: () => [] },
  newPreviews: { type: Array, default: () => [] },
  maxImages: { type: Number, default: 5 },
});

const emit = defineEmits([
  "update:marginPct",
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

const totalImages = computed(
  () => props.existingImages.length + props.newPreviews.length,
);

// 固定渲染 maxImages 个格子：空位也占位，既交代上限，又避免图片区下半截空一大块
const emptySlots = computed(() => Math.max(0, props.maxImages - totalImages.value));

const onMarginInput = (raw) => {
  emit("update:marginPct", raw);
};
</script>

<template>
  <div class="space-y-5">
    <!-- 图片：整行横排，5 个固定格子（空位也占位，交代上限） -->
    <section>
      <div class="flex items-center gap-3 mb-2.5">
        <ImagePlus :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">Imágenes</span>
        <span class="h-px flex-1 bg-line"></span>
        <span class="text-[11px] font-bold text-muted tabular-nums">{{ totalImages }}/{{ maxImages }}</span>
      </div>

      <div class="rounded-xl border border-line bg-surface-raised p-3 flex flex-wrap items-center gap-4">
        <div class="flex flex-wrap gap-2.5">
          <!-- 已有图片 -->
          <div
            v-for="(img, idx) in existingImages"
            :key="'old-' + idx"
            class="relative w-[80px] h-[80px] rounded-lg overflow-hidden border border-line bg-surface-muted group"
          >
            <img :src="apiUrl(img)" :alt="'Imagen ' + (idx + 1)" class="w-full h-full object-cover" />
            <button
              type="button"
              class="absolute top-1 right-1 w-6 h-6 rounded-md bg-black/55 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-opacity"
              aria-label="Eliminar imagen"
              @click="emit('remove-existing', idx)"
            >
              <X :size="12" />
            </button>
          </div>

          <!-- 新增预览 -->
          <div
            v-for="(src, idx) in newPreviews"
            :key="'new-' + idx"
            class="relative w-[80px] h-[80px] rounded-lg overflow-hidden border border-accent/50 bg-surface-muted"
          >
            <img :src="src" :alt="'Nueva imagen ' + (idx + 1)" class="w-full h-full object-cover" />
            <button
              type="button"
              class="absolute top-1 right-1 w-6 h-6 rounded-md bg-black/55 text-white flex items-center justify-center"
              aria-label="Quitar imagen"
              @click="emit('remove-new', idx)"
            >
              <X :size="12" />
            </button>
            <span class="absolute bottom-0 inset-x-0 bg-accent/85 text-white text-[9px] font-bold text-center py-0.5">Nueva</span>
          </div>

          <!-- 空位 = 添加入口 -->
          <label
            v-for="i in emptySlots"
            :key="'empty-' + i"
            class="w-[80px] h-[80px] rounded-lg border border-dashed border-line hover:border-accent hover:bg-accent/5 hover:text-accent text-muted/60 flex flex-col items-center justify-center gap-1 cursor-pointer transition-colors"
          >
            <ImagePlus :size="16" />
            <span v-if="i === 1" class="text-[10px] font-bold">Añadir</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              class="hidden"
              @change="(e) => { emit('add-files', Array.from(e.target.files || [])); e.target.value = ''; }"
            />
          </label>
        </div>

        <p class="text-[11px] text-muted leading-relaxed max-w-[260px]">
          Hasta {{ maxImages }} por producto · JPG / PNG / WEBP.<br />
          Se optimizan a 1600px antes de subir.
        </p>
      </div>
    </section>

    <!-- 识别信息 -->
    <section>
      <div class="flex items-center gap-3 mb-2.5">
        <Tag :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">Identificación</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-3 gap-x-4 gap-y-3">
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
        <BaseInput v-model="part.brand" :label="t.inventory.colBrand" />

        <div>
          <BaseLabel>{{ t.inventory.colCategory }}</BaseLabel>
          <BaseSelect v-model="part.category" :options="categoryOptions" />
        </div>

        <div class="col-span-2">
          <CrossReferencesInput
            v-model="part.cross_references"
            label="Referencias cruzadas"
            hint="Códigos equivalentes de este producto: número alterno, código de proveedor, código anterior. Enter para añadir."
          />
        </div>
      </div>
    </section>

    <!-- 包装与单位 -->
    <section>
      <div class="flex items-center gap-3 mb-2.5">
        <Boxes :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">Empaque y unidades</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-3 gap-x-4 gap-y-3">
        <div>
          <BaseLabel>{{ $tv('Unidad de venta') }}</BaseLabel>
          <BaseSelect v-model="part.base_unit" :options="unitOptions" />
          <p class="text-[11px] text-muted mt-1">{{ $tv('La unidad mínima en la que vendes (Unidad, Litro, Metro…).') }}</p>
        </div>
        <div>
          <BaseLabel>{{ $tv('Empaque') }}</BaseLabel>
          <BaseSelect v-model="part.packaging_unit" :options="packagingUnitOptions" />
          <p class="text-[11px] text-muted mt-1">{{ $tv('Cómo llega el producto (Caja, Paquete…). Opcional.') }}</p>
        </div>
        <BaseInput
          v-model.number="part.packaging_qty"
          type="number"
          min="1"
          step="1"
          :label="$tv('Unidades por empaque')"
        />
        <p
          v-if="part.packaging_unit && part.base_unit"
          class="col-span-3 -mt-1 text-[11px] font-bold"
          :class="Number(part.packaging_qty) > 1 ? 'text-accent' : 'text-muted'"
        >
          <template v-if="Number(part.packaging_qty) > 1">
            1 {{ part.packaging_unit }} = {{ part.packaging_qty }} {{ part.base_unit }} — puedes vender {{ part.base_unit }} suelta o {{ part.packaging_unit }} completa.
          </template>
          <template v-else>
            Sin empaque configurado: se vende solo por {{ part.base_unit }}.
          </template>
        </p>
      </div>
    </section>

    <!-- 价格 -->
    <section>
      <div class="flex items-center gap-3 mb-2.5">
        <DollarSign :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">Precios</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-4 gap-x-4 gap-y-3">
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
      </div>
    </section>

    <!-- 库存与税 -->
    <section>
      <div class="flex items-center gap-3 mb-2.5">
        <Warehouse :size="14" class="text-muted shrink-0" />
        <span class="text-[11px] font-extrabold uppercase tracking-wider text-muted">Inventario</span>
        <span class="h-px flex-1 bg-line"></span>
      </div>

      <div class="grid grid-cols-3 gap-x-4 gap-y-3">
        <div>
          <BaseLabel>{{ t.inventory.colStock }}</BaseLabel>
          <div class="h-[34px] flex items-center px-3 rounded-md border border-line bg-surface-muted text-sm font-bold text-primary tabular-nums">
            {{ Number(part.stock || 0) }}
          </div>
          <p class="text-[11px] text-muted mt-1">{{ part.id ? 'Los ajustes se registran en Movimiento de inventario.' : 'Se crea en 0; ingrese stock desde Inventario → Movimiento.' }}</p>
        </div>
        <BaseInput
          v-model="part.bin_location"
          :label="t.inventory.colBin"
          :placeholder="'Ej. A-01'"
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
      </div>
    </section>
  </div>
</template>
