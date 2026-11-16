<template>
  <div class="flex flex-col gap-4 h-full">
    <!-- 上半部分：商品大图 -->
    <div class="flex-[5] border border-dashed border-line rounded-xl bg-surface-raised flex flex-col items-center justify-center p-6 text-center">
      <template v-if="activeItem">
        <div class="aspect-square w-full max-w-[200px] bg-surface rounded-xl shadow-sm mb-4 overflow-hidden flex items-center justify-center border border-line">
          <img v-if="activeItem.image_url" :src="activeItem.image_url" class="object-contain w-full h-full" />
          <PackageX v-else :size="64" class="text-muted/50" />
        </div>
        <h3 class="text-lg font-black text-primary">{{ activeItem.name }}</h3>
        <p class="text-sm font-mono text-muted mt-1">OEM: {{ activeItem.oem }}</p>
        <div class="mt-3 bg-emerald-500/10 text-emerald-600 px-4 py-1.5 rounded-full font-bold text-sm">
          {{ $tv('Stock') }}: {{ activeItem.stock }} {{ $tv('pcs') }}
        </div>
      </template>
      <template v-else>
        <div class="aspect-square w-full max-w-[200px] bg-surface rounded-xl mb-4 flex items-center justify-center border border-line">
          <ShoppingCart :size="64" class="text-muted/30" />
        </div>
        <p class="text-muted font-bold">{{ $tv('Seleccione un producto') }}</p>
      </template>
    </div>

    <!-- 下半部分：总账金额 -->
    <div class="flex-[4] border border-line rounded-xl bg-surface p-5 flex flex-col justify-between shadow-sm">
      <div class="space-y-2">
        <div class="flex justify-between items-center text-sm font-bold text-muted">
          <span>{{ $tv('Base Imponible') }}</span>
          <span class="font-mono text-primary">$ {{ totalBase.toFixed(2) }}</span>
        </div>
        <div class="flex justify-between items-center text-sm font-bold text-muted">
          <span>{{ $tv('IVA') }} (16%)</span>
          <span class="font-mono text-primary">$ {{ totalTax.toFixed(2) }}</span>
        </div>
      </div>
      
      <div class="border-t-2 border-dashed border-line pt-3 mt-2">
        <div class="flex justify-between items-end mb-4">
          <span class="text-base font-black text-primary">{{ $tv('Total a Pagar') }}</span>
          <span class="text-4xl font-black font-mono text-emerald-600">$ {{ totalUsd.toFixed(2) }}</span>
        </div>
        
        <!-- 收款按钮移到卡片内部 -->

              <button
          v-if="showBtn"
          @click="$emit('checkout')"
          :disabled="!hasItems"
          class="w-full disabled:bg-surface-muted disabled:text-muted disabled:shadow-none disabled:cursor-not-allowed bg-success hover:bg-success/90 text-white font-black py-3 rounded-xl shadow-lg shadow-success/30 transition-all cursor-pointer flex items-center justify-center gap-2 active:scale-[0.98]"
        >
          <span>{{ $tv('Cobrar y Facturar') }}</span>
          <span class="bg-white/20 px-2 py-0.5 rounded text-xs font-mono">F8</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { PackageX, ShoppingCart } from "lucide-vue-next";

defineProps({
  showBtn: { type: Boolean, default: true },
  activeItem: { type: Object, default: null },
  totalBase: { type: Number, required: true },
  totalTax: { type: Number, required: true },
  totalUsd: { type: Number, required: true },
  hasItems: { type: Boolean, default: true },
});
</script>
