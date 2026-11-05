<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line flex flex-col gap-4">
      
      <!-- 标题 -->
      <h1 class="text-xl font-black text-primary flex items-center gap-2">
        <Package :size="22" class="text-accent" /> 
        {{ labels.inventory }}
      </h1>

      <!-- 库存资产看板（固有色主卡，保留渐变） -->
      <div class="bg-gradient-to-br from-emerald-500 to-teal-600 rounded-2xl p-4 shadow-lg flex items-center justify-between relative overflow-hidden">
        <div class="absolute -right-4 -top-4 w-24 h-24 bg-white/10 rounded-full blur-2xl"></div>
        <div class="absolute -right-2 -bottom-4 w-16 h-16 bg-white/10 rounded-full blur-xl"></div>
        
        <div class="relative z-10">
          <p class="text-xs font-bold text-white/80 uppercase tracking-widest">{{ labels.inventoryValue }}</p>
          <h2 class="text-3xl font-black text-white font-mono tabular-nums mt-1">
            <span class="text-lg opacity-80">$</span> {{ formatMoney(inventoryStats.value) }}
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

      <!-- 分段控制器 (Tabs) -->
      <div class="flex bg-surface-muted p-1 rounded-xl">
        <button @click="activeTab = 'list'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all', activeTab === 'list' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabProducts }}</button>
        <button @click="activeTab = 'audit'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all', activeTab === 'audit' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabAudit }}</button>
        <button @click="activeTab = 'restock'" :class="['flex-1 py-2 text-xs font-bold rounded-lg transition-all', activeTab === 'restock' ? 'bg-surface shadow-sm text-primary' : 'text-muted']">{{ labels.tabRestock }}</button>
      </div>
      
      <!-- 搜索与扫码 -->
      <div v-if="activeTab !== 'restock'" class="flex items-center gap-2">
        <div class="relative flex-1">
          <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input v-model="searchQuery" type="text" :placeholder="labels.searchPlaceholder" class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-3 text-sm outline-none shadow-sm" />
        </div>
        <button @click="showScanner = true" class="w-12 h-12 bg-accent text-white rounded-xl flex items-center justify-center active:scale-95 shadow-md shadow-accent/20 shrink-0">
          <ScanLine :size="22" />
        </button>
      </div>
    </div>

    <!-- ==================== 1. 商品列表 Tab ==================== -->
    <div v-if="activeTab === 'list'" class="px-5 mt-4 space-y-3">
      <div class="flex justify-between items-center mb-3 mt-2 px-1">
        <span class="text-xs font-bold text-muted">{{ filteredParts.length }} {{ labels.productsCount }}</span>
        <button @click="showLowStock = !showLowStock" class="px-3 py-1.5 rounded-lg border text-[11px] font-bold transition-colors flex items-center gap-1" :class="showLowStock ? 'bg-warning/15 border-warning/40 text-warning' : 'bg-surface border-line text-muted'">
          <AlertTriangle :size="12" /> {{ labels.lowStockFilter }}
        </button>
      </div>
      <div v-for="part in filteredParts" :key="part.id" @click="openDetail(part)" data-testid="part-card" class="bg-surface rounded-2xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer flex flex-col mb-3">
        <div class="flex justify-between items-start mb-2">
          <div class="flex-1 min-w-0 pr-3">
            <div class="flex flex-wrap items-center gap-1.5 mb-1">
              <span class="text-[10px] font-black uppercase tracking-wider text-accent bg-accent/10 px-2 py-0.5 rounded">{{ part.brand || labels.general }}</span>
              <span v-if="part.stock <= (part.min_stock || 5)" class="text-[10px] font-black text-danger bg-danger/10 px-2 py-0.5 rounded flex items-center gap-1">
                <AlertTriangle :size="10" /> {{ labels.lowStockBadge }}
              </span>
            </div>
            <h3 class="font-bold text-sm text-primary leading-tight line-clamp-2">{{ part.name }}</h3>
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
            <p class="text-sm font-black font-mono text-primary mt-0.5">${{ Number(part.price || 0).toFixed(2) }}</p>
          </div>
          <div>
            <p class="text-[9px] text-muted font-bold uppercase">{{ labels.taller }}</p>
            <p class="text-sm font-black font-mono text-info mt-0.5" :class="{'opacity-40': !part.taller_price}">
              ${{ Number(part.taller_price || part.price || 0).toFixed(2) }}
            </p>
          </div>
          <div>
            <p class="text-[9px] text-muted font-bold uppercase">{{ labels.mayor }}</p>
            <p class="text-sm font-black font-mono text-success mt-0.5" :class="{'opacity-40': !part.mayorista_price}">
              ${{ Number(part.mayorista_price || part.price || 0).toFixed(2) }}
            </p>
          </div>
        </div>
      </div>
      <ListEndHint :has-data="filteredParts.length > 0" />
    </div>

    <!-- ==================== 2. 盘点 Tab ==================== -->
    <div v-else-if="activeTab === 'audit'" class="px-5 mt-4 pb-24 space-y-3">
      <div class="bg-warning/10 border border-warning/30 p-3 rounded-xl mb-3 text-xs">
        <p class="font-bold text-warning">{{ labels.auditMode }}</p>
        <p class="text-warning/80 mt-1">{{ labels.auditHint }}</p>
      </div>
      <div v-for="part in auditList" :key="part.id" class="bg-surface rounded-xl p-4 border border-line shadow-sm">
        <div class="flex justify-between items-center">
          <div class="flex-1 min-w-0 pr-3">
            <h3 class="font-bold text-sm text-primary truncate">{{ part.name }}</h3>
            <p class="text-xs font-mono text-muted">{{ part.oem }}</p>
            <p class="text-xs text-muted mt-1">{{ labels.systemStock }}: <span class="font-bold">{{ part.stock }}</span></p>
          </div>
          <div class="w-24 shrink-0 flex flex-col items-center gap-1">
            <input v-model.number="part.realStock" type="number" min="0" @keyup.enter="submitSingleAudit(part)" :placeholder="labels.realPlaceholder" class="w-full bg-surface-raised border border-line rounded-lg px-2 py-1.5 text-sm text-center font-bold outline-none" />
            
            <!-- 差异显示 -->
            <p v-if="part.realStock !== null && part.realStock !== undefined && part.realStock !== part.stock" class="text-[10px] font-bold" :class="part.realStock > part.stock ? 'text-success' : 'text-danger'">
              {{ part.realStock > part.stock ? '+' : '' }}{{ part.realStock - part.stock }}
            </p>
            
            <!-- 行内保存按钮 -->
            <button 
              v-if="part.realStock !== null && part.realStock !== undefined && part.realStock !== part.stock"
              @click="submitSingleAudit(part)"
              :disabled="isSubmittingAudit[part.id]"
              class="w-full py-1.5 bg-success text-white rounded-lg text-xs font-bold shadow-sm active:scale-95 transition-transform disabled:opacity-50"
            >
              {{ isSubmittingAudit[part.id] ? '...' : labels.save }}
            </button>
          </div>
        </div>
      </div>
      <ListEndHint :has-data="auditList.length > 0" />
      
      <!-- 悬浮固定底部的保存按钮 -->

    </div>

    <!-- ==================== 3. 补货 Tab ==================== -->
    <div v-else-if="activeTab === 'restock'" class="px-5 mt-4 space-y-3">
      <div class="bg-info/10 border border-info/30 p-3 rounded-xl mb-3 text-xs text-info">
        <p class="font-bold">{{ labels.restockTitle }}</p>
        <p class="mt-1">{{ labels.restockHint }}</p>
      </div>
      <div v-if="restockList.length === 0" class="text-center py-10 text-muted text-xs">{{ labels.restockHealthy }}</div>
      <div v-for="part in restockList" :key="part.id" class="bg-surface rounded-xl p-4 border border-line shadow-sm flex items-center gap-3">
        <input type="checkbox" v-model="selectedRestockIds" :value="part.id" class="w-5 h-5 rounded border-line-strong text-accent" />
        <div class="flex-1 min-w-0">
          <h3 class="font-bold text-sm text-primary truncate">{{ part.name }}</h3>
          <p class="text-xs font-mono text-muted">{{ part.oem }}</p>
          <p class="text-xs text-danger font-bold mt-1">{{ labels.stock }}: {{ part.stock }}</p>
        </div>
        <div class="text-right">
          <p class="text-[10px] text-muted uppercase">{{ labels.suggested }}</p>
          <p class="text-sm font-bold text-accent">+{{ Math.max(10 - part.stock, 5) }}</p>
        </div>
      </div>
      <div v-if="selectedRestockIds.length > 0" class="fixed bottom-[calc(80px+env(safe-area-inset-bottom))] inset-x-4 z-50">
        <button @click="generatePurchaseOrder" class="w-full py-3.5 bg-accent text-white font-bold rounded-xl shadow-xl flex items-center justify-center gap-2">
          {{ labels.generateOrder }} ({{ selectedRestockIds.length }})
        </button>
      </div>
    </div>

    <!-- 右下角悬浮新增按钮 -->
    <button v-if="activeTab === 'list'" @click="openCreateForm" data-testid="btn-add-part" class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform">
      <Plus :size="24" />
    </button>

    <!-- 扫码组件挂载 -->
    <MobileScannerModal :visible="showScanner" mode="single" @close="showScanner = false" @scan-success="handleScanSuccess" />

    <!-- ==================== 详情全屏页 (Teleport) ==================== -->
    <Teleport to="body">
      <div 
        v-if="selectedPart && drawerMode === 'read'" 
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0 bg-surface">
          <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted"><ArrowLeft :size="20" class="text-primary" /></button>
          <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
          <div class="flex items-center gap-1">
            <button @click="openEditForm" data-testid="btn-edit-part" class="p-2 rounded-full text-accent hover:bg-accent/10"><Edit3 :size="18" /></button>
            <button @click="confirmDelete" data-testid="btn-delete-part" class="p-2 rounded-full text-danger hover:bg-danger/10"><Trash2 :size="18" /></button>
          </div>
        </header>

        <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24">
          <div class="w-full aspect-[4/3] bg-surface-muted rounded-xl border border-line flex items-center justify-center overflow-hidden cursor-pointer" @click="showImageZoom = true">
            <img v-if="selectedPart.image_url" :src="apiUrl(selectedPart.image_url)" class="w-full h-full object-contain" />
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
                  <button @click.stop="adjustStock(1)" class="w-7 h-7 bg-success/10 text-success rounded-md flex items-center justify-center"><Plus :size="14" /></button>
                  <button @click.stop="adjustStock(-1)" class="w-7 h-7 bg-danger/10 text-danger rounded-md flex items-center justify-center"><Minus :size="14" /></button>
                </div>
              </div>
            </div>
            <div class="bg-surface p-4 rounded-xl border border-line">
              <p class="text-[10px] font-bold text-muted uppercase">{{ labels.salePrice }}</p>
              <p class="text-2xl font-black font-mono text-success mt-1">${{ Number(selectedPart.price || 0).toFixed(2) }}</p>
            </div>
          </div>
          
          <div class="bg-surface rounded-xl border border-line overflow-hidden">
            <h3 class="text-[11px] font-bold text-muted uppercase p-3 bg-surface-raised border-b border-line">{{ labels.specialPrices }}</h3>
            <div class="divide-y divide-line">
              <div class="p-3 flex justify-between text-xs"><span class="font-bold text-primary">{{ labels.taller }}</span><span class="font-mono font-bold text-info">${{ Number(selectedPart.taller_price || 0).toFixed(2) }}</span></div>
              <div class="p-3 flex justify-between text-xs"><span class="font-bold text-primary">{{ labels.mayor }}</span><span class="font-mono font-bold text-success">${{ Number(selectedPart.mayorista_price || 0).toFixed(2) }}</span></div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 编辑全屏页 (Teleport) ==================== -->
    <Teleport to="body">
      <div 
        v-if="drawerMode === 'create' || drawerMode === 'edit'" 
        class="fixed inset-0 z-[150] flex flex-col bg-surface"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">{{ labels.cancel }}</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? labels.newProduct : labels.editProduct }}</h2>
          <button @click="savePart" data-testid="btn-save-part" class="text-accent font-bold text-sm">{{ labels.save }}</button>
        </header>
        
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24">
          <div class="flex flex-col items-center justify-center border-2 border-dashed border-line rounded-xl p-4 bg-surface-raised relative">
            <button v-if="imagePreview" @click="removeImage" class="absolute top-2 right-2 w-6 h-6 bg-danger text-white rounded-full flex items-center justify-center z-10"><XCircle :size="14" /></button>
            <img v-if="imagePreview" :src="imagePreview" class="w-32 h-32 object-cover rounded-lg mb-2 shadow-sm" />
            <Package v-else :size="48" class="text-muted mb-2" />
            <label class="cursor-pointer bg-accent/10 text-accent font-bold text-xs px-4 py-2 rounded-lg">
              {{ labels.photoUpload }}
              <input type="file" accept="image/*" capture="environment" class="hidden" @change="handleImageUpload" />
            </label>
          </div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.oem }} *</label><input v-model="formData.oem" data-testid="input-part-oem" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.name }} *</label><input v-model="formData.name" data-testid="input-part-name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.brand }}</label><input v-model="formData.brand" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.stock }}</label><input v-model.number="formData.stock" data-testid="input-part-stock" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.binLocation }}</label><input v-model="formData.bin_location" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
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
      <div v-if="showImageZoom && selectedPart?.image_url" class="fixed inset-0 z-[200] flex items-center justify-center bg-black/90 backdrop-blur-sm p-4" @click="showImageZoom = false">
        <img :src="apiUrl(selectedPart.image_url)" class="max-w-full max-h-full object-contain rounded-lg" />
        <button class="absolute top-10 right-5 p-3 text-white bg-white/10 rounded-full"><XCircle :size="24" /></button>
      </div>
    </Teleport>

    <!-- 轻提示 (Toast) -->
    <Teleport to="body">
      <Transition name="slide-down">
        <div v-if="toastMsg" class="fixed top-12 left-1/2 -translate-x-1/2 z-[99999] text-white text-sm font-bold px-6 py-2.5 rounded-full shadow-lg flex items-center gap-2 transition-colors w-max max-w-[90vw]" :class="toastType === 'error' ? 'bg-danger' : 'bg-success'">
          <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path></svg>
          <span class="whitespace-nowrap">{{ toastMsg }}</span>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, onUnmounted } from 'vue';

