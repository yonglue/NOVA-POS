<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.detailTitle"
    body-class="p-4 space-y-3"
    @close="$emit('close')"
  >
    <template v-if="canPrintLabels" #actions>
      <MobileIconButton
        tone="outline"
        :aria-label="$tv('Etiqueta')"
        data-testid="btn-mobile-product-label"
        @click="$emit('open-label', part)"
      >
        <Printer :size="18" />
      </MobileIconButton>
    </template>

    <template v-if="part">
      <button
        type="button"
        class="flex aspect-[16/9] max-h-48 w-full items-center justify-center overflow-hidden rounded-xl border border-line bg-surface-muted disabled:cursor-default"
        :class="firstImage ? 'cursor-pointer active:opacity-90' : ''"
        :disabled="!firstImage"
        :aria-label="firstImage ? $tv('Ampliar imagen') : labels.productImage"
        :aria-haspopup="firstImage ? 'dialog' : undefined"
        @click="firstImage && $emit('zoom-image')"
      >
        <img v-if="firstImage" :src="firstImage" :alt="labels.productImage" decoding="async" class="h-full w-full object-contain" />
        <Package v-else :size="48" class="text-muted" />
      </button>
      <div>
        <div class="mb-1.5 flex items-center gap-2">
          <MobileBadge tone="accent">{{ displayProductBrand(part.brand, labels.general) }}</MobileBadge>
        </div>
        <h1 class="text-lg font-black leading-tight text-primary">{{ part.name }}</h1>
        <p class="mt-0.5 font-mono text-sm text-muted">{{ part.code }}</p>
      </div>
      <div class="grid grid-cols-2 gap-3">
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.stock }}</p>
          <div class="mt-1 flex items-center justify-between">
            <p class="font-mono text-xl font-black leading-tight tabular-nums" :class="stockClass">{{ formatStockBreakdown(part) }}</p>
          </div>
          <button
            v-if="canStockAdjust"
            type="button"
            class="mt-1.5 inline-flex text-[11px] font-bold text-accent active:opacity-70"
            data-testid="btn-mobile-initial-stock-correction"
            @click="$emit('open-initial-stock')"
          >
            {{ labels.correctInitialStock }}
          </button>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.salePrice }}</p>
          <p class="mt-1 truncate font-mono text-xl font-black tabular-nums text-success" :title="formatMoney(part.price)">{{ formatMoney(part.price) }}</p>
          <p
            v-if="priceMargin(part.price) != null"
            class="mt-0.5 font-mono text-[10px] font-semibold text-muted"
            data-testid="detail-regular-margin"
          >{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(part.price)) }}</p>
        </div>
      </div>
      <div class="rounded-2xl border border-line bg-surface p-3 shadow-sm" data-testid="detail-stock-by-warehouse">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.byWarehouse }}</p>
        <p v-if="warehouseStockLoading" class="mt-2 text-[11px] text-muted">...</p>
        <p v-else-if="!warehouseStock.length" class="mt-2 text-[11px] text-muted">{{ labels.warehouseNone }}</p>
        <div v-else class="mt-2 space-y-1.5">
          <div v-for="row in warehouseStock" :key="row.warehouse_id" class="flex items-center justify-between gap-2 rounded-lg bg-surface-raised px-2.5 py-2">
            <div class="min-w-0">
              <p class="truncate text-xs font-bold text-primary"><span class="font-mono text-accent">{{ row.warehouse_code }}</span> · {{ row.warehouse_name }}</p>
              <p v-if="row.store_code" class="truncate text-[10px] text-muted">{{ row.store_code }} · {{ row.store_name }}</p>
            </div>
            <div class="shrink-0 text-right">
              <p class="font-mono text-xs font-black tabular-nums text-primary">{{ formatQty(row.available) }}</p>
              <p class="text-[9px] text-muted">{{ labels.warehouseAvailable }} · {{ labels.warehouseInStock }} {{ formatQty(row.qty) }}</p>
            </div>
          </div>
        </div>
      </div>

      <div class="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3">
        <div class="min-w-0">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.totalValue }}</p>
          <p class="mt-0.5 text-[10px] text-muted">{{ labels.totalValueHint }}</p>
        </div>
        <p class="shrink-0 truncate font-mono text-xl font-black tabular-nums text-primary" :title="formatMoney(totalValue)">{{ formatMoney(totalValue) }}</p>
      </div>

      <div
        v-if="canViewCostPrice || canViewProfit"
        class="rounded-2xl border border-line bg-surface p-3 shadow-sm"
        data-testid="detail-profit-card"
      >
        <MobileSectionTitle :title="profitSectionTitle" />
        <div class="mt-2.5 grid gap-2.5" :class="canViewCostPrice && canViewProfit ? 'grid-cols-2' : 'grid-cols-1'">
          <div v-if="canViewCostPrice" class="rounded-xl bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.cost }}</p>
            <p class="mt-1 font-mono text-lg font-black tabular-nums text-warning" data-testid="detail-cost">{{ formatMoney(part.cost_price) }}</p>
          </div>
          <div v-if="canViewProfit" class="rounded-xl bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.profit }}</p>
            <p
              class="mt-1 font-mono text-lg font-black tabular-nums"
              :class="profit != null && profit < 0 ? 'text-danger' : 'text-success'"
              data-testid="detail-profit"
            >{{ profit == null ? "—" : formatMoney(profit) }}</p>
            <p v-if="marginPct != null" class="mt-0.5 text-[10px] font-semibold text-muted">
              {{ labels.marginMarkup }}: <span class="font-mono font-bold text-secondary">{{ marginPct.toFixed(1) }}%</span>
            </p>
          </div>
        </div>
      </div>

      <div v-if="hasSpecialPrices" class="overflow-hidden rounded-xl border border-line bg-surface">
        <div class="border-b border-line bg-surface-raised px-3 py-2.5">
          <MobileSectionTitle :title="labels.specialPrices" />
        </div>
        <div class="divide-y divide-line">
          <div v-if="Number(part.mayorista_price) > 0" class="flex justify-between gap-2 p-3 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.mayor }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-success" :title="formatMoney(part.mayorista_price)">{{ formatMoney(part.mayorista_price) }}</span>
              <span v-if="priceMargin(part.mayorista_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(part.mayorista_price)) }}</span>
            </span>
          </div>
          <div v-if="Number(part.mayor2_price) > 0" class="flex justify-between gap-2 p-3 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.mayor2 }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-info" :title="formatMoney(part.mayor2_price)">{{ formatMoney(part.mayor2_price) }}</span>
              <span v-if="priceMargin(part.mayor2_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(part.mayor2_price)) }}</span>
            </span>
          </div>
          <div v-if="Number(part.mayor3_price) > 0" class="flex justify-between gap-2 p-3 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.mayor3 }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-warning" :title="formatMoney(part.mayor3_price)">{{ formatMoney(part.mayor3_price) }}</span>
              <span v-if="priceMargin(part.mayor3_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(part.mayor3_price)) }}</span>
            </span>
          </div>
        </div>
      </div>
    </template>

    <template v-if="canManageProducts || canStockAdjust" #footer>
      <div class="space-y-2">
        <div v-if="canStockAdjust" class="grid grid-cols-3 gap-2">
          <MobileButton variant="secondary" size="sm" block @click="$emit('open-ops', 'in', part)">
            <ArrowDownToLine :size="15" />
            {{ $tv("Entrada") }}
          </MobileButton>
          <MobileButton variant="secondary" size="sm" block @click="$emit('open-ops', 'out', part)">
            <ArrowUpFromLine :size="15" />
            {{ $tv("Salida") }}
          </MobileButton>
          <MobileButton variant="secondary" size="sm" block @click="$emit('open-ops', 'count', part)">
            <ClipboardList :size="15" />
            {{ $tv("Conteo") }}
          </MobileButton>
        </div>
        <div v-if="canManageProducts" class="grid grid-cols-2 gap-2">
          <MobileButton
            variant="danger"
            block
            :disabled="deleteBusy"
            data-testid="btn-mobile-delete-product"
            @click="$emit('delete')"
          >
            <Trash2 :size="16" />
            {{ $tv("Eliminar") }}
          </MobileButton>
          <MobileButton
            block
            data-testid="btn-mobile-edit-product"
            @click="$emit('edit')"
          >
            <Pencil :size="16" />
            {{ labels.editProduct }}
          </MobileButton>
        </div>
      </div>
    </template>
  </MobileDetailSheet>

  <!-- 图片全屏预览 -->
  <MobileDetailSheet
    :open="showImageZoom && Boolean(firstImage)"
    :title="labels.productImage"
    immersive
    body-class="!p-0 items-center justify-center !bg-black"
    @close="$emit('close-zoom')"
  >
    <div data-testid="product-image-zoom" class="relative flex h-full min-h-0 w-full flex-1 items-center justify-center overflow-hidden p-4" @click.self="$emit('close-zoom')">
      <img :src="firstImage" :alt="labels.productImage" decoding="async" loading="lazy" class="max-h-full max-w-full rounded-lg object-contain" />
      <button
        type="button"
        :aria-label="$tv('Cerrar')"
        class="absolute right-5 top-[calc(1.5rem+env(safe-area-inset-top))] rounded-full bg-white/10 p-3 text-white active:scale-90"
        @click.stop="$emit('close-zoom')"
      >
        <XCircle :size="24" />
      </button>
    </div>
  </MobileDetailSheet>
