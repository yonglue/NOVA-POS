<template>
  <div 
    class="min-h-full bg-surface-raised pb-24 relative overflow-hidden"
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
        <span v-else>{{ pullDistance > 60 ? labels.releaseToRefresh : labels.pullToRefresh }}</span>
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
          <button @click="activeTab = 'audit'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all active:scale-95', activeTab === 'audit' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabAudit }}</button>
          <button @click="activeTab = 'restock'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all active:scale-95', activeTab === 'restock' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabRestock }}</button>
        </div>

        <!-- 搜索与扫码 -->
        <div v-if="activeTab !== 'restock'" class="flex items-center gap-2">
          <div class="relative flex-1">
            <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input v-model="searchQuery" @input="handleSearchInput" type="text" :placeholder="labels.searchPlaceholder" class="w-full bg-surface border border-line rounded-xl pl-10 pr-10 py-3 text-sm outline-none shadow-sm" />
            <button v-if="searchQuery" @click="searchQuery = ''; fetchParts(true)" class="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-surface-muted rounded-full text-muted hover:text-primary active:scale-90 transition-transform">
              <X :size="14" />
            </button>
          </div>
          <button @click="showScanner = true" :class="isQuoteMode ? 'hidden' : 'flex'" class="w-12 h-12 bg-accent text-white rounded-xl items-center justify-center active:scale-95 shadow-md shadow-accent/20 shrink-0">
            <ScanLine :size="22" />
          </button>
          <button v-if="activeTab === 'list'" @click="toggleQuoteMode" :class="isQuoteMode ? 'bg-accent text-white' : 'bg-surface text-accent border border-accent/30'" class="w-12 h-12 rounded-xl flex items-center justify-center active:scale-95 shadow-sm shrink-0 transition-colors">
            <FileText :size="22" />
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
          <div v-for="part in parts" :key="part.id" @click="handleCardClick(part)" :data-testid="isQuoteMode ? 'quote-part-card' : 'part-card'" :class="['relative bg-surface rounded-2xl p-4 border shadow-sm active:scale-[0.98] transition-all cursor-pointer flex flex-col mb-3', isQuoteMode && selectedQuoteIds.includes(part.id) ? 'border-accent ring-1 ring-accent' : 'border-line']">

          <div class="flex justify-between items-start mb-2">
            <div class="flex-1 min-w-0 pr-3">
              <div class="flex flex-wrap items-center gap-1.5 mb-1">
                <span class="text-[10px] font-black uppercase tracking-wider text-accent bg-accent/10 px-2 py-0.5 rounded">{{ part.brand || labels.general }}</span>
                <span v-if="part.stock <= (part.min_stock || 5)" class="text-[10px] font-black text-danger bg-danger/10 px-2 py-0.5 rounded flex items-center gap-1">
                  <AlertTriangle :size="10" /> {{ labels.lowStockBadge }}
                </span>
              </div>
              <div class="flex items-start gap-1.5 mt-1">
              <!-- 报价模式下的内联勾选框 -->
              <div v-if="isQuoteMode" class="mt-0.5 shrink-0 w-5 h-5 rounded-full flex items-center justify-center border transition-colors" :class="selectedQuoteIds.includes(part.id) ? 'bg-accent border-accent text-white' : 'border-line text-transparent'">
                <Check :size="12" stroke-width="3" />
              </div>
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

      <!-- ========== 3. 补货 Tab ========== -->
      <div v-else-if="activeTab === 'restock'" class="px-5 mt-4 space-y-3">
        <div class="bg-info/10 border border-info/30 p-3 rounded-xl mb-3 text-xs text-info">
          <p class="font-bold">{{ labels.restockTitle }}</p>
          <p class="mt-1">{{ labels.restockHint }}</p>
        </div>
        <div v-if="restockLoading" class="py-20 text-center">
          <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        </div>
        <div v-else-if="restockList.length === 0" class="text-center py-10 text-muted text-xs">{{ labels.restockHealthy }}</div>
        <template v-else>
          <div v-for="part in restockList" :key="part.id" class="bg-surface rounded-xl p-4 border border-line shadow-sm flex items-center gap-3">
          <input type="checkbox" v-model="selectedRestockIds" :value="part.id" class="w-5 h-5 rounded border-line-strong text-accent" />
          <div class="flex-1 min-w-0">
            <h3 class="font-bold text-sm text-primary truncate">{{ part.name }}</h3>
            <p class="text-xs font-mono text-muted">{{ part.oem }}</p>
            <p class="text-xs text-danger font-bold mt-1">{{ labels.stock }}: {{ part.current_stock }}</p>
          </div>
          <div class="text-right">
            <p class="text-[10px] text-muted uppercase">{{ labels.suggested }}</p>
            <p class="text-sm font-bold text-accent">+{{ part.suggested_qty }}</p>
          </div>
          </div>
        </template>
        <ListEndHint :has-data="restockList.length > 0" />
        <div v-if="selectedRestockIds.length > 0" class="fixed bottom-[calc(80px+env(safe-area-inset-bottom))] inset-x-4 z-50">
          <button @click="generatePurchaseOrder" class="w-full py-3.5 bg-accent text-white font-bold rounded-xl shadow-xl flex items-center justify-center gap-2 active:scale-95 transition-transform">
            {{ labels.generateOrder }} ({{ selectedRestockIds.length }})
          </button>
        </div>
      </div>

      <!-- 悬浮新增按钮 -->
      <Teleport to="body">
        <button v-if="activeTab === 'list' && !isQuoteMode" @click="openCreateForm" data-testid="btn-add-part" class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform">
          <Plus :size="24" />
        </button>
      </Teleport>

      <!-- 🌟 报价模式底部悬浮栏 (通过 Teleport 固定在最顶层) -->
      <Teleport to="body">
        <div v-if="isQuoteMode" class="fixed bottom-[calc(80px+env(safe-area-inset-bottom))] inset-x-4 z-[999]">
          <button @click="openQuoteClientModal" :disabled="selectedQuoteIds.length === 0" class="w-full py-4 bg-accent text-white font-bold rounded-2xl shadow-2xl shadow-accent/30 flex items-center justify-center gap-2 active:scale-95 transition-transform disabled:opacity-50 disabled:active:scale-100">
            <FileText :size="20" />
            Generar Cotización ({{ selectedQuoteIds.length }})
          </button>
        </div>
      </Teleport>

      <!-- 🌟 报价单：输入客户名弹窗 -->
      <Teleport to="body">
        <div v-if="showQuoteClientModal" class="fixed inset-0 z-[200] flex items-center justify-center bg-black/60 px-4" @click.self="showQuoteClientModal = false">
          <div class="bg-surface w-full max-w-sm rounded-3xl p-5 shadow-2xl">
                      <h3 class="font-bold text-lg text-primary mb-1">{{ $tv("Datos del Cliente") }}</h3>
          <p class="text-[11px] text-muted mb-3">{{ $tv('Busca un cliente o escribe uno nuevo') }}</p>
          
          <!-- 已选客户显示 -->
          <div class="mb-3 px-1">
            <span class="text-[10px] font-bold text-muted uppercase">{{ $tv("Cliente seleccionado:") }}</span>
            <p class="text-sm font-bold text-accent mt-0.5 truncate">{{ quoteClientName || $tv('Cliente General') }}</p>
          </div>

          <div class="relative mb-3">
            <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input 
              v-model="quoteClientSearch" 
              @input="handleQuoteClientSearch"
              type="text" 
              :placeholder="$tv('Nombre, código o teléfono...')"
              class="w-full bg-surface-raised border border-line rounded-xl pl-9 pr-4 py-2.5 text-sm outline-none" 
            />
            <div v-if="isLoadingClients" class="absolute right-3 top-1/2 -translate-y-1/2">
              <div class="w-4 h-4 border-2 border-accent/30 border-t-accent rounded-full animate-spin"></div>
            </div>
          </div>

          <!-- 客户列表 -->
          <div class="max-h-[30vh] overflow-y-auto mb-4 bg-surface border border-line rounded-xl divide-y divide-line">
            <div v-if="quoteClientList.length === 0 && !isLoadingClients" class="p-4 text-center text-xs text-muted"> {{ $tv('No se encontraron clientes') }} </div>
            <button 
              v-for="c in quoteClientList" 
              :key="c.id" 
              @click="selectQuoteClient(c)"
              class="w-full text-left px-4 py-3 hover:bg-surface-muted active:bg-surface-muted transition-colors flex items-center justify-between"
              :class="quoteClientName === c.name ? 'bg-accent/10' : ''"
            >
              <div>
                <p class="text-sm font-bold text-primary truncate max-w-[200px]">{{ c.name }}</p>
                <p class="text-[10px] text-muted">{{ c.client_code || 'S/N' }} · {{ c.phone || $tv('Sin teléfono') }}</p>
              </div>
              <Check v-if="quoteClientName === c.name" :size="16" class="text-accent" />
            </button>
          </div>
            <div class="flex gap-2">
              <button @click="showQuoteClientModal = false" class="flex-1 py-3 bg-surface-muted text-muted rounded-xl font-bold">{{ $tv("Cancelar") }}</button>
              <button @click="submitQuotation" :disabled="isGeneratingQuote" class="flex-1 py-3 bg-accent text-white rounded-xl font-bold flex justify-center items-center disabled:opacity-50">
                <span v-if="isGeneratingQuote" class="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
                <span v-else>Generar</span>
              </button>
            </div>
          </div>
        </div>
      </Teleport>

      <!-- 🌟 报价单：图片预览弹窗 -->
      <Teleport to="body">
        <div v-if="showQuoteImageModal" class="fixed inset-0 z-[250] flex flex-col items-center justify-center bg-black/80 backdrop-blur-sm p-4" @click.self="showQuoteImageModal = false">
          <div class="w-full max-w-sm bg-surface rounded-2xl p-4 flex flex-col items-center shadow-2xl">
            <h3 class="font-bold text-primary mb-1 text-sm">{{ $tv("Cotización Generada") }}</h3>
            <p class="text-[10px] text-muted mb-4 text-center">{{ $tv("Mantén presionada la imagen para guardarla o enviarla.") }}</p>
            <div class="w-full h-[60vh] bg-surface rounded-lg border border-line mb-4 overflow-hidden relative flex items-center justify-center">
              <div v-if="!quoteImageUrl" class="animate-spin w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent"></div>
              <img v-else :src="quoteImageUrl" alt="Cotización" class="w-full h-full object-contain" />
            </div>
            <div class="flex w-full gap-2">
              <a :href="quoteImageUrl" :download="`Cotizacion_${Date.now()}.png`" class="flex-1 py-3 bg-success text-white rounded-xl font-bold flex items-center justify-center gap-2 active:scale-95 transition-transform">
                <Download :size="18" /> {{ $tv('Descargar') }} </a>
              <button @click="showQuoteImageModal = false" class="flex-1 py-3 bg-surface-muted text-primary rounded-xl font-bold active:scale-95 transition-transform">{{ $tv("Cerrar") }}</button>
            </div>
          </div>
        </div>
      </Teleport>
    </div>

    <!-- 扫码组件 -->
    <MobileScannerModal :visible="showScanner" mode="single" @close="showScanner = false" @scan-success="handleScanSuccess" />

    <!-- 详情全屏页 -->
    <Teleport to="body">
      <div
        v-if="selectedPart"
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{ 
          transform: drawerMode === 'read' ? `translateX(${swipeX}px)` : 'translateX(0px)', 
          transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', 
          boxShadow: (drawerMode === 'read' && swipeX > 0) ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' 
        }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0 bg-surface">
          <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted active:scale-90 transition-transform"><ArrowLeft :size="20" class="text-primary" /></button>
          <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
          <div class="flex items-center gap-1">
            <button @click="openEditForm" data-testid="btn-edit-part" class="p-2 rounded-full text-accent hover:bg-accent/10 active:scale-90 transition-transform"><Edit3 :size="18" /></button>
            <button @click="confirmDelete" data-testid="btn-delete-part" class="p-2 rounded-full text-danger hover:bg-danger/10 active:scale-90 transition-transform"><Trash2 :size="18" /></button>
          </div>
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
                <div class="flex flex-col gap-1">
                  <!-- 防连点锁 -->
                  <button @click.stop="adjustStock(1)" :disabled="isAdjusting" class="w-7 h-7 bg-success/10 text-success rounded-md flex items-center justify-center active:scale-90 disabled:opacity-50"><Plus :size="14" /></button>
                  <button @click.stop="adjustStock(-1)" :disabled="isAdjusting" class="w-7 h-7 bg-danger/10 text-danger rounded-md flex items-center justify-center active:scale-90 disabled:opacity-50"><Minus :size="14" /></button>
                </div>
              </div>
            </div>
            <div class="bg-surface p-4 rounded-xl border border-line">
              <p class="text-[10px] font-bold text-muted uppercase">{{ labels.salePrice }}</p>
              <p class="text-2xl font-black font-mono text-success mt-1">{{ formatMoney(selectedPart.price) }}</p>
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

    <!-- 编辑全屏页 -->
    <Teleport to="body">
      <div
        v-if="drawerMode === 'create' || drawerMode === 'edit'"
        class="fixed inset-0 z-[150] flex flex-col bg-surface"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm active:opacity-50">{{ labels.cancel }}</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? labels.newProduct : labels.editProduct }}</h2>
          <button @click="savePart" data-testid="btn-save-part" class="text-accent font-bold text-sm active:opacity-50">{{ labels.save }}</button>
        </header>
        <div class="drawer-form-container flex-1 overflow-y-auto p-5 space-y-4 pb-24" @keydown="handleEnterToNext">
          <div class="border border-line rounded-xl p-3 bg-surface-raised space-y-2">
            <div class="flex items-center justify-between">
              <label class="text-xs font-bold text-muted uppercase tracking-wider">{{ labels.images }}</label>
              <span class="text-[11px] text-muted">{{ totalImages }}/{{ MAX_IMAGES }}</span>
            </div>
            <div class="grid grid-cols-3 gap-2">
              <!-- 已有图片 -->
              <div
                v-for="(img, idx) in existingImages"
                :key="'old-' + idx"
                class="relative aspect-square rounded-lg overflow-hidden border border-line bg-surface-muted"
              >
                <img :src="apiUrl(img)" :alt="'Imagen ' + (idx + 1)" class="w-full h-full object-cover" />
                <button
                  class="absolute top-1 right-1 w-6 h-6 rounded-full bg-black/60 text-white flex items-center justify-center active:scale-90"
                  :aria-label="labels.removeImage"
                  @click="removeExistingImage(idx)"
                ><X :size="12" /></button>
              </div>

              <!-- 新图预览 -->
              <div
                v-for="(src, idx) in newPreviews"
                :key="'new-' + idx"
                class="relative aspect-square rounded-lg overflow-hidden border border-accent/60 bg-surface-muted"
              >
                <img :src="src" :alt="'Nueva imagen ' + (idx + 1)" class="w-full h-full object-cover" />
                <button
                  class="absolute top-1 right-1 w-6 h-6 rounded-full bg-black/60 text-white flex items-center justify-center active:scale-90"
                  :aria-label="labels.removeNewImage"
                  @click="removeNewImage(idx)"
                ><X :size="12" /></button>
                <span class="absolute bottom-0 inset-x-0 bg-accent/85 text-white text-[9px] font-bold text-center py-0.5">{{ labels.newImage }}</span>
              </div>

              <!-- 添加入口 -->
              <label
                v-if="totalImages < MAX_IMAGES"
                class="aspect-square rounded-lg border-2 border-dashed border-line text-muted flex flex-col items-center justify-center gap-1 active:bg-surface-muted"
              >
                <ImagePlus :size="20" />
                <span class="text-[10px] font-bold">{{ labels.addImage }}</span>
                <input
                  type="file"
                  accept="image/*"
                  multiple
                  class="hidden"
                  @change="(e) => { addImageFiles(Array.from(e.target.files || [])); e.target.value = ''; }"
                />
              </label>
            </div>
            <p class="text-[10px] text-muted">{{ localizeTemplate(labels.maxImages, { n: MAX_IMAGES }) }}</p>
          </div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.oem }} *</label><input v-model="formData.oem" data-testid="input-part-oem" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.name }} *</label><input v-model="formData.name" data-testid="input-part-name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.brand }}</label><input v-model="formData.brand" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{ labels.stock }}</label>
            <input
              v-if="drawerMode === 'create'"
              v-model.number="formData.stock"
              data-testid="input-part-stock"
              type="number"
              min="0"
              step="1"
              class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none"
            />
            <div v-else class="w-full bg-surface-muted border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary">
              {{ Number(formData.stock || 0) }}
            </div>
            <p class="text-[10px] text-muted mt-1">{{ drawerMode === "create" ? labels.initialStockHint : labels.adjustStockHint }}</p>
          </div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.binLocation }}</label><input v-model="formData.bin_location" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>

          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{ labels.crossReferences }}</label>
            <input v-model="formData.cross_references" type="text" :placeholder="labels.crossReferencesPlaceholder" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" />
            <p class="text-[10px] text-muted mt-1">{{ labels.crossReferencesHint }}</p>
          </div>
          <div class="grid grid-cols-3 gap-2">
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.priceLabel }}</label><input v-model.number="formData.price" data-testid="input-part-price" type="number" step="0.01" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.costLabel }}</label><input v-model.number="formData.cost_price" type="number" step="0.01" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.tallerLabel }}</label><input v-model.number="formData.taller_price" type="number" step="0.01" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.mayorLabel }}</label><input v-model.number="formData.mayorista_price" type="number" step="0.01" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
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
import { useI18n, localizeReactive, localize, localizeTemplate } from "../composables/useI18n";
const { t } = useI18n();
import { ref, computed, onMounted, onUnmounted, watch } from 'vue';
import { Search, Package, Plus, Minus, ArrowLeft, Edit3, Trash2, ScanLine, X, XCircle, Boxes, AlertTriangle, FileText, Check, Download, ImagePlus } from 'lucide-vue-next';
import { apiFetch, apiUrl, readApiError } from "../utils/api";
import { compressImage } from "../utils/image";
import { useNotifications } from "../composables/useNotifications";
import MobileScannerModal from "./MobileScannerModal.vue";
import ListEndHint from "../components/ui/ListEndHint.vue";