// 监听移动端软键盘高度
const keyboardHeight = ref(0);
const onViewportResize = () => {
  if (!window.visualViewport) return;
  const diff = window.innerHeight - window.visualViewport.height;
  // 如果高度差大于 100px，说明弹出了键盘
  keyboardHeight.value = diff > 100 ? diff : 0;
};
import { Search, Package, Plus, Minus, ArrowLeft, Edit3, Trash2, ScanLine, XCircle, Boxes, AlertTriangle } from "lucide-vue-next";
import { apiFetch, apiUrl } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import MobileScannerModal from "./MobileScannerModal.vue";
import ListEndHint from "../components/ui/ListEndHint.vue";

// 临时硬编码文案（下一步接入 useI18n 后统一替换为 t.xxx）
const labels = {
  inventory: "Inventario",
  inventoryValue: "Valor del Inventario",
  alerts: "alertas",
  tabProducts: "Productos",
  tabAudit: "Auditoría",
  tabRestock: "Reposición",
  searchPlaceholder: "Buscar OEM, nombre o código...",
  productsCount: "productos",
  lowStockFilter: "Bajo Stock",
  lowStockBadge: "Bajo Stock",
  noProducts: "No hay productos registrados.",
  auditMode: "Modo Auditoría",
  auditHint: "Ingresa la cantidad real para calcular las diferencias.",
  systemStock: "Sistema",
  realPlaceholder: "Real",
  finishAudit: "Finalizar Auditoría",
  restockTitle: "Sugerencias de Reposición",
  restockHint: "Productos con stock bajo. Selecciónalos para generar una orden.",
  restockHealthy: "Inventario saludable, sin sugerencias.",
  suggested: "Sugerido",
  generateOrder: "Generar Orden",
  detailTitle: "Detalles del producto",
  salePrice: "Precio Venta",
  specialPrices: "Precios Especiales",
  newProduct: "Nuevo Producto",
  editProduct: "Editar Producto",
  cancel: "Cancelar",
  save: "Guardar",
  photoUpload: "Tomar Foto / Subir",
  oem: "OEM",
  name: "Nombre",
  brand: "Marca",
  stock: "Stock",
  binLocation: "Ubicación",
  priceLabel: "Precio Venta ($)",
  costLabel: "Costo ($)",
  tallerLabel: "Taller ($)",
  mayorLabel: "Mayorista ($)",
  regular: "Regular",
  taller: "Taller",
  mayor: "Mayor",
  general: "GENERAL",
};

