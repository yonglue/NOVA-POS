<template>
  <div 
    class="min-h-full bg-surface-raised pb-28 relative"
  >
    <!-- 内容包裹层 -->
    <div 
      class="relative z-10 bg-surface-raised flex flex-col min-h-screen"
    >
      <!-- 顶部固定区 -->
      <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-4 pt-6 pb-3 border-b border-line flex flex-col gap-3">
        <MobilePageHeader :title="labels.inventory" :icon="Package">
          <template #right>
            <MobileIconButton
              v-if="stockFilter === 'low'"
              tone="accent"
              :aria-label="$tv('Lista de bajo stock')"
              :disabled="isDownloadingLowStock"
              @click="downloadLowStock"
            >
              <Download :size="18" />
            </MobileIconButton>
          </template>
        </MobilePageHeader>

        <!-- 库存看板：与 Ventas / Clientes 同款渐变横幅 -->
        <div v-if="hasPermission('data:cost_view')" class="rounded-xl bg-gradient-to-r from-success to-success/80 px-4 py-2.5 shadow-sm">
          <div class="flex items-center justify-between gap-3">
            <div class="min-w-0">
              <p class="text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.inventoryValue }}</p>
              <p class="mt-0.5 truncate font-mono text-xl font-black leading-tight tabular-nums text-white" :title="formatMoney(inventoryStats.value)">{{ formatMoney(inventoryStats.value) }}</p>
            </div>
            <div class="flex shrink-0 items-center gap-3 border-l border-white/20 pl-3">
              <div class="text-right">
                <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.totalSkus }}</p>
                <p class="mt-0.5 font-mono text-base font-black leading-tight text-white/95">{{ inventoryStats.total }}</p>
              </div>
              <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/20 backdrop-blur-md">
                <Package :size="18" stroke-width="2.5" class="text-white" />
              </div>
            </div>
          </div>
        </div>

        <!-- 胶囊统计：同时作为库存筛选（全部 SKU / 低库存 / 缺货） -->
        <div class="flex items-center gap-2">
          <MobileChip block :active="stockFilter === 'all'" @click="setStockFilter('all')">
            <span class="truncate">SKUs</span>
            <span class="shrink-0 font-mono text-sm font-black tabular-nums">{{ inventoryStats.total }}</span>
          </MobileChip>
          <MobileChip block tone="warning" :active="stockFilter === 'low'" @click="setStockFilter('low')">
            <span class="truncate">{{ labels.lowStockFilter }}</span>
            <span class="shrink-0 font-mono text-sm font-black tabular-nums">{{ inventoryStats.lowStock }}</span>
          </MobileChip>
          <MobileChip block tone="danger" :active="stockFilter === 'out'" @click="setStockFilter('out')">
            <span class="truncate">{{ labels.outOfStock }}</span>
            <span class="shrink-0 font-mono text-sm font-black tabular-nums">{{ inventoryStats.outOfStock }}</span>
          </MobileChip>
        </div>

        <!-- 搜索（只读查看） -->
        <MobileSearchInput
          v-model="searchQuery"
          :placeholder="labels.searchPlaceholder"
          :clear-label="$tv('Limpiar')"
          @input="handleSearchInput"
          @clear="fetchParts(true)"
        />
      </div>

      <!-- ========== 1. 商品列表 Tab ========== -->
      <div class="px-4 mt-4 space-y-3">
        <div class="mb-3 mt-2 flex items-center justify-between px-1">
          <span class="text-xs font-bold text-muted">{{ partTotal }} {{ labels.productsCount }}</span>
        </div>

        <!-- 骨架屏 (Skeleton) -->
        <div v-if="partIsLoading" class="space-y-3">
          <div v-for="i in 5" :key="i" class="bg-surface rounded-xl p-3 border border-line shadow-sm animate-pulse">
            <div class="flex justify-between items-start mb-2">
              <div class="flex-1 min-w-0 pr-3">
                <div class="w-16 h-4 bg-surface-muted rounded mb-2"></div>
                <div class="w-3/4 h-5 bg-surface-muted rounded mb-2"></div>
                <div class="w-1/2 h-3 bg-surface-muted rounded"></div>
              </div>
              <div class="w-14 h-14 bg-surface-muted rounded-xl shrink-0"></div>
            </div>
            <div class="grid grid-cols-3 gap-2 border-t border-line/60 pt-3 mt-3">
              <div class="h-8 bg-surface-muted rounded"></div>
              <div class="h-8 bg-surface-muted rounded"></div>
              <div class="h-8 bg-surface-muted rounded"></div>
            </div>
          </div>
        </div>

        <MobileEmpty v-else-if="parts.length === 0" :text="labels.noProducts" />

        <template v-else>
          <div v-for="part in parts" :key="part.id" @click="openDetail(part)" data-testid="part-card" class="relative mb-3 flex cursor-pointer flex-col rounded-xl border border-line bg-surface p-3 shadow-sm transition-all active:scale-[0.98]">

          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1.5">
                <MobileBadge tone="accent">{{ part.brand || labels.general }}</MobileBadge>
                <span class="truncate font-mono text-[11px] text-muted">{{ part.oem }}</span>
              </div>
              <h3 class="mt-1.5 font-bold text-sm leading-tight text-primary line-clamp-2">{{ part.name }}</h3>
            </div>
            <div class="max-w-[55%] shrink-0 rounded-xl border border-line/50 bg-surface-raised px-2.5 py-1.5 text-right">
              <p class="text-[10px] font-bold uppercase leading-none text-muted">{{ labels.stock }}</p>
              <p class="mt-1 font-mono text-[13px] font-black leading-tight tabular-nums" :class="getStockClass(part.stock)">{{ formatStockBreakdown(part) }}</p>
              <p v-if="part.stock <= (part.min_stock || 5)" class="mt-1 flex items-center justify-end gap-0.5 text-[10px] font-black leading-none text-danger">
                <AlertTriangle :size="9" /> {{ labels.lowStockBadge }}
              </p>
            </div>
          </div>
          <div class="mt-3 grid grid-cols-3 gap-2 border-t border-line/60 pt-3">
            <div>
              <p class="text-[10px] text-muted font-bold uppercase">{{ labels.regular }}</p>
              <p class="text-sm font-black font-mono text-primary mt-0.5 tabular-nums">{{ formatMoney(part.price) }}</p>
            </div>
            <div>
              <p class="text-[10px] text-muted font-bold uppercase">{{ labels.taller }}</p>
              <p class="text-sm font-black font-mono text-info mt-0.5 tabular-nums" :class="{'opacity-40': !part.taller_price}">{{ formatMoney(part.taller_price || part.price) }}</p>
            </div>
            <div>
              <p class="text-[10px] text-muted font-bold uppercase">{{ labels.mayor }}</p>
              <p class="text-sm font-black font-mono text-success mt-0.5 tabular-nums" :class="{'opacity-40': !part.mayorista_price}">{{ formatMoney(part.mayorista_price || part.price) }}</p>
            </div>
          </div>
          </div>
        </template>

        <!-- 加载更多 loading -->
        <div v-if="partIsLoadingMore" class="py-4 text-center">
          <div class="inline-block w-6 h-6 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        </div>

        <div v-if="parts.length > 0" ref="partsSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
        <ListEndHint v-if="parts.length > 0" :has-data="true" />
      </div>

    </div>

    <!-- 详情全屏页 -->
    <MobileDetailSheet
      :open="!!selectedPart"
      :title="labels.detailTitle"
      body-class="p-4 space-y-4"
      @close="selectedPart = null"
    >
      <div class="flex w-full aspect-[16/9] max-h-48 bg-surface-muted rounded-xl border border-line items-center justify-center overflow-hidden cursor-pointer active:opacity-90" @click="showImageZoom = true">
        <img v-if="firstImage" :src="firstImage" :alt="labels.productImage" class="w-full h-full object-contain" />
        <Package v-else :size="48" class="text-muted" />
      </div>
      <div>
        <div class="flex items-center gap-2 mb-1.5">
          <MobileBadge tone="accent">{{ selectedPart.brand || labels.general }}</MobileBadge>
        </div>
        <h1 class="text-lg font-black leading-tight text-primary">{{ selectedPart.name }}</h1>
        <p class="text-sm font-mono text-muted mt-0.5">{{ selectedPart.oem }}</p>
      </div>
      <div class="grid grid-cols-2 gap-3">
        <div class="bg-surface p-3 rounded-xl border border-line">
          <p class="text-[10px] font-bold text-muted uppercase tracking-wider">{{ labels.stock }}</p>
          <div class="flex items-center justify-between mt-1">
            <p class="text-xl font-black font-mono leading-tight tabular-nums" :class="getStockClass(selectedPart.stock)">{{ formatStockBreakdown(selectedPart) }}</p>
          </div>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3">
          <div class="flex items-center justify-between">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.salePrice }}</p>
          </div>
          <p class="mt-1 font-mono text-xl font-black tabular-nums text-success">{{ formatMoney(selectedPart.price) }}</p>
        </div>
      </div>
      <div class="bg-surface rounded-xl border border-line overflow-hidden">
        <div class="border-b border-line bg-surface-raised px-3 py-2.5">
          <MobileSectionTitle :title="labels.specialPrices" />
        </div>
        <div class="divide-y divide-line">
          <div class="p-3 flex justify-between text-xs">
            <span class="font-bold text-primary">{{ labels.mayor }}</span>
            <span class="text-right">
              <span class="font-mono font-bold tabular-nums" :class="selectedPart.mayorista_price > 0 ? 'text-success' : 'text-muted'">{{ formatMoney(selectedPart.mayorista_price || selectedPart.price) }}</span>
              <span v-if="!selectedPart.mayorista_price" class="block text-[10px] text-muted">{{ labels.usesList }}</span>
            </span>
          </div>
          <div class="p-3 flex justify-between text-xs">
            <span class="font-bold text-primary">{{ labels.taller }}</span>
            <span class="text-right">
              <span class="font-mono font-bold tabular-nums" :class="selectedPart.taller_price > 0 ? 'text-info' : 'text-muted'">{{ formatMoney(selectedPart.taller_price || selectedPart.price) }}</span>
              <span v-if="!selectedPart.taller_price" class="block text-[10px] text-muted">{{ labels.usesList }}</span>
            </span>
          </div>
          <div class="p-3 flex justify-between text-xs">
            <span class="font-bold text-primary">{{ labels.mayor3 }}</span>
            <span class="text-right">
              <span class="font-mono font-bold tabular-nums" :class="selectedPart.mayor3_price > 0 ? 'text-warning' : 'text-muted'">{{ formatMoney(selectedPart.mayor3_price || selectedPart.price) }}</span>
              <span v-if="!selectedPart.mayor3_price" class="block text-[10px] text-muted">{{ labels.usesList }}</span>
            </span>
          </div>
        </div>
      </div>
    </MobileDetailSheet>

    <!-- 图片全屏预览 -->
    <Teleport to="body">
      <div v-if="showImageZoom && firstImage" class="fixed inset-0 z-[200] flex items-center justify-center bg-black/90 backdrop-blur-sm p-4" @click="showImageZoom = false">
        <img :src="firstImage" :alt="labels.productImage" class="max-w-full max-h-full object-contain rounded-lg" />
        <button type="button" :aria-label="$tv('Cerrar')" class="absolute top-10 right-5 p-3 text-white bg-white/10 rounded-full active:scale-90"><XCircle :size="24" /></button>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { formatMoney } from "../utils/money";
