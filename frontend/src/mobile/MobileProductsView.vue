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
      <header class="flex flex-col gap-3 border-b border-line bg-surface-raised px-4 pb-3 pt-4">
        <MobilePageHeader :title="selectionMode ? $tv('Seleccionar') : labels.inventory" :icon="selectionMode ? ListChecks : Package">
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

      <div v-if="!selectionMode" class="flex flex-col gap-3 px-4 pt-4">
        <MobileSummaryBanner v-if="hasPermission('data:cost_view')" :show-meta="inventoryStats.costValue != null">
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
        class="px-4 mt-4 space-y-3 transition-opacity duration-150"
        :class="[partIsRefreshing ? 'opacity-60' : 'opacity-100', selectionMode ? 'pb-4' : '']"
        :aria-busy="partIsRefreshing"
      >
        <!-- 仅首次加载显示骨架屏；筛选/搜索/刷新保留旧列表，避免整屏闪烁 -->
        <div v-if="partIsLoading && parts.length === 0" class="space-y-3">
          <div v-for="i in 5" :key="i" class="animate-pulse rounded-xl border border-line bg-surface p-3 shadow-sm">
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
            class="relative flex cursor-pointer flex-col rounded-xl border bg-surface p-3 shadow-sm transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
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
                    <span class="truncate font-mono text-[11px] font-bold text-muted">{{ part.oem }}</span>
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
              <span v-if="hasPositivePrice(part.taller_price)" class="inline-flex min-w-0 items-baseline gap-1">
                <span class="shrink-0 text-[10px] font-bold uppercase tracking-tight text-muted">{{ labels.taller }}</span>
                <span class="truncate font-mono text-[13px] font-black tabular-nums text-info" :title="formatMoney(part.taller_price)">{{ formatMoney(part.taller_price) }}</span>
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
        <p class="text-sm font-mono text-muted mt-0.5">{{ selectedPart.oem }}</p>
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
          <div v-if="hasPositivePrice(selectedPart.taller_price)" class="p-3 flex justify-between gap-2 text-xs">
            <span class="shrink-0 font-bold text-primary">{{ labels.taller }}</span>
            <span class="min-w-0 text-right">
              <span class="block truncate font-mono font-bold tabular-nums text-info" :title="formatMoney(selectedPart.taller_price)">{{ formatMoney(selectedPart.taller_price) }}</span>
              <span v-if="priceMargin(selectedPart.taller_price) != null" class="mt-0.5 block font-mono text-[10px] font-semibold text-muted">{{ labels.margin }} {{ formatGrossMarginPct(priceMargin(selectedPart.taller_price)) }}</span>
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

      <template v-if="canManageProducts || hasPermission('parts:stock_adjust')" #footer>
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
      :open="inventoryOpsOpen"
      :mode="inventoryOpsMode"
      :initial-part="inventoryOpsPart"
      @close="closeInventoryOps"
      @completed="handleInventoryOpsCompleted"
    />

    <MobileInventoryHistorySheet
      :open="inventoryHistoryOpen"
      @close="inventoryHistoryOpen = false"
    />

    <MobileInventoryAuditRecordsSheet
      :open="inventoryAuditsOpen"
      @close="inventoryAuditsOpen = false"
    />

    <MobileProductEditSheet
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
      :open="categoriesSheetOpen"
      @close="categoriesSheetOpen = false"
    />

    <MobileUnitsSheet
      :open="unitsSheetOpen"
      @close="unitsSheetOpen = false"
    />

    <MobilePriceAdjustSheet
      :open="priceAdjustOpen"
      @close="priceAdjustOpen = false"
      @applied="refresh"
    />

    <MobileArchivedProductsSheet
      :open="archivedOpen"
      @close="archivedOpen = false"
      @restored="refresh"
    />

    <MobileBulkCreateSheet
      :open="bulkCreateOpen"
      :existing-parts="parts"
      @close="bulkCreateOpen = false"
      @created="refresh"
    />

    <MobileLabelsSheet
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
      :open="initialStockOpen"
      :part="selectedPart"
      @close="initialStockOpen = false"
      @saved="handleInitialStockSaved"
    />

    <MobileBarcodeScanner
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
import { formatGrossMarginPct, grossMarginPct } from "../utils/margin";
import { localizeReactive, localize, localizeTemplate, useI18n } from "../composables/useI18n";
import { ref, computed, nextTick, onMounted, onUnmounted, onActivated, onDeactivated, watch } from 'vue';
import { Package, PackagePlus, Plus, Printer, XCircle, AlertTriangle, Download, ScanBarcode, ArrowDownToLine, ArrowUpFromLine, ClipboardList, History, Pencil, Ruler, Tags, TrendingUp, Archive, MoreHorizontal, Trash2, Check, Info, ListChecks, Loader2, X } from 'lucide-vue-next';
import { apiFetch, apiUrl, readApiError } from "../utils/api";
import { putParts } from "../offline/db";
import { fetchMobileCached, isMobileOnline } from "./offline";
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
import MobileInventoryOps from "./MobileInventoryOps.vue";
import MobileInventoryHistorySheet from "./MobileInventoryHistorySheet.vue";
import MobileInventoryAuditRecordsSheet from "./MobileInventoryAuditRecordsSheet.vue";
import MobileProductEditSheet from "./MobileProductEditSheet.vue";
import MobileExportSheet from "./ui/MobileExportSheet.vue";
import MobileUnitsSheet from "./MobileUnitsSheet.vue";
import MobileCategoriesSheet from "./MobileCategoriesSheet.vue";
import MobilePriceAdjustSheet from "./MobilePriceAdjustSheet.vue";
import MobileArchivedProductsSheet from "./MobileArchivedProductsSheet.vue";
import MobileBulkCreateSheet from "./MobileBulkCreateSheet.vue";
import MobileLabelsSheet from "./MobileLabelsSheet.vue";
import MobileInventoryMoreSheet from "./MobileInventoryMoreSheet.vue";
import MobileBarcodeScanner from "./MobileBarcodeScanner.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import MobileInitialStockCorrectionSheet from "./MobileInitialStockCorrectionSheet.vue";
import { notifyInventoryChanged, useInventoryChanged } from "../composables/useInventorySync";
import { useMobileBack, whenMobileBackSettled } from "./ui/overlay";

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
  moreCategoriesDesc: "Organizar productos por categoría", moreUnitsDesc: "Gestionar unidades de venta y empaque", morePriceDesc: "Ajuste individual o masivo de precios",
  moreBulkDesc: "Crear varios productos desde archivo o lista", moreLabelsDesc: "Imprimir etiquetas en 80 mm o A4",
  moreExportDesc: "Descargar el inventario en Excel, CSV o PDF", moreArchivedDesc: "Ver y restaurar productos archivados",
  totalSkus: "SKUs totales", skus: "SKUs", inStock: "En stock", alerts: "alertas", outOfStock: "Agotados", needRestock: "requieren reposición",
  tabAll: "Todos",
  searchPlaceholder: "Buscar código, nombre o referencia...",
  lowStockFilter: "Bajo Stock", lowStockBadge: "Bajo Stock", noProducts: "No hay productos registrados.",
  detailTitle: "Detalles del producto", salePrice: "Precio Venta", specialPrices: "Precios Especiales", updatePrice: "Actualizar precio de venta",
  totalValue: "Valor total", totalValueHint: "Stock × precio venta",
  newProduct: "Nuevo producto", editProduct: "Editar Producto", cancel: "Cancelar", save: "Guardar",
  exportAllProducts: "Todos los productos", exportLowStock: "Solo bajo stock",
  photoUpload: "Tomar Foto / Subir", oem: "Código", name: "Nombre", brand: "Marca", stock: "Stock",
  marginLabel: "Margen s/ costo", belowCost: "Precio por debajo del costo",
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

