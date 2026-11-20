<template>
  <div class="space-y-2">


    <div class="pb-2">
      <nav class="flex flex-wrap gap-2" aria-:label="$tv('Product and inventory sections')">
        <button
          v-if="canViewParts"
          type="button"
          data-testid="product-inventory-tab-products"
          :aria-current="activeSection === 'products' ? 'page' : undefined"
          @click="activeSection = 'products'"
          :class="tabClass('products')"
        >
          {{ $tv("Productos") }}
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
          {{ $tv("Ajustes de Cantidad") }}
        </button>
        
        <button
          v-if="canManageInventory"
          type="button"
          :aria-current="activeSection === 'price-adjust' ? 'page' : undefined"
          @click="activeSection = 'price-adjust'"
          :class="tabClass('price-adjust')"
        >
          {{ $tv("Ajustes de Precios") }}
        </button>
        <button
          v-if="canViewParts"
          type="button"
          :aria-current="activeSection === 'categories' ? 'page' : undefined"
          @click="activeSection = 'categories'"
          :class="tabClass('categories')"
        >
          {{ $tv("Departamentos") }}
        </button>
        <button
          v-if="canViewParts"
          type="button"
          :aria-current="activeSection === 'units' ? 'page' : undefined"
          @click="activeSection = 'units'"
          :class="tabClass('units')"
        >
          {{ $tv("Unidades") }}
        </button>
<button
          v-if="canViewTransactions"
          type="button"
          data-testid="nav-transactions"
          :aria-current="activeSection === 'transactions' ? 'page' : undefined"
          @click="activeSection = 'transactions'"
          :class="tabClass('transactions')"
        >
          {{ $tv("Movimientos") }}
        </button>
        <button
          v-if="canManageAudit"
          type="button"
          data-testid="product-inventory-tab-history"
          :aria-current="activeSection === 'history' ? 'page' : undefined"
          @click="activeSection = 'history'"
          :class="tabClass('history')"
        >
          {{ $tv("Historial") }}
        </button>
      </nav>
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

    <PriceAdjustView
      v-else-if="activeSection === 'price-adjust' && canManageInventory"
      :partsList="partsList"
      :searchQuery="searchQuery"
      :selectedBrand="selectedBrand"
    />

    <InventoryStockLedger
      v-else-if="activeSection === 'ledger' && canViewParts"
      :parts="partsList"
      :categoriesList="categoriesList"
      :can-manage-inventory="canAdjustStock"
      @open-batch-modal="openBatchModal"
    />

    <InventoryAuditView
      v-else-if="activeSection === 'audit' && canManageAudit"
      :categoriesList="categoriesList"
    />

    <InventoryHistoryView
      v-else-if="activeSection === 'history' && canManageAudit"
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
import PriceAdjustView from "./parts/PriceAdjustView.vue";
import { onMounted, ref } from 'vue';
import { usePermissions } from '../composables/usePermissions';
import BatchInventoryModal from './BatchInventoryModal.vue';
import InventoryAuditView from './InventoryAuditView.vue';
import InventoryHistoryView from './InventoryHistoryView.vue';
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
const canAdjustStock =
  hasPermission('parts:manage') || hasPermission('parts:stock_adjust');
const canManageAudit = hasPermission('parts:view') && canAdjustStock;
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
  'border rounded-lg px-4 py-2 text-sm font-bold transition-all mx-1',
  activeSection.value === section
    ? 'border-accent text-accent bg-accent/5 shadow-sm'
    : 'border-transparent text-muted hover:text-primary hover:bg-surface-raised',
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