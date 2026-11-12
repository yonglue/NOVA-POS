<template>
  <div class="space-y-5">
    <!-- 页面大标题 -->
    <div class="mb-6 flex items-center justify-between">
      <div>
        <h1 class="text-2xl font-black text-primary flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-blue-500"><path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>
          {{ $tv('Inventario') }}
        </h1>
        <p class="text-sm text-muted mt-1">{{ $tv('Gestiona el catálogo, existencias y movimientos.') }}</p>
      </div>
    </div>

    <div class="border-b border-line">
      <nav class="flex flex-wrap gap-2" aria-label="Product and inventory sections">
        <button
          v-if="canViewParts"
          type="button"
          data-testid="product-inventory-tab-products"
          :aria-current="activeSection === 'products' ? 'page' : undefined"
          @click="activeSection = 'products'"
          :class="tabClass('products')"
        >
          {{ $tv("Catálogo") }}
        </button>
        <button
          v-if="canViewParts"
          type="button"
          data-testid="product-inventory-tab-ledger"
          :aria-current="activeSection === 'ledger' ? 'page' : undefined"
          @click="activeSection = 'ledger'"
          :class="tabClass('ledger')"
        >
          {{ $tv("Existencias") }}
        </button>
        <button
          v-if="canManageAudit"
          type="button"
          data-testid="product-inventory-tab-audit"
          :aria-current="activeSection === 'audit' ? 'page' : undefined"
          @click="activeSection = 'audit'"
          :class="tabClass('audit')"
        >
          {{ $tv("Ajustes") }}
        </button>
        <button
          v-if="canViewParts"
          type="button"
          @click="activeSection = 'categories'"
          :class="tabClass('categories')"
        >
          {{ $tv("Categorías") }}
        </button>
        <button
          v-if="canViewParts"
          type="button"
          @click="activeSection = 'units'"
          :class="tabClass('units')"
        >
          {{ $tv("Unidades") }}
        </button>
      </nav>
    </div>

    <!-- 🚨 修改点：将按钮组靠左紧挨，并预留右侧空间给总值 -->
    <div
      v-if="activeSection === 'ledger' && canManageInventory"
      class="flex items-center justify-between w-full mb-4"
    >
      <!-- 左侧：批量按钮组 -->
      <div class="flex items-center gap-3">
        <button
          type="button"
          data-testid="batch-stock-in"
          class="rounded-xl bg-emerald-600 px-5 py-3 text-sm font-bold text-white shadow-sm transition-colors hover:bg-emerald-700"
          @click="openBatchModal('IN')"
        >
          {{ $tv("Carga masiva") }}
        </button>
        <button
          type="button"
          data-testid="batch-stock-out"
          class="rounded-xl bg-amber-600 px-5 py-3 text-sm font-bold text-white shadow-sm transition-colors hover:bg-amber-700"
          @click="openBatchModal('OUT')"
        >
          {{ $tv("Descarga masiva") }}
        </button>
      </div>

      <!-- 右侧：为了把总值提上来，我们在这里预留一个插槽，或者如果你把总值代码拿出来了，就放这里 -->
      <!-- <div id="total-value-container"></div> -->
    </div>

    <PartsView
      v-if="activeSection === 'products' && canViewParts"
      :parts-list="partsList"
      :search-query="searchQuery"
      :selected-brand="selectedBrand"
      :brands-list="brandsList"
      :bcv-rate="bcvRate"
      @update:dirty="emit('update:dirty', $event)"
      @update:searchQuery="emit('update:searchQuery', $event)"
      @update:selectedBrand="emit('update:selectedBrand', $event)"
      @open-add-modal="emit('open-add-modal')"
      @open-gallery="(images, index) => emit('open-gallery', images, index)"
      @delete-part="emit('delete-part', $event)"
      @refresh-data="emit('refresh-data')"
    />

    <CategoriesView
      v-else-if="activeSection === 'categories' && canViewParts"
    />

    <UnitsView
      v-else-if="activeSection === 'units' && canViewParts"
    />

    <InventoryStockLedger
      v-else-if="activeSection === 'ledger' && canViewParts"
      :parts="partsList"
      :categoriesList="categoriesList"
    />

    <InventoryAuditView
      v-else-if="activeSection === 'audit' && canManageAudit"
      :categoriesList="categoriesList"
    />

    <TransactionsView
      v-else-if="activeSection === 'transactions' && canViewTransactions"
      :transactions-list="transactionsList"
      :meta="transactionsMeta"
      :categoriesList="categoriesList"
      @export-transactions="emit('export-transactions', $event)"
      @open-tx-modal="emit('open-tx-modal')"
      @delete-tx="emit('delete-tx', $event)"
      @change-tab="emit('change-tab', $event)"
      @change-page="emit('change-page', $event)"
      @search-change="emit('search-change', $event)"
    />

    <BatchInventoryModal
      v-if="batchDirection"
      :direction="batchDirection"
      @close="batchDirection = null"
      @submitted="handleBatchSubmitted"
    />
  </div>
