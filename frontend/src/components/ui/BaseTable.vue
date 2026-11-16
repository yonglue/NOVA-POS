<template>
  <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
    <div class="overflow-x-auto">
      <table class="w-full text-left border-collapse" :class="minWidth">
        <thead>
          <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider whitespace-nowrap">
            <th v-if="selectable" class="py-3 px-3 w-12 text-center">
              <input
                type="checkbox"
                :checked="isAllSelected"
                @change="toggleSelectAll"
                class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
              />
            </th>
            <th
              v-for="col in columns"
              :key="col.key"
              :class="[col.headerClass || 'py-3 px-3', col.sortable ? 'cursor-pointer select-none hover:bg-surface-muted transition-colors group' : '']"
              @click="col.sortable ? handleSort(col.key) : null"
            >
              <div :class="['flex items-center gap-1', col.align === 'right' ? 'justify-end' : col.align === 'center' ? 'justify-center' : '']">
                {{ col.label }}
                <component
                  v-if="col.sortable && sortKey === col.key"
                  :is="sortOrder === 'asc' ? ArrowUp : ArrowDown"
                  :size="14"
                  class="text-accent dark:text-accent"
                />
              </div>
            </th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line">
          <tr v-if="data.length === 0">
            <td :colspan="columnCount" class="py-12 text-center text-muted text-sm">
              {{ emptyText }}
            </td>
          </tr>
          <tr
            v-for="row in data"
            :key="row[rowKey]"
            :class="[
              'transition-colors cursor-pointer group border-l-4 align-middle',
              isRowActive && isRowActive(row)
                ? 'bg-accent/5 dark:bg-accent/10 border-l-accent'
                : 'hover:bg-surface-raised/50 border-l-transparent'
            ]"
            @click="$emit('row-click', row)"
          >
            <td v-if="selectable" class="py-3 px-3 text-center" @click.stop>
              <input
                type="checkbox"
                :checked="selectedIds.includes(row[rowKey])"
                @change="toggleSelect(row[rowKey])"
                class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
              />
            </td>
            <td v-for="col in columns" :key="col.key" :class="[col.cellClass || 'py-3 px-3', col.align === 'right' ? 'text-right' : col.align === 'center' ? 'text-center' : '']">
              <slot :name="'cell-' + col.key" :row="row" :value="row[col.key]">
                {{ row[col.key] }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { ArrowUp, ArrowDown } from "lucide-vue-next";

const props = defineProps({
  columns: { type: Array, required: true },
  data: { type: Array, required: true },
  minWidth: { type: String, default: "min-w-[900px]" },
  selectable: { type: Boolean, default: false },
  selectedIds: { type: Array, default: () => [] },
  rowKey: { type: String, default: "id" },
  emptyText: { type: String, default: "无数据" },
  sortKey: { type: String, default: "" },
  sortOrder: { type: String, default: "asc" },
  isRowActive: { type: Function, default: null },
});

const emit = defineEmits(["update:selectedIds", "sort", "row-click"]);

const columnCount = computed(() => props.columns.length + (props.selectable ? 1 : 0));
const isAllSelected = computed(() => props.data.length > 0 && props.selectedIds.length === props.data.length);

const toggleSelectAll = () => {
  if (isAllSelected.value) {
    emit("update:selectedIds", []);
  } else {
    emit("update:selectedIds", props.data.map((r) => r[props.rowKey]));
  }
};

const toggleSelect = (id) => {
  const newIds = [...props.selectedIds];
  const idx = newIds.indexOf(id);
  if (idx > -1) newIds.splice(idx, 1);
  else newIds.push(id);
  emit("update:selectedIds", newIds);
};

const handleSort = (key) => {
  const newOrder = props.sortKey === key && props.sortOrder === "asc" ? "desc" : "asc";
  emit("sort", { key, order: newOrder });
};
</script>
