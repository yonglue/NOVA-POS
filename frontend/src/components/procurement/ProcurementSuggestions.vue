<template>
<!-- ================= 模块二：智能补货 ================= -->
    <div
      
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col"
    >
        <BaseTable
          :columns="suggestionColumns"
          :data="paginatedSuggestions"
          row-key="code"
          embedded
          min-width="min-w-[900px]"
          max-height="calc(100vh - 330px)"
          :empty-text="tExt.emptySuggestion"
          :empty-icon="PackageSearch"
          :is-row-active="(item) => selectedSuggestionIds.includes(item.code)"
          @row-click="$emit('open-detail', $event)"
        >
          <template #header-select>
            <input
              type="checkbox"
              :aria-label="$tv('Seleccionar todo')"
              :checked="isAllSuggestionsSelected"
              class="rounded border-line-strong text-accent focus:ring-0 w-4 h-4 cursor-pointer"
              @change="$emit('toggle-select-all', $event)"
            />
          </template>

          <template #cell-select="{ row: item }">
            <input
              type="checkbox"
              :aria-label="$tv('Seleccionar') + ' ' + item.name"
              :checked="selectedSuggestionIds.includes(item.code)"
              class="rounded border-line-strong text-accent focus:ring-0 w-4 h-4 cursor-pointer"
              @click.stop
              @change="$emit('toggle-select', item.code)"
            />
          </template>

          <template #cell-code="{ row: item }">
            <span class="font-mono text-xs font-bold text-accent">{{ item.code }}</span>
          </template>

          <template #cell-name="{ row: item }">
            <div class="max-w-[480px] truncate font-bold text-primary" :title="item.name">{{ item.name }}</div>
          </template>

          <template #cell-current_stock="{ row: item }">
            <span class="font-mono font-bold text-danger">{{ formatQty(item.current_stock) }}</span>
          </template>

          <template #cell-suggested_qty="{ row: item }">
            <span class="font-mono font-bold text-success">+ {{ item.suggested_qty }}</span>
          </template>

          <template #cell-unit_price="{ row: item }">
            <span class="font-mono text-xs text-muted">{{ formatMoney(item.cost_price ?? item.unit_price) }}</span>
          </template>

          <template #cell-estimated_cost="{ row: item }">
            <span class="font-mono font-bold text-primary">{{ formatMoney(item.estimated_cost) }}</span>
          </template>
          <template #cell-actions="{ row: item }">
            <div class="flex items-center justify-end" @click.stop>
              <ActionButton
                icon="Eye"
                color="blue"
                :tooltip="$tv('Detalle')"
                @click="$emit('open-detail', item)"
              />
            </div>
          </template>
        </BaseTable>

      <!-- 分页 -->
      <BasePagination
        v-if="suggestionsTotalPages > 1"
        :currentPage="suggestionsCurrentPage"
        :totalPages="suggestionsTotalPages"
        :totalItems="filteredSuggestions.length"
        :infoText="`${tExt.showing} ${(suggestionsCurrentPage - 1) * suggestionsPageSize + 1} ${tExt.to} ${Math.min(suggestionsCurrentPage * suggestionsPageSize, filteredSuggestions.length)} ${tExt.of} ${filteredSuggestions.length} ${tExt.suggestions}.`"
        @change-page="$emit('update:suggestionsCurrentPage', $event)"
      />
    </div>
</template>

<script setup>
import BaseTable from "../ui/BaseTable.vue";
import BasePagination from "../ui/BasePagination.vue";
import { formatMoney } from "../../utils/money";
import { formatQty } from "../../utils/quantity";
import { computed } from "vue";
import { PackageSearch } from "lucide-vue-next";
import ActionButton from "../ui/ActionButton.vue";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  tExt: { type: Object, required: true },
  t: { type: Object, required: true },
  isAllSuggestionsSelected: { type: Boolean, required: true },
  paginatedSuggestions: { type: Array, required: true },
  suggestionsTotalPages: { type: Number, required: true },
  filteredSuggestions: { type: Array, required: true },
  selectedSuggestionIds: { type: Array, default: () => [] },
  suggestionsCurrentPage: { type: Number, default: 1 },
  suggestionsPageSize: { type: Number, default: 10 },
  showCost: { type: Boolean, default: false },
});

const suggestionColumns = computed(() => [
  { key: "select", label: "", headerClass: "px-3 w-12", cellClass: "px-3", align: "center" },
  { key: "code", label: localize("Código"), headerClass: "px-3 w-[160px]", cellClass: "px-3 whitespace-nowrap" },
  { key: "name", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3 min-w-0" },
  { key: "current_stock", label: localize("Stock Actual"), align: "center", headerClass: "px-3 w-[128px]", cellClass: "px-3 whitespace-nowrap" },
  { key: "suggested_qty", label: localize("Cant. Sugerida"), align: "center", headerClass: "px-3 w-[140px]", cellClass: "px-3 whitespace-nowrap" },
  { key: "unit_price", label: localize("Último Costo"), align: "right", headerClass: "px-3 w-[128px] text-right", cellClass: "px-3 whitespace-nowrap" },
  { key: "estimated_cost", label: localize("Costo Estimado"), align: "right", headerClass: "px-3 w-[140px] text-right", cellClass: "px-3 whitespace-nowrap" },
  { stickyRight: true, key: "actions", label: localize("Acciones"), align: "right", headerClass: "px-3 w-[96px] text-right", cellClass: "px-3 text-right whitespace-nowrap" },
].filter((column) => props.showCost || !["unit_price", "estimated_cost"].includes(column.key)));

const emit = defineEmits([
  'update:suggestionsCurrentPage',
  'fetch-suggestions',
  'toggle-select-all',
  'toggle-select',
  'open-detail',
]);

</script>