const { showSuccessModal } = useNotifications();

// 顶部轻盈气泡提示 (Toast)
const toastMsg = ref("");
const toastType = ref("success");
let toastTimer = null;
const showToast = (msg, type = "success") => {
  toastMsg.value = msg;
  toastType.value = type;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastMsg.value = ""; }, 2500);
};

const activeTab = ref("list");
const parts = ref([]);

const formatMoney = (val) => {
  return Number(val || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
};

const inventoryStats = computed(() => {
  let totalValue = 0;
  let lowStockCount = 0;
  
  parts.value.forEach(p => {
    const stock = Number(p.stock) || 0;
    const cost = Number(p.cost_price) || (Number(p.price) * 0.7) || 0;
    totalValue += stock * cost;
    
    if (stock <= (Number(p.min_stock) || 5) && stock > 0) {
      lowStockCount++;
    }
  });
  
  return {
    value: totalValue,
    total: parts.value.length,
    lowStock: lowStockCount
  };
});
const searchQuery = ref("");
const isLoading = ref(true);
const selectedPart = ref(null);
const showLowStock = ref(false);
const showScanner = ref(false);
const showImageZoom = ref(false);

const auditList = ref([]);
const restockList = ref([]);
const selectedRestockIds = ref([]);

const drawerMode = ref("read");

const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0;
let touchStartY = 0;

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

  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY)) {
    if (touchStartX < 50) {
      swipeX.value = Math.pow(deltaX, 1.05);
    }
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
  window.visualViewport?.addEventListener('resize', onViewportResize);
  window.addEventListener('touchstart', onGlobalTouchStart, { passive: true });
  window.addEventListener('touchmove', onGlobalTouchMove, { passive: false });
  window.addEventListener('touchend', onGlobalTouchEnd, { passive: true });
  fetchParts();
});

