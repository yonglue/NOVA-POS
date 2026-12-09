<template>
  <section class="space-y-4">
    <!-- 二级 Tab：按批次 / 单笔 -->
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <AppSegmented
        :model-value="activeTab"
        :items="stockTabs"
        size="sm"
        :aria-label="$tv('Entradas y salidas')"
        @update:model-value="activeTab = $event"
      />
    </div>

    <template v-if="activeTab === 'batch'">
      <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface px-4 py-3">
        <div>
          <h3 class="text-sm font-black text-primary">{{ $tv("Por lote") }}</h3>
          <p class="mt-0.5 text-[11px] text-muted">
            {{ $tv("Registra varias líneas en una sola operación.") }}
          </p>
        </div>
        <AppSegmented
          :model-value="batchDirection"
          :items="directionTabs"
          size="sm"
          :aria-label="$tv('Tipo')"
          @update:model-value="batchDirection = $event"
        />
      </div>

      <!-- 内嵌的批量操作表单 (保留所有业务逻辑) -->
      <BatchInventoryModal
        :direction="batchDirection"
        :embedded="true"
        @close="activeTab = 'batch'"
        @submitted="handleBatchSubmitted"
      />
    </template>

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
