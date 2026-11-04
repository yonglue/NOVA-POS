<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line">
      <h1 class="text-lg font-bold text-primary mb-3 flex items-center gap-1.5">
        <Package :size="18" class="text-accent" /> Inventario
      </h1>
      <div class="relative">
        <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Buscar OEM o nombre..."
          class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-2.5 text-sm outline-none focus:border-accent transition-colors"
        />
      </div>
    </div>

    <!-- 商品列表 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
    </div>

    <div v-else class="px-5 mt-4 space-y-3">
      <div
        v-for="part in filteredParts"
        :key="part.id"
        @click="openDetail(part)"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex justify-between items-start">
          <div class="flex-1 min-w-0 pr-3">
            <span class="text-[10px] font-bold text-accent bg-accent/10 px-2 py-0.5 rounded">
              {{ part.brand || "GENERAL" }}
            </span>
            <h3 class="font-bold text-sm text-primary mt-2 truncate">{{ part.name }}</h3>
            <p class="text-xs font-mono text-muted mt-0.5">{{ part.oem }}</p>
          </div>
          <div class="text-right shrink-0">
            <p class="text-[10px] font-bold text-muted uppercase tracking-wider">Stock</p>
            <p class="text-xl font-black font-mono tabular-nums" :class="getStockClass(part.stock)">
              {{ part.stock }}
            </p>
          </div>
        </div>
      </div>
      <div v-if="filteredParts.length === 0" class="text-center py-10 text-muted text-xs">
        No hay productos registrados.
      </div>
    </div>

    <!-- 右下角悬浮新增按钮 -->
    <button
      @click="openCreateForm"
      class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform"
    >
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情面板 (Teleport) ==================== -->
    <Teleport to="body">
      <div v-if="selectedPart && drawerMode === 'read'" class="fixed inset-0 z-[100] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" @click="selectedPart = null"></div>
        
        <div 
          class="relative w-full h-[90vh] bg-surface-raised rounded-t-3xl flex flex-col overflow-hidden shadow-2xl z-[10000]"
          :style="{ transform: `translateY(${dragY}px)`, transition: isDragging ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', touchAction: 'none' }"
          @pointerdown="onPointerDown"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointercancel="onPointerUp"
        >
          <!-- 拖拽条 -->
          <div class="w-full flex justify-center py-2 shrink-0 absolute top-0 inset-x-0 z-20 cursor-pointer" @click="selectedPart = null">
            <div class="w-12 h-1.5 bg-slate-300 dark:bg-slate-600 rounded-full"></div>
          </div>

          <header class="px-5 pt-6 pb-4 flex items-center justify-between border-b border-line bg-surface shrink-0 z-10">
            <button @click="selectedPart = null" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors">
              <ArrowLeft :size="20" class="text-primary" />
            </button>
            <h2 class="font-bold text-sm text-primary">Detalles del producto</h2>
            <div class="flex items-center gap-1">
              <button @click="openEditForm(selectedPart)" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors">
                <Edit3 :size="18" />
              </button>
              <button @click="confirmDelete" class="p-2 rounded-full text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 transition-colors">
                <Trash2 :size="18" />
              </button>
            </div>
          </header>

          <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24">
            <!-- 图片与基本信息 -->
            <div class="w-full aspect-square bg-surface rounded-xl border border-line flex items-center justify-center overflow-hidden">
              <img v-if="selectedPart.image_url" :src="apiUrl(selectedPart.image_url)" class="w-full h-full object-cover" />
              <Package v-else :size="64" class="text-slate-200" />
            </div>

            <div>
              <div class="flex items-center gap-2 mb-2">
                <span class="text-xs font-bold text-accent bg-accent/10 px-2 py-0.5 rounded">{{ selectedPart.brand || "GENERAL" }}</span>
                <span class="text-xs font-bold text-muted bg-surface-muted px-2 py-0.5 rounded">{{ selectedPart.category || 'Sin categoria' }}</span>
              </div>
              <h1 class="text-xl font-black text-primary">{{ selectedPart.name }}</h1>
              <p class="text-sm font-mono text-muted mt-1">{{ selectedPart.oem }}</p>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div class="bg-surface p-4 rounded-xl border border-line">
                <p class="text-[10px] font-bold text-muted uppercase">Cantidad en stock</p>
                <p class="text-2xl font-black font-mono mt-1" :class="getStockClass(selectedPart.stock)">{{ selectedPart.stock }}</p>
              </div>
              <div class="bg-surface p-4 rounded-xl border border-line">
                <p class="text-[10px] font-bold text-muted uppercase">Precio Venta (USD)</p>
                <p class="text-2xl font-black font-mono text-emerald-600 dark:text-emerald-400 mt-1">${{ Number(selectedPart.price || 0).toFixed(2) }}</p>
              </div>
              <div class="bg-surface p-4 rounded-xl border border-line">
                <p class="text-[10px] font-bold text-muted uppercase">Costo (USD)</p>
                <p class="text-xl font-bold font-mono text-muted mt-1">${{ Number(selectedPart.cost_price || 0).toFixed(2) }}</p>
              </div>
              <div class="bg-surface p-4 rounded-xl border border-line">
                <p class="text-[10px] font-bold text-muted uppercase">Ubicación</p>
                <p class="text-xl font-bold font-mono text-primary mt-1">{{ selectedPart.bin_location || "-" }}</p>
              </div>
            </div>

            <!-- 历史流水 -->
            <div class="space-y-3">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider ml-1">Historial de Movimientos</h3>
              <div v-if="productHistory.length === 0" class="text-center py-6 text-xs text-muted bg-surface rounded-xl border border-line">Sin movimientos</div>
              <div v-for="tx in productHistory" :key="tx.id" class="bg-surface rounded-xl p-3 border border-line flex justify-between items-center">
                <div>
                  <p class="text-xs font-bold text-primary">{{ tx.type === 'IN' ? 'Entrada' : 'Salida' }}</p>
                  <p class="text-[10px] text-muted font-mono mt-0.5">{{ tx.timestamp }}</p>
                </div>
                <p class="text-sm font-black font-mono" :class="tx.type === 'IN' ? 'text-emerald-500' : 'text-rose-500'">
                  {{ tx.type === 'IN' ? '+' : '-' }}{{ tx.quantity }}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 新增/编辑表单 (Teleport) ==================== -->
    <Teleport to="body">
      <div v-if="drawerMode === 'create' || drawerMode === 'edit'" class="fixed inset-0 z-[100] flex flex-col bg-surface">
        <header class="px-5 py-4 flex items-center justify-between border-b border-line bg-surface shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">Cancelar</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? 'Nuevo Producto' : 'Editar Producto' }}</h2>
          <button @click="savePart" class="text-accent font-bold text-sm">Guardar</button>
        </header>
        
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24 bg-surface-raised">
          <!-- 拍照上传区 -->
          <div class="flex flex-col items-center justify-center border-2 border-dashed border-line rounded-xl p-4 bg-surface relative">
            <img v-if="imagePreview" :src="imagePreview" class="w-32 h-32 object-cover rounded-lg mb-2 shadow-sm" />
            <Package v-else :size="48" class="text-muted mb-2" />
            <label class="cursor-pointer bg-accent/10 text-accent font-bold text-xs px-4 py-2 rounded-lg">
              Tomar Foto / Subir
              <input type="file" accept="image/*" capture="environment" class="hidden" @change="handleImageUpload" />
            </label>
          </div>

          <div>
            <label class="block text-xs font-semibold text-muted mb-1">OEM *</label>
            <input v-model="formData.oem" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm font-mono outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Nombre *</label>
            <input v-model="formData.name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Marca</label>
            <input v-model="formData.brand" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Stock</label>
              <input v-model.number="formData.stock" type="number" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Ubicación</label>
              <input v-model="formData.bin_location" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Precio Venta ($)</label>
              <input v-model.number="formData.price" type="number" step="0.01" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Costo ($)</label>
              <input v-model.number="formData.cost_price" type="number" step="0.01" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { Search, Package, Plus, ArrowLeft, Edit3, Trash2 } from "lucide-vue-next";