</template>

<script setup>
import { apiFetch } from "../utils/api";
import CategoriesView from "./parts/CategoriesView.vue";
import UnitsView from "./parts/UnitsView.vue";
import { onMounted, ref } from 'vue';
import { usePermissions } from '../composables/usePermissions';
import BatchInventoryModal from './BatchInventoryModal.vue';
import InventoryAuditView from './InventoryAuditView.vue';
import InventoryStockLedger from './InventoryStockLedger.vue';
import PartsView from './PartsView.vue';
import TransactionsView from './TransactionsView.vue';

const props = defineProps({
  partsList: { type: Array, default: () => [] },
  searchQuery: { type: String, default: '' },
  selectedBrand: { type: String, default: 'ALL' },
  brandsList: { type: Array, default: () => [] },
  bcvRate: { type: Number, default: 0 },
  transactionsList: { type: Array, default: () => [] },
  transactionsMeta: { type: Object, default: () => ({}) },
});

const emit = defineEmits([
  'update:dirty',
  'update:searchQuery',
  'update:selectedBrand',
  'open-add-modal',
  'open-gallery',
  'delete-part',
  'refresh-data',
  'export-transactions',
  'open-tx-modal',
  'delete-tx',
  'change-tab',
  'change-page',
  'search-change',
  'load-transactions',
]);

const { hasPermission } = usePermissions();
const canViewParts = hasPermission('parts:view');
const canManageInventory = hasPermission('parts:manage');
const canManageAudit =
  hasPermission('parts:view') && hasPermission('parts:manage');
const canViewTransactions = hasPermission('transactions:history');

const categoriesList = ref([]);
const fetchCategories = async () => {
  try {
    const res = await apiFetch("/api/categories");
    if (res.ok) {
      categoriesList.value = await res.json();
    }
  } catch (e) {
    console.error("Error fetching categories", e);
  }
};

const activeSection = ref(
  canViewParts
    ? 'products'
    : canViewTransactions
      ? 'transactions'
      : canManageAudit
        ? 'audit'
        : 'products',
);
const batchDirection = ref(null);

const openBatchModal = (direction) => {
  batchDirection.value = direction;
};

const handleBatchSubmitted = () => {
  emit('refresh-data');
  if (canViewTransactions) emit('load-transactions');
};

const tabClass = (section) => [
  'border-b-2 px-4 py-3 text-sm font-bold transition-colors',
  activeSection.value === section
    ? 'border-accent text-accent dark:text-accent'
    : 'border-transparent text-muted hover:text-primary',
];

const openTransactions = () => {
  activeSection.value = 'transactions';
  emit('load-transactions');
};

onMounted(() => {
  fetchCategories();
  if (activeSection.value === 'transactions') emit('load-transactions');
});
</script>