<script setup>
import { computed } from "vue";
import { useI18n } from "../../composables/useI18n";
import { apiUrl } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { markupPct } from "../../utils/margin";
import { formatQty } from "../../utils/quantity";
import {
  getEffectiveBaseUnit,
  getEffectivePackQty,
  getEffectivePackUnit,
} from "../../utils/packaging";

const props = defineProps({
  part: { type: Object, required: true },
  showCost: { type: Boolean, default: false },
  showProfit: { type: Boolean, default: false },
  canAdjustStock: { type: Boolean, default: false },
});

const emit = defineEmits(["open-gallery", "correct-initial-stock"]);
const { t } = useI18n();

// 价格口径：POS 结账按 line_total / (1 + tax_rate) 倒算税基，
// 所以商品主档里的售价是含税价。这里只负责把口径明确显示出来。
const taxPct = computed(() => {
  const raw = Number(props.part?.tax_rate ?? 0.16);
  if (!Number.isFinite(raw) || raw < 0) return 16;
  return Math.round((raw > 1 ? raw : raw * 100) * 100) / 100;
});

// 单位防乱码与兜底
const normalizeUnit = (unit) => {
  if (unit === "个") return "Unidad";
  if (unit === "箱") return "Caja";
  return unit || "Unidad";
};

const baseUnitLabel = computed(() => normalizeUnit(getEffectiveBaseUnit(props.part)));
const packQty = computed(() => getEffectivePackQty(props.part));
const packUnitLabel = computed(() => normalizeUnit(getEffectivePackUnit(props.part)));

// No depender de profit_usd/profit_margin_pct del listado: tras guardar,
// editingPart puede conservar el snapshot anterior aunque partsList ya se actualizó.
const profitUsd = computed(() => {
  const price = Number(props.part?.price);
  const cost = Number(props.part?.cost_price);
  if (!Number.isFinite(price) || !Number.isFinite(cost)) return null;
  return price - cost;
});
const profitMarginPct = computed(() => markupPct(props.part?.price, props.part?.cost_price));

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
</script>

