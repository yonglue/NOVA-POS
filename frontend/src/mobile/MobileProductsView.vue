<template>
  <div 
    class="min-h-full bg-surface-raised pb-28 relative overflow-hidden"
  >
    <!-- 内容包裹层 -->
    <div 
      class="relative z-10 bg-surface-raised flex flex-col min-h-screen"
    >
      <!-- 顶部固定区 -->
      <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line flex flex-col gap-3">
        <div class="flex items-center justify-between gap-3">
          <h1 class="text-xl font-black text-primary flex items-center gap-2">
            <Package :size="22" class="text-accent" />
            {{ labels.inventory }}
          </h1>
          <div class="flex shrink-0 items-center gap-2">
            <MobileRefreshButton :action="refresh" :label="$tv('Actualizar')" />
            <span class="rounded-full bg-surface px-2.5 py-1 text-[10px] font-black text-muted border border-line">
              {{ inventoryStats.total }} SKUs
            </span>
          </div>
        </div>

        <!-- 老板首屏：库存资本与风险数字，固定两行避免横向裁切 -->
        <div class="grid grid-cols-3 gap-2">
          <div v-if="hasPermission('data:cost_view')" class="col-span-3 flex items-center justify-between gap-4 rounded-xl bg-gradient-to-br from-success to-success/80 px-4 py-3 text-white shadow-sm">
            <div class="min-w-0">
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/75">{{ labels.inventoryValue }}</p>
              <p class="mt-0.5 text-[9px] text-white/75">{{ labels.inventoryValueHint }}</p>
            </div>
            <p class="shrink-0 font-mono text-[clamp(20px,6vw,26px)] font-black leading-none tabular-nums">{{ formatMoney(inventoryStats.value) }}</p>
          </div>
          <div class="min-w-0 rounded-xl border border-line bg-surface p-3 shadow-xs">
            <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ labels.totalSkus }}</p>
            <p class="mt-1 font-mono text-2xl font-black tabular-nums text-primary">{{ inventoryStats.total }}</p>
            <p class="mt-0.5 text-[9px] text-muted">{{ labels.productsCount }}</p>
          </div>
          <button type="button" @click="setStockFilter('low')" class="min-w-0 rounded-xl border border-warning/30 bg-warning/5 p-3 text-left shadow-xs active:scale-95 transition-transform">
            <p class="text-[9px] font-bold uppercase tracking-wider text-warning">{{ labels.lowStockFilter }}</p>
            <p class="mt-1 font-mono text-2xl font-black tabular-nums text-warning">{{ inventoryStats.lowStock }}</p>
            <p class="mt-0.5 text-[9px] text-muted">{{ labels.alerts }}</p>
          </button>
          <button type="button" @click="setStockFilter('out')" class="min-w-0 rounded-xl border border-danger/30 bg-danger/5 p-3 text-left shadow-xs active:scale-95 transition-transform">
            <p class="text-[9px] font-bold uppercase tracking-wider text-danger">{{ labels.outOfStock }}</p>
            <p class="mt-1 font-mono text-2xl font-black tabular-nums text-danger">{{ inventoryStats.outOfStock }}</p>
            <p class="mt-0.5 text-[9px] text-muted">{{ labels.needRestock }}</p>
          </button>
        </div>

        <!-- 分段控制器 -->
        <div class="flex bg-surface-muted p-1 rounded-xl">
          <button @click="activeTab = 'list'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all active:scale-95', activeTab === 'list' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabProducts }}</button>
          <button v-if="canAuditStock" @click="activeTab = 'audit'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all active:scale-95', activeTab === 'audit' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabAudit }}</button>
        </div>

        <!-- 搜索与扫码（盘点 Tab 使用自己的扫码/搜索） -->
        <div v-if="activeTab === 'list'" class="flex items-center gap-2">
          <div class="relative flex-1">
            <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input v-model="searchQuery" @input="handleSearchInput" type="text" :placeholder="labels.searchPlaceholder" class="w-full bg-surface border border-line rounded-xl pl-10 pr-10 py-3 text-sm outline-none shadow-sm" />
            <button v-if="searchQuery" @click="searchQuery = ''; fetchParts(true)" class="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-surface-muted rounded-full text-muted hover:text-primary active:scale-90 transition-transform">
              <X :size="14" />
            </button>
          </div>
          <button @click="showScanner = true" class="w-12 h-12 bg-accent text-white rounded-xl flex items-center justify-center active:scale-95 shadow-md shadow-accent/20 shrink-0">
            <ScanLine :size="22" />
          </button>
        </div>
      </div>

      <!-- ========== 1. 商品列表 Tab ========== -->
      <div v-if="activeTab === 'list'" class="px-5 mt-4 space-y-3">
        <div class="mb-3 mt-2 space-y-2 px-1">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-muted">{{ partTotal }} {{ labels.productsCount }}</span>
            <button
              v-if="stockFilter === 'low'"
              @click="downloadLowStock"
              :disabled="isDownloadingLowStock"
              :aria-label="$tv('Lista de bajo stock')"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface text-accent active:scale-95 disabled:opacity-40"
            >
              <Download :size="14" />
            </button>
          </div>
          <div class="flex gap-1.5 overflow-x-auto [&::-webkit-scrollbar]:hidden">
            <button
              v-for="filter in stockFilters"
              :key="filter.key"
              type="button"
              class="shrink-0 rounded-lg border px-3 py-1.5 text-[11px] font-bold transition-colors active:scale-95"
              :class="stockFilter === filter.key ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted'"
              @click="setStockFilter(filter.key)"
            >
              {{ filter.label }}
            </button>
          </div>
        </div>

        <!-- 骨架屏 (Skeleton) -->
        <div v-if="partIsLoading" class="space-y-3">
          <div v-for="i in 5" :key="i" class="bg-surface rounded-2xl p-4 border border-line shadow-sm animate-pulse">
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

        <div v-else-if="parts.length === 0" class="text-center py-20 text-xs text-muted">
          {{ labels.noProducts }}
        </div>

        <template v-else>
          <div v-for="part in parts" :key="part.id" @click="openDetail(part)" data-testid="part-card" class="relative mb-3 flex cursor-pointer flex-col rounded-2xl border border-line bg-surface p-4 shadow-sm transition-all active:scale-[0.98]">

          <div class="flex justify-between items-start mb-2">
            <div class="flex-1 min-w-0 pr-3">
              <div class="flex flex-wrap items-center gap-1.5 mb-1">
                <span class="text-[10px] font-black uppercase tracking-wider text-accent bg-accent/10 px-2 py-0.5 rounded">{{ part.brand || labels.general }}</span>
                <span v-if="part.stock <= (part.min_stock || 5)" class="text-[10px] font-black text-danger bg-danger/10 px-2 py-0.5 rounded flex items-center gap-1">
                  <AlertTriangle :size="10" /> {{ labels.lowStockBadge }}
                </span>
              </div>
              <div class="flex items-start gap-1.5 mt-1">
              <h3 class="font-bold text-sm text-primary leading-tight line-clamp-2">{{ part.name }}</h3>
            </div>
              <p class="text-xs font-mono text-muted mt-1">{{ part.oem }}</p>
            </div>
            <div class="text-right shrink-0">
              <div class="bg-surface-raised border border-line/50 px-3 py-1.5 rounded-xl inline-block">
                <p class="text-[9px] font-bold text-muted uppercase">{{ labels.stock }}</p>
                <p class="text-xl font-black font-mono leading-none mt-0.5" :class="getStockClass(part.stock)">{{ part.stock }}</p>
              </div>
            </div>
          </div>
          <div class="grid grid-cols-3 gap-2 border-t border-line/60 pt-3 mt-auto">
            <div>
              <p class="text-[9px] text-muted font-bold uppercase">{{ labels.regular }}</p>
              <p class="text-sm font-black font-mono text-primary mt-0.5">{{ formatMoney(part.price) }}</p>
            </div>
            <div>
              <p class="text-[9px] text-muted font-bold uppercase">{{ labels.taller }}</p>
              <p class="text-sm font-black font-mono text-info mt-0.5" :class="{'opacity-40': !part.taller_price}">{{ formatMoney(part.taller_price || part.price) }}</p>
            </div>
            <div>
              <p class="text-[9px] text-muted font-bold uppercase">{{ labels.mayor }}</p>
              <p class="text-sm font-black font-mono text-success mt-0.5" :class="{'opacity-40': !part.mayorista_price}">{{ formatMoney(part.mayorista_price || part.price) }}</p>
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

      <!-- ========== 2. 盘点 Tab ========== -->
      <MobileInventoryAudit v-else-if="activeTab === 'audit'" @completed="refresh" />

    </div>

    <!-- 扫码组件 -->
    <MobileScannerModal v-if="activeTab === 'list'" :visible="showScanner" mode="single" @close="showScanner = false" @scan-success="handleScanSuccess" />

    <!-- 详情全屏页 -->
    <Teleport to="body">
      <div
        v-if="selectedPart"
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{ 
          transform: `translateX(${swipeX}px)`,
          transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)',
          boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none'
        }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0 bg-surface">
          <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted active:scale-90 transition-transform"><ArrowLeft :size="20" class="text-primary" /></button>
          <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
          <div class="h-9 w-9"></div>
        </header>
        <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24">
          <div class="w-full aspect-[4/3] bg-surface-muted rounded-xl border border-line flex items-center justify-center overflow-hidden cursor-pointer active:opacity-90" @click="showImageZoom = true">
            <img v-if="firstImage" :src="firstImage" :alt="labels.productImage" class="w-full h-full object-contain" />
            <Package v-else :size="64" class="text-muted" />
          </div>
          <div>
            <div class="flex items-center gap-2 mb-2">
              <span class="text-xs font-bold text-accent bg-accent/10 px-2 py-0.5 rounded">{{ selectedPart.brand || labels.general }}</span>
            </div>
            <h1 class="text-xl font-black text-primary">{{ selectedPart.name }}</h1>
            <p class="text-sm font-mono text-muted mt-1">{{ selectedPart.oem }}</p>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div class="bg-surface p-4 rounded-xl border border-line">
              <p class="text-[10px] font-bold text-muted uppercase">{{ labels.stock }}</p>
              <div class="flex items-center justify-between mt-1">
                <p class="text-2xl font-black font-mono" :class="getStockClass(selectedPart.stock)">{{ selectedPart.stock }}</p>
                <div v-if="canAdjustStock" class="flex flex-col gap-1">
                  <!-- 防连点锁 -->
                  <button @click.stop="adjustStock(1)" data-license-write :disabled="isAdjusting" class="w-7 h-7 bg-success/10 text-success rounded-md flex items-center justify-center active:scale-90 disabled:opacity-50"><Plus :size="14" /></button>
                  <button @click.stop="adjustStock(-1)" data-license-write :disabled="isAdjusting" class="w-7 h-7 bg-danger/10 text-danger rounded-md flex items-center justify-center active:scale-90 disabled:opacity-50"><Minus :size="14" /></button>
                </div>
              </div>
            </div>
            <div class="rounded-xl border border-line bg-surface p-4">
              <div class="flex items-center justify-between">
                <p class="text-[10px] font-bold uppercase text-muted">{{ labels.salePrice }}</p>
                <button v-if="canManagePrice" @click="openPriceEditor" data-license-write data-testid="btn-edit-price" class="rounded-full p-1 text-accent active:scale-90">
                  <Edit3 :size="15" />
                </button>
              </div>
              <p class="mt-1 font-mono text-2xl font-black text-success">{{ formatMoney(selectedPart.price) }}</p>
            </div>
          </div>
          <div class="bg-surface rounded-xl border border-line overflow-hidden">
            <h3 class="text-[11px] font-bold text-muted uppercase p-3 bg-surface-raised border-b border-line">{{ labels.specialPrices }}</h3>
            <div class="divide-y divide-line">
              <div class="p-3 flex justify-between text-xs">
                <span class="font-bold text-primary">{{ labels.taller }}</span>
                <span class="text-right">
                  <span class="font-mono font-bold" :class="selectedPart.taller_price > 0 ? 'text-info' : 'text-muted'">{{ formatMoney(selectedPart.taller_price || selectedPart.price) }}</span>
                  <span v-if="!selectedPart.taller_price" class="block text-[9px] text-muted">{{ labels.usesList }}</span>
                </span>
              </div>
              <div class="p-3 flex justify-between text-xs">
                <span class="font-bold text-primary">{{ labels.mayor }}</span>
                <span class="text-right">
                  <span class="font-mono font-bold" :class="selectedPart.mayorista_price > 0 ? 'text-success' : 'text-muted'">{{ formatMoney(selectedPart.mayorista_price || selectedPart.price) }}</span>
                  <span v-if="!selectedPart.mayorista_price" class="block text-[9px] text-muted">{{ labels.usesList }}</span>
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 快速改售价 -->
    <Teleport to="body">
      <div v-if="showPriceEditor" class="fixed inset-0 z-[200] flex items-center justify-center bg-black/60 px-4" @click.self="closePriceEditor">
        <div class="w-full max-w-sm rounded-2xl bg-surface p-5 shadow-2xl">
          <div class="mb-4 flex items-start justify-between gap-3">
            <div class="min-w-0">
              <h3 class="text-base font-black text-primary">{{ labels.updatePrice }}</h3>
              <p class="mt-1 truncate text-xs text-muted">{{ selectedPart?.name }}</p>
            </div>
            <button @click="closePriceEditor" class="rounded-full p-1 text-muted active:scale-90"><X :size="18" /></button>
          </div>
          <label class="mb-1.5 block text-xs font-bold text-muted">{{ labels.priceLabel }}</label>
          <input v-model.number="priceDraft" type="number" min="0" step="0.01" inputmode="decimal" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-3 font-mono text-lg font-bold text-primary outline-none focus:border-accent" />
          <div v-if="hasPermission('data:cost_view')" class="mt-3 rounded-xl border border-line bg-surface-raised p-3 text-xs">
            <div class="flex items-center justify-between gap-3">
              <span class="text-muted">{{ labels.costLabel }}</span>
              <span class="font-mono font-bold">{{ formatMoney(selectedPart?.cost_price) }}</span>
            </div>
            <div v-if="hasPermission('data:profit_view')" class="mt-1 flex items-center justify-between gap-3">
              <span class="text-muted">{{ labels.marginLabel }}</span>
              <span class="font-mono font-bold" :class="draftMargin === '—' ? 'text-muted' : draftBelowCost ? 'text-danger' : 'text-success'">{{ draftMargin }}</span>
            </div>
            <p v-if="draftBelowCost" class="mt-1 font-bold text-danger">{{ labels.belowCost }}</p>
          </div>
          <div class="mt-5 flex gap-2">
            <button @click="closePriceEditor" class="flex-1 rounded-xl bg-surface-muted py-3 text-sm font-bold text-secondary active:scale-95">{{ labels.cancel }}</button>
            <button @click="savePrice" data-license-write :disabled="isSavingPrice" class="flex-1 rounded-xl bg-accent py-3 text-sm font-bold text-white active:scale-95 disabled:opacity-50">{{ isSavingPrice ? '...' : labels.save }}</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 图片全屏预览 -->
    <Teleport to="body">
      <div v-if="showImageZoom && firstImage" class="fixed inset-0 z-[200] flex items-center justify-center bg-black/90 backdrop-blur-sm p-4" @click="showImageZoom = false">
        <img :src="firstImage" :alt="labels.productImage" class="max-w-full max-h-full object-contain rounded-lg" />
        <button class="absolute top-10 right-5 p-3 text-white bg-white/10 rounded-full active:scale-90"><XCircle :size="24" /></button>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { formatMoney, formatNumber } from "../utils/money";
