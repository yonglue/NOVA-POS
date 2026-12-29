<script setup>
import { computed, ref, watch } from "vue";
import { useI18n } from "../../composables/useI18n";
import { apiFetch, apiUrl } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { formatGrossMarginPct, grossMarginPct } from "../../utils/margin";
import { formatQty } from "../../utils/quantity";
import {
  formatStockBreakdown,
  getEffectiveBaseUnit,
  getEffectivePackQty,
  getEffectivePackUnit,
} from "../../utils/packaging";
import { Tag, DollarSign, Warehouse, ImagePlus } from "lucide-vue-next";

const props = defineProps({
  part: { type: Object, required: true },
  showCost: { type: Boolean, default: false },
  showProfit: { type: Boolean, default: false },
  canAdjustStock: { type: Boolean, default: false },
});

const emit = defineEmits(["open-gallery", "correct-initial-stock"]);
const warehouseStock = ref([]);
const warehouseStockLoading = ref(false);
watch(
  () => props.part?.id,
  async (partId) => {
    warehouseStock.value = [];
    if (!partId) return;
    warehouseStockLoading.value = true;
    try {
      const res = await apiFetch(`/api/parts/${partId}/stock-by-warehouse`, { silent: true });
      if (res.ok) {
        const data = await res.json();
        warehouseStock.value = Array.isArray(data.items) ? data.items : [];
      }
    } catch {
      warehouseStock.value = [];
    } finally {
      warehouseStockLoading.value = false;
    }
  },
  { immediate: true },
);
const { t } = useI18n();

// 价格口径：POS 结账按 line_total / (1 + tax_rate) 倒算税基，
// 所以商品主档里的售价是含税价。这里只负责把口径明确显示出来。
const taxPct = computed(() => {
  const raw = Number(props.part?.tax_rate ?? 0.16);
  if (!Number.isFinite(raw) || raw < 0) return 16;
  return Math.round((raw > 1 ? raw : raw * 100) * 100) / 100;
});
const taxLabel = computed(() => (taxPct.value > 0 ? `${taxPct.value}%` : "Exento"));

const normalizeUnit = (unit) => {
  if (unit === "个") return "Unidad";
  if (unit === "箱") return "Caja";
  return unit || "Unidad";
};

const baseUnitLabel = computed(() => normalizeUnit(getEffectiveBaseUnit(props.part)));
const packQty = computed(() => getEffectivePackQty(props.part));
const packUnitLabel = computed(() => normalizeUnit(getEffectivePackUnit(props.part)));
const hasPackaging = computed(() => Number(packQty.value) > 1);

const stockQty = computed(() => Number(props.part?.stock) || 0);
const minStockQty = computed(() => Number(props.part?.min_stock) || 0);

// 详情页只展示真实录入的档位价；Mayor 档为 0 时不再回退成 Precio regular，
// 而是显示 — 和“使用标价”，避免把零档位误读成已单独定价。
const positivePrice = (value) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
};
const priceRows = computed(() => [
  { label: "Precio regular", value: positivePrice(props.part?.price), margin: grossMarginPct(props.part?.price, props.part?.cost_price), emptyHint: null },
  { label: "Precio Mayor 1", value: positivePrice(props.part?.mayorista_price), margin: grossMarginPct(props.part?.mayorista_price, props.part?.cost_price), emptyHint: "Usa precio de lista" },
  { label: "Precio Mayor 2", value: positivePrice(props.part?.mayor2_price), margin: grossMarginPct(props.part?.mayor2_price, props.part?.cost_price), emptyHint: "Usa precio de lista" },
  { label: "Precio Mayor 3", value: positivePrice(props.part?.mayor3_price), margin: grossMarginPct(props.part?.mayor3_price, props.part?.cost_price), emptyHint: "Usa precio de lista" },
]);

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

