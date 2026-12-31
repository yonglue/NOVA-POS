<template>
  <div class="min-h-full bg-surface-raised relative">
    <!-- 内容包裹层 -->
    <div class="relative z-10 bg-surface-raised flex flex-col min-h-full">
      <!-- 顶部固定区：仅标题栏固定；库存看板随内容滚动，状态筛选 + 搜索吸顶 -->
      <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
        <MobilePageHeader :title="selectionMode ? $tv('Seleccionar') : labels.inventory" :subtitle="storeContextLabel" :icon="selectionMode ? ListChecks : Package">
          <template #right>
            <template v-if="selectionMode">
              <MobileIconButton
                :aria-label="allLoadedSelected ? $tv('Deseleccionar todo') : $tv('Seleccionar todo')"
                :title="allLoadedSelected ? $tv('Deseleccionar todo') : $tv('Seleccionar todo')"
                :disabled="batchDeleting || parts.length === 0"
                data-testid="btn-mobile-select-all"
                @click="toggleSelectAll"
              >
                <ListChecks :size="18" />
              </MobileIconButton>
              <MobileIconButton
                tone="solid"
                :aria-label="$tv('Cancelar')"
                :title="$tv('Cancelar')"
                :disabled="batchDeleting"
                data-testid="btn-mobile-select-cancel"
                @click="exitSelectionMode"
              >
                <X :size="18" />
              </MobileIconButton>
            </template>
            <MobileIconButton
              v-else-if="canManageProducts"
              tone="solid"
              :aria-label="$tv('Nuevo producto')"
              data-testid="btn-mobile-new-product"
              @click="openCreateProduct"
            >
              <Plus :size="18" />
            </MobileIconButton>
          </template>
        </MobilePageHeader>
        <div
          v-if="selectionMode"
          class="flex items-center justify-between gap-2"
          data-testid="inventory-selection-bar"
        >
          <span class="min-w-0 truncate text-xs font-bold text-secondary">
            {{ $tv("Seleccionados") }}: <span class="font-mono font-black text-primary" data-testid="inventory-selected-count">{{ selectedIds.length }}</span>
          </span>
          <MobileButton
            variant="danger"
            size="sm"
            :disabled="selectedIds.length === 0 || batchDeleting"
            data-testid="btn-mobile-batch-delete"
            @click="openBatchDeleteConfirm"
          >
            <Loader2 v-if="batchDeleting" :size="14" class="animate-spin" />
            <Trash2 v-else :size="14" />
            {{ batchDeleting ? $tv("Procesando...") : `${$tv("Eliminar")} (${selectedIds.length})` }}
          </MobileButton>
        </div>
        <MobileLoadingIndicator :active="partIsRefreshing" :label="$tv('Cargando')" />
      </header>
      </Teleport>

      <div v-if="!selectionMode" class="px-3 pt-2.5">
        <MobileSummaryBanner v-if="hasPermission('data:cost_view')" tone="success" :show-meta="inventoryStats.costValue != null">
          <div class="min-w-0">
            <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.inventoryValue }}</p>
            <p class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(inventoryStats.value)">{{ formatMoney(inventoryStats.value) }}</p>
          </div>
          <template #meta>
            <div class="min-w-0 text-right">
              <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.cost }}</p>
              <p class="mt-1.5 font-mono text-base font-black leading-none tabular-nums text-white/95" :title="formatMoney(inventoryStats.costValue)">{{ formatMoney(inventoryStats.costValue) }}</p>
            </div>
          </template>
        </MobileSummaryBanner>
      </div>

      <div v-if="!selectionMode" class="sticky top-0 z-10 flex flex-col gap-2 border-b border-line/60 bg-surface-raised px-3 pb-2 pt-2 shadow-xs">
        <!-- 状态筛选：与订单/客户页共用 MobileSegment，避免窄屏胶囊截断 -->
        <MobileSegment
          stacked
          :model-value="stockFilter"
          :options="stockSegmentOptions"
          @update:model-value="setStockFilter"
        />

        <!-- 搜索（只读查看）：扫码入口合并到搜索框右侧 -->
        <MobileSearchInput
          v-model="searchQuery"
          :placeholder="labels.searchPlaceholder"
          :clear-label="$tv('Limpiar')"
          @input="handleSearchInput"
          @clear="clearSearch"
        >
          <template #trailing>
            <button
              type="button"
              class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-accent/10 text-accent transition-colors active:scale-90 active:bg-accent/20"
              :aria-label="$tv('Escanear producto')"
              :title="$tv('Escanear producto')"
              data-testid="btn-mobile-inventory-scan"
              @click="openInventoryScanner"
            >
              <ScanBarcode :size="19" />
            </button>
          </template>
        </MobileSearchInput>
      </div>

      <div v-if="!selectionMode" class="px-3 pt-2">
        <!-- 高频入口一行四个：流水 / 盘点 / 调价 / 更多；其余按业务分组收进底部弹层 -->
        <div v-if="quickActionCount > 0" class="grid gap-2" :class="quickActionGridClass">
          <MobileButton
            v-if="canViewInventoryHistory"
            variant="secondary"
            size="sm"
            block
            stacked
            data-testid="btn-mobile-inventory-history"
            @click="inventoryHistoryOpen = true"
          >
            <History :size="17" />
            <span class="line-clamp-2">{{ labels.inventoryHistory }}</span>
          </MobileButton>
          <MobileButton
            v-if="canViewInventoryAudits"
            variant="secondary"
            size="sm"
            block
            stacked
            data-testid="btn-mobile-inventory-audits"
            @click="inventoryAuditsOpen = true"
          >
            <ClipboardList :size="17" />
            <span class="line-clamp-2">{{ labels.inventoryAudits }}</span>
          </MobileButton>
          <MobileButton
            v-if="canAccessPriceAdjust"
            variant="secondary"
            size="sm"
            block
            stacked
            data-testid="btn-mobile-inventory-price-adjust"
            @click="priceAdjustOpen = true"
          >
            <TrendingUp :size="17" />
            <span class="line-clamp-2">{{ labels.priceAdjust }}</span>
          </MobileButton>
          <MobileButton
            v-if="canOpenMore"
            variant="secondary"
            size="sm"
            block
            stacked
            data-testid="btn-mobile-inventory-more"
            :aria-label="labels.more"
            @click="moreSheetOpen = true"
          >
            <MoreHorizontal :size="17" />
            <span class="line-clamp-2">{{ labels.more }}</span>
          </MobileButton>
        </div>
      </div>

      <div v-if="selectionMode" class="px-3 pt-4" data-testid="inventory-selection-hint">
        <div class="flex items-start gap-2 rounded-xl border border-accent/25 bg-accent/5 px-3 py-2 text-[11px] font-semibold leading-snug text-secondary">
          <Info :size="14" class="mt-0.5 shrink-0 text-accent" />
          <span>{{ $tv("Toca los productos para seleccionarlos. Los productos con stock se omitirán.") }}</span>
        </div>
      </div>

      <!-- ========== 1. 商品列表 Tab ========== -->
      <div
        class="px-3 mt-2.5 space-y-2 transition-opacity duration-150"
        :class="[partIsRefreshing ? 'opacity-60' : 'opacity-100', selectionMode ? 'pb-4' : '']"
        :aria-busy="partIsRefreshing"
      >
        <!-- 仅首次加载显示骨架屏；筛选/搜索/刷新保留旧列表，避免整屏闪烁 -->
        <div v-if="partIsLoading && parts.length === 0" class="space-y-2">
          <div v-for="i in 5" :key="i" class="animate-pulse rounded-xl border border-line bg-surface p-2.5 shadow-sm">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div class="h-3 w-16 rounded bg-surface-muted"></div>
                <div class="mt-2 h-4 w-4/5 rounded bg-surface-muted"></div>
                <div class="mt-2 h-3 w-1/3 rounded bg-surface-muted"></div>
              </div>
              <div class="h-9 w-16 shrink-0 rounded-lg bg-surface-muted"></div>
            </div>
          </div>
        </div>

        <div v-else-if="partError && parts.length === 0" class="rounded-xl border border-line bg-surface px-4 py-10 text-center">
          <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
          <MobileButton variant="secondary" size="sm" class="mt-3" @click="fetchParts(true)">
            {{ $tv("Reintentar") }}
          </MobileButton>
        </div>

        <MobileEmpty
          v-else-if="parts.length === 0"
          data-testid="inventory-empty"
          :text="scanNotice || (hasActiveProductFilters ? $tv('No hay productos en este filtro.') : labels.noProducts)"
        />

        <template v-else>
          <MobileProductCard
            v-for="part in parts"
            :key="part.id"
            :part="part"
            :labels="labels"
            :selection-mode="selectionMode"
            :selected="selectionMode && isPartSelected(part)"
            @select="handlePartCardClick"
          />
        </template>

        <!-- 加载更多 loading -->
        <div v-if="partIsLoadingMore" class="py-4 text-center">
          <div class="inline-block w-6 h-6 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        </div>

        <div v-if="parts.length > 0" ref="partsSentinel" data-testid="list-end-sentinel" class="h-10 w-full"></div>
        <MobileButton
          v-if="partError && parts.length > 0"
          variant="secondary"
          size="sm"
          block
          class="mb-2"
          :disabled="partIsLoadingMore || partIsRefreshing"
          data-testid="parts-load-retry"
          @click="retryParts"
        >
          {{ $tv("Reintentar") }}
        </MobileButton>
        <ListEndHint v-if="parts.length > 0" :has-data="true" :has-more="partHasMore" :loading="partIsLoadingMore" />
      </div>
    </div>

    <MobileProductDetailSheet
      v-if="openedSheets.productDetail"
      :open="!!selectedPart"
      :part="selectedPart"
      :labels="labels"
      :first-image="firstImage"
      :show-image-zoom="showImageZoom"
      :total-value="selectedPartTotalValue"
      :can-view-cost-price="canViewCostPrice"
      :can-view-profit="canViewProfit"
      :profit="selectedPartProfit"
      :profit-section-title="profitSectionTitle"
      :margin-pct="selectedPartMarginPct"
      :price-margin="priceMargin"
      :can-print-labels="canPrintLabels"
      :can-manage-products="canManageProducts"
      :delete-busy="deleteBusy"
      @close="closeDetail"
      @open-label="openSingleLabel"
      @zoom-image="showImageZoom = true"
      @close-zoom="showImageZoom = false"
      @open-initial-stock="openInitialStockCorrection"
      @open-ops="openInventoryOps"
      @edit="openProductEdit"
      @delete="askDeleteProduct"
      :can-stock-adjust="canStockAdjust"
      :warehouse-stock="warehouseStock"
      :warehouse-stock-loading="warehouseStockLoading"
    />

    <MobileInventoryOps
      v-if="openedSheets.inventoryOps"
      :open="inventoryOpsOpen"
      :mode="inventoryOpsMode"
      :initial-part="inventoryOpsPart"
      @close="closeInventoryOps"
      @completed="handleInventoryOpsCompleted"
    />

    <MobileInventoryHistorySheet
      v-if="openedSheets.inventoryHistory"
      :open="inventoryHistoryOpen"
      @close="inventoryHistoryOpen = false"
    />

    <MobileInventoryAuditRecordsSheet
      v-if="openedSheets.inventoryAudits"
      :open="inventoryAuditsOpen"
      @close="inventoryAuditsOpen = false"
    />

    <MobileProductEditSheet
      v-if="openedSheets.editProduct"
      :open="editProductOpen"
      :part="selectedPart"
      @close="editProductOpen = false"
      @saved="handleProductSaved"
      @created="handleProductCreated"
    />

    <MobileExportSheet
      v-if="openedSheets.export"
      :open="exportSheetOpen"
      :default-lang="exportLang"
      :default-scope="exportDefaultScope"
      show-scope
      :scope-options="exportScopeOptions"
      @cancel="exportSheetOpen = false"
      @confirm="handleExportConfirm"
    />

    <MobileCategoriesSheet
      v-if="openedSheets.categories"
      :open="categoriesSheetOpen"
      @close="categoriesSheetOpen = false"
    />

    <MobileUnitsSheet
      v-if="openedSheets.units"
      :open="unitsSheetOpen"
      @close="unitsSheetOpen = false"
    />

    <MobilePriceAdjustSheet
      v-if="openedSheets.priceAdjust"
      :open="priceAdjustOpen"
      @close="priceAdjustOpen = false"
      @applied="refresh"
    />

    <MobileArchivedProductsSheet
      v-if="openedSheets.archived"
      :open="archivedOpen"
      @close="archivedOpen = false"
      @restored="refresh"
    />

    <MobileBulkCreateSheet
      v-if="openedSheets.bulkCreate"
      :open="bulkCreateOpen"
      :existing-parts="parts"
      @close="bulkCreateOpen = false"
      @created="refresh"
    />

    <MobileLabelsSheet
      v-if="openedSheets.labels"
      :open="labelsSheetOpen"
      :initial-part="labelsInitialPart"
      @close="closeLabelsSheet"
    />

    <MobileInventoryMoreSheet
      v-if="openedSheets.more"
      :open="moreSheetOpen"
      :groups="moreGroups"
      @close="moreSheetOpen = false"
      @select="handleMoreSelect"
    />

    <MobileStockAlertsSheet :open="stockAlertsOpen" @close="stockAlertsOpen = false" />

    <MobileTransfersSheet :open="transfersOpen" @close="transfersOpen = false" @changed="refresh" />

    <MobileConfirmDialog
      :visible="!!deleteTarget"
      :title="labels.deleteProductTitle"
      :message="deleteMessage"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Eliminar')"
      danger
      @cancel="deleteTarget = null"
      @confirm="confirmDeleteProduct"
    />

    <MobileConfirmDialog
      :visible="batchDeleteConfirmOpen"
      :title="$tv('Eliminar productos seleccionados')"
      :message="batchDeleteMessage"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Eliminar')"
      danger
      @cancel="batchDeleteConfirmOpen = false"
      @confirm="confirmBatchDelete"
    />

    <MobileInitialStockCorrectionSheet
      v-if="openedSheets.initialStock"
      :open="initialStockOpen"
      :part="selectedPart"
      @close="initialStockOpen = false"
      @saved="handleInitialStockSaved"
    />

    <MobileBarcodeScanner
      v-if="openedSheets.scanner"
      :open="scannerOpen"
      @close="scannerOpen = false"
      @detected="handleInventoryScan"
    />
  </div>