<template>
  <div class="space-y-6">
    <!-- 商品主标题 -->
    <div>
      <h2 class="text-2xl font-black text-primary leading-tight">{{ part.name }}</h2>
      <div class="flex flex-wrap items-center gap-2 mt-2">
        <span class="font-mono text-xs font-bold text-accent bg-accent/10 px-2 py-1 rounded-md">{{ part.oem }}</span>
        <span
          v-if="part.internal_code"
          class="font-mono text-[10px] font-bold text-secondary bg-surface-muted border border-line px-2 py-1 rounded-md"
        >
          {{ $tv("Código interno") }}: {{ part.internal_code }}
        </span>
        <span v-if="part.brand" class="text-xs font-bold text-muted uppercase tracking-wider">{{ part.brand }}</span>
        <span v-if="part.category" class="text-xs text-muted">| {{ part.category }}</span>
      </div>
    </div>

    <!-- 核心数据卡片（售价 & 库存） -->
    <div class="grid grid-cols-2 gap-4">
      <div class="bg-accent/5 border border-accent/20 p-5 rounded-2xl">
        <p class="text-xs font-bold text-accent uppercase tracking-widest mb-1">{{ $tv("Precio Venta") }}</p>
        <p class="text-3xl font-black text-accent font-mono">{{ formatMoney(part.price) }}</p>
        <p class="text-[10px] font-bold text-accent/80 mt-1">
          {{ taxPct > 0 ? $tv("IVA incluido") : $tv("Exento de IVA") }}<span v-if="taxPct > 0"> ({{ taxPct }}%)</span>
        </p>
      </div>
      <div class="bg-surface-raised border border-line p-5 rounded-2xl shadow-xs">
        <p class="text-xs font-bold text-muted uppercase tracking-widest mb-1">{{ $tv("Stock Actual") }}</p>
        <div class="flex items-baseline gap-1.5">
          <p class="text-3xl font-black font-mono" :class="part.stock <= 5 ? 'text-danger' : 'text-primary'">
            {{ formatQty(part.stock) }}
          </p>
          <span class="text-sm font-bold text-secondary">{{ baseUnitLabel }}</span>
        </div>
        <button
          v-if="canAdjustStock"
          type="button"
          class="mt-3 text-[11px] font-bold text-accent hover:underline"
          @click="emit('correct-initial-stock')"
        >
          {{ $tv("Corregir carga inicial") }}
        </button>
      </div>
    </div>

    <!-- 其他详细信息 -->
    <div class="grid grid-cols-2 gap-x-8 gap-y-5 text-sm bg-surface p-6 rounded-2xl border border-line shadow-xs">
      <!-- 成本 -->
      <div v-if="showCost">
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv('Costo Unitario') }}</p>
        <p class="font-mono font-bold text-warning">{{ formatMoney(part.cost_price) }}</p>
      </div>
      
      <!-- 利润 -->
      <div v-if="showProfit">
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv('Ganancia') }}</p>
        <p class="font-mono font-bold" :class="profitUsd == null ? 'text-muted' : profitUsd >= 0 ? 'text-success' : 'text-danger'">
          {{ profitUsd == null ? '—' : formatMoney(profitUsd) }}
          <span
            v-if="profitMarginPct != null"
            class="text-xs ml-1"
            :class="profitMarginPct < 0 ? 'text-danger' : 'text-muted'"
          >({{ Number(profitMarginPct).toFixed(1) }}%)</span>
        </p>
      </div>

      <!-- Mayor 1 -->
      <div>
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv('Precio Mayor 1') }}</p>
        <p class="font-mono font-bold" :class="part.mayorista_price > 0 ? 'text-primary' : 'text-muted'">
          {{ formatMoney(part.mayorista_price || part.price) }}
        </p>
        <p v-if="!part.mayorista_price" class="text-[10px] text-muted">{{ $tv('Usa precio de lista') }}</p>
      </div>

      <!-- Mayor 2 -->
      <div>
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv('Precio Mayor 2') }}</p>
        <p class="font-mono font-bold" :class="part.taller_price > 0 ? 'text-primary' : 'text-muted'">
          {{ formatMoney(part.taller_price || part.price) }}
        </p>
        <p v-if="!part.taller_price" class="text-[10px] text-muted">{{ $tv('Usa precio de lista') }}</p>
      </div>

      <!-- Mayor 3 -->
      <div>
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv('Precio Mayor 3') }}</p>
        <p class="font-mono font-bold" :class="part.mayor3_price > 0 ? 'text-primary' : 'text-muted'">
          {{ formatMoney(part.mayor3_price || part.price) }}
        </p>
        <p v-if="!part.mayor3_price" class="text-[10px] text-muted">{{ $tv('Usa precio de lista') }}</p>
      </div>

      <!-- 库位 -->
      <div>
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv("Ubicación") }}</p>
        <p class="font-mono font-bold text-primary">{{ part.bin_location || '-' }}</p>
      </div>

      <!-- 包装单位：没有实际包装（qty <= 1）时不显示，避免出现“Empaque: Unidad” -->
      <div v-if="packQty > 1">
        <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-1">{{ $tv('Unidad de Empaque') }}</p>
        <p class="font-bold text-primary">
          {{ packUnitLabel }}
          <span class="text-muted text-xs">
            ({{ formatQty(packQty) }} {{ baseUnitLabel }})
          </span>
        </p>
      </div>
    </div>

    <!-- 备注 -->
    <div v-if="part.cross_references" class="bg-surface p-5 rounded-2xl border border-line shadow-xs">
      <p class="text-[11px] font-bold text-muted uppercase tracking-wider mb-2">{{ $tv('Notas Adicionales') }}</p>
      <p class="text-sm text-secondary whitespace-pre-wrap">{{ part.cross_references }}</p>
    </div>

    <!-- 图片展示区（置底） -->
    <div v-if="parseImages(part.image_url).length > 0" class="flex flex-wrap gap-3">
      <div
        v-for="(img, idx) in parseImages(part.image_url)"
        :key="idx"
        @click="emit('open-gallery', parseImages(part.image_url), idx)"
        class="w-24 h-24 rounded-xl overflow-hidden border border-line cursor-pointer hover:scale-105 hover:shadow-md transition-all"
      >
        <img :src="img.startsWith('http') ? img : apiUrl(img)" :alt="$tv('Imagen del producto')" class="w-full h-full object-cover" />
      </div>
    </div>
    <div v-else class="w-full h-28 rounded-xl bg-surface-raised/50 border border-dashed border-line flex items-center justify-center text-muted text-sm shadow-inner">
      {{ t.inventory.noImage }}
    </div>
  </div>
</template>
