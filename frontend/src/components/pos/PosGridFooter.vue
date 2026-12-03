<template>
  <footer
    class="shrink-0 h-[104px] flex items-stretch rounded-xl border border-line bg-surface px-4 py-2.5 shadow-sm"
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
        <div v-else class="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-line bg-surface-muted">
          <Package :size="26" class="text-muted/60" />
        </div>

        <div class="min-w-0 flex-1">
          <div class="flex min-w-0 items-center gap-2.5">
            <span class="shrink-0 font-mono text-[13px] font-black uppercase tracking-tight text-accent">
              {{ item?.oem || "—" }}
            </span>
            <span
              v-if="item"
              class="shrink-0 rounded-md bg-surface-muted px-2 py-1 font-mono text-[11px] font-bold text-muted"
            >
              Stock {{ item.stock ?? 0 }}
            </span>
          </div>

          <div class="mt-1 line-clamp-2 text-[18px] font-black leading-[22px] text-primary">
            {{ item?.name || $tv("Seleccione una línea") }}
          </div>

          <div class="mt-2 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[12px] font-bold text-muted">
            <span
              v-if="item"
              data-testid="pos-preview-price-mode"
              class="rounded-md border px-2 py-0.5 text-[12px] font-black"
              :class="
                mode === 'mayor'
                  ? 'border-wholesale/30 bg-wholesale/10 text-wholesale'
                  : 'border-accent/30 bg-accent/10 text-accent'
              "
            >
              {{ priceLabel }} {{ formatBs(item.price || 0, rate) }}
              <span class="ml-1 font-mono text-[10px] font-bold text-muted">{{ formatMoney(item.price || 0) }}</span>
            </span>
            <span
              data-testid="pos-footer-article-count"
              class="rounded-md border border-line/70 bg-surface-raised px-2 py-0.5 font-mono text-[11px] font-black text-primary"
            >
              {{ itemCount }} {{ itemCount === 1 ? $tv("línea") : $tv("líneas") }}
              <span class="font-bold text-muted"> · {{ totalUnits }} {{ totalUnits === 1 ? $tv("unidad") : $tv("unidades") }}</span>
            </span>
            <span v-if="item?.unit_code" class="text-muted">· {{ item.unit_code === "base" ? item.base_unit : item.packaging_unit }}</span>
          </div>
        </div>
      </div>

      <!-- 合计：在单行内拉开，避免挤在右侧 -->
      <div class="hidden shrink-0 items-center gap-8 border-l border-line/80 pl-7 xl:flex">
        <div class="text-right">
          <div class="text-[13px] font-black uppercase tracking-wide text-primary min-[1360px]:text-[14px]">{{ $tv("Base Imponible") }}</div>
          <div class="mt-1 font-mono text-[22px] font-black text-primary min-[1360px]:text-[24px]">{{ baseBs }}</div>
          <div class="font-mono text-[11px] font-bold text-muted">{{ formatMoney(totalBase) }}</div>
        </div>
        <div class="text-right">
          <div class="text-[13px] font-black uppercase tracking-wide text-primary min-[1360px]:text-[14px]">{{ $tv("IVA") }} 16%</div>
          <div class="mt-1 font-mono text-[22px] font-black text-primary min-[1360px]:text-[24px]">{{ taxBs }}</div>
          <div class="font-mono text-[11px] font-bold text-muted">{{ formatMoney(totalTax) }}</div>
        </div>
        <div v-if="Number(discountAmountUsd) > 0" class="text-right">
          <div class="text-[13px] font-black uppercase tracking-wide text-accent min-[1360px]:text-[14px]">
            {{ $tv("DTO") }} {{ formatNumber(Number(discountPercent), 2) }}%
          </div>
          <div class="mt-1 whitespace-nowrap font-mono text-[22px] font-black text-accent min-[1360px]:text-[24px]">
            - {{ discountBs }}
          </div>
          <div class="font-mono text-[11px] font-bold text-muted">- {{ formatMoney(discountAmountUsd) }}</div>
        </div>
      </div>

      <!-- 收银确认：金额详情占主位，按钮收窄 -->
      <div class="ml-auto flex shrink-0 items-stretch gap-4">
        <div class="text-right">
          <div class="text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv("Total") }}</div>
          <div class="whitespace-nowrap font-mono text-[26px] font-black leading-none text-success min-[1360px]:text-[30px]">{{ totalBs }}</div>
          <div class="font-mono text-[12px] font-bold text-muted">{{ formatMoney(totalUsd) }}</div>
        </div>
        <AppButton
          data-testid="pos-open-checkout"
          :variant="checkoutVariant"
          size="lg"
          class="min-w-[220px] shrink-0 self-stretch !h-auto text-[16px] font-black min-[1360px]:min-w-[240px]"
          :loading="checkoutLoading"
          :disabled="!hasItems || checkoutLoading"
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
import { ChevronLeft, ChevronRight, Package, X, ZoomIn } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { formatBs, formatMoney, formatNumber } from "../../utils/money";
import { apiUrl } from "../../utils/api";
import { parseImages } from "../../utils/image";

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
});

defineEmits(["checkout"]);

const rate = computed(() => Number(props.bcvRate) || 0);
const baseBs = computed(() => formatBs(props.totalBase, rate.value));
const taxBs = computed(() => formatBs(props.totalTax, rate.value));
const discountBs = computed(() => formatBs(props.discountAmountUsd, rate.value));
const totalBs = computed(() => formatBs(props.totalUsd, rate.value));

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