</template>

<script setup>
import { formatMoney } from "../utils/money";
import { localizeReactive, localize, localizeTemplate, useI18n } from "../composables/useI18n";
import { ref, reactive, computed, nextTick, onMounted, onUnmounted, onActivated, onDeactivated, watch } from "vue";
import { keepPreviousData, useInfiniteQuery, useQueryClient } from "@tanstack/vue-query";
import { Package, PackagePlus, Plus, Printer, Download, ScanBarcode, ClipboardList, History, Ruler, Tags, TrendingUp, Archive, MoreHorizontal, Trash2, ListChecks, Loader2, X, AlertTriangle, Truck } from "lucide-vue-next";
import { putParts } from "../offline/db";
import { fetchMobileCached } from "./offline";
import { mergeRefreshedFirstPage } from "./refreshInfinite";
import { cleanScannedCode, findExactCodeMatch } from "./inventoryOps";
import { searchByBarcode } from "./scanLookup";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { useExports } from "../composables/useExports";
import {
  buildPartsExportParams,
  defaultPartsExportScope,
  partsExportScopeKeys,
} from "../utils/partsExport";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import { resetMobileScrollTop } from "./ui/mobileScroll";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobileProductCard from "./MobileProductCard.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";
const MobileProductDetailSheet = defineMobileAsyncSheet(() => import("./MobileProductDetailSheet.vue"));
const MobileInventoryOps = defineMobileAsyncSheet(() => import("./MobileInventoryOps.vue"));
const MobileInventoryHistorySheet = defineMobileAsyncSheet(() => import("./MobileInventoryHistorySheet.vue"));
const MobileInventoryAuditRecordsSheet = defineMobileAsyncSheet(() => import("./MobileInventoryAuditRecordsSheet.vue"));
const MobileProductEditSheet = defineMobileAsyncSheet(() => import("./MobileProductEditSheet.vue"));
const MobileExportSheet = defineMobileAsyncSheet(() => import("./ui/MobileExportSheet.vue"));
const MobileUnitsSheet = defineMobileAsyncSheet(() => import("./MobileUnitsSheet.vue"));
const MobileCategoriesSheet = defineMobileAsyncSheet(() => import("./MobileCategoriesSheet.vue"));
const MobilePriceAdjustSheet = defineMobileAsyncSheet(() => import("./MobilePriceAdjustSheet.vue"));
const MobileArchivedProductsSheet = defineMobileAsyncSheet(() => import("./MobileArchivedProductsSheet.vue"));
const MobileBulkCreateSheet = defineMobileAsyncSheet(() => import("./MobileBulkCreateSheet.vue"));
const MobileLabelsSheet = defineMobileAsyncSheet(() => import("./MobileLabelsSheet.vue"));
const MobileInventoryMoreSheet = defineMobileAsyncSheet(() => import("./MobileInventoryMoreSheet.vue"));
const MobileStockAlertsSheet = defineMobileAsyncSheet(() => import("./MobileStockAlertsSheet.vue"));
const MobileTransfersSheet = defineMobileAsyncSheet(() => import("./MobileTransfersSheet.vue"));
const MobileBarcodeScanner = defineMobileAsyncSheet(() => import("./MobileBarcodeScanner.vue"));
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
const MobileInitialStockCorrectionSheet = defineMobileAsyncSheet(() => import("./MobileInitialStockCorrectionSheet.vue"));
import { notifyInventoryChanged, useInventoryChanged } from "../composables/useInventorySync";
import { apiFetch } from "../utils/api";
import { useStoreContext } from "../composables/useStoreContext";
import { whenMobileBackSettled } from "./ui/overlay";
import { useMobileProductSelection } from "./useMobileProductSelection";
import { useMobileProductDetail } from "./useMobileProductDetail";

