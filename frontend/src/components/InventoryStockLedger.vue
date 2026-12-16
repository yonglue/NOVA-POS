<template>
  <section
    data-testid="inventory-ledger"
    class="w-full min-w-0"
    :class="
      activeTab === 'batch'
        ? 'flex min-h-0 flex-col gap-5 h-[calc(100vh-180px)] min-h-[460px]'
        : 'space-y-5'
    "
  >
    <!-- 顶部工具栏：与 Productos 的操作栏卡片一致 -->
    <div class="shrink-0 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4">
      <div class="flex min-w-0 flex-wrap items-center gap-3">
        <AppSegmented
          :model-value="activeTab"
          :items="stockTabs"
          size="sm"
          :aria-label="$tv('Cargar y descargar')"
          @update:model-value="activeTab = $event"
        />
        <span class="hidden h-7 w-px bg-line sm:block"></span>
        <div class="min-w-0">
          <h3 class="text-sm font-black text-primary">
            {{ activeTab === 'batch' ? $tv('Por lote') : $tv('Movimiento individual') }}
          </h3>
          <p class="mt-0.5 text-[11px] text-muted">
            {{
              activeTab === 'batch'
                ? $tv('Registra varias líneas en una sola operación.')
                : $tv('Registra una entrada o salida manual. El stock no puede quedar negativo.')
            }}
          </p>
        </div>
      </div>
      <AppSegmented
        v-if="activeTab === 'batch'"
        :model-value="batchDirection"
        :items="directionTabs"
        size="sm"
        :aria-label="$tv('Tipo')"
        @update:model-value="batchDirection = $event"
      />
    </div>

    <BatchInventoryModal
      v-if="activeTab === 'batch'"
      :direction="batchDirection"
      :embedded="true"
      @close="activeTab = 'batch'"
      @submitted="handleBatchSubmitted"
    />

    <IndividualInventoryMovement
      v-else
      @submitted="handleIndividualSubmitted"
    />
  </section>
</template>

<script setup>
import { computed, ref } from "vue";
import BatchInventoryModal from "./BatchInventoryModal.vue";
import IndividualInventoryMovement from "./IndividualInventoryMovement.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import { localize } from "../composables/useI18n";

const emit = defineEmits(["refresh-data"]);
const activeTab = ref("batch");
const batchDirection = ref("IN");

const stockTabs = computed(() => [
  { value: "batch", label: localize("Por lote"), testId: "inventory-ledger-tab-batch" },
  { value: "individual", label: localize("Individual"), testId: "inventory-ledger-tab-individual" },
]);

const directionTabs = computed(() => [
  { value: "IN", label: localize("Entrada de mercancía"), testId: "inventory-batch-direction-in" },
  { value: "OUT", label: localize("Salida de mercancía"), testId: "inventory-batch-direction-out" },
]);

const handleBatchSubmitted = () => {
  emit("refresh-data");
};

const handleIndividualSubmitted = () => {
  emit("refresh-data");
};

const showIndividual = () => {
  activeTab.value = "individual";
};

defineExpose({ showIndividual });
</script>