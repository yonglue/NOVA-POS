<!-- src/components/pos/PosEmptyBrand.vue -->
<template>
  <div class="pointer-events-none absolute inset-0 z-0 flex flex-col items-center justify-center gap-2 px-6 text-center opacity-80">
    <div v-if="logoUrl" class="flex h-20 w-40 items-center justify-center overflow-hidden rounded-xl">
      <img :src="apiUrl(logoUrl)" :alt="companyName || 'Logo'" class="max-h-20 max-w-40 object-contain" />
    </div>
    <div v-else class="flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-surface-raised text-muted">
      <Store :size="24" />
    </div>
    <p v-if="companyName" class="max-w-sm text-sm font-black uppercase tracking-wide text-secondary">
      {{ companyName }}
    </p>
    <p v-if="rif" class="font-mono text-[11px] text-muted">{{ rif }}</p>
    <p v-if="address" class="max-w-xs text-[11px] leading-relaxed text-muted">{{ address }}</p>
    <p class="mt-1 text-[10px] font-bold uppercase tracking-wider text-muted/70">
      {{ $tv("Escanee o busque un producto para comenzar") }}
    </p>
  </div>
</template>

<script setup>
import { Store } from "lucide-vue-next";
import { apiUrl } from "../../utils/api";

defineProps({
  logoUrl: { type: String, default: "" },
  companyName: { type: String, default: "" },
  rif: { type: String, default: "" },
  address: { type: String, default: "" },
});
</script>