const labels = localizeReactive({
  inventory: "Inventario", inventoryHistory: "Movimientos", inventoryAudits: "Conteos", categories: "Categorías", units: "Unidades", priceAdjust: "Ajustes de Precios", bulkCreate: "Crear en lote", labelsButton: "Etiquetas", inventoryValue: "Valor del Inventario", inventoryValueHint: "capital en stock",
  more: "Más", exportProducts: "Exportar Productos", archived: "Archivados",
  deleteProductTitle: "Eliminar producto",
  selectProducts: "Seleccionar productos", moreSelectDesc: "Elige varios productos para eliminar en lote",
  correctInitialStock: "Corregir carga inicial",
  profitSection: "Costo y ganancia",
  cost: "Costo",
  profit: "Ganancia",
  margin: "Margen",
  marginMarkup: "Margen s/ costo",
  moreGroupProducts: "Configuración de productos", moreGroupBatch: "Lote e impresión", moreGroupData: "Datos y archivo",
  moreGroupMulti: "Multi-almacén", stockAlerts: "Alertas de stock", transfers: "Traslados",
  moreStockAlertsDesc: "Ver productos bajos o agotados por almacén", moreTransfersDesc: "Solicitar, aprobar, despachar y recibir traslados",
  moreCategoriesDesc: "Organizar productos por categoría", moreUnitsDesc: "Gestionar unidades de venta y empaque", morePriceDesc: "Ajuste individual o masivo de precios",
  moreBulkDesc: "Crear varios productos desde archivo o lista", moreLabelsDesc: "Imprimir etiquetas en 80 mm o A4",
  moreExportDesc: "Descargar el inventario en Excel, CSV o PDF", moreArchivedDesc: "Ver y restaurar productos archivados",
  totalSkus: "SKUs totales", skus: "SKUs", inStock: "En stock", alerts: "alertas", outOfStock: "Agotados", needRestock: "requieren reposición",
  tabAll: "Todos",
  searchPlaceholder: "Buscar código, nombre o referencia...",
  lowStockFilter: "Bajo Stock", lowStockBadge: "Bajo Stock", noProducts: "No hay productos registrados.",
  detailTitle: "Detalles del producto", salePrice: "Precio Venta", specialPrices: "Precios Especiales", updatePrice: "Actualizar precio de venta",
  totalValue: "Valor total", totalValueHint: "Stock × precio venta",
  byWarehouse: "Por almacén", warehouseAvailable: "Disponible", warehouseInStock: "En existencia", warehouseNone: "Sin stock por almacén",
  newProduct: "Nuevo producto", editProduct: "Editar Producto", cancel: "Cancelar", save: "Guardar",
  exportAllProducts: "Todos los productos", exportLowStock: "Solo bajo stock",
  photoUpload: "Tomar Foto / Subir", code: "Código", name: "Nombre", brand: "Marca", stock: "Stock",
  marginLabel: "Margen s/ costo", belowCost: "Precio por debajo del costo",
  binLocation: "Ubicación", priceLabel: "Precio Venta", costLabel: "Costo", mayor2Label: "Precio Mayor 2", mayorLabel: "Precio Mayor 1",
  regular: "Normal", mayor2: "Precio Mayor 2", mayor: "Precio Mayor 1", mayor3: "Precio Mayor 3", general: "GENERAL",
  images: "Imágenes", productImage: "Imagen del producto", newImage: "Nueva", addImage: "Añadir",
  removeImage: "Eliminar imagen", removeNewImage: "Quitar imagen",
  maxImages: "Máx. {n} · se optimizan a 1600px",
  initialStockHint: "Carga inicial: se registra como entrada (IN).",
  adjustStockHint: "Los ajustes se registran en Movimiento de inventario.",
  crossReferences: "Referencias cruzadas",
  crossReferencesPlaceholder: "Ej: 12345, 67890 (separadas por coma)",
  crossReferencesHint: "Códigos equivalentes: número alterno, código de proveedor, código anterior.",
});