const labels = localizeReactive({
  inventory: "Inventario", inventoryValue: "Valor del Inventario", alerts: "alertas",
  tabProducts: "Productos", tabAudit: "Auditoría", tabRestock: "Reposición",
  searchPlaceholder: "Buscar OEM, nombre o código...", productsCount: "productos",
  lowStockFilter: "Bajo Stock", lowStockBadge: "Bajo Stock", noProducts: "No hay productos registrados.",
  auditMode: "Modo Auditoría", auditHint: "Ingresa la cantidad real para calcular las diferencias.",
  systemStock: "Sistema", realPlaceholder: "Real", finishAudit: "Finalizar Auditoría",
  restockTitle: "Sugerencias de Reposición", restockHint: "Productos con stock bajo. Selecciónalos para generar una orden.",
  restockHealthy: "Inventario saludable, sin sugerencias.", suggested: "Sugerido", generateOrder: "Generar Orden",
  detailTitle: "Detalles del producto", salePrice: "Precio Venta", specialPrices: "Precios Especiales",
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

// 🌟 报价单模式状态
const isQuoteMode = ref(false);
const selectedQuoteIds = ref([]);
const showQuoteClientModal = ref(false);
const quoteClientName = ref("Cliente General");
// 🌟 新增：客户搜索与列表状态
const quoteClientSearch = ref("");
const quoteClientList = ref([]);
const isLoadingClients = ref(false);
let clientSearchTimeout = null;
const isGeneratingQuote = ref(false);
const showQuoteImageModal = ref(false);
const quoteImageUrl = ref("");

const restockList = ref([]);
const restockLoading = ref(false);
const selectedRestockIds = ref([]);

const selectedPart = ref(null);
const showScanner = ref(false);
const showImageZoom = ref(false);
const drawerMode = ref("read");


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
    if (pullDistance.value > 80) pullDistance.value = 80 + (pullDistance.value - 80) * 0.2;
  }
};