import { grossMarginPct, formatGrossMarginPct } from "../utils/margin";
import { useI18n, localizeReactive, localize, localizeTemplate } from "../composables/useI18n";
const { t, currentLang } = useI18n();
import { ref, computed, defineAsyncComponent, onMounted, onUnmounted, watch } from 'vue';
import { Search, Package, Plus, Minus, ArrowLeft, Edit3, ScanLine, X, XCircle, AlertTriangle, Download } from 'lucide-vue-next';
import { apiFetch, apiUrl, readApiError } from "../utils/api";
import { apiDownload } from "../utils/download";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import MobileScannerModal from "./MobileScannerModal.vue";
import MobileRefreshButton from "./MobileRefreshButton.vue";
const MobileInventoryAudit = defineAsyncComponent(() => import("./MobileInventoryAudit.vue"));
import ListEndHint from "../components/ui/ListEndHint.vue";

const labels = localizeReactive({
  inventory: "Inventario", inventoryValue: "Valor del Inventario", inventoryValueHint: "capital en stock",
  totalSkus: "SKUs totales", alerts: "alertas", outOfStock: "Agotados", needRestock: "requieren reposición",
  tabAll: "Todos", tabProducts: "Productos", tabAudit: "Conteo",
  searchPlaceholder: "Buscar código, nombre o referencia...", productsCount: "productos",
  lowStockFilter: "Bajo Stock", lowStockBadge: "Bajo Stock", noProducts: "No hay productos registrados.",
  detailTitle: "Detalles del producto", salePrice: "Precio Venta", specialPrices: "Precios Especiales", updatePrice: "Actualizar precio de venta",
  newProduct: "Nuevo Producto", editProduct: "Editar Producto", cancel: "Cancelar", save: "Guardar",
  photoUpload: "Tomar Foto / Subir", oem: "Código", name: "Nombre", brand: "Marca", stock: "Stock",
  marginLabel: "Margen bruto", belowCost: "Precio por debajo del costo", usesList: "Usa precio de lista",
  binLocation: "Ubicación", priceLabel: "Precio Venta ($)", costLabel: "Costo ($)", tallerLabel: "Precio Especial ($)", mayorLabel: "Mayorista ($)",
  regular: "Regular", taller: "Especial", mayor: "Mayor", general: "GENERAL",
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
const canAdjustStock = hasPermission("parts:manage") || hasPermission("parts:stock_adjust");
const canAuditStock = hasPermission("parts:stock_adjust");
const canManagePrice = hasPermission("parts:manage");

// ====== 分页与 UI 状态 ======
const activeTab = ref("list");
const parts = ref([]);
const partPage = ref(1);
const partHasMore = ref(true);
const partIsLoading = ref(true);
const partIsLoadingMore = ref(false);
const partTotal = ref(0);
const partStats = ref({ total_skus: 0, total_value: 0, low_stock_count: 0, out_of_stock_count: 0 });
const searchQuery = ref("");
const stockFilter = ref("all");
const stockFilters = computed(() => [
  { key: "all", label: labels.tabAll },
  { key: "low", label: labels.lowStockFilter },
  { key: "out", label: labels.outOfStock },
]);
const isDownloadingLowStock = ref(false);
const isAdjusting = ref(false); // 防止库存连点

const selectedPart = ref(null);
const showScanner = ref(false);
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
    if (activeTab.value === "list" && stockFilter.value === "low") params.set("low_stock", "true");
    if (activeTab.value === "list" && stockFilter.value === "out") params.set("out_of_stock", "true");

    const res = await apiFetch(`/api/parts/paginated?${params.toString()}`);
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
watch(stockFilter, () => { if (activeTab.value === "list") fetchParts(true); });

watch(activeTab, () => {
  if (activeTab.value === "list") fetchParts(true);
});

// ====== 详情 / 快速改价 ======
const openDetail = (part) => { selectedPart.value = part; };

const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0, touchStartY = 0;

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedPart.value = null;
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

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

const showPriceEditor = ref(false);
const priceDraft = ref(0);
const isSavingPrice = ref(false);
const draftMargin = computed(() =>
  formatGrossMarginPct(grossMarginPct(priceDraft.value, selectedPart.value?.cost_price)),
);
const draftBelowCost = computed(() => {
  const cost = Number(selectedPart.value?.cost_price) || 0;
  return cost > 0 && Number(priceDraft.value) < cost;
});

const openPriceEditor = () => {
  if (!selectedPart.value) return;
  priceDraft.value = Number(selectedPart.value.price || 0);
  showPriceEditor.value = true;
};

const closePriceEditor = () => {
  if (isSavingPrice.value) return;
  showPriceEditor.value = false;
};

const buildPartUpdatePayload = (part, overrides = {}) => ({
  oem: part.oem,
  name: part.name,
  brand: part.brand || "GENERAL",
  category: part.category || "General",
  stock: Number(part.stock ?? 0),
  price: String(part.price ?? 0),
  ...(hasPermission("data:cost_view")
    ? { cost_price: String(part.cost_price ?? 0) }
    : {}),
  taller_price: String(part.taller_price ?? 0),
  mayorista_price: String(part.mayorista_price ?? 0),
  tax_rate: String(part.tax_rate ?? 0.16),
  bin_location: part.bin_location || "Estante A-1",
  cross_references: part.cross_references || "",
  ...overrides,
});

const savePrice = async () => {
  if (!selectedPart.value || isSavingPrice.value) return;
  const nextPrice = Number(priceDraft.value);
  if (!Number.isFinite(nextPrice) || nextPrice < 0) {
    return showToast(localize("El precio no puede ser negativo"), "error");
  }
  isSavingPrice.value = true;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}/json`, {
      method: "PUT",
      body: JSON.stringify(buildPartUpdatePayload(selectedPart.value, { price: String(nextPrice) })),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    selectedPart.value = { ...selectedPart.value, price: nextPrice };
    const local = parts.value.find((p) => p.id === selectedPart.value.id);
    if (local) local.price = nextPrice;
    showPriceEditor.value = false;
    showToast(localize("Precio actualizado"), "success");
  } catch (e) {
    showToast(t.common_extra.networkError, "error");
  } finally {
    isSavingPrice.value = false;
  }
};

const adjustStock = async (delta) => {
  if (!selectedPart.value || isAdjusting.value) return;
  const newStock = Number(selectedPart.value.stock) + delta;
  if (newStock < 0) return;

  isAdjusting.value = true;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}/json`, {
      method: "PUT",
      body: JSON.stringify(buildPartUpdatePayload(selectedPart.value, { stock: newStock })),
    });
    if (res.ok) {
      selectedPart.value = { ...selectedPart.value, stock: newStock };
      const local = parts.value.find((p) => p.id === selectedPart.value.id);
      if (local) local.stock = newStock;
      showToast(localizeTemplate("Stock: {n}", { n: newStock }));
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(t.common_extra.updateError);
  } finally {
    isAdjusting.value = false;
  }
};

