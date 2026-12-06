<template>
  <div class="w-full min-w-0 space-y-6">


    <div class="pb-2">
      <div class="w-full min-w-0 overflow-x-auto">
        <AppSegmented
          :model-value="activeSection"
          :items="inventoryTabs"
          size="md"
          :aria-label="$tv('Product and inventory sections')"
          @update:model-value="activeSection = $event"
        />
      </div>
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
import { computed, onMounted, ref } from 'vue';
import { usePermissions } from '../composables/usePermissions';
import { localize } from '../composables/useI18n';
import BatchInventoryModal from './BatchInventoryModal.vue';
import InventoryAuditView from './InventoryAuditView.vue';
import InventoryHistoryView from './InventoryHistoryView.vue';
import InventoryStockLedger from './InventoryStockLedger.vue';
import PartsView from './PartsView.vue';
import TransactionsView from './TransactionsView.vue';
import AppSegmented from './ui/AppSegmented.vue';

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

const inventoryTabs = computed(() => {
  const items = [];
  if (canViewParts) {
    items.push({ value: 'products', label: localize('Productos'), testId: 'product-inventory-tab-products' });
    items.push({ value: 'ledger', label: localize('Movimientos'), testId: 'product-inventory-tab-ledger' });
  }
  if (canManageAudit) {
    items.push({ value: 'audit', label: localize('Ajustes de Cantidad'), testId: 'product-inventory-tab-audit' });
  }
  if (canManageInventory) {
    items.push({ value: 'price-adjust', label: localize('Ajustes de Precios'), testId: 'product-inventory-tab-price-adjust' });
  }
  if (canViewParts) {
    items.push({ value: 'categories', label: localize('Departamentos'), testId: 'product-inventory-tab-categories' });
    items.push({ value: 'units', label: localize('Unidades'), testId: 'product-inventory-tab-units' });
  }
  if (canViewTransactions) {
    items.push({ value: 'transactions', label: localize('Movimientos'), testId: 'nav-transactions' });
  }
  if (canManageAudit) {
    items.push({ value: 'history', label: localize('Historial'), testId: 'product-inventory-tab-history' });
  }
  return items;
});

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

const openTransactions = () => {
  activeSection.value = 'transactions';
  emit('load-transactions');
};

onMounted(() => {
  fetchCategories();
  if (activeSection.value === 'transactions') emit('load-transactions');
});
</script>