const onTouchEnd = () => {
  if (!isSwipingDown.value) return;
  isSwipingDown.value = false;
  if (pullDistance.value > 60) {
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
// 🌟 报价单逻辑
const toggleQuoteMode = () => {
  isQuoteMode.value = !isQuoteMode.value;
  selectedQuoteIds.value = [];
};

const handleCardClick = (part) => {
  if (isQuoteMode.value) {
    const index = selectedQuoteIds.value.indexOf(part.id);
    if (index > -1) {
      selectedQuoteIds.value.splice(index, 1);
    } else {
      selectedQuoteIds.value.push(part.id);
    }
  } else {
    openDetail(part);
  }
};

let fetchAbortController = null;

const fetchQuoteClients = async () => {
  isLoadingClients.value = true;
  
  // 如果上一次请求还没完成，取消它，防止搜索"123"时，先发出的"1"的结果覆盖了"123"的结果
  if (fetchAbortController) {
    fetchAbortController.abort();
  }
  fetchAbortController = new AbortController();

  try {
    const q = encodeURIComponent(quoteClientSearch.value.trim());
    const res = await apiFetch(`/api/clients/paginated?page=1&page_size=15&q=${q}&status=ALL`, {
      signal: fetchAbortController.signal
    });
    if (res.ok) {
      const data = await res.json();
      quoteClientList.value = data.items;
    }
  } catch (e) {
    // 忽略被取消的请求错误
  } finally {
    isLoadingClients.value = false;
    fetchAbortController = null;
  }
};

const handleQuoteClientSearch = () => {
  if (clientSearchTimeout) clearTimeout(clientSearchTimeout);
  clientSearchTimeout = setTimeout(() => {
    fetchQuoteClients();
  }, 300);
};

const selectQuoteClient = (client) => {
  quoteClientName.value = client.name;
  quoteClientSearch.value = ""; // 清空搜索框，让输入框显示已选的名字
};

const openQuoteClientModal = () => {
  if (selectedQuoteIds.value.length === 0) return;
  quoteClientName.value = "Cliente General";
  quoteClientSearch.value = "";
  showQuoteClientModal.value = true;
  fetchQuoteClients(); // 打开时默认拉取
};

const submitQuotation = async () => {
  if (isGeneratingQuote.value) return;
  isGeneratingQuote.value = true;

  try {
    // 1. 组装商品明细
    const selectedParts = parts.value.filter(p => selectedQuoteIds.value.includes(p.id));
    const items = selectedParts.map(p => ({
      oem: p.oem,
      name: p.name,
      brand: p.brand || "GENERAL",
      price: p.price, // 默认取零售价，如有需要可扩展选择级别
      quantity: 1 // 移动端报价暂时默认每个商品数量为 1，后续可加数量修改器
    }));

    // 2. 调生成接口
    const res = await apiFetch("/api/quotations/generate", {
      method: "POST",
      body: JSON.stringify({
        client_name: quoteClientName.value.trim() || "Cliente General",
        items: items
      })
    });

    if (!res.ok) throw new Error(t("common_ext.genQuoteFailed"));
    const data = await res.json();
    const qNo = data.quotation_no;

    // 3. 调图片下载接口获取 PNG
    const imgRes = await apiFetch(`/api/quotation/image/download?quotation_no=${qNo}`);
    if (!imgRes.ok) throw new Error(t("common_ext.fetchImageFailed"));
    
    const blob = await imgRes.blob();
    if (quoteImageUrl.value) URL.revokeObjectURL(quoteImageUrl.value);
    quoteImageUrl.value = URL.createObjectURL(blob);

    showQuoteClientModal.value = false;
    showQuoteImageModal.value = true;
    
    // 清理选中状态
    toggleQuoteMode();
    
  } catch (e) {
    console.error(e);
    showToast(localize("Error al generar cotización"), "error");
  } finally {
    isGeneratingQuote.value = false;
  }
};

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

watch(activeTab, (newTab) => {
  // 🌟 切换 Tab 时，强制退出报价模式
  isQuoteMode.value = false;
  selectedQuoteIds.value = [];
  
  realStocks.value = {};
  if (newTab === "restock") {
    fetchRestockSuggestions();
    return;
  }
  fetchParts(true);
});

// ====== 补货 ======
const fetchRestockSuggestions = async () => {
  restockLoading.value = true;
  try {
    const res = await apiFetch("/api/procurement/suggestions");
    if (res.ok) restockList.value = await res.json();
  } finally {
    restockLoading.value = false;
  }
};

const generatePurchaseOrder = async () => {
  if (selectedRestockIds.value.length === 0) return;
  try {
    const items = restockList.value
      .filter(p => selectedRestockIds.value.includes(p.id))
      .map(p => {
        const cPrice = Number(p.cost_price) > 0 ? Number(p.cost_price) : (Number(p.unit_price) * 0.7 || 0.01);
        return {
          part_id: p.id, oem: p.oem, name: p.name,
          quantity: Math.max(1, p.suggested_qty),
          unit_price: Number(cPrice.toFixed(2))
        };
      });
    const res = await apiFetch("/api/purchase-orders", {
      method: "POST",
      body: JSON.stringify({ supplier_name: "Proveedor General", items }),
    });
    if (res.ok) {
      showToast(`Orden generada para ${selectedRestockIds.value.length} productos`);
      selectedRestockIds.value = [];
      activeTab.value = "list";
    } else {
      showToast(`Error al generar PO: ${await readApiError(res)}`);
    }
  } catch (e) {
    showToast(t.common_extra.networkError);
  }
};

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

// ====== 详情 / 编辑 / 删除 ======
const openDetail = (part) => { selectedPart.value = part; drawerMode.value = "read"; };

const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0, touchStartY = 0;

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedPart.value = null;
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

const formData = ref({});
const MAX_IMAGES = 5;
const existingImages = ref([]);   // 已有图片路径
const newFiles = ref([]);         // 待上传文件（已压缩）
const newPreviews = ref([]);      // 新图本地预览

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

const totalImages = computed(() => existingImages.value.length + newPreviews.value.length);

const openCreateForm = () => {
  formData.value = { oem: "", name: "", brand: "", stock: 0, bin_location: "", cross_references: "", price: 0, cost_price: 0, taller_price: 0, mayorista_price: 0 };
  existingImages.value = [];
  newFiles.value = [];
  newPreviews.value.forEach((u) => URL.revokeObjectURL(u));
  newPreviews.value = [];
  drawerMode.value = "create";
};

const openEditForm = () => {
  formData.value = { ...selectedPart.value };
  existingImages.value = parseImages(selectedPart.value.image_url);
  newFiles.value = [];
  newPreviews.value.forEach((u) => URL.revokeObjectURL(u));
  newPreviews.value = [];
  drawerMode.value = "edit";
};

const closeForm = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

const addImageFiles = async (files) => {
  if (!files.length) return;
  const room = MAX_IMAGES - totalImages.value;
  if (room <= 0) {
    showToast(`Máximo ${MAX_IMAGES} imágenes`, "error");
    return;
  }
  const accepted = files.filter((f) => f.type.startsWith("image/")).slice(0, room);
  if (files.filter((f) => f.type.startsWith("image/")).length > room) {
    showToast(`Solo ${accepted.length} imagen(es) añadida(s): límite ${MAX_IMAGES}`, "error");
  }
  for (const f of accepted) {
    const optimized = await compressImage(f);
    newFiles.value.push(optimized);
    newPreviews.value.push(URL.createObjectURL(optimized));
  }
};

const removeNewImage = (idx) => {
  const url = newPreviews.value[idx];
  if (url) URL.revokeObjectURL(url);
  newPreviews.value.splice(idx, 1);
  newFiles.value.splice(idx, 1);
};

const removeExistingImage = (idx) => {
  existingImages.value.splice(idx, 1);
};

const adjustStock = async (delta) => {
  if (!selectedPart.value || isAdjusting.value) return;
  const newStock = Number(selectedPart.value.stock) + delta;
  if (newStock < 0) return;
  
  isAdjusting.value = true;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}`, { method: "PUT", body: JSON.stringify({ ...selectedPart.value, stock: newStock }) });
    if (res.ok) {
      const updated = await res.json();
      selectedPart.value = updated;
      const local = parts.value.find(p => p.id === updated.id);
      if (local) local.stock = updated.stock;
      showToast(`Stock: ${newStock}`);
    }
  } catch (e) { 
    showToast(t.common_extra.updateError); 
  } finally {
    isAdjusting.value = false;
  }
};

const savePart = async () => {
  if (!formData.value.oem || !formData.value.name) return showToast(t.parts_extra.oemNameRequired);
  const isCreate = drawerMode.value === "create";
  const f = formData.value;
  const payload = {
    oem: f.oem,
    name: f.name,
    brand: f.brand || "GENERAL",
    category: f.category || "General",
    stock: isCreate ? Math.max(0, Number(f.stock ?? 0)) : Number(f.stock ?? 0),
    price: String(f.price ?? 0),
    cost_price: String(f.cost_price ?? 0),
    taller_price: String(f.taller_price ?? 0),
    mayorista_price: String(f.mayorista_price ?? 0),
    tax_rate: String(f.tax_rate ?? 0.16),
    bin_location: f.bin_location || "Estante A-1",
    cross_references: f.cross_references || "",
  };
  if (f.base_unit) payload.base_unit = f.base_unit;
  if (f.packaging_unit) payload.packaging_unit = f.packaging_unit;
  if (f.packaging_qty) payload.packaging_qty = Number(f.packaging_qty);

  const url = isCreate ? "/api/parts/json" : `/api/parts/${f.id}/json`;
  const method = isCreate ? "POST" : "PUT";
  try {
    const res = await apiFetch(url, { method, body: JSON.stringify(payload) });
    if (!res.ok) {
      showToast(`Error: ${await readApiError(res)}`);
      return;
    }
    const data = await res.json();
    const partId = isCreate ? data.id : f.id;

    // 图片：keep_paths（保留旧图） + 新上传
    const originalCount = isCreate ? 0 : parseImages(f.image_url || "").length;
    const removed = !isCreate && existingImages.value.length !== originalCount;
    if (partId && (newFiles.value.length > 0 || removed)) {
      const fd = new FormData();
      newFiles.value.forEach((file) => fd.append("files", file));
      fd.append("keep_paths", JSON.stringify(isCreate ? [] : existingImages.value));
      const imgRes = await apiFetch(`/api/parts/${partId}/images`, { method: "POST", body: fd });
      if (!imgRes.ok) showToast(`Error: ${await readApiError(imgRes)}`);
    }

    showToast(isCreate ? localize("Producto creado") : localize("Producto actualizado"));
    newPreviews.value.forEach((u) => URL.revokeObjectURL(u));
    newPreviews.value = [];
    newFiles.value = [];
    drawerMode.value = "read";
    if (selectedPart.value) selectedPart.value = null;
    fetchParts(true);
  } catch (e) {
    showToast(t.common_extra.networkError);
  }
};

const confirmDelete = async () => {
  if (!confirm(t.parts_extra.confirmDelete)) return;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}`, { method: "DELETE" });
    if (res.ok) {
      showToast(t.parts_extra.deleted);
      selectedPart.value = null;
      fetchParts(true);
    }
  } catch (e) { showToast(t.common_extra.networkError); }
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
  if (drawerMode.value === 'read' || drawerMode.value === 'create' || drawerMode.value === 'edit') {
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
    isSwiping.value = true;
  }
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
    // 🌟 核心修复：根据当前模式智能判断返回层级
    if (drawerMode.value === 'edit' || drawerMode.value === 'create') {
      closeForm(); // 从编辑退回到详情
    } else {
      closeDetail(); // 从详情退回到列表
    }
  } else {
    swipeX.value = 0;
  }
};


const keyboardHeight = ref(0);
const onViewportResize = () => {
  if (!window.visualViewport) return;
  const diff = window.innerHeight - window.visualViewport.height;
  keyboardHeight.value = diff > 100 ? diff : 0;
};
onMounted(() => { window.visualViewport?.addEventListener('resize', onViewportResize); });
onUnmounted(() => { window.visualViewport?.removeEventListener('resize', onViewportResize); });



// 🌟 按回车自动聚焦当前容器内的下一个输入框
const handleEnterToNext = (e) => {
  if (e.key !== 'Enter') return;
  const target = e.target;
  if (target.tagName !== 'INPUT' && target.tagName !== 'SELECT') return;
  
  e.preventDefault(); 
  const container = target.closest('.drawer-form-container');
  if (!container) return;
  
  const focusable = Array.from(container.querySelectorAll('input, select'))
    .filter(el => !el.disabled && el.offsetParent !== null);
    
  const index = focusable.indexOf(target);
  if (index > -1 && index < focusable.length - 1) {
    focusable[index + 1].focus();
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