const handleScanSuccess = (barcode) => {
  searchQuery.value = barcode;
  showScanner.value = false;
  fetchParts(true);
};

// ====== 全局滑动手势 + IntersectionObserver ======
const partsSentinel = ref(null);
let partsObserver = null;

const onGlobalTouchStart = (e) => {
  if (!selectedPart.value) return;
  touchStartX = e.touches[0].clientX;
  touchStartY = e.touches[0].clientY;
  isSwiping.value = true;
};
const onGlobalTouchMove = (e) => {
  if (!isSwiping.value) return;
  const currentX = e.touches[0].clientX;
  const currentY = e.touches[0].clientY;
  const deltaX = currentX - touchStartX;
  const deltaY = currentY - touchStartY;
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY) && touchStartX < 50) {
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};
const onGlobalTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  
  if (swipeX.value > 100) {
    closeDetail();
  } else {
    swipeX.value = 0;
  }
};


onMounted(() => {
  window.addEventListener('touchstart', onGlobalTouchStart, { passive: true });
  window.addEventListener('touchmove', onGlobalTouchMove, { passive: false });
  window.addEventListener('touchend', onGlobalTouchEnd, { passive: true });
  fetchParts(true);
  partsObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && partHasMore.value && !partIsLoading.value && !partIsLoadingMore.value) {
      fetchParts(false);
    }
  }, { rootMargin: "200px" });
});

onUnmounted(() => {
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd);
  if (partsObserver) partsObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

watch(partsSentinel, (el) => {
  if (!partsObserver) return;
  partsObserver.disconnect();
  if (el) partsObserver.observe(el);
});
</script>
