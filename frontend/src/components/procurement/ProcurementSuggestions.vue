<template>
<!-- ================= 模块二：智能补货 ================= -->
    <div
      
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col"
    >
      <div
        class="p-6 border-b border-line flex flex-wrap items-center justify-between gap-4 bg-surface/50 shrink-0"
      >
        <div class="flex items-center gap-4 flex-wrap">
          

          <transition name="fade">
            <div
              v-if="selectedSuggestionIds.length > 0"
              class="flex items-center gap-3"
            >
              <span
                class="text-xs font-bold text-warning bg-warning/10 px-2 py-1 rounded-md border"
                >{{ tExt.selected }} {{ selectedSuggestionIds.length }}</span
              >
              <AppButton variant="primary" size="sm" @click="$emit('generate-po')">{{ tExt.addToPo }}</AppButton>
              <AppButton variant="link" size="xs" @click="$emit('update:selectedSuggestionIds', [])">{{ tExt.deselect }}</AppButton>
            </div>
          </transition>
        </div>


      </div>

      <div class="overflow-x-auto flex-1">
        <BaseTable
          :columns="suggestionColumns"
          :data="paginatedSuggestions"
          row-key="oem"
          embedded
          min-width="min-w-[900px]"
          :empty-text="tExt.emptySuggestion"
          :empty-icon="PackageSearch"
          :is-row-active="(item) => selectedSuggestionIds.includes(item.oem)"
          @row-click="$emit('open-drawer', $event)"
        >
          <template #header-select>
            <input
              type="checkbox"
              aria-label="选择全部"
              :checked="isAllSuggestionsSelected"
              class="rounded border-line-strong text-accent focus:ring-0 w-4 h-4 cursor-pointer"
              @change="$emit('toggle-select-all', $event)"
            />
          </template>

          <template #cell-select="{ row: item }">
            <input
              type="checkbox"
              :aria-label="'选择 ' + item.name"
              :checked="selectedSuggestionIds.includes(item.oem)"
              class="rounded border-line-strong text-accent focus:ring-0 w-4 h-4 cursor-pointer"
              @click.stop
              @change="$emit('toggle-select', item.oem)"
            />
          </template>

          <template #cell-product="{ row: item }">
            <div class="font-bold text-primary truncate">{{ item.name }}</div>
            <div class="text-[11px] text-accent font-mono truncate">{{ item.oem }}</div>
          </template>

          <template #cell-current_stock="{ row: item }">
            <span class="font-mono font-bold text-danger">{{ item.current_stock }}</span>
          </template>

          <template #cell-suggested_qty="{ row: item }">
            <span class="font-mono font-bold text-success">+ {{ item.suggested_qty }}</span>
          </template>

          <template #cell-unit_price="{ row: item }">
            <span class="font-mono text-xs text-muted">{{ formatMoney(item.unit_price) }}</span>
          </template>

          <template #cell-estimated_cost="{ row: item }">
            <span class="font-mono font-bold text-primary">{{ formatMoney(item.estimated_cost) }}</span>
          </template>
        </BaseTable>
      </div>

      <!-- 分页 -->
      <div
        v-if="suggestionsTotalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs shrink-0"
      >
        <span class="text-muted font-medium">
          {{ tExt.showing }}
          <strong class="text-primary">{{
            (suggestionsCurrentPage - 1) * suggestionsPageSize + 1
          }}</strong>
          {{ tExt.to }}
          <strong class="text-primary">{{
            Math.min(
              suggestionsCurrentPage * suggestionsPageSize,
              filteredSuggestions.length,
            )
          }}</strong>
          {{ tExt.of }}
          <strong class="text-primary">{{ filteredSuggestions.length }}</strong>
          {{ tExt.suggestions }}.
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ tExt.jumpTo }}</span>
            <input
              type="number"
              min="1"
              :max="suggestionsTotalPages"
              :value="jumpSuggestionsPageInput" @input="$emit('update:jumpSuggestionsPageInput', Number($event.target.value))"
              @keyup.enter="handleJumpSuggestionsPage"
              class="w-12 text-center font-mono font-bold text-warning bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-warning text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ suggestionsTotalPages }} {{ tExt.page }}</span
            >
            <AppButton variant="secondary" size="xs" @click="handleJumpSuggestionsPage">{{ tExt.jumpBtn }}</AppButton>
          </div>

          <div class="flex items-center gap-1.5">
            <AppButton variant="secondary" size="xs" :disabled="suggestionsCurrentPage === 1" @click="suggestionsCurrentPage--">{{ $tv('Anterior') }}</AppButton>
            <span class="px-3 py-1 font-mono font-bold text-primary"
              >{{ suggestionsCurrentPage }} / {{ suggestionsTotalPages }}</span
            >
            <AppButton variant="secondary" size="xs" :disabled="suggestionsCurrentPage === suggestionsTotalPages" @click="suggestionsCurrentPage++">{{ $tv('Siguiente') }}</AppButton>
          </div>
        </div>
      </div>
    </div>
</template>

<script setup>
import BaseTable from "../ui/BaseTable.vue";
import { formatMoney } from "../../utils/money";
import { PackageSearch } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

const props = defineProps({
  tExt: { type: Object, required: true },
  t: { type: Object, required: true },
  isAllSuggestionsSelected: { type: Boolean, required: true },
  paginatedSuggestions: { type: Array, required: true },
  suggestionsTotalPages: { type: Number, required: true },
  filteredSuggestions: { type: Array, required: true },
  selectedSuggestionIds: { type: Array, default: () => [] },
  suggestionsCurrentPage: { type: Number, default: 1 },
  jumpSuggestionsPageInput: { type: Number, default: 1 },
  suggestionsPageSize: { type: Number, default: 10 },
});

const suggestionColumns = [
  { key: "select", label: "", headerClass: "px-3 w-12", cellClass: "px-3", align: "center" },
  { key: "product", label: "Producto (OEM & Nombre)" },
  { key: "current_stock", label: "Stock Actual", align: "center", headerClass: "px-3 w-32", cellClass: "px-3" },
  { key: "suggested_qty", label: "Cant. Sugerida", align: "center", headerClass: "px-3 w-32", cellClass: "px-3" },
  { key: "unit_price", label: "Último Costo", align: "right", headerClass: "px-3 w-32", cellClass: "px-3" },
  { key: "estimated_cost", label: "Costo Estimado", align: "right", headerClass: "px-3 w-32", cellClass: "px-3" },
];

const emit = defineEmits([
  'update:selectedSuggestionIds',
  'update:suggestionsCurrentPage',
  'update:jumpSuggestionsPageInput',
  'generate-po',
  'fetch-suggestions',
  'toggle-select-all',
  'toggle-select',
  'open-drawer',
]);

const handleJumpSuggestionsPage = () => {
  let target = parseInt(props.jumpSuggestionsPageInput);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > props.suggestionsTotalPages) target = props.suggestionsTotalPages;
  emit('update:suggestionsCurrentPage', target);
};
</script>