const props = defineProps({
  initialStockFilter: { type: String, default: null },
});

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const { currentLang } = useI18n();
const { exportPartsExcel, exportLowStock } = useExports();

// ====== 分页与 UI 状态 ======
const PAGE_SIZE = 20;
const parts = ref([]);
const isViewActive = ref(true);
const searchQuery = ref("");
const debouncedSearchQuery = ref("");
const scanNotice = ref("");
const isScanMode = ref(false);
const scanLoading = ref(false);
let scanRequestId = 0;

const VALID_STOCK_FILTERS = new Set(["all", "in", "low", "out"]);
const stockFilter = ref(
  props.initialStockFilter && VALID_STOCK_FILTERS.has(props.initialStockFilter)
    ? props.initialStockFilter
    : "all",
);

const queryClient = useQueryClient();
const partsQueryKey = computed(() => [
  "mobile",
  "products",
  debouncedSearchQuery.value.trim(),
  stockFilter.value,
]);

const fetchPartsPage = async (pageParam) => {
  const params = new URLSearchParams({ page: String(pageParam), page_size: String(PAGE_SIZE) });
  const q = debouncedSearchQuery.value.trim();
  if (q) params.set("q", q);
  if (stockFilter.value === "in") params.set("in_stock", "true");
  if (stockFilter.value === "low") params.set("low_stock", "true");
  if (stockFilter.value === "out") params.set("out_of_stock", "true");

  const res = await fetchMobileCached(`/api/products/paginated?${params.toString()}`);
  if (!res.ok) throw new Error("products_load_failed");
  const data = res.data || {};
  const items = Array.isArray(data.items) ? data.items : [];
  if (typeof requestIdleCallback === "function") {
    requestIdleCallback(() => putParts(items).catch(() => {}), { timeout: 2000 });
  } else {
    setTimeout(() => putParts(items).catch(() => {}), 1200);
  }
  return {
    items,
    total: Number(data.total || 0),
    stats: data.stats || null,
  };
};