import { apiFetch, apiUrl } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useI18n } from "../composables/useI18n";

const { t } = useI18n();
const { showSuccessModal } = useNotifications();

const parts = ref([]);
const searchQuery = ref("");
const isLoading = ref(true);
const selectedPart = ref(null);
const productHistory = ref([]);

const drawerMode = ref("read"); // read | create | edit
const formData = ref({});
const imagePreview = ref(null);
const selectedFile = ref(null);

// 手势拖拽
const dragY = ref(0);
const isDragging = ref(false);
let startY = 0;

const onPointerDown = (e) => {
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  const scrollContainer = e.currentTarget.querySelector('.overflow-y-auto');
  if (scrollContainer && scrollContainer.scrollTop > 0) return;
  startY = e.clientY;
  isDragging.value = true;
};
const onPointerMove = (e) => {
  if (!isDragging.value) return;
  const diff = e.clientY - startY;
  if (diff > 0) {
    dragY.value = diff;
    if (e.cancelable) e.preventDefault();
  }
};
const onPointerUp = () => {
  if (!isDragging.value) return;
  isDragging.value = false;
  if (dragY.value > 100) selectedPart.value = null;
  dragY.value = 0;
};

const getStockClass = (stock) => {
  const s = Number(stock || 0);
  if (s <= 0) return "text-rose-500";
  if (s < 10) return "text-amber-500";
  return "text-emerald-500";
};

