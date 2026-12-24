<template>
  <footer
    class="shrink-0 h-[118px] flex items-stretch rounded-xl border border-line bg-surface px-4 py-2.5 shadow-sm"
    data-testid="pos-grid-footer"
    :data-mode="mode"
  >
    <div class="flex h-full w-full items-center gap-4">
      <!-- 选中商品：单行底部内用足横向宽度 -->
      <div class="flex min-w-0 flex-1 items-center gap-4">
        <button
          v-if="selectedImage"
          type="button"
          data-testid="pos-footer-image"
          class="group relative flex h-16 w-16 shrink-0 cursor-zoom-in items-center justify-center overflow-hidden rounded-lg border border-line bg-surface-muted ring-offset-2 ring-offset-surface transition focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          :aria-label="$tv('Ampliar imagen')"
          :title="$tv('Ampliar imagen')"
          @click="openImagePreview"
        >
          <img
            :src="selectedImage"
            :alt="item?.name || ''"
            class="h-full w-full object-contain transition duration-200 group-hover:scale-[1.04]"
          />
          <span class="absolute inset-0 flex items-center justify-center bg-black/0 opacity-0 transition group-hover:bg-black/35 group-hover:opacity-100">
            <ZoomIn :size="20" class="text-white drop-shadow" />
          </span>
          <span
            v-if="selectedImages.length > 1"
            class="absolute bottom-0.5 right-0.5 z-10 rounded bg-black/65 px-1 py-0.5 font-mono text-[9px] font-black leading-none text-white"
          >
            {{ selectedImages.length }}
          </span>
        </button>
        <div class="flex min-w-0 flex-1 items-center gap-3">
          <div class="min-w-0 flex-1">
            <div
              data-testid="pos-footer-name"
              class="line-clamp-2 text-[19px] font-black leading-[23px] tracking-tight text-primary"
            >
              {{ item?.name || $tv("Seleccione una línea") }}
            </div>
            <!-- 产品下方：当前行库存，字号与原来的汇总行一致 -->
            <div
              v-if="item?.code"
              data-testid="pos-footer-stock"
              class="mt-0.5 truncate font-mono text-[11px] font-bold text-muted"
            >
              {{ $tv("Stock") }}: {{ formatStockBreakdown(item) }}
            </div>
          </div>
          <!-- 品名右侧竖线分隔 + 商品行数 / 总单位数上下两行 -->
          <template v-if="itemCount > 0">
            <span class="h-10 w-px shrink-0 bg-line/80" aria-hidden="true"></span>
            <div
              data-testid="pos-footer-counts"
              class="flex shrink-0 flex-col items-start justify-center gap-0.5 font-mono text-[13px] font-black leading-[16px] text-primary"
            >
              <span class="whitespace-nowrap">{{ itemCount }} {{ $tv("Productos") }}</span>
              <span class="whitespace-nowrap">{{ formatQty(totalUnits) }} {{ $tv("Unidades") }}</span>
            </div>
          </template>
        </div>
      </div>

      <!-- 金额明细：卡片化；窄屏隐藏 Base/IVA，只保留合计卡 -->
      <div class="hidden shrink-0 items-stretch gap-2 border-l border-line/80 pl-5 xl:flex">
        <div class="flex w-[180px] flex-col justify-center rounded-lg border border-line bg-surface-raised px-2.5 py-1.5 text-right">
          <div class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Base Imponible") }}</div>
          <div class="mt-0.5 whitespace-nowrap font-mono font-black leading-tight text-primary" :style="{ fontSize: fitAmountSize(baseBs, 156, 19) + 'px' }" :title="baseBs">{{ baseBs }}</div>
          <div class="font-mono font-bold text-muted" :style="{ fontSize: fitAmountSize(formatMoney(totalBase), 156, 12) + 'px' }">{{ formatMoney(totalBase) }}</div>
        </div>
        <div class="flex w-[180px] flex-col justify-center rounded-lg border border-line bg-surface-raised px-2.5 py-1.5 text-right">
          <div class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("IVA") }} 16%</div>
          <div class="mt-0.5 whitespace-nowrap font-mono font-black leading-tight text-primary" :style="{ fontSize: fitAmountSize(taxBs, 156, 19) + 'px' }" :title="taxBs">{{ taxBs }}</div>
          <div class="font-mono font-bold text-muted" :style="{ fontSize: fitAmountSize(formatMoney(totalTax), 156, 12) + 'px' }">{{ formatMoney(totalTax) }}</div>
        </div>
        <div
          v-if="Number(discountAmountUsd) > 0"
          class="flex w-[150px] flex-col justify-center rounded-lg border border-accent/25 bg-accent/5 px-2.5 py-1.5 text-right"
        >
          <div class="text-[10px] font-black uppercase tracking-wide text-accent">
            {{ $tv("DTO") }} {{ formatNumber(Number(discountPercent), 2) }}%
          </div>
          <div class="mt-0.5 whitespace-nowrap font-mono font-black leading-tight text-accent" :style="{ fontSize: fitAmountSize(`- ${discountBs}`, 126, 22) + 'px' }" :title="`- ${discountBs}`">
            - {{ discountBs }}
          </div>
          <div class="font-mono font-bold text-muted" :style="{ fontSize: fitAmountSize(`- ${formatMoney(discountAmountUsd)}`, 126, 12) + 'px' }">- {{ formatMoney(discountAmountUsd) }}</div>
        </div>
      </div>

      <!-- 合计 + 动作：合计卡固定宽度，动作按钮固定宽度，金额不会被挤走 -->
      <div class="ml-auto flex shrink-0 items-stretch gap-2">
        <div class="flex w-[218px] shrink-0 flex-col justify-center rounded-lg border border-success/30 bg-success/5 px-3.5 py-1.5 text-right">
          <div class="flex items-center justify-between gap-2">
            <button
              type="button"
              class="rounded-md border border-success/30 bg-surface px-1.5 py-0.5 font-mono text-[10px] font-black leading-none text-success transition hover:border-success hover:bg-success/10"
              data-testid="pos-currency-symbol"
              :title="$tv('Cambiar símbolo (Bs. / $ / ¥)')"
              @click="cycleSymbol"
            >
              {{ currencySymbol }}
            </button>
            <div class="text-[10px] font-black uppercase tracking-wide text-success">{{ $tv("Total a Pagar") }}</div>
          </div>
          <div class="mt-0.5 whitespace-nowrap font-mono font-black leading-tight text-success" :style="{ fontSize: fitAmountSize(primaryTotal, 186, 24) + 'px' }" :title="primaryTotal">{{ primaryTotal }}</div>
          <div class="font-mono font-bold text-muted" :style="{ fontSize: fitAmountSize(secondaryTotal, 186, 12) + 'px' }">{{ secondaryTotal }}</div>
        </div>
        <AppButton
          v-if="showQuoteAction"
          data-testid="pos-mayor-quote-btn"
          variant="secondary"
          size="lg"
          class="w-[124px] shrink-0 self-stretch !h-auto text-[14px] font-bold"
          :icon="Printer"
          :loading="quoteLoading"
          :disabled="quoteDisabled || checkoutLoading || quoteLoading"
          @click="$emit('quote')"
        >
          {{ $tv(quoteLabel) }}
        </AppButton>
        <AppButton
          data-testid="pos-open-checkout"
          :variant="checkoutVariant"
          size="lg"
          class="w-[216px] shrink-0 self-stretch !h-auto text-[16px] font-black min-[1360px]:w-[236px]"
          :loading="checkoutLoading"
          :disabled="!hasItems || checkoutLoading || quoteLoading"
          @click="$emit('checkout')"
        >
          {{ $tv(checkoutLabel) }}
          <span
            v-if="showCheckoutShortcut && hasItems"
            class="ml-2 whitespace-nowrap rounded-sm bg-white/20 px-2 py-0.5 font-mono text-[11px]"
          >
            {{ shortcutLabel }}
          </span>
        </AppButton>
      </div>
    </div>
  </footer>

  <Teleport to="body">
    <div
      v-if="imagePreviewOpen && previewImage"
      class="fixed inset-0 z-[140] flex items-center justify-center bg-black/85 p-6 backdrop-blur-sm"
      data-testid="pos-image-preview"
      @click="closeImagePreview"
    >
      <button
        type="button"
        class="absolute right-5 top-5 z-20 flex h-11 w-11 items-center justify-center rounded-full bg-white/10 text-white/90 transition hover:bg-white/20 hover:text-white"
        :aria-label="$tv('Cerrar')"
        @click.stop="closeImagePreview"
      >
        <X :size="24" />
      </button>

      <div
        v-if="selectedImages.length > 1"
        class="absolute left-1/2 top-5 z-20 -translate-x-1/2 rounded-full bg-black/45 px-4 py-1.5 font-mono text-[15px] font-bold text-white/90 ring-1 ring-white/15"
      >
        {{ previewIndex + 1 }} / {{ selectedImages.length }}
      </div>

      <button
        v-if="selectedImages.length > 1"
        type="button"
        data-testid="pos-image-prev"
        class="absolute left-4 top-1/2 z-20 flex h-14 w-14 -translate-y-1/2 items-center justify-center rounded-full bg-white/10 text-white/90 ring-1 ring-white/15 transition hover:bg-white/20 hover:text-white"
        :aria-label="$tv('Imagen anterior')"
        @click.stop="stepImage(-1)"
      >
        <ChevronLeft :size="30" />
      </button>

      <img
        :src="previewImage"
        :alt="item?.name || ''"
        class="max-h-[88vh] max-w-[92vw] rounded-xl object-contain shadow-2xl ring-1 ring-white/10"
        @click.stop
      />

      <button
        v-if="selectedImages.length > 1"
        type="button"
        data-testid="pos-image-next"
        class="absolute right-4 top-1/2 z-20 flex h-14 w-14 -translate-y-1/2 items-center justify-center rounded-full bg-white/10 text-white/90 ring-1 ring-white/15 transition hover:bg-white/20 hover:text-white"
        :aria-label="$tv('Imagen siguiente')"
        @click.stop="stepImage(1)"
      >
        <ChevronRight :size="30" />
      </button>

      <div
        v-if="selectedImages.length > 1"
        class="absolute bottom-4 left-1/2 -translate-x-1/2 rounded-full bg-black/40 px-3 py-1 font-mono text-[11px] text-white/60"
      >
        ← → {{ $tv("para cambiar de imagen") }}
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { ChevronLeft, ChevronRight, Printer, X, ZoomIn } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { formatBs, formatMoney, formatNumber } from "../../utils/money";
import { formatQty } from "../../utils/quantity";
import { formatStockBreakdown } from "../../utils/packaging";
import { apiUrl } from "../../utils/api";
import { parseImages } from "../../utils/image";
import { useCurrencySymbol } from "../../composables/useCurrencySymbol";

