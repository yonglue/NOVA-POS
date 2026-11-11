<template>
  <div class="space-y-5">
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
          v-if="canViewTransactions"
          type="button"
          data-testid="product-inventory-tab-transactions"
          :aria-current="activeSection === 'transactions' ? 'page' : undefined"
          @click="openTransactions"
          :class="tabClass('transactions')"
        >
          {{ $tv("Historial") }}
        </button>
      </nav>
    </div>

    <div
      v-if="activeSection === 'ledger' && canManageInventory"
      class="flex flex-wrap justify-end gap-3"
    >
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

    <InventoryStockLedger
      v-else-if="activeSection === 'ledger' && canViewParts"
      :parts="partsList"
    />

    <InventoryAuditView
      v-else-if="activeSection === 'audit' && canManageAudit"
    />

    <TransactionsView
      v-else-if="activeSection === 'transactions' && canViewTransactions"
      :transactions-list="transactionsList"
      :meta="transactionsMeta"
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
import { onMounted, ref } from "vue";
import { usePermissions } from "../composables/usePermissions";
import BatchInventoryModal from "./BatchInventoryModal.vue";
import InventoryAuditView from "./InventoryAuditView.vue";
import InventoryStockLedger from "./InventoryStockLedger.vue";
import PartsView from "./PartsView.vue";
import TransactionsView from "./TransactionsView.vue";

const props = defineProps({
  partsList: { type: Array, default: () => [] },
  searchQuery: { type: String, default: "" },
  selectedBrand: { type: String, default: "ALL" },
  brandsList: { type: Array, default: () => [] },
  bcvRate: { type: Number, default: 0 },
  transactionsList: { type: Array, default: () => [] },
  transactionsMeta: { type: Object, default: () => ({}) },
});

const emit = defineEmits([
  "update:dirty",
  "update:searchQuery",
  "update:selectedBrand",
  "open-add-modal",
  "open-gallery",
  "delete-part",
  "refresh-data",
  "export-transactions",
  "open-tx-modal",
  "delete-tx",
  "change-tab",
  "change-page",
  "search-change",
  "load-transactions",
]);

const { hasPermission } = usePermissions();
const canViewParts = hasPermission("parts:view");
const canManageInventory = hasPermission("parts:manage");
const canManageAudit =
  hasPermission("parts:view") && hasPermission("parts:manage");
const canViewTransactions = hasPermission("transactions:history");
const activeSection = ref(
  canViewParts
    ? "products"
    : canViewTransactions
      ? "transactions"
      : canManageAudit
        ? "audit"
        : "products",
);
const batchDirection = ref(null);

const openBatchModal = (direction) => {
  batchDirection.value = direction;
};

const handleBatchSubmitted = () => {
  emit("refresh-data");
  if (canViewTransactions) emit("load-transactions");
};

const tabClass = (section) => [
  "border-b-2 px-4 py-3 text-sm font-bold transition-colors",
  activeSection.value === section
    ? "border-accent text-accent dark:text-accent"
    : "border-transparent text-muted hover:text-primary",
];

const openTransactions = () => {
  activeSection.value = "transactions";
  emit("load-transactions");
};

onMounted(() => {
  if (activeSection.value === "transactions") emit("load-transactions");
});
</script>
