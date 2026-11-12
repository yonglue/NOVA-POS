<script setup>
import { useI18n } from "../../composables/useI18n";
import { isValidEan13 } from "../../utils/barcode";
import { apiUrl } from "../../utils/api";
import BarcodeSvg from "../ui/BarcodeSvg.vue";

defineProps({
  part: { type: Object, required: true },
});

const emit = defineEmits(["open-gallery"]);

const { t } = useI18n();

const tExt = {
  labelTierTaller: "Precio Taller ($)",
  labelTierMayorista: "Precio Mayorista ($)",
  uncategorized: "Sin categoría",
  crossRef: "Referencias Cruzadas / Notas",
};

const parseImages = (imageUrlStr) => {
  if (!imageUrlStr) return [];
  try {
    const parsed = JSON.parse(imageUrlStr);
    if (Array.isArray(parsed)) return parsed.slice(0, 5);
  } catch (e) {
    if (imageUrlStr.startsWith("http") || imageUrlStr.startsWith("/uploads/"))
      return [imageUrlStr];
  }
  return [];
};

const formatMarginPct = (price, cost) => {
  const p = Number(price) || 0;
  const c = Number(cost) || 0;
  if (p <= 0 || c <= 0) return null;
  return +(((p - c) / p) * 100).toFixed(2);
};
</script>

<template>
  <div class="space-y-5">
    <div
      v-if="parseImages(part.image_url).length > 0"
      class="flex flex-wrap gap-2"
    >
      <div
        v-for="(img, idx) in parseImages(part.image_url)"
        :key="idx"
        @click="
          emit(
            'open-gallery',
            parseImages(part.image_url),
            idx,
          )
        "
        class="w-20 h-20 rounded-xl overflow-hidden border border-line cursor-pointer hover:scale-105 transition-transform"
      >
        <img
          :src="img.startsWith('http') ? img : apiUrl(img)"
          class="w-full h-full object-cover"
        />
      </div>
    </div>
    <div
      v-else
      class="w-full h-24 rounded-xl bg-surface-raised/50 border border-dashed border-line flex items-center justify-center text-muted text-xs"
    >
      {{ t.inventory.noImage }}
    </div>

    <div class="grid grid-cols-2 gap-4 text-sm">
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colOem }}
        </p>
        <p class="font-mono font-bold text-primary">
          {{ part.oem }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colName }}
        </p>
        <p class="font-medium text-primary">{{ part.name }}</p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colStock }}
        </p>
        <p
          class="font-bold font-mono"
          :class="
            part.stock <= 5 ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400' : 'text-primary '
          "
        >
          {{ part.stock }}
        </p>
      </div>
      <div>
        <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
          {{ $tv("Unidad base") }}
        </p>
        <p class="font-medium text-primary">
          {{ part.base_unit || "个" }}
        </p>
      </div>
      <div>
        <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
          {{ $tv("Unidad de empaque") }}
        </p>
        <p class="font-medium text-primary">
          {{ part.packaging_unit || "箱" }} ({{ part.packaging_qty ?? 1 }} {{ part.base_unit || "个" }})
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colBin }}
        </p>
        <p class="font-mono text-primary">
          {{ part.bin_location || "—" }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colPriceUsd }}
        </p>
        <p class="font-bold text-accent dark:text-accent">
          $ {{ Number(part.price || 0).toFixed(2) }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.costPrice }}
        </p>
        <p class="font-bold text-amber-600 dark:text-amber-500 dark:text-amber-500">
          $ {{ Number(part.cost_price || 0).toFixed(2) }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ tExt.labelTierTaller }}
        </p>
        <p class="font-bold text-purple-600 dark:text-purple-400 dark:text-purple-400">
          $ {{ Number(part.taller_price || 0).toFixed(2) }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ tExt.labelTierMayorista }}
        </p>
        <p class="font-bold text-orange-600">
          $ {{ Number(part.mayorista_price || 0).toFixed(2) }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.profit }}
        </p>
        <p
          class="font-black"
          :class="
            part.price - (part.cost_price || 0) > 0
              ? 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
              : 'text-rose-500 dark:text-rose-400 dark:text-rose-400'
          "
        >
          $
          {{
            Number(
              (part.price || 0) -
                (part.cost_price || 0),
            ).toFixed(2)
          }}<span
            v-if="
              formatMarginPct(
                part.price,
                part.cost_price,
              ) !== null
            "
            class="text-[11px] text-muted font-normal ml-2"
            >({{
              formatMarginPct(
                part.price,
                part.cost_price,
              ).toFixed(1)
            }}%)</span
          >
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.taxRate }}
        </p>
        <p class="font-bold text-primary">
          {{
            part.tax_rate === 0.16
              ? t.inventory.tax16
              : part.tax_rate === 0.08
                ? t.inventory.tax8
                : t.inventory.tax0
          }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colCategory }}
        </p>
        <p class="text-primary">
          {{ part.category || tExt.uncategorized }}
        </p>
      </div>
      <div>
        <p
          class="block text-[11px] font-semibold text-muted uppercase mb-1"
        >
          {{ t.inventory.colBrand }}
        </p>
        <p class="text-primary">{{ part.brand || "—" }}</p>
      </div>
    </div>

    <div>
      <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
        {{ $tv('Código de barras') }}
      </p>
      <div
        v-if="
          part.barcode && isValidEan13(part.barcode)
        "
        class="barcode-paper rounded-xl p-3 flex justify-center"
      >
        <BarcodeSvg :value="part.barcode" />
      </div>
      <p
        v-else-if="part.barcode"
        class="text-xs font-mono text-primary bg-surface-raised/50 rounded-xl p-3"
      >
        {{ part.barcode }}
        <span class="text-rose-500 dark:text-rose-400 dark:text-rose-400">{{ $tv("(inválido)") }}</span>
      </p>
      <p
        v-else
        class="text-xs font-mono text-muted bg-surface-raised/50 rounded-xl p-3"
      >
        —
      </p>
    </div>

    <div>
      <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
        {{ tExt.crossRef }}
      </p>
      <p
        class="text-xs font-mono text-secondary bg-surface-raised/50 rounded-xl p-3 whitespace-pre-wrap min-h-[48px]"
      >
        {{ part.cross_references || "—" }}
      </p>
    </div>
  </div>
</template>