const props = defineProps({
  mode: {
    type: String,
    default: "detal",
    validator: (value) => ["detal", "mayor"].includes(value),
  },
  item: { type: Object, default: null },
  itemCount: { type: Number, default: 0 },
  totalUnits: { type: Number, default: 0 },
  priceLabel: { type: String, default: "Precio al detal" },
  totalBase: { type: Number, default: 0 },
  totalTax: { type: Number, default: 0 },
  discountPercent: { type: Number, default: 0 },
  discountAmountUsd: { type: Number, default: 0 },
  totalUsd: { type: Number, default: 0 },
  // 主币种：合计条默认按 Bs 展示，USD 只作辅助小字。
  bcvRate: { type: Number, default: 0 },
  hasItems: { type: Boolean, default: false },
  checkoutLabel: { type: String, default: "Facturar" },
  checkoutVariant: { type: String, default: "success" },
  checkoutLoading: { type: Boolean, default: false },
  showCheckoutShortcut: { type: Boolean, default: true },
  shortcutLabel: { type: String, default: "F9" },
  showQuoteAction: { type: Boolean, default: false },
  quoteLabel: { type: String, default: "Cotizar" },
  quoteLoading: { type: Boolean, default: false },
  quoteDisabled: { type: Boolean, default: false },
});