const partsQuery = useInfiniteQuery({
  queryKey: partsQueryKey,
  initialPageParam: 1,
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: ({ pageParam }) => fetchPartsPage(pageParam),
  getNextPageParam: (lastPage, allPages) => {
    const seen = new Set();
    for (const page of allPages) {
      for (const item of page.items) seen.add(item.id);
    }
    return seen.size < lastPage.total ? allPages.length + 1 : undefined;
  },
});

const partStats = computed(() => {
  const pages = partsQuery.data.value?.pages || [];
  const latest = pages.length ? (pages[0].stats || pages[pages.length - 1].stats) : null;
  return latest || { total_skus: 0, total_value: 0, in_stock_count: 0, low_stock_count: 0, out_of_stock_count: 0 };
});

const flattenPartsPages = (data) => {
  if (!data) return [];
  const seen = new Set();
  const list = [];
  for (const page of data.pages || []) {
    for (const item of page.items || []) {
      if (seen.has(item.id)) continue;
      seen.add(item.id);
      list.push(item);
    }
  }
  return list;
};

const restorePartsFromQuery = () => {
  const cached = queryClient.getQueryData(partsQueryKey.value);
  if (cached?.pages?.length) {
    parts.value = flattenPartsPages(cached);
    return;
  }
  partsQuery.refetch();
};

watch(
  () => partsQuery.data.value,
  (data) => {
    if (isScanMode.value || !data) return;
    parts.value = flattenPartsPages(data);
  },
  { immediate: true },
);

const partIsLoading = computed(() => (isScanMode.value ? scanLoading.value && parts.value.length === 0 : partsQuery.isPending.value));
const partIsLoadingMore = computed(() => !isScanMode.value && partsQuery.isFetchingNextPage.value);
const partIsRefreshing = computed(() =>
  isScanMode.value
    ? scanLoading.value && parts.value.length > 0
    : partsQuery.isFetching.value && !partsQuery.isPending.value && !partsQuery.isFetchingNextPage.value,
);
const partError = computed(() => !isScanMode.value && partsQuery.isError.value);
const partHasMore = computed(() => !isScanMode.value && Boolean(partsQuery.hasNextPage.value));

watch(
  () => partsQuery.error.value,
  (err) => {
    if (!err || isScanMode.value) return;
    if (parts.value.length > 0) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  },
);

const fetchParts = async (reset = false) => {
  if (reset) {
    isScanMode.value = false;
    scanNotice.value = "";
    await partsQuery.refetch();
  } else if (partHasMore.value && !partIsLoadingMore.value && !partIsLoading.value && !partIsRefreshing.value) {
    await partsQuery.fetchNextPage();
  }
};

const retryParts = () => fetchParts(!partsQuery.isFetchNextPageError?.value);

const exportSheetOpen = ref(false);
const { allStoresMode, contextLabel: storeContextLabel, refreshStoreContext } = useStoreContext();
const canStockAdjust = computed(() => hasPermission("parts:stock_adjust") && !allStoresMode.value);
const canViewProducts = computed(() => hasPermission("parts:view"));
const canManageProducts = computed(() => hasPermission("parts:manage") && !allStoresMode.value);
const canViewExportCost = computed(
  () => hasPermission("parts:view") && hasPermission("data:cost_view"),
);
const exportScopeOptions = computed(() => {
  const labelsByKey = { all: labels.exportAllProducts, low: labels.exportLowStock };
  return partsExportScopeKeys(canViewExportCost.value).map((key) => ({
    key,
    label: labelsByKey[key],
  }));
});
const exportDefaultScope = computed(() => defaultPartsExportScope(canViewExportCost.value));
const exportLang = computed(() => String(currentLang.value || "es").slice(0, 2));
const hasActiveProductFilters = computed(
  () => Boolean(searchQuery.value.trim()) || stockFilter.value !== "all",
);