import { formatStockBreakdown } from "../utils/packaging";
import { localizeReactive, localize } from "../composables/useI18n";
import { ref, computed, onMounted, onUnmounted, watch } from 'vue';
import { Package, XCircle, AlertTriangle, Download } from 'lucide-vue-next';
import { apiFetch, apiUrl } from "../utils/api";
import { apiDownload } from "../utils/download";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";

const labels = localizeReactive({
  inventory: "Inventario", inventoryValue: "Valor del Inventario", inventoryValueHint: "capital en stock",
  totalSkus: "SKUs totales", alerts: "alertas", outOfStock: "Agotados", needRestock: "requieren reposición",
  tabAll: "Todos",
  searchPlaceholder: "Buscar código, nombre o referencia...", productsCount: "productos",
  lowStockFilter: "Bajo Stock", lowStockBadge: "Bajo Stock", noProducts: "No hay productos registrados.",
  detailTitle: "Detalles del producto", salePrice: "Precio Venta", specialPrices: "Precios Especiales", updatePrice: "Actualizar precio de venta",
  newProduct: "Nuevo producto", editProduct: "Editar Producto", cancel: "Cancelar", save: "Guardar",
  photoUpload: "Tomar Foto / Subir", oem: "Código", name: "Nombre", brand: "Marca", stock: "Stock",
  marginLabel: "Margen s/ costo", belowCost: "Precio por debajo del costo", usesList: "Usa precio de lista",
  binLocation: "Ubicación", priceLabel: "Precio Venta", costLabel: "Costo", tallerLabel: "Precio Mayor 2", mayorLabel: "Precio Mayor 1",
  regular: "Normal", taller: "Precio Mayor 2", mayor: "Precio Mayor 1", mayor3: "Precio Mayor 3", general: "GENERAL",
  images: "Imágenes", productImage: "Imagen del producto", newImage: "Nueva", addImage: "Añadir",
  removeImage: "Eliminar imagen", removeNewImage: "Quitar imagen",
  maxImages: "Máx. {n} · se optimizan a 1600px",
  initialStockHint: "Carga inicial: se registra como entrada (IN).",
  adjustStockHint: "Los ajustes se registran en Movimiento de inventario.",
  crossReferences: "Referencias cruzadas",
  crossReferencesPlaceholder: "Ej: 12345, 67890 (separadas por coma)",
  crossReferencesHint: "Códigos equivalentes: número alterno, código de proveedor, código anterior.",
})

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();

