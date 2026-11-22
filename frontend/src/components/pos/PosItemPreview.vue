<template>
  <div class="flex flex-col gap-4" :class="compact ? '' : 'h-full'">
    <!-- 商品大图 -->
    <div
      class="flex flex-col items-center justify-center rounded-xl border border-dashed border-line bg-surface-raised text-center"
      :class="[showTotals ? 'flex-[5]' : compact ? 'shrink-0' : 'flex-1', compact ? 'p-3' : 'p-6']"
    >
      <template v-if="activeItem">
        <div
          class="mb-4 flex aspect-square w-full items-center justify-center overflow-hidden rounded-xl border border-line bg-surface-muted shadow-sm"
          :class="compact ? 'max-w-[140px]' : 'max-w-[200px]'"
        >
          <img v-if="activeImage" :src="activeImage" :alt="activeItem.name" class="h-full w-full object-contain" />
          <div v-else class="flex h-full w-full flex-col items-center justify-center gap-1.5 text-muted">
            <ImageOff :size="compact ? 24 : 34" class="text-muted/50" />
            <span class="text-[9px] font-black uppercase tracking-[0.12em]">{{ $tv('Sin foto') }}</span>
          </div>
        </div>
        <h3 class="font-black text-primary" :class="compact ? 'text-sm' : 'text-lg'">{{ activeItem.name }}</h3>
        <p class="mt-1 font-mono text-muted" :class="compact ? 'text-xs' : 'text-sm'">{{ $tv('Código') }}: {{ activeItem.oem }}</p>
        <div
          v-if="priceLabel"
          class="mt-2 inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-black"
          :class="
            priceTone === 'mayor'
              ? 'border-wholesale/30 bg-wholesale/10 text-wholesale'
              : 'border-accent/30 bg-accent/10 text-accent'
          "
          data-testid="pos-preview-price-mode"
        >
          <span>{{ $tv(priceLabel) }}</span>
          <span class="font-mono tabular-nums">{{ formatMoney(unitPrice) }}</span>
        </div>
        <div
          class="rounded-full bg-success/10 font-bold text-success"
          :class="compact ? 'mt-2 px-3 py-1 text-[11px]' : 'mt-3 px-4 py-1.5 text-sm'"
        >
          {{ $tv('Stock') }}: {{ activeItem.stock }} {{ $tv('pcs') }}
        </div>
      </template>
      <template v-else>
        <div class="mb-4 flex h-24 w-24 items-center justify-center rounded-2xl border border-line/70 bg-surface-muted/70">
          <ShoppingCart :size="36" class="text-muted/45" />
        </div>
        <p class="text-sm font-black text-primary">{{ $tv(emptyTitle) }}</p>
        <p class="mt-1 max-w-[220px] text-xs font-medium text-muted">{{ $tv(emptyHint) }}</p>
        <div v-if="showShortcuts" class="mt-4 flex flex-wrap items-center justify-center gap-1.5">
          <span class="rounded-md bg-surface-muted px-2 py-0.5 text-[10px] font-bold text-secondary">F2 / {{ $tv('Buscar') }}</span>
          <span class="rounded-md bg-surface-muted px-2 py-0.5 text-[10px] font-bold text-secondary">F3 {{ $tv('Cliente') }}</span>
          <span v-if="showCheckoutShortcut" class="rounded-md bg-surface-muted px-2 py-0.5 text-[10px] font-bold text-secondary">F9 {{ $tv('Cobrar') }}</span>
        </div>
      </template>
    </div>

    <!-- 总账金额 -->
    <div v-if="showTotals" class="flex-[4] rounded-xl border border-line bg-surface p-5 shadow-sm flex flex-col justify-between">
      <div class="space-y-2">
        <div class="flex items-center justify-between text-sm font-bold text-muted">
          <span>{{ $tv('Base Imponible') }}</span>
          <span class="font-mono text-primary">{{ formatMoney(totalBase) }}</span>
        </div>
        <div class="flex items-center justify-between text-sm font-bold text-muted">
          <span>{{ $tv('IVA') }} (16%)</span>
          <span class="font-mono text-primary">{{ formatMoney(totalTax) }}</span>
        </div>
      </div>

      <div class="mt-2 border-t-2 border-dashed border-line pt-3">
        <div class="mb-4 flex items-end justify-between">
          <span class="text-sm font-black text-primary">{{ $tv('Total') }}</span>
          <span class="whitespace-nowrap font-mono text-3xl font-black text-success">{{ formatMoney(totalUsd) }}</span>
        </div>

        <AppButton
          v-if="showBtn"
          data-testid="pos-open-checkout"
          :variant="checkoutVariant"
          size="lg"
          block
          :loading="checkoutLoading"
          :disabled="!hasItems"
          @click="$emit('checkout')"
        >
          {{ $tv(checkoutLabel) }}
          <span v-if="showCheckoutShortcut" class="ml-2 whitespace-nowrap rounded-sm bg-white/20 px-2 py-0.5 font-mono text-[11px]">F9</span>
        </AppButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { formatMoney } from "../../utils/money";
import { apiUrl } from "../../utils/api";
import { firstImagePath } from "../../utils/image";
import { ImageOff, ShoppingCart } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

const props = defineProps({
  showBtn: { type: Boolean, default: true },
  showCheckoutShortcut: { type: Boolean, default: true },
  checkoutLabel: { type: String, default: "Cobrar y facturar" },
  checkoutVariant: { type: String, default: "success" },
  checkoutLoading: { type: Boolean, default: false },
  showTotals: { type: Boolean, default: true },
  showShortcuts: { type: Boolean, default: true },
  compact: { type: Boolean, default: false },
  activeItem: { type: Object, default: null },
  priceLabel: { type: String, default: "" },
  unitPrice: { type: Number, default: 0 },
  priceTone: {
    type: String,
    default: "detal",
    validator: (value) => ["detal", "mayor"].includes(value),
  },
  totalBase: { type: Number, default: 0 },
  totalTax: { type: Number, default: 0 },
  totalUsd: { type: Number, default: 0 },
  hasItems: { type: Boolean, default: true },
  emptyTitle: { type: String, default: "Carrito vacío" },
  emptyHint: { type: String, default: "Use el buscador de arriba para comenzar la venta." },
});

const activeImage = computed(() => {
  const path = firstImagePath(props.activeItem?.image_url);
  return path ? apiUrl(path) : null;
});
</script>
