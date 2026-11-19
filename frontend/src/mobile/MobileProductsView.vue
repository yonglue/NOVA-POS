<template>
  <div 
    class="min-h-full bg-surface-raised pb-28 relative overflow-hidden"
    @touchstart.passive="onTouchStart"
    @touchmove="onTouchMove"
    @touchend="onTouchEnd"
  >
    <!-- 下拉刷新指示器 -->
    <div 
      class="absolute top-0 inset-x-0 flex items-center justify-center overflow-hidden z-0"
      :style="{ height: `${pullDistance}px` }"
    >
      <div class="flex items-center gap-2 text-muted text-xs font-bold transition-opacity" :class="pullDistance > 20 ? 'opacity-100' : 'opacity-0'">
        <div v-if="isRefreshing" class="w-4 h-4 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        <span v-else>{{ pullDistance > 90 ? labels.releaseToRefresh : labels.pullToRefresh }}</span>
      </div>
    </div>

    <!-- 内容包裹层（用于实现下拉位移） -->
    <div 
      class="relative z-10 bg-surface-raised flex flex-col min-h-screen"
      :style="{ transform: `translateY(${pullDistance}px)`, transition: isSwipingDown ? 'none' : 'transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1)' }"
    >
      <!-- 顶部固定区 -->
      <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line flex flex-col gap-4">
        <h1 class="text-xl font-black text-primary flex items-center gap-2">
          <Package :size="22" class="text-accent" />
          {{ labels.inventory }}
        </h1>

        <!-- 库存资产看板 -->
        <div class="bg-gradient-to-br from-success to-success/85 rounded-2xl p-4 shadow-lg flex items-center justify-between relative overflow-hidden">
          <div class="absolute -right-4 -top-4 w-24 h-24 bg-white/10 rounded-full blur-2xl"></div>
          <div class="absolute -right-2 -bottom-4 w-16 h-16 bg-white/10 rounded-full blur-xl"></div>
          <div class="relative z-10">
            <p class="text-xs font-bold text-white/80 uppercase tracking-widest">{{ labels.inventoryValue }}</p>
            <h2 class="text-3xl font-black text-white font-mono tabular-nums mt-1">
              {{ formatMoney(inventoryStats.value) }}
            </h2>
            <div class="flex items-center gap-2 mt-2">
              <span class="bg-black/20 text-white text-[10px] font-bold px-2 py-0.5 rounded">{{ inventoryStats.total }} SKUs</span>
              <span v-if="inventoryStats.lowStock > 0" class="bg-warning text-white text-[10px] font-black px-2 py-0.5 rounded shadow-sm flex items-center gap-1">
                <AlertTriangle :size="10" /> {{ inventoryStats.lowStock }} {{ labels.alerts }}
              </span>
            </div>
          </div>
          <div class="relative z-10 w-12 h-12 ml-2 bg-white/20 rounded-full flex items-center justify-center backdrop-blur-md shadow-inner border border-white/10">
            <Boxes :size="24" stroke-width="2.5" class="text-white" />
          </div>
        </div>

        <!-- 分段控制器 -->
        <div class="flex bg-surface-muted p-1 rounded-xl">
          <button @click="activeTab = 'list'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all active:scale-95', activeTab === 'list' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabProducts }}</button>
          <button v-if="canAdjustStock" @click="activeTab = 'audit'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all active:scale-95', activeTab === 'audit' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabAudit }}</button>
        </div>

        <!-- 搜索与扫码 -->
        <div class="flex items-center gap-2">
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
        <div class="flex justify-between items-center mb-3 mt-2 px-1">
          <span class="text-xs font-bold text-muted">{{ partTotal }} {{ labels.productsCount }}</span>
          <button @click="showLowStock = !showLowStock" class="px-3 py-1.5 rounded-lg border text-[11px] font-bold transition-colors flex items-center gap-1 active:scale-95" :class="showLowStock ? 'bg-warning/15 border-warning/40 text-warning' : 'bg-surface border-line text-muted'">
            <AlertTriangle :size="12" /> {{ labels.lowStockFilter }}
          </button>
        </div>

        <!-- 骨架屏 (Skeleton) -->
        <div v-if="partIsLoading && !isRefreshing" class="space-y-3">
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

        <div ref="partsSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
        <ListEndHint :has-data="parts.length > 0" />
      </div>

      <!-- ========== 2. 盘点 Tab ========== -->
      <div v-else-if="activeTab === 'audit'" class="px-5 mt-4 pb-24 space-y-3">
        <div class="bg-warning/10 border border-warning/30 p-3 rounded-xl mb-3 text-xs">
          <p class="font-bold text-warning">{{ labels.auditMode }}</p>
          <p class="text-warning/80 mt-1">{{ labels.auditHint }}</p>
        </div>

        <!-- 骨架屏 -->
        <div v-if="partIsLoading && !isRefreshing" class="space-y-3">
          <div v-for="i in 4" :key="i" class="bg-surface rounded-xl p-4 border border-line shadow-sm animate-pulse flex justify-between items-center">
            <div class="flex-1 pr-3">
              <div class="w-1/2 h-5 bg-surface-muted rounded mb-2"></div>
              <div class="w-1/3 h-3 bg-surface-muted rounded"></div>
            </div>
            <div class="w-24 h-10 bg-surface-muted rounded-lg"></div>
          </div>
        </div>

        <div v-else-if="parts.length === 0" class="text-center py-20 text-xs text-muted">{{ labels.noProducts }}</div>

        <template v-else>
          <div v-for="part in parts" :key="part.id" class="bg-surface rounded-xl p-4 border border-line shadow-sm">
          <div class="flex justify-between items-center">
            <div class="flex-1 min-w-0 pr-3">
              <h3 class="font-bold text-sm text-primary truncate">{{ part.name }}</h3>
              <p class="text-xs font-mono text-muted">{{ part.oem }}</p>
              <p class="text-xs text-muted mt-1">{{ labels.systemStock }}: <span class="font-bold">{{ part.stock }}</span></p>
            </div>
            <div class="w-24 shrink-0 flex flex-col items-center gap-1">
              <input
                :value="realStocks[part.id] ?? ''"
                @input="realStocks[part.id] = $event.target.value === '' ? null : Number($event.target.value)"
                type="number"
                min="0"
                @keyup.enter="submitSingleAudit(part)"
                :placeholder="labels.realPlaceholder"
                class="w-full bg-surface-raised border border-line rounded-lg px-2 py-1.5 text-sm text-center font-bold outline-none"
              />
              <p v-if="realStocks[part.id] != null && realStocks[part.id] !== part.stock" class="text-[10px] font-bold" :class="realStocks[part.id] > part.stock ? 'text-success' : 'text-danger'">
                {{ realStocks[part.id] > part.stock ? '+' : '' }}{{ realStocks[part.id] - part.stock }}
              </p>
              <button
                v-if="realStocks[part.id] != null && realStocks[part.id] !== part.stock"
                @click="submitSingleAudit(part)"
                :disabled="isSubmittingAudit[part.id]"
                class="w-full py-1.5 bg-success text-white rounded-lg text-xs font-bold shadow-sm active:scale-95 transition-transform disabled:opacity-50"
              >
                {{ isSubmittingAudit[part.id] ? '...' : labels.save }}
              </button>
            </div>
          </div>
          </div>
        </template>

        <div ref="partsSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
        <ListEndHint :has-data="parts.length > 0" />
      </div>

    </div>

    <!-- 扫码组件 -->
    <MobileScannerModal :visible="showScanner" mode="single" @close="showScanner = false" @scan-success="handleScanSuccess" />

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
                  <button @click.stop="adjustStock(1)" :disabled="isAdjusting" class="w-7 h-7 bg-success/10 text-success rounded-md flex items-center justify-center active:scale-90 disabled:opacity-50"><Plus :size="14" /></button>
                  <button @click.stop="adjustStock(-1)" :disabled="isAdjusting" class="w-7 h-7 bg-danger/10 text-danger rounded-md flex items-center justify-center active:scale-90 disabled:opacity-50"><Minus :size="14" /></button>
                </div>
              </div>
            </div>
            <div class="rounded-xl border border-line bg-surface p-4">
              <div class="flex items-center justify-between">
                <p class="text-[10px] font-bold uppercase text-muted">{{ labels.salePrice }}</p>
                <button v-if="canManagePrice" @click="openPriceEditor" data-testid="btn-edit-price" class="rounded-full p-1 text-accent active:scale-90">
                  <Edit3 :size="15" />
                </button>
              </div>
              <p class="mt-1 font-mono text-2xl font-black text-success">{{ formatMoney(selectedPart.price) }}</p>
            </div>
          </div>
          <div class="bg-surface rounded-xl border border-line overflow-hidden">
            <h3 class="text-[11px] font-bold text-muted uppercase p-3 bg-surface-raised border-b border-line">{{ labels.specialPrices }}</h3>
            <div class="divide-y divide-line">
              <div class="p-3 flex justify-between text-xs"><span class="font-bold text-primary">{{ labels.taller }}</span><span class="font-mono font-bold text-info">{{ formatMoney(selectedPart.taller_price) }}</span></div>
              <div class="p-3 flex justify-between text-xs"><span class="font-bold text-primary">{{ labels.mayor }}</span><span class="font-mono font-bold text-success">{{ formatMoney(selectedPart.mayorista_price) }}</span></div>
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
          <div class="mt-5 flex gap-2">
            <button @click="closePriceEditor" class="flex-1 rounded-xl bg-surface-muted py-3 text-sm font-bold text-secondary active:scale-95">{{ labels.cancel }}</button>
            <button @click="savePrice" :disabled="isSavingPrice" class="flex-1 rounded-xl bg-accent py-3 text-sm font-bold text-white active:scale-95 disabled:opacity-50">{{ isSavingPrice ? '...' : labels.save }}</button>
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
import { useI18n, localizeReactive, localize } from "../composables/useI18n";
const { t } = useI18n();
import { ref, computed, onMounted, onUnmounted, watch } from 'vue';
import { Search, Package, Plus, Minus, ArrowLeft, Edit3, ScanLine, X, XCircle, Boxes, AlertTriangle } from 'lucide-vue-next';
import { apiFetch, apiUrl, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import MobileScannerModal from "./MobileScannerModal.vue";
import ListEndHint from "../components/ui/ListEndHint.vue";

const labels = localizeReactive({
  inventory: "Inventario", inventoryValue: "Valor del Inventario", alerts: "alertas",
  tabProducts: "Productos", tabAudit: "Auditoría",
  searchPlaceholder: "Buscar OEM, nombre o código...", productsCount: "productos",
  lowStockFilter: "Bajo Stock", lowStockBadge: "Bajo Stock", noProducts: "No hay productos registrados.",
  auditMode: "Modo Auditoría", auditHint: "Ingresa la cantidad real para calcular las diferencias.",
  systemStock: "Sistema", realPlaceholder: "Real", finishAudit: "Finalizar Auditoría",
  detailTitle: "Detalles del producto", salePrice: "Precio Venta", specialPrices: "Precios Especiales", updatePrice: "Actualizar precio de venta",
  newProduct: "Nuevo Producto", editProduct: "Editar Producto", cancel: "Cancelar", save: "Guardar",
  photoUpload: "Tomar Foto / Subir", oem: "OEM", name: "Nombre", brand: "Marca", stock: "Stock",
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
  pullToRefresh: "Desliza para actualizar", releaseToRefresh: "Suelta para actualizar"
})

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canAdjustStock = hasPermission("parts:manage") || hasPermission("parts:stock_adjust");
const canManagePrice = hasPermission("parts:manage");

// ====== 分页与 UI 状态 ======
const activeTab = ref("list");
const parts = ref([]);
const partPage = ref(1);
const partHasMore = ref(true);
const partIsLoading = ref(true);
const partIsLoadingMore = ref(false);
const partTotal = ref(0);
const partStats = ref({ total_skus: 0, total_value: 0, low_stock_count: 0 });
const searchQuery = ref("");
const showLowStock = ref(false);
const realStocks = ref({});
const isSubmittingAudit = ref({});
const isAdjusting = ref(false); // 防止库存连点

const selectedPart = ref(null);
const showScanner = ref(false);
const showImageZoom = ref(false);


const inventoryStats = computed(() => ({
  value: partStats.value.total_value || 0,
  total: partStats.value.total_skus || 0,
  lowStock: partStats.value.low_stock_count || 0,
}));

const getStockClass = (stock) => Number(stock) <= 0 ? "text-danger" : Number(stock) < 10 ? "text-warning" : "text-success";

// ====== 下拉刷新逻辑 ======
const startY = ref(0);
const pullDistance = ref(0);
const isRefreshing = ref(false);
const isSwipingDown = ref(false);

const onTouchStart = (e) => {
  if (window.scrollY > 0 || isRefreshing.value) return;
  startY.value = e.touches[0].clientY;
  isSwipingDown.value = true;
};

const onTouchMove = (e) => {
  if (!isSwipingDown.value) return;
  const currentY = e.touches[0].clientY;
  const diff = currentY - startY.value;
  if (diff > 0 && window.scrollY <= 0) {
    // 增加阻力系数，让下拉越来越难
    pullDistance.value = Math.pow(diff, 0.85); 
    if (pullDistance.value > 100) pullDistance.value = 100 + (pullDistance.value - 100) * 0.2;
  }
};

const onTouchEnd = () => {
  if (!isSwipingDown.value) return;
  isSwipingDown.value = false;
  if (pullDistance.value > 90) {
    triggerRefresh();
  } else {
    pullDistance.value = 0;
  }
};

const triggerRefresh = async () => {
  isRefreshing.value = true;
  pullDistance.value = 50; // 停留在刷新状态
  await fetchParts(true);
  isRefreshing.value = false;
  pullDistance.value = 0;
};

// ====== 分页加载 ======
const fetchParts = async (reset = false) => {
  if (reset) {
    partPage.value = 1;
    partHasMore.value = true;
    parts.value = [];
    partIsLoading.value = true;
  } else {
    if (!partHasMore.value || partIsLoadingMore.value) return;
    partIsLoadingMore.value = true;
  }
  try {
    const params = new URLSearchParams({ page: String(partPage.value), page_size: "20" });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    if (activeTab.value === "list" && showLowStock.value) params.set("low_stock", "true");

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

let searchTimeout = null;
const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchParts(true), 500);
};

watch(showLowStock, () => { if (activeTab.value === "list") fetchParts(true); });

watch(activeTab, () => {
  realStocks.value = {};
  fetchParts(true);
});

// ====== 盘点 ======
const submitSingleAudit = async (part) => {
  if (isSubmittingAudit.value[part.id]) return;
  const val = Number(realStocks.value[part.id]);
  if (isNaN(val) || val < 0) return showToast("El stock no puede ser negativo", "error");
  if (val === Number(part.stock)) {
    delete realStocks.value[part.id];
    return;
  }
  isSubmittingAudit.value[part.id] = true;
  try {
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      body: JSON.stringify({ items: [{ part_id: part.id, actual_stock: val, reason: "Mobile Audit" }] }),
    });
    if (res.ok) {
      showToast("Guardado", "success");
      part.stock = val;
      delete realStocks.value[part.id];
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isSubmittingAudit.value[part.id] = false;
  }
};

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
  cost_price: String(part.cost_price ?? 0),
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
    return showToast("El precio no puede ser negativo", "error");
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
      showToast(`Stock: ${newStock}`);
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
