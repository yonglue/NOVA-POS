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
          {{ $tv("Catálogo de productos") }}
        </button>
        <button
          v-if="canManageAudit"
          type="button"
          data-testid="product-inventory-tab-audit"
          :aria-current="activeSection === 'audit' ? 'page' : undefined"
          @click="activeSection = 'audit'"
          :class="tabClass('audit')"
        >
          {{ $tv("Ajuste de inventario") }}
        </button>
        <button
          v-if="canViewTransactions"
          type="button"
          data-testid="product-inventory-tab-transactions"
          :aria-current="activeSection === 'transactions' ? 'page' : undefined"
          @click="openTransactions"
          :class="tabClass('transactions')"
        >
          {{ $tv("Historial de inventario") }}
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
      :show-audit-tab="false"
      @update:dirty="emit('update:dirty', $event)"
      @update:searchQuery="emit('update:searchQuery', $event)"
      @update:selectedBrand="emit('update:selectedBrand', $event)"
      @open-add-modal="emit('open-add-modal')"
      @open-gallery="(images, index) => emit('open-gallery', images, index)"
      @delete-part="emit('delete-part', $event)"
      @refresh-data="emit('refresh-data')"
      @create-po-from-suggestions="emit('create-po-from-suggestions', $event)"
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
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { usePermissions } from "../composables/usePermissions";
import InventoryAuditView from "./InventoryAuditView.vue";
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
  "create-po-from-suggestions",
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
const canManageAudit =
  hasPermission("parts:view") && hasPermission("parts:manage");
const canViewTransactions = hasPermission("transactions:history");
const activeSection = ref(canViewParts ? "products" : "transactions");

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