const props = defineProps({
  initialStockFilter: { type: String, default: null },
});

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const { currentLang } = useI18n();
const { exportPartsExcel, exportLowStock } = useExports();

// ====== 分页与 UI 状态 ======
const parts = ref([]);
const partPage = ref(1);
const partHasMore = ref(true);
const partIsLoading = ref(true);
const partIsLoadingMore = ref(false);
const partIsRefreshing = ref(false);
const hasLoadedParts = ref(false);
const partError = ref(false);
let partsRequestId = 0;
let lastLoadedAt = 0;
const partStats = ref({ total_skus: 0, total_value: 0, in_stock_count: 0, low_stock_count: 0, out_of_stock_count: 0 });
const searchQuery = ref("");
const scanNotice = ref("");
const VALID_STOCK_FILTERS = new Set(["all", "in", "low", "out"]);
const stockFilter = ref(
  props.initialStockFilter && VALID_STOCK_FILTERS.has(props.initialStockFilter)
    ? props.initialStockFilter
    : "all",
);
const exportSheetOpen = ref(false);
const canViewProducts = computed(() => hasPermission("parts:view"));
const canManageProducts = computed(() => hasPermission("parts:manage"));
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

const selectedPart = ref(null);
const showImageZoom = ref(false);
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
const scannerOpen = ref(false);
const editProductOpen = ref(false);
const deleteTarget = ref(null);
const deleteBusy = ref(false);
const selectionMode = ref(false);
const selectedIds = ref([]);
const batchDeleteConfirmOpen = ref(false);
const batchDeleting = ref(false);
const initialStockOpen = ref(false);
const canViewInventoryHistory = computed(() => hasPermission("transactions:history"));
const canViewInventoryAudits = computed(
  () => hasPermission("transactions:history") || hasPermission("parts:stock_adjust"),
);
const canViewUnits = computed(() => hasPermission("parts:view"));
const canViewCategories = computed(() => hasPermission("parts:view"));
const canAccessPriceAdjust = computed(() => hasPermission("parts:view"));
const canBulkCreate = computed(() => hasPermission("parts:manage"));
const canPrintLabels = computed(() => hasPermission("parts:view"));
const canViewArchived = computed(() => hasPermission("parts:view"));

