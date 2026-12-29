<template>
  <div 
    class="min-h-full bg-surface-raised relative"
  >
    <!-- 内容包裹层 -->
    <div 
      class="relative z-10 bg-surface-raised flex flex-col min-h-full"
    >
      <!-- 顶部固定区：仅 69px 标题栏吸顶；库存看板、筛选和搜索随内容滚动 -->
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

      <div v-if="!selectionMode" class="flex flex-col gap-2 px-3 pt-2.5">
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
              class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent transition-colors active:scale-90 active:bg-accent/20"
              :aria-label="$tv('Escanear producto')"
              :title="$tv('Escanear producto')"
              data-testid="btn-mobile-inventory-scan"
              @click="openInventoryScanner"
            >
              <ScanBarcode :size="19" />
            </button>
          </template>
        </MobileSearchInput>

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

      <div v-if="selectionMode" class="px-4 pt-4" data-testid="inventory-selection-hint">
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
          <div
            v-for="part in parts"
            :key="part.id"
            :role="selectionMode ? 'checkbox' : 'button'"
            :aria-checked="selectionMode ? isPartSelected(part) : undefined"
            :data-selected="selectionMode ? (isPartSelected(part) ? 'true' : 'false') : undefined"
            tabindex="0"
            @click="handlePartCardClick(part)"
            @keydown.enter.prevent="handlePartCardClick(part)"
            @keydown.space.prevent="handlePartCardClick(part)"
            data-testid="part-card"
            class="relative flex cursor-pointer flex-col rounded-xl border bg-surface p-2.5 shadow-sm transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
            :class="selectionMode && isPartSelected(part) ? 'border-accent bg-accent/5 ring-2 ring-accent/25' : 'border-line'"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="flex min-w-0 flex-1 items-start gap-2.5">
                <span
                  v-if="selectionMode"
                  class="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border-2 transition-colors"
                  :class="isPartSelected(part) ? 'border-accent bg-accent text-white' : 'border-line bg-surface'"
                  data-testid="part-select-box"
                >
                  <Check v-if="isPartSelected(part)" :size="13" :stroke-width="3" />
                </span>
                <div class="min-w-0 flex-1">
                  <div class="flex min-w-0 items-center gap-1.5">
                    <span class="truncate font-mono text-[11px] font-bold text-muted">{{ part.code }}</span>
                    <MobileBadge v-if="hasBrandBadge(part)" tone="accent">{{ part.brand }}</MobileBadge>
                  </div>
                  <h3 class="mt-1 text-sm font-bold leading-snug text-primary line-clamp-2">{{ part.name }}</h3>
                </div>
              </div>
              <div class="flex max-w-[48%] shrink-0 flex-col items-end text-right">
                <p class="text-[10px] font-bold uppercase leading-none tracking-wider text-muted">{{ labels.stock }}</p>
                <p class="mt-1 max-w-full break-words font-mono text-sm font-black leading-tight tabular-nums" :class="getStockClass(part)">{{ formatStockBreakdown(part) }}</p>
                <span
                  v-if="isLowStock(part)"
                  class="mt-1 inline-flex items-center gap-0.5 rounded-md bg-warning/10 px-1.5 py-0.5 text-[10px] font-black leading-none text-warning"
                >
                  <AlertTriangle :size="9" /> {{ labels.lowStockBadge }}
                </span>
              </div>
            </div>
            <div class="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span class="inline-flex min-w-0 items-baseline gap-1">
                <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.regular }}</span>
                <span class="truncate font-mono text-[13px] font-black tabular-nums text-primary" :title="formatMoney(part.price)">{{ formatMoney(part.price) }}</span>
              </span>
              <span v-if="hasPositivePrice(part.mayor2_price)" class="inline-flex min-w-0 items-baseline gap-1">
                <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.mayor2 }}</span>
                <span class="truncate font-mono text-[13px] font-black tabular-nums text-info" :title="formatMoney(part.mayor2_price)">{{ formatMoney(part.mayor2_price) }}</span>
              </span>
              <span v-if="hasPositivePrice(part.mayorista_price)" class="inline-flex min-w-0 items-baseline gap-1">
                <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.mayor }}</span>
                <span class="truncate font-mono text-[13px] font-black tabular-nums text-success" :title="formatMoney(part.mayorista_price)">{{ formatMoney(part.mayorista_price) }}</span>
              </span>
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
      @close="closeDetail"
    >
      <template v-if="canPrintLabels" #actions>
        <MobileIconButton
          :aria-label="$tv('Etiqueta')"
          data-testid="btn-mobile-product-label"
          @click="openSingleLabel(selectedPart)"
        >
          <Printer :size="18" />
        </MobileIconButton>
      </template>
      <div
        class="flex w-full aspect-[16/9] max-h-48 bg-surface-muted rounded-xl border border-line items-center justify-center overflow-hidden"
        :class="firstImage ? 'cursor-pointer active:opacity-90' : ''"
        @click="firstImage && (showImageZoom = true)"
      >
        <img v-if="firstImage" :src="firstImage" :alt="labels.productImage" class="w-full h-full object-contain" />
        <Package v-else :size="48" class="text-muted" />
      </div>
      <div>
        <div class="flex items-center gap-2 mb-1.5">
          <MobileBadge tone="accent">{{ selectedPart.brand || labels.general }}</MobileBadge>
        </div>
        <h1 class="text-lg font-black leading-tight text-primary">{{ selectedPart.name }}</h1>
        <p class="text-sm font-mono text-muted mt-0.5">{{ selectedPart.code }}</p>
      </div>
      <div class="grid grid-cols-2 gap-3">
        <div class="bg-surface p-3 rounded-xl border border-line">
          <p class="text-[10px] font-bold text-muted uppercase tracking-wider">{{ labels.stock }}</p>
          <div class="flex items-center justify-between mt-1">
            <p class="text-xl font-black font-mono leading-tight tabular-nums" :class="getStockClass(selectedPart)">{{ formatStockBreakdown(selectedPart) }}</p>
          </div>
          <button
            v-if="hasPermission('parts:stock_adjust')"
            type="button"
            class="mt-1.5 inline-flex text-[11px] font-bold text-accent active:opacity-70"
            data-testid="btn-mobile-initial-stock-correction"
            @click="openInitialStockCorrection"
          >
            {{ labels.correctInitialStock }}
          </button>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.salePrice }}</p>
          <p class="mt-1 truncate font-mono text-xl font-black tabular-nums text-success" :title="formatMoney(selectedPart.price)">{{ formatMoney(selectedPart.price) }}</p>
          <p
            v-if="priceMargin(selectedPart.price) != null"
            class="mt-0.5 font-mono text-[10px] font-semibold text-muted"
            data-testid="detail-regular-margin"
          >{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(selectedPart.price)) }}</p>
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
        <p class="shrink-0 truncate font-mono text-xl font-black tabular-nums text-primary" :title="formatMoney(selectedPartTotalValue)">{{ formatMoney(selectedPartTotalValue) }}</p>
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
            <p class="mt-1 font-mono text-lg font-black tabular-nums text-warning" data-testid="detail-cost">{{ formatMoney(selectedPart.cost_price) }}</p>
          </div>
          <div v-if="canViewProfit" class="rounded-xl bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.profit }}</p>
            <p
              class="mt-1 font-mono text-lg font-black tabular-nums"
              :class="selectedPartProfit != null && selectedPartProfit < 0 ? 'text-danger' : 'text-success'"
              data-testid="detail-profit"
            >{{ selectedPartProfit == null ? "—" : formatMoney(selectedPartProfit) }}</p>
            <p v-if="selectedPartMarginPct != null" class="mt-0.5 text-[10px] font-semibold text-muted">
              {{ labels.marginMarkup }}: <span class="font-mono font-bold text-secondary">{{ selectedPartMarginPct.toFixed(1) }}%</span>
            </p>
          </div>
        </div>
      </div>
      <div v-if="hasSpecialPrices(selectedPart)" class="bg-surface rounded-xl border border-line overflow-hidden">
        <div class="border-b border-line bg-surface-raised px-3 py-2.5">
          <MobileSectionTitle :title="labels.specialPrices" />
        </div>
        <div class="divide-y divide-line">
          <div v-if="hasPositivePrice(selectedPart.mayorista_price)" class="p-3 flex justify-between gap-2 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.mayor }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-success" :title="formatMoney(selectedPart.mayorista_price)">{{ formatMoney(selectedPart.mayorista_price) }}</span>
              <span v-if="priceMargin(selectedPart.mayorista_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(selectedPart.mayorista_price)) }}</span>
            </span>
          </div>
          <div v-if="hasPositivePrice(selectedPart.mayor2_price)" class="p-3 flex justify-between gap-2 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.mayor2 }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-info" :title="formatMoney(selectedPart.mayor2_price)">{{ formatMoney(selectedPart.mayor2_price) }}</span>
              <span v-if="priceMargin(selectedPart.mayor2_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(selectedPart.mayor2_price)) }}</span>
            </span>
          </div>
          <div v-if="hasPositivePrice(selectedPart.mayor3_price)" class="p-3 flex justify-between gap-2 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.mayor3 }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-warning" :title="formatMoney(selectedPart.mayor3_price)">{{ formatMoney(selectedPart.mayor3_price) }}</span>
              <span v-if="priceMargin(selectedPart.mayor3_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(selectedPart.mayor3_price)) }}</span>
            </span>
          </div>
        </div>
      </div>

      <template v-if="!allStoresMode && (canManageProducts || hasPermission('parts:stock_adjust'))" #footer>
        <div class="space-y-2">
          <div v-if="hasPermission('parts:stock_adjust')" class="grid grid-cols-3 gap-2">
            <MobileButton variant="secondary" size="sm" block @click="openInventoryOps('in', selectedPart)">
              <ArrowDownToLine :size="15" />
              {{ $tv("Entrada") }}
            </MobileButton>
            <MobileButton variant="secondary" size="sm" block @click="openInventoryOps('out', selectedPart)">
              <ArrowUpFromLine :size="15" />
              {{ $tv("Salida") }}
            </MobileButton>
            <MobileButton variant="secondary" size="sm" block @click="openInventoryOps('count', selectedPart)">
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
              @click="askDeleteProduct"
            >
              <Trash2 :size="16" />
              {{ $tv("Eliminar") }}
            </MobileButton>
            <MobileButton
              block
              data-testid="btn-mobile-edit-product"
              @click="openProductEdit"
            >
              <Pencil :size="16" />
              {{ labels.editProduct }}
            </MobileButton>
          </div>
        </div>
      </template>
    </MobileDetailSheet>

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

    <!-- 图片全屏预览 -->
    <Teleport to="body">
      <div v-if="showImageZoom && firstImage" class="fixed inset-0 z-[var(--mobile-z-image-zoom)] flex items-center justify-center bg-black/90 backdrop-blur-sm p-4" @click="showImageZoom = false">
        <img :src="firstImage" :alt="labels.productImage" class="max-w-full max-h-full object-contain rounded-lg" />
        <button type="button" :aria-label="$tv('Cerrar')" @click.stop="showImageZoom = false" class="absolute top-[calc(1.5rem+env(safe-area-inset-top))] right-5 p-3 text-white bg-white/10 rounded-full active:scale-90"><XCircle :size="24" /></button>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { formatMoney } from "../utils/money";
