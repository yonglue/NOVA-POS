<template>
  <section class="space-y-4">
    <!-- 极简 Tab 切换 (只保留出入库) -->
    <div class="mb-6 flex items-center gap-3">
      <button @click="activeTab = 'in'" :class="tabClass('in')">
        <ArrowDownToLine :size="16" /> {{ $tv('Carga masiva') }}
      </button>
      <button @click="activeTab = 'out'" :class="tabClass('out')">
        <ArrowUpFromLine :size="16" /> {{ $tv('Descarga masiva') }}
      </button>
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
import { ref } from "vue";
import BatchInventoryModal from "./BatchInventoryModal.vue";
import { ArrowDownToLine, ArrowUpFromLine } from "lucide-vue-next";

const emit = defineEmits(['refresh-data']);
const activeTab = ref('in');

const tabClass = (tab) => [
  'flex items-center gap-2 px-4 py-2 border rounded-lg font-bold text-sm transition-all cursor-pointer',
  activeTab.value === tab
    ? 'border-accent text-accent bg-accent/5 shadow-sm'
    : 'border-transparent text-muted hover:text-primary hover:bg-surface-raised'
];

const handleBatchSubmitted = () => {
  emit('refresh-data');
};
</script>