</template>

<script setup>
import { computed } from "vue";
import { ArrowDownToLine, ArrowUpFromLine, ClipboardList, Package, Pencil, Printer, Trash2, XCircle } from "lucide-vue-next";
import { displayProductBrand } from "../utils/productDisplay";
import { formatMoney } from "../utils/money";
import { formatStockBreakdown } from "../utils/packaging";
import { formatQty } from "../utils/quantity";
import { formatGrossMarginPct } from "../utils/margin";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileButton from "./ui/MobileButton.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  part: { type: Object, default: null },
  labels: { type: Object, required: true },
  firstImage: { type: String, default: "" },
  showImageZoom: { type: Boolean, default: false },
  totalValue: { type: Number, default: 0 },
  canViewCostPrice: { type: Boolean, default: false },
  canViewProfit: { type: Boolean, default: false },
  profit: { type: Number, default: null },
  profitSectionTitle: { type: String, default: "" },
  marginPct: { type: Number, default: null },
  priceMargin: { type: Function, required: true },
  canPrintLabels: { type: Boolean, default: false },
  canManageProducts: { type: Boolean, default: false },
  canStockAdjust: { type: Boolean, default: false },
  warehouseStock: { type: Array, default: () => [] },
  warehouseStockLoading: { type: Boolean, default: false },
  deleteBusy: { type: Boolean, default: false },
});

defineEmits([
  "close",
  "open-label",
  "zoom-image",
  "close-zoom",
  "open-initial-stock",
  "open-ops",
  "edit",
  "delete",
]);

const stockClass = computed(() => {
  const stock = Number(props.part?.stock || 0);
  if (stock <= 0) return "text-danger";
  const reorder = Math.max(Number(props.part?.min_stock) || 0, 5);
  return stock <= reorder ? "text-warning" : "text-success";
});
const hasSpecialPrices = computed(
  () =>
    Number(props.part?.mayorista_price) > 0 ||
    Number(props.part?.mayor2_price) > 0 ||
    Number(props.part?.mayor3_price) > 0,
);
</script>