import { formatStockBreakdown } from "../utils/packaging";
import { formatQty } from "../utils/quantity";
import { formatGrossMarginPct } from "../utils/margin";
import { localizeReactive, localize, localizeTemplate, useI18n } from "../composables/useI18n";
import { ref, reactive, computed, nextTick, onMounted, onUnmounted, onActivated, onDeactivated, watch } from 'vue';
import { keepPreviousData, useInfiniteQuery } from "@tanstack/vue-query";
import { Package, PackagePlus, Plus, Printer, XCircle, AlertTriangle, Download, ScanBarcode, ArrowDownToLine, ArrowUpFromLine, ClipboardList, History, Pencil, Ruler, Tags, TrendingUp, Archive, MoreHorizontal, Trash2, Check, Info, ListChecks, Loader2, X, Truck } from 'lucide-vue-next';
import { putParts } from "../offline/db";
import { fetchMobileCached } from "./offline";
import { cleanScannedCode, findExactCodeMatch } from "./inventoryOps";
import { searchByBarcode } from "./scanLookup";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { useExports } from "../composables/useExports";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";
const MobileInventoryOps = defineMobileAsyncSheet(() => import("./MobileInventoryOps.vue"));
const MobileInventoryHistorySheet = defineMobileAsyncSheet(() => import("./MobileInventoryHistorySheet.vue"));
const MobileInventoryAuditRecordsSheet = defineMobileAsyncSheet(() => import("./MobileInventoryAuditRecordsSheet.vue"));
const MobileProductEditSheet = defineMobileAsyncSheet(() => import("./MobileProductEditSheet.vue"));
import MobileExportSheet from "./ui/MobileExportSheet.vue";
const MobileUnitsSheet = defineMobileAsyncSheet(() => import("./MobileUnitsSheet.vue"));
const MobileCategoriesSheet = defineMobileAsyncSheet(() => import("./MobileCategoriesSheet.vue"));
const MobilePriceAdjustSheet = defineMobileAsyncSheet(() => import("./MobilePriceAdjustSheet.vue"));
const MobileArchivedProductsSheet = defineMobileAsyncSheet(() => import("./MobileArchivedProductsSheet.vue"));
const MobileBulkCreateSheet = defineMobileAsyncSheet(() => import("./MobileBulkCreateSheet.vue"));
const MobileLabelsSheet = defineMobileAsyncSheet(() => import("./MobileLabelsSheet.vue"));
import MobileInventoryMoreSheet from "./MobileInventoryMoreSheet.vue";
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