const moreGroups = computed(() => {
  const groups = [];
  const productSettings = [];
  if (canViewCategories.value) {
    productSettings.push({ key: "categories", label: labels.categories, description: labels.moreCategoriesDesc, icon: Tags });
  }
  if (canViewUnits.value) {
    productSettings.push({ key: "units", label: labels.units, description: labels.moreUnitsDesc, icon: Ruler });
  }
  if (productSettings.length > 0) {
    groups.push({ key: "products", title: labels.moreGroupProducts, items: productSettings });
  }

  const batchTools = [];
  if (canBulkCreate.value) {
    batchTools.push({ key: "bulkCreate", label: labels.bulkCreate, description: labels.moreBulkDesc, icon: PackagePlus });
  }
  if (canPrintLabels.value) {
    batchTools.push({ key: "labels", label: labels.labelsButton, description: labels.moreLabelsDesc, icon: Printer });
  }
  if (canManageProducts.value) {
    batchTools.push({ key: "select", label: labels.selectProducts, description: labels.moreSelectDesc, icon: ListChecks });
  }
  if (batchTools.length > 0) {
    groups.push({ key: "batch", title: labels.moreGroupBatch, items: batchTools });
  }

  const dataTools = [];
  if (canViewProducts.value) {
    dataTools.push({ key: "export", label: labels.exportProducts, description: labels.moreExportDesc, icon: Download });
  }
  if (canViewArchived.value) {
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
const selectedPartTotalValue = computed(() => {
  const part = selectedPart.value;
  if (!part) return 0;
  return Number(part.stock || 0) * Number(part.price || 0);
});
const canViewCostPrice = computed(() => hasPermission("data:cost_view"));
const canViewProfit = computed(() => hasPermission("data:profit_view"));
const selectedPartProfit = computed(() => {
  const value = selectedPart.value?.profit_usd;
  return value == null || !Number.isFinite(Number(value)) ? null : Number(value);
});
const profitSectionTitle = computed(() => {
  if (canViewCostPrice.value && canViewProfit.value) return labels.profitSection;
  return canViewProfit.value ? labels.profit : labels.cost;
});
const selectedPartMarginPct = computed(() => {
  const value = selectedPart.value?.profit_margin_pct;
  return value == null || !Number.isFinite(Number(value)) ? null : Number(value);
});
function priceMargin(price) {
  const cost = Number(selectedPart.value?.cost_price);
  if (!canViewProfit.value || !canViewCostPrice.value || !Number.isFinite(cost) || cost <= 0) return null;
  return grossMarginPct(price, cost);
}


const inventoryStats = computed(() => {
  const stats = partStats.value || {};
  const total = Number(stats.total_skus || 0);
  const outOfStock = Number(stats.out_of_stock_count || 0);
  return {
    value: stats.total_value || 0,
    costValue: stats.total_cost_value != null ? Number(stats.total_cost_value) : null,
    total,
    // 兼容旧版 Windows 打包后端：旧接口没有 in_stock_count，用总数-已售罄兜底，避免显示 0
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
// 已售罄（stock <= 0）归入 Agotados，不再重复标记“Bajo Stock”。
const isLowStock = (part) => {
  const stock = Number(part?.stock || 0);
  return stock > 0 && stock <= reorderPoint(part);
};
// 库存数字颜色与低库存判定同口径：售罄红 / 低库存橙 / 正常绿。
const getStockClass = (part) => {
  const stock = Number(part?.stock || 0);
  if (stock <= 0) return "text-danger";
  return isLowStock(part) ? "text-warning" : "text-success";
};
const hasPositivePrice = (value) => Number(value) > 0;
// 通用品牌 GENERAL 在列表里默认弱化，不再让每张卡片都重复一个高亮胶囊。
const hasBrandBadge = (part) => {
  const brand = String(part?.brand || "").trim();
  return Boolean(brand) && brand.toUpperCase() !== "GENERAL";
};
const hasSpecialPrices = (part) =>
  hasPositivePrice(part?.mayorista_price) ||
  hasPositivePrice(part?.taller_price) ||
  hasPositivePrice(part?.mayor3_price);

// ====== 分页加载 ======
const fetchParts = async (reset = false, silent = false, preserveLoaded = false) => {
  let requestId = partsRequestId;
  const resumePage = partPage.value;
  const previousCount = parts.value.length;
  if (reset) {
    const initialLoad = !hasLoadedParts.value;
    requestId = ++partsRequestId;
    partPage.value = 1;
    partHasMore.value = true;
    partError.value = false;
    partIsLoadingMore.value = false;
    scanNotice.value = "";
    // 保留旧列表直到新数据返回；只有首屏才清空并显示骨架屏。
    if (!silent) {
      if (initialLoad) {
        parts.value = [];
        partIsLoading.value = true;
        partIsRefreshing.value = false;
      } else {
        partIsRefreshing.value = true;
      }
    }
  } else {
    if (!partHasMore.value || partIsLoadingMore.value || partIsLoading.value || partIsRefreshing.value) return;
    partIsLoadingMore.value = true;
  }
  try {
    const params = new URLSearchParams({ page: String(partPage.value), page_size: "20" });
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    if (stockFilter.value === "in") params.set("in_stock", "true");
    if (stockFilter.value === "low") params.set("low_stock", "true");
    if (stockFilter.value === "out") params.set("out_of_stock", "true");

    const res = await fetchMobileCached(`/api/products/paginated?${params.toString()}`);
    if (!res.ok) throw new Error("products_load_failed");
    const data = res.data || {};
    if (requestId !== partsRequestId) return;
    const items = Array.isArray(data.items) ? data.items : [];
    const total = Number(data.total || 0);
    if (reset && preserveLoaded && previousCount > items.length) {
      // 切回页面时只刷新第一页，把新的第一页与已加载的后续页合并，
      // 避免 80 条列表瞬间缩回 20 条造成整页重排和滚动跳动。
      const freshIds = new Set(items.map((item) => item.id));
      const tail = parts.value.filter((item) => !freshIds.has(item.id));
      parts.value = [...items, ...tail];
      partPage.value = resumePage;
      partHasMore.value = parts.value.length < total;
    } else if (reset) {
      parts.value = items;
      if (parts.value.length >= total) {
        partHasMore.value = false;
      } else {
        partHasMore.value = true;
        partPage.value++;
      }
    } else {
      const seenIds = new Set(parts.value.map((item) => item.id));
      parts.value = [...parts.value, ...items.filter((item) => !seenIds.has(item.id))];
      if (parts.value.length >= total) {
        partHasMore.value = false;
      } else {
        partHasMore.value = true;
        partPage.value++;
      }
    }
    setTimeout(() => putParts(items).catch(() => {}), 1200);
    hasLoadedParts.value = true;
    lastLoadedAt = Date.now();
    partStats.value = data.stats || partStats.value;
    partError.value = false;
  } catch (error) {
    if (requestId !== partsRequestId) return;
    console.error(error);
    if (reset && !hasLoadedParts.value) {
      partError.value = true;
    } else {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  } finally {
    if (requestId === partsRequestId) {
      partIsLoading.value = false;
      partIsRefreshing.value = false;
      partIsLoadingMore.value = false;
    }
  }
};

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

const refresh = () => fetchParts(true, true, true);
defineExpose({ refresh });

let searchTimeout = null;
let skipNextFilterFetch = false;

const clearSearchTimeout = () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
};

const runScanLookup = async (code) => {
  const clean = cleanScannedCode(code);
  if (!clean) return null;
  const requestId = ++partsRequestId;
  const initialLoad = !hasLoadedParts.value;
  partPage.value = 1;
  partHasMore.value = false;
  partError.value = false;
  partIsLoadingMore.value = false;
  scanNotice.value = "";
  if (initialLoad) {
    parts.value = [];
    partIsLoading.value = true;
    partIsRefreshing.value = false;
  } else {
    partIsRefreshing.value = true;
  }
  try {
    const result = await searchByBarcode(clean, { timeoutMs: 8000 });
    if (requestId !== partsRequestId) return null;
    const items = Array.isArray(result.items) ? result.items : [];
    parts.value = items;
    partHasMore.value = false;
    hasLoadedParts.value = true;
    lastLoadedAt = Date.now();
    partError.value = false;
    if (items.length === 0) {
      scanNotice.value = result.error
        ? localize("No se pudo buscar el producto.")
        : result.offline
          ? localize("Sin conexión y el producto no está en caché.")
          : localizeTemplate("No se encontró el producto {code}.", { code: clean });
    }
    return { items, error: result.error || null, offline: Boolean(result.offline) };
  } catch (error) {
    if (requestId !== partsRequestId) return null;
    console.error(error);
    parts.value = [];
    partHasMore.value = false;
    scanNotice.value = localize("No se pudo buscar el producto.");
    return null;
  } finally {
    if (requestId === partsRequestId) {
      partIsLoading.value = false;
      partIsRefreshing.value = false;
      partIsLoadingMore.value = false;
    }
  }
};

const handleSearchInput = () => {
  clearSearchTimeout();
  scanNotice.value = "";
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    fetchParts(true);
  }, 500);
};

const clearSearch = () => {
  clearSearchTimeout();
  scanNotice.value = "";
  fetchParts(true);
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
  // 扫码查找不受当前库存状态筛选影响，先回到 Todos；避免筛选 watch 再次发起分页请求。
  if (stockFilter.value !== "all") {
    skipNextFilterFetch = true;
    stockFilter.value = "all";
    await nextTick();
    skipNextFilterFetch = false;
  }
  const lookup = await runScanLookup(clean);
  if (!lookup || lookup.error || lookup.items.length === 0) return;
  // 扫码查询命中精确编码时直接进入商品详情；多条模糊结果仍留在列表供选择。
  const exact = findExactCodeMatch(lookup.items, clean);
  if (exact) openDetail(exact);
};

const setStockFilter = (key) => {
  if (stockFilter.value === key) return;
  clearSearchTimeout();
  stockFilter.value = key;
};
watch(
  () => props.initialStockFilter,
  (nextFilter) => {
    if (nextFilter && VALID_STOCK_FILTERS.has(nextFilter) && stockFilter.value !== nextFilter) {
      stockFilter.value = nextFilter;
    }
  },
);
watch(stockFilter, () => {
  if (skipNextFilterFetch) {
    skipNextFilterFetch = false;
    return;
  }
  fetchParts(true);
});

// ====== 列表多选批量删除 ======
const selectedParts = computed(() =>
  parts.value.filter((part) => selectedIds.value.includes(part.id)),
);
const allLoadedSelected = computed(
  () =>
    parts.value.length > 0 &&
    parts.value.every((part) => selectedIds.value.includes(part.id)),
);
const isPartSelected = (part) => Boolean(part?.id) && selectedIds.value.includes(part.id);
const enterSelectionMode = () => {
  if (!canManageProducts.value) return;
  selectionMode.value = true;
  selectedIds.value = [];
};
const exitSelectionMode = () => {
  if (batchDeleting.value) return;
  selectionMode.value = false;
  selectedIds.value = [];
};
const togglePartSelection = (part) => {
  if (!selectionMode.value || !part?.id || batchDeleting.value) return;
  if (isPartSelected(part)) {
    selectedIds.value = selectedIds.value.filter((id) => id !== part.id);
  } else {
    selectedIds.value = [...selectedIds.value, part.id];
  }
};
const toggleSelectAll = () => {
  if (batchDeleting.value) return;
  if (allLoadedSelected.value) {
    selectedIds.value = [];
  } else {
    selectedIds.value = parts.value.map((part) => part.id);
  }
};
const handlePartCardClick = (part) => {
  if (batchDeleting.value) return;
  if (selectionMode.value) {
    togglePartSelection(part);
    return;
  }
  openDetail(part);
};

// ====== 详情 ======
const openDetail = (part) => {
  showImageZoom.value = false;
  selectedPart.value = part;
};
const closeDetail = () => {
  showImageZoom.value = false;
  initialStockOpen.value = false;
  selectedPart.value = null;
};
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
const openInitialStockCorrection = () => {
  const part = selectedPart.value;
  if (!part?.id || !hasPermission("parts:stock_adjust")) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: corregir la carga inicial requiere conexión."), "error");
    return;
  }
  initialStockOpen.value = true;
};
const handleInitialStockSaved = (data) => {
  if (!data?.part_id) return;
  const nextStock = Number(data.new_stock);
  showToast(
    localizeTemplate("Carga inicial corregida: {old} → {new}", {
      old: formatQty(data.original_quantity),
      new: formatQty(data.new_quantity),
    }),
    "success",
  );
  notifyInventoryChanged({
    source: "mobile-initial-stock",
    partIds: [data.part_id],
    stockUpdates: [{ partId: data.part_id, newStock: nextStock }],
  });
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
  const sources = Array.isArray(event?.sources) ? event.sources : [];
  const onlySingleItemPatch = sources.length > 0 && sources.every((s) => s === "mobile-initial-stock");
  fetchParts(true, true, onlySingleItemPatch);
});
const DELETE_CONFIRM_MESSAGE =
  '¿Eliminar el producto "{name}"? Si tiene historial de ventas o movimientos, se archivará y ocultará sin borrar su historial. Esta acción no se puede deshacer.';
const deleteMessage = computed(() =>
  localizeTemplate(DELETE_CONFIRM_MESSAGE, { name: deleteTarget.value?.name || "" }),
);
const askDeleteProduct = () => {
  const part = selectedPart.value;
  if (!part || !canManageProducts.value || deleteBusy.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
    return;
  }
  if (Number(part.stock || 0) > 0) {
    showToast(
      localizeTemplate(
        "No se puede eliminar: tiene stock ({stock}). Ajusta el inventario a 0 con una salida o conteo primero.",
        { stock: formatStockBreakdown(part) },
      ),
      "error",
    );
    return;
  }
  deleteTarget.value = part;
};
const confirmDeleteProduct = async () => {
  const part = deleteTarget.value;
  deleteTarget.value = null;
  if (!part?.id || deleteBusy.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
    return;
  }
  deleteBusy.value = true;
  try {
    const res = await apiFetch(`/api/products/${part.id}`, { method: "DELETE", silent: true });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json().catch(() => ({}));
    selectedPart.value = null;
    parts.value = parts.value.filter((item) => item.id !== part.id);
    if (data.status === "archived") {
      showToast(localize("El producto tiene historial; se archivó y ocultó"), "success");
    } else {
      showToast(localize("Producto eliminado"), "success");
    }
    await fetchParts(true, true, true);
  } catch (error) {
    console.error(error);
    showToast(localize("No se pudo eliminar el producto"), "error");
  } finally {
    deleteBusy.value = false;
  }
};
const BATCH_DELETE_CONFIRM_MESSAGE =
  "¿Eliminar {n} productos seleccionados? No se puede deshacer.";
const selectedStockCount = computed(
  () => selectedParts.value.filter((part) => Number(part.stock || 0) > 0).length,
);
const batchDeleteMessage = computed(() => {
  let message = localizeTemplate(BATCH_DELETE_CONFIRM_MESSAGE, { n: selectedIds.value.length });
  if (selectedStockCount.value > 0) {
    message += " " + localize("Los productos con stock se omitirán; ajústalos a 0 primero.");
  }
  return message;
});
const openBatchDeleteConfirm = () => {
  if (!canManageProducts.value || batchDeleting.value || selectedIds.value.length === 0) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
    return;
  }
  batchDeleteConfirmOpen.value = true;
};
const confirmBatchDelete = async () => {
  batchDeleteConfirmOpen.value = false;
  if (batchDeleting.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: eliminar productos requiere conexión."), "error");
    return;
  }
  const targets = selectedParts.value.slice();
  if (targets.length === 0) {
    exitSelectionMode();
    return;
  }
  batchDeleting.value = true;
  let deleted = 0;
  let archived = 0;
  let failed = 0;
  const removedIds = new Set();
  try {
    for (const part of targets) {
      if (!isMobileOnline.value) {
        failed += 1;
        continue;
      }
      try {
        const res = await apiFetch(`/api/products/${part.id}`, { method: "DELETE", silent: true });
        if (!res.ok) {
          failed += 1;
          continue;
        }
        const data = await res.json().catch(() => ({}));
        if (data.status === "archived") archived += 1;
        else deleted += 1;
        removedIds.add(part.id);
      } catch (error) {
        console.error(error);
        failed += 1;
      }
    }
    if (removedIds.size > 0) {
      parts.value = parts.value.filter((item) => !removedIds.has(item.id));
    }
    selectionMode.value = false;
    selectedIds.value = [];
    if (failed > 0) {
      showToast(
        localizeTemplate(
          "Eliminación completa: {deleted} eliminados, {archived} archivados, {failed} fallidos",
          { deleted, archived, failed },
        ),
        "error",
      );
    } else if (archived > 0) {
      showToast(
        localizeTemplate(
          "Eliminación completa: {deleted} eliminados, {archived} archivados (con historial)",
          { deleted, archived },
        ),
        "success",
      );
    } else if (deleted > 1) {
      showToast(localizeTemplate("Productos eliminados: {n}", { n: deleted }), "success");
    } else {
      showToast(localize("Producto eliminado"), "success");
    }
    await fetchParts(true, true, true);
  } finally {
    batchDeleting.value = false;
  }
};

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
};
const handleMoreSelect = async (key) => {
  const action = moreActions[key];
  if (!action) return;
  moreSheetOpen.value = false;
  // 等“更多”弹层的历史标记和滚动锁释放后再打开目标弹层，返回键始终只关闭最上层。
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
  fetchParts(true, true, true);
};
const handleProductCreated = (created) => {
  editProductOpen.value = false;
  if (!created?.id) return;
  parts.value = [created, ...parts.value.filter((part) => part.id !== created.id)];
  fetchParts(true, true, true);
};
watch(selectedPart, () => {
  showImageZoom.value = false;
});
useMobileBack(
  () => showImageZoom.value,
  () => {
    showImageZoom.value = false;
  },
);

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
    if (entries[0].isIntersecting && partHasMore.value && !partIsLoading.value && !partIsLoadingMore.value && !partIsRefreshing.value) {
      fetchParts(false);
    }
  }, { rootMargin: "200px" });
});