// ====== 分页与 UI 状态 ======
const parts = ref([]);
const partPage = ref(1);
const partHasMore = ref(true);
const partIsLoading = ref(true);
const partIsLoadingMore = ref(false);
const partTotal = ref(0);
const partStats = ref({ total_skus: 0, total_value: 0, low_stock_count: 0, out_of_stock_count: 0 });
const searchQuery = ref("");
const stockFilter = ref("all");
const isDownloadingLowStock = ref(false);

const selectedPart = ref(null);
const showImageZoom = ref(false);


const inventoryStats = computed(() => ({
  value: partStats.value.total_value || 0,
  total: partStats.value.total_skus || 0,
  lowStock: partStats.value.low_stock_count || 0,
  outOfStock: partStats.value.out_of_stock_count || 0,
}));

const getStockClass = (stock) => Number(stock) <= 0 ? "text-danger" : Number(stock) < 10 ? "text-warning" : "text-success";

// ====== 分页加载 ======
const fetchParts = async (reset = false, silent = false) => {
  if (reset) {
    partPage.value = 1;
    partHasMore.value = true;
    parts.value = [];
    if (!silent) partIsLoading.value = true;
  } else {
    if (!partHasMore.value || partIsLoadingMore.value) return;
    partIsLoadingMore.value = true;
  }
  try {
    const params = new URLSearchParams({ page: String(partPage.value), page_size: "20" });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    if (stockFilter.value === "low") params.set("low_stock", "true");
    if (stockFilter.value === "out") params.set("out_of_stock", "true");

    const res = await apiFetch(`/api/products/paginated?${params.toString()}`);
    if (res.ok) {
      const data = await res.json();
      parts.value = reset ? data.items : [...parts.value, ...data.items];
      partTotal.value = data.total;
      partStats.value = data.stats || partStats.value;
      if (parts.value.length >= data.total) {
        partHasMore.value = false;
      } else {
        partHasMore.value = true;
        partPage.value++;
      }
    }
  } finally {
    partIsLoading.value = false;
    partIsLoadingMore.value = false;
  }
};