const filteredParts = computed(() => {
  let result = parts.value;
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(
      (p) => p.name.toLowerCase().includes(q) || p.oem.toLowerCase().includes(q)
    );
  }
  return result.sort((a, b) => a.name.localeCompare(b.name));
});

const fetchParts = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch("/api/parts");
    if (res.ok) parts.value = await res.json();
  } finally {
    isLoading.value = false;
  }
};

const openDetail = async (part) => {
  selectedPart.value = part;
  dragY.value = 0;
  drawerMode.value = "read";
  productHistory.value = [];
  
  // 简单拉取一下流水记录
  try {
    const res = await apiFetch("/api/transactions?page=1&page_size=50");
    if (res.ok) {
      const data = await res.json();
      productHistory.value = (data.items || []).filter(
        (tx) => tx.part_oem === part.oem
      );
    }
  } catch (e) {}
};

const openCreateForm = () => {
  formData.value = { oem: "", name: "", brand: "", stock: 1, bin_location: "", price: 0, cost_price: 0 };
  imagePreview.value = null;
  selectedFile.value = null;
  drawerMode.value = "create";
};

const openEditForm = (part) => {
  formData.value = { ...part };
  imagePreview.value = part.image_url ? apiUrl(part.image_url) : null;
  selectedFile.value = null;
  drawerMode.value = "edit";
};

const closeForm = () => {
  drawerMode.value = "read";
};

const handleImageUpload = (e) => {
  const file = e.target.files[0];
  if (!file) return;
  selectedFile.value = file;
  imagePreview.value = URL.createObjectURL(file);
};

const savePart = async () => {
  if (!formData.value.oem || !formData.value.name) return showSuccessModal("OEM y Nombre son obligatorios");
  
  const isCreate = drawerMode.value === "create";
  const url = isCreate ? "/api/parts" : `/api/parts/${formData.value.id}`;
  const method = isCreate ? "POST" : "PUT";

  // 使用 FormData 以便上传图片
  const formPayload = new FormData();
  Object.keys(formData.value).forEach((key) => {
    if (formData.value[key] !== null && formData.value[key] !== undefined) {
      formPayload.append(key, formData.value[key]);
    }
  });
  if (selectedFile.value) {
    formPayload.append("files", selectedFile.value);
  }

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
  } catch (e) {
    showSuccessModal("Error de red");
  }
};

const confirmDelete = async () => {
  if (!confirm("¿Está seguro de eliminar este producto?")) return;
  try {
    const res = await apiFetch(`/api/parts/${selectedPart.value.id}`, { method: "DELETE" });
    if (res.ok) {
      showSuccessModal("Producto eliminado");
      selectedPart.value = null;
      await fetchParts();
    } else {
      showSuccessModal("Error al eliminar");
    }
  } catch (e) {
    showSuccessModal("Error de red");
  }
};

onMounted(() => {
  fetchParts();
});
</script>