onUnmounted(() => {
  window.visualViewport?.removeEventListener('resize', onViewportResize);
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd);
});

const formData = ref({});
const imagePreview = ref(null);
const selectedFile = ref(null);

watch(activeTab, (newTab) => {
  if (newTab === 'audit') {
    auditList.value = parts.value.map(p => ({ ...p, realStock: null }));
  } else if (newTab === 'restock') {
    restockList.value = parts.value.filter(p => Number(p.stock) <= 10);
  }
});

const getStockClass = (stock) => Number(stock) <= 0 ? "text-danger" : Number(stock) < 10 ? "text-warning" : "text-success";

const filteredParts = computed(() => {
  let result = parts.value;
  if (showLowStock.value) result = result.filter(p => Number(p.stock) <= 10);
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(p => p.name.toLowerCase().includes(q) || p.oem.toLowerCase().includes(q));
  }
  return result;
});

const fetchParts = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch("/api/parts");
    if (res.ok) parts.value = await res.json();
  } finally { isLoading.value = false; }
};

const handleScanSuccess = (barcode) => {
  searchQuery.value = barcode;
  showScanner.value = false;
};

const isSubmittingAudit = ref({}); // 记录每行的防连点状态

const submitSingleAudit = async (part) => {
  if (isSubmittingAudit.value[part.id]) return;
  
  const val = Number(part.realStock);
  // 1. 前端拦截非法输入
  if (isNaN(val) || val < 0) {
    return showToast("El stock no puede ser negativo", "error");
  }
  if (val === Number(part.stock)) {
    part.realStock = null; // 相等就不提交了，直接清空输入
    return;
  }

  // 2. 开启防连点
  isSubmittingAudit.value[part.id] = true;
  
  try {
    const items = [{ part_id: part.id, actual_stock: val, reason: "Mobile Audit" }];
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      body: JSON.stringify({ items })
    });
    if (res.ok) {
      showToast("Guardado");
      part.stock = val;
      part.realStock = null;
      await fetchParts();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error al guardar', "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    // 3. 释放防连点
    isSubmittingAudit.value[part.id] = false;
  }
};

