<template>
  <div ref="rootRef" class="w-full min-w-0 space-y-5">

    <div class="pb-2">
      <div class="flex items-center justify-between gap-3">
        <div class="min-w-0 flex-1 overflow-x-auto">
          <AppSegmented
            :model-value="activeSection"
            :items="inventoryTabs"
            size="md"
            :aria-label="$tv('Product and inventory sections')"
            @update:model-value="activeSection = $event"
          />
        </div>
        <AppButton
          v-if="activeSection === 'products' && canViewParts && canManageInventory"
          variant="secondary"
          size="md"
          :icon="Layers"
          class="shrink-0"
          data-testid="inventory-bulk-create-btn"
          @click="bulkModalVisible = true"
        >
          {{ $tv("Crear productos en lote") }}
        </AppButton>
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
      @open-tx-modal="openIndividualMovement"
      @open-gallery="(images, index) => emit('open-gallery', images, index)"
      @delete-part="emit('delete-part', $event)"
      @refresh-data="emit('refresh-data')"
    />

    <ConfiguracionView
      v-else-if="activeSection === 'configuracion' && (canViewParts || canManageInventory)"
    />

    <PriceAdjustView
      v-else-if="activeSection === 'price-adjust' && canManageInventory"
      :parts-list="partsList"
      :search-query="searchQuery"
      :selected-brand="selectedBrand"
    />

    <InventoryStockLedger
      v-else-if="activeSection === 'ledger' && canViewParts"
      ref="inventoryLedgerRef"
      @refresh-data="handleInventoryRefresh"
    />

    <InventoryAuditView
      v-else-if="activeSection === 'audit' && canManageAudit"
      :categoriesList="categoriesList"
    />

    <InventoryHistoryView
      v-else-if="activeSection === 'history' && canViewParts"
    />

    <StockTransfersView
      v-else-if="activeSection === 'transfers' && (canViewParts || canAdjustStock)"
      :parts-list="partsList"
      @refresh-data="emit('refresh-data')"
    />

    <WarehouseLowStockView
      v-else-if="activeSection === 'low-stock' && canViewParts"
    />

    <TransactionsView
      v-else-if="!FEATURES.unifiedInventoryHistory && activeSection === 'transactions' && canViewTransactions"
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

    <BulkCreateProductsModal
      v-if="bulkModalVisible"
      v-model:visible="bulkModalVisible"
      :existing-parts="partsList"
      :categories="categoriesList"
      @created="handleBulkCreated"
    />
  </div>
</template>

<script setup>
import { apiFetch } from "../utils/api";
import { Layers } from "lucide-vue-next";
import { FEATURES } from "../config/features";
import { computed, defineAsyncComponent, nextTick, onMounted, ref, watch } from 'vue';
import { usePermissions } from '../composables/usePermissions';
import { localize } from '../composables/useI18n';
import { useInventoryChanged } from '../composables/useInventorySync';
import AppSegmented from './ui/AppSegmented.vue';
import AppButton from './ui/AppButton.vue';
const ConfiguracionView = defineAsyncComponent(() => import('./ConfiguracionView.vue'));
const InventoryAuditView = defineAsyncComponent(() => import('./InventoryAuditView.vue'));
const InventoryHistoryView = defineAsyncComponent(() => import('./InventoryHistoryView.vue'));
const InventoryStockLedger = defineAsyncComponent(() => import('./InventoryStockLedger.vue'));
const StockTransfersView = defineAsyncComponent(() => import('./StockTransfersView.vue'));
const WarehouseLowStockView = defineAsyncComponent(() => import('./reports/WarehouseLowStockView.vue'));
const PartsView = defineAsyncComponent(() => import('./PartsView.vue'));
const PriceAdjustView = defineAsyncComponent(() => import('./parts/PriceAdjustView.vue'));
const TransactionsView = defineAsyncComponent(() => import('./TransactionsView.vue'));
const BulkCreateProductsModal = defineAsyncComponent(() => import('./parts/BulkCreateProductsModal.vue'));

defineProps({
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
    items.push({ value: 'ledger', label: localize('Cargar y descargar'), testId: 'product-inventory-tab-ledger' });
  }
  if (canManageAudit) {
    items.push({ value: 'audit', label: localize('Conteo físico'), testId: 'product-inventory-tab-audit' });
  }
  if (!FEATURES.unifiedInventoryHistory && canViewTransactions) {
    items.push({ value: 'transactions', label: localize('Movimientos de inventario'), testId: 'nav-transactions' });
  }
  if (canManageInventory) {
    items.push({ value: 'price-adjust', label: localize('Ajustes de Precios'), testId: 'product-inventory-tab-price-adjust' });
  }
  if (canViewParts || canAdjustStock) {
    items.push({ value: 'transfers', label: localize('Traslados'), testId: 'product-inventory-tab-transfers' });
  }
  if (canViewParts) {
    items.push({ value: 'low-stock', label: localize('Alertas de stock'), testId: 'product-inventory-tab-low-stock' });
  }
  // 流水页签读的是 /api/inventory/transactions，必须有 transactions:history；
  // 否则只有 parts:view 的只读账号点进来会被 403 弹“权限不足”。
  if (canViewParts && canViewTransactions) {
    items.push({ value: 'history', label: localize('Movimientos'), testId: 'product-inventory-tab-history' });
  }
  if (canViewParts || canManageInventory) {
    items.push({ value: 'configuracion', label: localize('Configuración'), testId: 'product-inventory-tab-configuracion' });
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
    : !FEATURES.unifiedInventoryHistory && canViewTransactions
      ? 'transactions'
      : canManageAudit
        ? 'audit'
        : canManageInventory
          ? 'price-adjust'
          : 'products',
);

// C3：旧深链 categories / units 仍落到 Configuración；
// price-adjust 现在是一级 tab，不再重定向。
watch(activeSection, (section) => {
  if (['categories', 'units'].includes(section)) {
    activeSection.value = 'configuracion';
    return;
  }
  if (section === 'price-adjust' && !canManageInventory) {
    activeSection.value = 'products';
  }
});
const bulkModalVisible = ref(false);
const handleBulkCreated = () => {
  emit('refresh-data');
};
const inventoryLedgerRef = ref(null);
const rootRef = ref(null);

// 切换 tab 后把光标放到该页第一个可输入的框里：
// 商品→搜索、出入库→编码、盘点/调价→第一行编码、配置→新建分类。
// 目的是省掉"点一下输入框"这一步，键盘流可以直接开打。
const focusFirstField = () => {
  const host = rootRef.value;
  if (!host) return;
  const el = host.querySelector(
    'input:not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([disabled]):not([readonly]), textarea, select',
  );
  if (!el) return;
  el.focus({ preventScroll: true });
};

watch(activeSection, () => {
  nextTick(() => focusFirstField());
});

const handleInventoryRefresh = () => {
  emit('refresh-data');
  if (canViewTransactions) emit('load-transactions');
};

useInventoryChanged(() => {
  handleInventoryRefresh();
});

const openIndividualMovement = () => {
  activeSection.value = 'ledger';
  nextTick(() => inventoryLedgerRef.value?.showIndividual());
};


onMounted(() => {
  fetchCategories();
  if (activeSection.value === 'transactions') emit('load-transactions');
  nextTick(() => focusFirstField());
});
</script>