const {
  selectedPart,
  showImageZoom,
  deleteTarget,
  deleteBusy,
  initialStockOpen,
  selectedPartTotalValue,
  canViewCostPrice,
  canViewProfit,
  selectedPartProfit,
  profitSectionTitle,
  selectedPartMarginPct,
  priceMargin,
  firstImage,
  deleteMessage,
  openDetail,
  closeDetail,
  openInitialStockCorrection,
  handleInitialStockSaved,
  askDeleteProduct,
  confirmDeleteProduct,
} = useMobileProductDetail({
  parts,
  labels,
  canManageProducts,
  hasPermission,
  showToast,
  onRefreshAfterDelete: () => fetchParts(true),
});

const warehouseStock = ref([]);
const warehouseStockLoading = ref(false);
watch(
  () => selectedPart.value?.id,
  async (partId) => {
    if (!partId) { warehouseStock.value = []; return; }
    warehouseStockLoading.value = true;
    try {
      const res = await apiFetch(`/api/parts/${partId}/stock-by-warehouse`, { silent: true });
      if (res.ok) {
        const data = await res.json();
        warehouseStock.value = Array.isArray(data.items) ? data.items : [];
      } else {
        warehouseStock.value = [];
      }
    } catch {
      warehouseStock.value = [];
    } finally {
      warehouseStockLoading.value = false;
    }
  },
);

const inventoryOpsOpen = ref(false);
const inventoryHistoryOpen = ref(false);
const inventoryAuditsOpen = ref(false);
const unitsSheetOpen = ref(false);
const categoriesSheetOpen = ref(false);
const priceAdjustOpen = ref(false);
const bulkCreateOpen = ref(false);
const archivedOpen = ref(false);
const labelsSheetOpen = ref(false);
const labelsInitialPart = ref(null);
const moreSheetOpen = ref(false);
const stockAlertsOpen = ref(false);
const transfersOpen = ref(false);
const scannerOpen = ref(false);
const editProductOpen = ref(false);
const openedSheets = reactive({});
const lazySheetMap = [
  ["productDetail", selectedPart],
  ["export", exportSheetOpen],
  ["more", moreSheetOpen],
  ["inventoryOps", inventoryOpsOpen],
  ["inventoryHistory", inventoryHistoryOpen],
  ["inventoryAudits", inventoryAuditsOpen],
  ["units", unitsSheetOpen],
  ["categories", categoriesSheetOpen],
  ["priceAdjust", priceAdjustOpen],
  ["bulkCreate", bulkCreateOpen],
  ["archived", archivedOpen],
  ["labels", labelsSheetOpen],
  ["scanner", scannerOpen],
  ["editProduct", editProductOpen],
  ["initialStock", initialStockOpen],
];
for (const [key, stateRef] of lazySheetMap) {
  watch(stateRef, (isOpen) => {
    if (isOpen && !openedSheets[key]) openedSheets[key] = true;
  });
}
const canViewInventoryHistory = computed(() => hasPermission("transactions:history"));
const canViewInventoryAudits = computed(
  () => !allStoresMode.value && (hasPermission("transactions:history") || hasPermission("parts:stock_adjust")),
);
const canViewUnits = computed(() => hasPermission("parts:view"));
const canViewCategories = computed(() => hasPermission("parts:view"));
const canAccessPriceAdjust = computed(() => hasPermission("parts:view") && !allStoresMode.value);
const canBulkCreate = computed(() => hasPermission("parts:manage"));
const canPrintLabels = computed(() => hasPermission("parts:view"));
const canViewArchived = computed(() => hasPermission("parts:view"));

const moreGroups = computed(() => {
  const groups = [];
  const productSettings = [];
  if (!allStoresMode.value && canViewCategories.value) {
    productSettings.push({ key: "categories", label: labels.categories, description: labels.moreCategoriesDesc, icon: Tags });
  }
  if (!allStoresMode.value && canViewUnits.value) {
    productSettings.push({ key: "units", label: labels.units, description: labels.moreUnitsDesc, icon: Ruler });
  }
  if (productSettings.length > 0) {
    groups.push({ key: "products", title: labels.moreGroupProducts, items: productSettings });
  }

  const batchTools = [];
  if (!allStoresMode.value && canBulkCreate.value) {
    batchTools.push({ key: "bulkCreate", label: labels.bulkCreate, description: labels.moreBulkDesc, icon: PackagePlus });
  }
  if (!allStoresMode.value && canPrintLabels.value) {
    batchTools.push({ key: "labels", label: labels.labelsButton, description: labels.moreLabelsDesc, icon: Printer });
  }
  if (canManageProducts.value) {
    batchTools.push({ key: "select", label: labels.selectProducts, description: labels.moreSelectDesc, icon: ListChecks });
  }
  if (batchTools.length > 0) {
    groups.push({ key: "batch", title: labels.moreGroupBatch, items: batchTools });
  }

  const multiTools = [];
  if (canViewProducts.value) {
    multiTools.push({ key: "stockAlerts", label: labels.stockAlerts, description: labels.moreStockAlertsDesc, icon: AlertTriangle });
    multiTools.push({ key: "transfers", label: labels.transfers, description: labels.moreTransfersDesc, icon: Truck });
  }
  if (multiTools.length > 0) {
    groups.push({ key: "multi", title: labels.moreGroupMulti, items: multiTools });
  }

  const dataTools = [];
  if (canViewProducts.value) {
    dataTools.push({ key: "export", label: labels.exportProducts, description: labels.moreExportDesc, icon: Download });
  }
  if (!allStoresMode.value && canViewArchived.value) {
    dataTools.push({ key: "archived", label: labels.archived, description: labels.moreArchivedDesc, icon: Archive });
  }
  if (dataTools.length > 0) {
    groups.push({ key: "data", title: labels.moreGroupData, items: dataTools });
  }
  return groups;
});
const canOpenMore = computed(() => moreGroups.value.length > 0);
const quickActionCount = computed(
  () =>
    [
      canViewInventoryHistory.value,
      canViewInventoryAudits.value,
      canAccessPriceAdjust.value,
      canOpenMore.value,
    ].filter(Boolean).length,
);
const quickActionGridClass = computed(() => {
  if (quickActionCount.value >= 4) return "grid-cols-4";
  if (quickActionCount.value === 3) return "grid-cols-3";
  return quickActionCount.value === 2 ? "grid-cols-2" : "grid-cols-1";
});
const inventoryOpsMode = ref("lookup");
const inventoryOpsPart = ref(null);
const inventoryStats = computed(() => {
  const stats = partStats.value || {};
  const total = Number(stats.total_skus || 0);
  const outOfStock = Number(stats.out_of_stock_count || 0);
  return {
    value: stats.total_value || 0,
    costValue: stats.total_cost_value != null ? Number(stats.total_cost_value) : null,
    total,
    inStock: stats.in_stock_count != null
      ? Number(stats.in_stock_count || 0)
      : Math.max(total - outOfStock, 0),
    lowStock: stats.low_stock_count || 0,
    outOfStock,
  };
});

