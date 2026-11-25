<template>
  <section class="space-y-4">
    <!-- 二级 Tab：与全站二级导航共用 AppSegmented -->
    <div class="mb-6 flex flex-wrap items-center gap-3">
      <AppSegmented
        :model-value="activeTab"
        :items="stockTabs"
        size="sm"
        :aria-label="$tv('Movimientos de inventario')"
        @update:model-value="activeTab = $event"
      />
    </div>

    <!-- 内嵌的批量操作表单 (保留所有业务逻辑) -->
    <BatchInventoryModal
      :direction="activeTab === 'in' ? 'IN' : 'OUT'"
      :embedded="true"
      @close="activeTab = 'in'"
      @submitted="handleBatchSubmitted"
    />
  </section>
</template>

<script setup>
import { ref, computed } from "vue";
import BatchInventoryModal from "./BatchInventoryModal.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import { ArrowDownToLine, ArrowUpFromLine } from "lucide-vue-next";
import { localize } from "../composables/useI18n";

const emit = defineEmits(['refresh-data']);
const activeTab = ref('in');

const stockTabs = computed(() => [
  { value: "in", label: localize("Carga masiva"), icon: ArrowDownToLine },
  { value: "out", label: localize("Descarga masiva"), icon: ArrowUpFromLine },
]);

const handleBatchSubmitted = () => {
  emit('refresh-data');
};
</script>