const submitAudit = async () => {
  const changed = auditList.value.filter(p => p.realStock !== null && p.realStock !== undefined && p.realStock !== p.stock);
  if (changed.length === 0) return showSuccessModal("Sin cambios");
  
  try {
    const items = changed.map(p => ({
      part_id: p.id,
      actual_stock: Number(p.realStock),
      reason: "Mobile Audit"
    }));
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      body: JSON.stringify({ items })
    });
    if (res.ok) {
      const data = await res.json();
      showSuccessModal(data.message || `Auditoría guardada: ${changed.length} ajustes`);
      activeTab.value = 'list';
      await fetchParts();
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || 'Desconocido'}`);
    }
  } catch (e) {
    showSuccessModal("Error de red");
  }
};

const generatePurchaseOrder = async () => {
  if (selectedRestockIds.value.length === 0) return;
  try {
    const items = restockList.value
      .filter(p => selectedRestockIds.value.includes(p.id))
      .map(p => ({
        part_id: p.id,
        quantity: Math.max(10 - p.stock, 5),
        cost_price: p.cost_price || 0
      }));
      
    const payload = {
      supplier_name: "Proveedor General",
      items
    };
    
    const res = await apiFetch("/api/purchase-orders", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      showSuccessModal(`Orden generada para ${selectedRestockIds.value.length} productos`);
      selectedRestockIds.value = [];
      activeTab.value = 'list';
    } else {
      const err = await res.json();
      showSuccessModal(`Error al generar PO: ${err.detail || 'Desconocido'}`);
    }
  } catch (e) {
    showSuccessModal("Error de red");
  }
};

const openDetail = (part) => {
  selectedPart.value = part;
  drawerMode.value = "read";
};

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedPart.value = null;
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

const openCreateForm = () => {
  formData.value = { oem: "", name: "", brand: "", stock: 1, bin_location: "", price: 0, cost_price: 0, taller_price: 0, mayorista_price: 0 };
  imagePreview.value = null;
  selectedFile.value = null;
  drawerMode.value = "create";
};

const openEditForm = () => {
  formData.value = { ...selectedPart.value };
  imagePreview.value = selectedPart.value.image_url ? apiUrl(selectedPart.value.image_url) : null;
  selectedFile.value = null;
  drawerMode.value = "edit";
};

const closeForm = () => { 
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

const handleImageUpload = (e) => {
  const file = e.target.files[0];
  if (!file) return;
  selectedFile.value = file;
  imagePreview.value = URL.createObjectURL(file);
};

const removeImage = () => {
  imagePreview.value = null;
  selectedFile.value = null;
  formData.value.image_url = "";
};

const adjustStock = async (delta) => {
  if (!selectedPart.value) return;
  const newStock = Number(selectedPart.value.stock) + delta;
  if (newStock < 0) return;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}`, { method: "PUT", body: JSON.stringify({ ...selectedPart.value, stock: newStock }) });
    if (res.ok) {
      const updated = await res.json();
      selectedPart.value = updated;
      await fetchParts();
      showSuccessModal(`Stock: ${newStock}`);
    }
  } catch (e) { showSuccessModal("Error al actualizar"); }
};