const stockSegmentOptions = computed(() => [
  { key: "all", label: labels.tabAll, count: inventoryStats.value.total, tone: "primary" },
  { key: "in", label: labels.inStock, count: inventoryStats.value.inStock, tone: "success" },
  { key: "low", label: labels.lowStockFilter, count: inventoryStats.value.lowStock, tone: "warning" },
  { key: "out", label: labels.outOfStock, count: inventoryStats.value.outOfStock, tone: "danger" },
]);

const handleExportConfirm = async ({ lang, format, scope }) => {
  exportSheetOpen.value = false;
  const params = buildPartsExportParams(scope, {
    lang,
    format,
    q: searchQuery.value,
  });
  try {
    const ok = scope === "low"
      ? await exportLowStock(params)
      : await exportPartsExcel(params);
    if (ok) showToast(localize("Lista descargada"), "success");
  } catch (error) {
    showToast(localize("Error de descarga"), "error");
  }
};

const refreshFirstPage = async () => {
  if (isScanMode.value || !partsQuery.data.value?.pages?.length) return;
  try {
    const firstPage = await fetchPartsPage(1);
    queryClient.setQueryData(partsQueryKey.value, (old) => mergeRefreshedFirstPage(old, firstPage));
  } catch (error) {
    if (parts.value.length > 0) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  }
};

const refresh = () => {
  if (isScanMode.value) return Promise.resolve();
  if (!partsQuery.data.value?.pages?.length) return fetchParts(true);
  return refreshFirstPage();
};
defineExpose({ refresh });

let searchTimeout = null;

const clearSearchTimeout = () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
};

const runScanLookup = async (code) => {
  const clean = cleanScannedCode(code);
  if (!clean) return null;
  const requestId = ++scanRequestId;
  isScanMode.value = true;
  scanLoading.value = true;
  scanNotice.value = "";
  try {
    const result = await searchByBarcode(clean, { timeoutMs: 8000 });
    if (requestId !== scanRequestId) return null;
    const items = Array.isArray(result.items) ? result.items : [];
    parts.value = items;
    if (items.length === 0) {
      scanNotice.value = result.error
        ? localize("No se pudo buscar el producto.")
        : result.offline
          ? localize("Sin conexión y el producto no está en caché.")
          : localizeTemplate("No se encontró el producto {code}.", { code: clean });
    }
    return { items, error: result.error || null, offline: Boolean(result.offline) };
  } catch (error) {
    if (requestId !== scanRequestId) return null;
    parts.value = [];
    scanNotice.value = localize("No se pudo buscar el producto.");
    return null;
  } finally {
    if (requestId === scanRequestId) scanLoading.value = false;
  }
};

const handleSearchInput = () => {
  clearSearchTimeout();
  scanNotice.value = "";
  const wasScanMode = isScanMode.value;
  isScanMode.value = false;
  if (wasScanMode) restorePartsFromQuery();
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    debouncedSearchQuery.value = searchQuery.value;
  }, 500);
};

const clearSearch = () => {
  clearSearchTimeout();
  scanNotice.value = "";
  const wasScanMode = isScanMode.value;
  isScanMode.value = false;
  debouncedSearchQuery.value = "";
  if (wasScanMode) restorePartsFromQuery();
};

const openInventoryScanner = () => {
  clearSearchTimeout();
  scannerOpen.value = true;
};

const handleInventoryScan = async (code) => {
  scannerOpen.value = false;
  const clean = cleanScannedCode(code);
  if (!clean) return;
  clearSearchTimeout();
  searchQuery.value = clean;
  scanNotice.value = "";
  if (stockFilter.value !== "all") {
    stockFilter.value = "all";
  }
  const lookup = await runScanLookup(clean);
  if (!lookup || lookup.error || lookup.items.length === 0) return;
  const exact = findExactCodeMatch(lookup.items, clean);
  if (exact) openDetail(exact);
};

const setStockFilter = (key) => {
  if (stockFilter.value === key) return;
  clearSearchTimeout();
  isScanMode.value = false;
  stockFilter.value = key;
};

watch(
  () => props.initialStockFilter,
  (nextFilter) => {
    if (nextFilter && VALID_STOCK_FILTERS.has(nextFilter) && stockFilter.value !== nextFilter) {
      isScanMode.value = false;
      stockFilter.value = nextFilter;
    }
  },
);