const ACTIVATE_REFRESH_MS = 30_000;
let hasActivated = false;
onActivated(() => {
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  // 短时间内切 Tab 回来直接复用当前列表和滚动位置；超过 30 秒才静默刷新第一页。
  if (lastLoadedAt && Date.now() - lastLoadedAt < ACTIVATE_REFRESH_MS) return;
  refresh();
});

onUnmounted(() => {
  if (partsObserver) partsObserver.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

onDeactivated(() => {
  scannerOpen.value = false;
  showImageZoom.value = false;
  selectedPart.value = null;
  selectionMode.value = false;
  selectedIds.value = [];
  batchDeleteConfirmOpen.value = false;
  inventoryOpsOpen.value = false;
  inventoryOpsPart.value = null;
  inventoryHistoryOpen.value = false;
  inventoryAuditsOpen.value = false;
  moreSheetOpen.value = false;
  editProductOpen.value = false;
});

watch(parts, (list) => {
  if (!selectionMode.value || selectedIds.value.length === 0) return;
  const loadedIds = new Set(list.map((part) => part.id));
  const next = selectedIds.value.filter((id) => loadedIds.has(id));
  if (next.length !== selectedIds.value.length) selectedIds.value = next;
});

watch(partsSentinel, (el) => {
  if (!partsObserver) return;
  partsObserver.disconnect();
  if (el) partsObserver.observe(el);
});
</script>