const images = computed(() => parseImages(props.part?.image_url));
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
          <div class="col-span-1">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Código') }}</p>
            <p class="flex h-[34px] items-center truncate rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-primary">
              {{ part.code || '—' }}
            </p>
          </div>
          <div class="col-span-1">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Marca') }}</p>
            <p class="flex h-[34px] items-center truncate rounded-lg border border-line bg-surface-muted px-3 text-xs font-bold text-primary">
              {{ part.brand || '—' }}
            </p>
          </div>
          <div class="col-span-2">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Descripción') }}</p>
            <p class="flex min-h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 py-2 text-sm font-bold text-primary">
              {{ part.name || '—' }}
            </p>
          </div>
          <div class="col-span-1">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Categoría') }}</p>
            <p class="flex h-[34px] items-center truncate rounded-lg border border-line bg-surface-muted px-3 text-xs font-bold text-primary">
              {{ part.category || '—' }}
            </p>
          </div>
          <div class="col-span-1">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Referencia') }}</p>
            <p class="flex h-[34px] items-center truncate rounded-lg border border-line bg-surface-muted px-3 text-xs font-bold text-primary">
              {{ part.cross_references || '—' }}
            </p>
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
          <div v-if="showCost" class="col-span-1">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Costo') }}</p>
            <p class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-warning">
              {{ formatMoney(part.cost_price) }}
            </p>
          </div>
          <div v-for="row in priceRows" :key="row.label" class="col-span-1">
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv(row.label) }}</p>
            <div class="flex h-[34px] items-center justify-between gap-2 rounded-lg border border-line bg-surface-muted px-3">
              <span class="font-mono text-xs font-bold" :class="row.value ? 'text-primary' : 'text-muted'">
                {{ row.value ? formatMoney(row.value) : '—' }}
              </span>
              <span v-if="row.emptyHint && !row.value" data-testid="part-price-empty-hint" class="shrink-0 text-[10px] font-semibold text-muted">
                {{ $tv(row.emptyHint) }}
              </span>
              <span v-else-if="showProfit && row.value" class="shrink-0 font-mono text-[10px] font-bold" :class="row.margin == null || row.margin < 0 ? 'text-danger' : 'text-muted'">
                {{ formatGrossMarginPct(row.margin) }}
              </span>
            </div>
          </div>
        </div>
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

        <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div>
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Unidad de venta') }}</p>
            <p class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 text-xs font-bold text-primary">{{ baseUnitLabel }}</p>
          </div>
          <div>
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Empaque') }}</p>
            <p class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 text-xs font-bold text-primary">
              <template v-if="hasPackaging">{{ packUnitLabel }} <span class="ml-1 text-[10px] font-semibold text-muted">({{ formatQty(packQty) }} {{ baseUnitLabel }})</span></template>
              <template v-else>{{ $tv('Sin empaque') }}</template>
            </p>
          </div>
          <div>
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Stock Actual') }}</p>
            <div class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3">
              <span class="font-mono text-sm font-black" :class="stockQty <= 5 ? 'text-danger' : 'text-primary'">{{ formatStockBreakdown(part) }}</span>
              <button v-if="canAdjustStock" type="button" class="ml-auto text-[10px] font-bold text-accent hover:underline" @click="emit('correct-initial-stock')">
                {{ $tv('Corregir carga inicial') }}
              </button>
            </div>
          </div>
        </div>

        <div class="mt-3 grid grid-cols-1 gap-3 md:grid-cols-3">
          <div>
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Ubicación') }}</p>
            <p class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-primary">{{ part.bin_location || '—' }}</p>
          </div>
          <div>
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('Punto de reposición') }}</p>
            <p class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 font-mono text-xs font-bold text-primary">
              {{ formatQty(minStockQty) }} <span class="ml-1 font-sans text-[10px] font-bold text-muted">{{ baseUnitLabel }}</span>
            </p>
          </div>
          <div>
            <p class="mb-1.5 text-xs font-semibold text-secondary">{{ $tv('IVA') }}</p>
            <p class="flex h-[34px] items-center rounded-lg border border-line bg-surface-muted px-3 text-xs font-bold text-primary">{{ taxLabel }}</p>
          </div>
        </div>
      </div>
    
        <div class="mt-3 rounded-lg border border-line bg-surface-muted p-3" data-testid="pc-detail-stock-by-warehouse">
          <p class="text-xs font-bold text-secondary">{{ $tv('En existencia') }} · {{ $tv('Por almacén') }}</p>
          <p v-if="warehouseStockLoading" class="mt-2 text-[11px] text-muted">...</p>
          <p v-else-if="!warehouseStock.length" class="mt-2 text-[11px] text-muted">{{ $tv('Sin stock por almacén') }}</p>
          <div v-else class="mt-2 grid grid-cols-1 gap-2 md:grid-cols-2">
            <div v-for="row in warehouseStock" :key="row.warehouse_id" class="flex items-center justify-between gap-3 rounded-md border border-line bg-surface px-3 py-2">
              <div class="min-w-0">
                <p class="truncate text-xs font-bold text-primary"><span class="font-mono text-accent">{{ row.warehouse_code }}</span> · {{ row.warehouse_name }}</p>
                <p v-if="row.store_code" class="truncate text-[10px] text-muted">{{ row.store_code }} · {{ row.store_name }}</p>
              </div>
              <div class="shrink-0 text-right">
                <p class="font-mono text-xs font-black tabular-nums text-primary">{{ formatQty(row.qty) }}</p>
                <p class="text-[10px] text-muted">{{ $tv('Disponible') }} {{ formatQty(row.available) }}</p>
              </div>
            </div>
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
            <span class="text-[11px] font-bold text-muted tabular-nums">{{ images.length }}/5</span>
          </div>

          <div v-if="images.length" class="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
            <button
              v-for="(img, idx) in images"
              :key="idx"
              type="button"
              class="h-[var(--part-image-h)] w-full overflow-hidden rounded-lg border border-line bg-surface-muted transition-transform hover:scale-[1.02]"
              @click="emit('open-gallery', images, idx)"
            >
              <img :src="img.startsWith('http') ? img : apiUrl(img)" :alt="$tv('Imagen del producto')" class="h-full w-full object-cover" />
            </button>
          </div>
          <div v-else class="flex h-[var(--part-image-h)] items-center justify-center rounded-lg border border-dashed border-line bg-surface-muted/40 text-xs text-muted">
            {{ t.inventory.noImage }}
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