watch(stockFilter, () => {
  if (isViewActive.value) resetMobileScrollTop();
});
watch(debouncedSearchQuery, () => {
  if (isViewActive.value) resetMobileScrollTop();
});

// ====== 列表多选批量删除 ======
const {
  selectionMode,
  selectedIds,
  batchDeleteConfirmOpen,
  batchDeleting,
  allLoadedSelected,
  batchDeleteMessage,
  isPartSelected,
  enterSelectionMode,
  exitSelectionMode,
  resetSelection,
  toggleSelectAll,
  handlePartCardClick,
  openBatchDeleteConfirm,
  confirmBatchDelete,
} = useMobileProductSelection({
  parts,
  canManageProducts,
  showToast,
  onOpenDetail: (part) => openDetail(part),
  onRefreshAfterDelete: () => fetchParts(true),
});

// ====== 详情 ======
const openInventoryOps = (mode = "lookup", part = null) => {
  inventoryOpsMode.value = mode;
  inventoryOpsPart.value = part || null;
  inventoryOpsOpen.value = true;
};
const closeInventoryOps = () => {
  inventoryOpsOpen.value = false;
  inventoryOpsPart.value = null;
};
const handleInventoryOpsCompleted = () => {
  closeDetail();
  notifyInventoryChanged({ source: "mobile-inventory-ops" });
};
const openProductEdit = () => {
  if (!selectedPart.value) return;
  editProductOpen.value = true;
};

useInventoryChanged((event) => {
  if (Array.isArray(event?.stockUpdates) && event.stockUpdates.length > 0) {
    const patchMap = new Map(event.stockUpdates.map((item) => [item.partId, Number(item.newStock)]));
    parts.value = parts.value.map((item) =>
      patchMap.has(item.id) ? { ...item, stock: patchMap.get(item.id) } : item,
    );
    if (selectedPart.value?.id && patchMap.has(selectedPart.value.id)) {
      selectedPart.value = { ...selectedPart.value, stock: patchMap.get(selectedPart.value.id) };
    }
  }
  fetchParts(true);
});

const openLabelsSheet = (part = null) => {
  if (!hasPermission("parts:view")) return;
  labelsInitialPart.value = part || null;
  labelsSheetOpen.value = true;
};
const openSingleLabel = (part) => {
  if (!part) return;
  openLabelsSheet(part);
};
const closeLabelsSheet = () => {
  labelsSheetOpen.value = false;
  labelsInitialPart.value = null;
};
const openCreateProduct = () => {
  selectedPart.value = null;
  editProductOpen.value = true;
};
const moreActions = {
  categories: () => { categoriesSheetOpen.value = true; },
  units: () => { unitsSheetOpen.value = true; },
  priceAdjust: () => { priceAdjustOpen.value = true; },
  bulkCreate: () => { bulkCreateOpen.value = true; },
  labels: () => openLabelsSheet(),
  export: () => { exportSheetOpen.value = true; },
  archived: () => { archivedOpen.value = true; },
  select: () => { enterSelectionMode(); },
  stockAlerts: () => { stockAlertsOpen.value = true; },
  transfers: () => { transfersOpen.value = true; },
};
const handleMoreSelect = async (key) => {
  const action = moreActions[key];
  if (!action) return;
  moreSheetOpen.value = false;
  await nextTick();
  await whenMobileBackSettled();
  action();
};
const handleProductSaved = (updated) => {
  editProductOpen.value = false;
  if (!updated) return;
  selectedPart.value = updated;
  const idx = parts.value.findIndex((part) => part.id === updated.id);
  if (idx !== -1) parts.value[idx] = { ...parts.value[idx], ...updated };
  fetchParts(true);
};
const handleProductCreated = (created) => {
  editProductOpen.value = false;
  if (!created?.id) return;
  parts.value = [created, ...parts.value.filter((part) => part.id !== created.id)];
  fetchParts(true);
};

// ====== IntersectionObserver（返回/右滑手势由 MobileDetailSheet 处理） ======
const partsSentinel = ref(null);
let partsObserver = null;

onMounted(() => {
  refreshStoreContext();
  partsObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && partHasMore.value && !partIsLoading.value && !partIsLoadingMore.value && !partIsRefreshing.value) {
      fetchParts(false);
    }
  }, { rootMargin: "200px" });
});

let hasActivated = false;
let activateRefreshTimer = null;
const ACTIVATE_REFRESH_DELAY_MS = 200;
const scheduleActivatedRefresh = () => {
  if (activateRefreshTimer) clearTimeout(activateRefreshTimer);
  activateRefreshTimer = setTimeout(() => {
    activateRefreshTimer = null;
    if (!isScanMode.value && partsQuery.isStale.value) refresh();
  }, ACTIVATE_REFRESH_DELAY_MS);
};
onActivated(() => {
  isViewActive.value = true;
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (!isScanMode.value && partsQuery.isStale.value) {
    // 先完成从 KeepAlive 挂回的首帧渲染，再静默刷新商品列表。
    scheduleActivatedRefresh();
  }
});

onUnmounted(() => {
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
  if (partsObserver) partsObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

onDeactivated(() => {
  isViewActive.value = false;
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
  scannerOpen.value = false;
  showImageZoom.value = false;
  selectedPart.value = null;
  resetSelection();
  inventoryOpsOpen.value = false;
  inventoryOpsPart.value = null;
  inventoryHistoryOpen.value = false;
  inventoryAuditsOpen.value = false;
  moreSheetOpen.value = false;
  editProductOpen.value = false;
});

watch(partsSentinel, (el) => {
  if (!partsObserver) return;
  partsObserver.disconnect();
  if (el) partsObserver.observe(el);
});
</script>