const downloadLowStock = async () => {
  if (isDownloadingLowStock.value) return;
  isDownloadingLowStock.value = true;
  try {
    const params = new URLSearchParams({
      lang: String(currentLang.value || "es").slice(0, 2),
      format: "xlsx",
    });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    const ok = await apiDownload(
      `/api/export/low-stock?${params.toString()}`,
      "TOS_LowStock.xlsx",
    );
    if (ok) showToast(localize("Lista descargada"), "success");
  } finally {
    isDownloadingLowStock.value = false;
  }
};

const refresh = () => fetchParts(true, true);
defineExpose({ refresh });

let searchTimeout = null;
const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchParts(true), 500);
};

const setStockFilter = (key) => {
  if (stockFilter.value === key) return;
  stockFilter.value = key;
};
watch(stockFilter, () => fetchParts(true));

// ====== 详情 ======
const openDetail = (part) => { selectedPart.value = part; };

const parseImages = (value) => {
  if (!value) return [];
  try {
    const parsed = JSON.parse(value);
    if (Array.isArray(parsed)) return parsed.filter(Boolean);
  } catch {
    /* 纯路径 */
  }
  return value.startsWith("http") || value.startsWith("/uploads/") ? [value] : [];
};

const firstImage = computed(() => {
  const list = parseImages(selectedPart.value?.image_url || "");
  return list.length ? apiUrl(list[0]) : null;
});

// ====== IntersectionObserver（返回/右滑手势由 MobileDetailSheet 处理） ======
const partsSentinel = ref(null);
let partsObserver = null;

onMounted(() => {
  fetchParts(true);
  partsObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && partHasMore.value && !partIsLoading.value && !partIsLoadingMore.value) {
      fetchParts(false);
    }
  }, { rootMargin: "200px" });
});

onUnmounted(() => {
  if (partsObserver) partsObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

watch(partsSentinel, (el) => {
  if (!partsObserver) return;
  partsObserver.disconnect();
  if (el) partsObserver.observe(el);
});
</script>