const partsQuery = useInfiniteQuery({
  queryKey: computed(() => [
    "mobile",
    "products",
    debouncedSearchQuery.value.trim(),
    stockFilter.value,
  ]),
  initialPageParam: 1,
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: async ({ pageParam }) => {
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
    setTimeout(() => putParts(items).catch(() => {}), 1200);
    return {
      items,
      total: Number(data.total || 0),
      stats: data.stats || null,
    };
  },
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
  const latest = pages.length ? pages[pages.length - 1].stats : null;
  return latest || { total_skus: 0, total_value: 0, in_stock_count: 0, low_stock_count: 0, out_of_stock_count: 0 };
});

watch(
  () => partsQuery.data.value,
  (data) => {
    if (isScanMode.value || !data) return;
    const seen = new Set();
    const list = [];
    for (const page of data.pages || []) {
      for (const item of page.items || []) {
        if (seen.has(item.id)) continue;
        seen.add(item.id);
        list.push(item);
      }
    }
    parts.value = list;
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
    console.error(err);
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

const exportSheetOpen = ref(false);
const canViewProducts = computed(() => hasPermission("parts:view"));
const canManageProducts = computed(() => hasPermission("parts:manage") && !allStoresMode.value);
const canViewExportCost = computed(
  () => hasPermission("parts:view") && hasPermission("data:cost_view"),
);
const exportScopeOptions = computed(() => {
  const options = [];
  if (canViewExportCost.value) options.push({ key: "all", label: labels.exportAllProducts });
  options.push({ key: "low", label: labels.exportLowStock });
  return options;
});
const exportDefaultScope = computed(() => (canViewExportCost.value ? "all" : "low"));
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
const { allStoresMode, contextLabel: storeContextLabel, refreshStoreContext } = useStoreContext();
const transfersOpen = ref(false);
const scannerOpen = ref(false);
const editProductOpen = ref(false);
const openedSheets = reactive({});
const lazySheetMap = [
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

const reorderPoint = (part) => Math.max(Number(part?.min_stock) || 0, 5);
const isLowStock = (part) => {
  const stock = Number(part?.stock || 0);
  return stock > 0 && stock <= reorderPoint(part);
};
const getStockClass = (part) => {
  const stock = Number(part?.stock || 0);
  if (stock <= 0) return "text-danger";
  return isLowStock(part) ? "text-warning" : "text-success";
};
const hasPositivePrice = (value) => Number(value) > 0;
const hasBrandBadge = (part) => {
  const brand = String(part?.brand || "").trim();
  return Boolean(brand) && brand.toUpperCase() !== "GENERAL";
};
const hasSpecialPrices = (part) =>
  hasPositivePrice(part?.mayorista_price) ||
  hasPositivePrice(part?.mayor2_price) ||
  hasPositivePrice(part?.mayor3_price);

const handleExportConfirm = async ({ lang, format, scope }) => {
  exportSheetOpen.value = false;
  const params = { lang, format };
  const q = searchQuery.value.trim();
  if (scope === "low" && q) params.q = q;
  try {
    const ok = scope === "low"
      ? await exportLowStock(params)
      : await exportPartsExcel(params);
    if (ok) showToast(localize("Lista descargada"), "success");
  } catch (error) {
    console.error(error);
    showToast(localize("Error de descarga"), "error");
  }
};

const refresh = () => fetchParts(true);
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
    console.error(error);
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
  isScanMode.value = false;
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    debouncedSearchQuery.value = searchQuery.value;
  }, 500);
};

const clearSearch = () => {
  clearSearchTimeout();
  scanNotice.value = "";
  isScanMode.value = false;
  debouncedSearchQuery.value = "";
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
onActivated(() => {
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (!isScanMode.value && partsQuery.isStale.value) {
    refresh();
  }
});

onUnmounted(() => {
  if (partsObserver) partsObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

onDeactivated(() => {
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