const savePart = async () => {
  if (!formData.value.oem || !formData.value.name) return showSuccessModal("OEM y Nombre son obligatorios");
  const isCreate = drawerMode.value === "create";
  const url = isCreate ? "/api/parts" : `/api/parts/${formData.value.id}`;
  const method = isCreate ? "POST" : "PUT";

  const formPayload = new FormData();
  Object.keys(formData.value).forEach((key) => {
    if (formData.value[key] !== null && formData.value[key] !== undefined) formPayload.append(key, formData.value[key]);
  });
  if (selectedFile.value) formPayload.append("files", selectedFile.value);

  try {
    const res = await apiFetch(url, { method, body: formPayload });
    if (res.ok) {
      showSuccessModal(isCreate ? "Producto creado" : "Producto actualizado");
      drawerMode.value = "read";
      if (selectedPart.value) selectedPart.value = null;
      await fetchParts();
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || "Desconocido"}`);
    }
  } catch (e) { showSuccessModal("Error de red"); }
};

const confirmDelete = async () => {
  if (!confirm("¿Eliminar este producto?")) return;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}`, { method: "DELETE" });
    if (res.ok) { showSuccessModal("Producto eliminado"); selectedPart.value = null; await fetchParts(); }
  } catch (e) { showSuccessModal("Error de red"); }
};
</script>
<style scoped>
.slide-down-enter-active {
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}
.slide-down-leave-active {
  transition: all 0.2s ease-in;
}
.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translate(-50%, -30px);
}
</style>