defineEmits(["checkout", "quote"]);

const rate = computed(() => Number(props.bcvRate) || 0);
const baseBs = computed(() => formatBs(props.totalBase, rate.value));
const taxBs = computed(() => formatBs(props.totalTax, rate.value));
const discountBs = computed(() => formatBs(props.discountAmountUsd, rate.value));
const totalBs = computed(() => formatBs(props.totalUsd, rate.value));

// 符号开关：只换符号不换数字，避免收银员看到的总数与实际收款口径打架。
const { currencySymbol, cycleSymbol } = useCurrencySymbol();
const primaryTotal = computed(() => {
  if (currencySymbol.value === "Bs.") return totalBs.value;
  if (currencySymbol.value === "$") return formatMoney(props.totalUsd);
  return `¥ ${formatNumber(props.totalUsd, 2)}`;
});
const secondaryTotal = computed(() => {
  if (currencySymbol.value === "Bs.") return formatMoney(props.totalUsd);
  return totalBs.value;
});

// 固定宽度金额卡按字符数收缩字号，避免大额 Bs 金额溢出串到相邻卡片。
function fitAmountSize(text, maxWidth, maxSize, minSize = 10) {
  const chars = Array.from(String(text ?? "")).length || 1;
  return Math.max(minSize, Math.min(maxSize, Math.floor(maxWidth / (chars * 0.6))));
}

const selectedImages = computed(() =>
  parseImages(props.item?.image_url)
    .map((path) => apiUrl(path))
    .filter(Boolean),
);

const selectedImage = computed(() => selectedImages.value[0] || null);
const previewIndex = ref(0);
const previewImage = computed(
  () => selectedImages.value[previewIndex.value] || selectedImages.value[0] || null,
);

const imagePreviewOpen = ref(false);

function openImagePreview() {
  if (!selectedImage.value) return;
  previewIndex.value = 0;
  imagePreviewOpen.value = true;
  document.body.style.overflow = "hidden";
}

function closeImagePreview() {
  imagePreviewOpen.value = false;
  document.body.style.overflow = "";
}

function stepImage(direction) {
  const total = selectedImages.value.length;
  if (!imagePreviewOpen.value || total < 2) return;
  previewIndex.value = (previewIndex.value + direction + total) % total;
}

function onPreviewKeydown(event) {
  if (!imagePreviewOpen.value) return;
  if (event.key === "Escape") {
    event.preventDefault();
    event.stopImmediatePropagation();
    closeImagePreview();
    return;
  }
  if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    event.stopImmediatePropagation();
    stepImage(event.key === "ArrowLeft" ? -1 : 1);
  }
}

onMounted(() => window.addEventListener("keydown", onPreviewKeydown, true));
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onPreviewKeydown, true);
  if (imagePreviewOpen.value) document.body.style.overflow = "";
});
</script>
