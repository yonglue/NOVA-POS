<!-- src/components/ui/BaseTable.vue -->
<!--
  统一数据表（全站唯一表格实现）。
  - 纵向密度由 style.css 的 @layer base 统一（表头 8px / 正文 6px / 行高 32px），
    这里不要再写 py-*。
  - embedded: 嵌在已有卡片里时关掉自身的边框/圆角/阴影，避免双重描边。
-->
<script setup>
import { computed } from "vue";
import { ArrowUp, ArrowDown } from "lucide-vue-next";
import AppEmptyState from "./AppEmptyState.vue";

const props = defineProps({
  columns: { type: Array, required: true },
  data: { type: Array, required: true },
  minWidth: { type: String, default: "min-w-[900px]" },
  selectable: { type: Boolean, default: false },
  selectedIds: { type: Array, default: () => [] },
  rowKey: { type: String, default: "id" },
  emptyText: { type: String, default: "Sin datos" },
  emptyIcon: { type: [Object, Function], default: null },
  sortKey: { type: String, default: "" },
  sortOrder: { type: String, default: "asc" },
  isRowActive: { type: Function, default: null },
  embedded: { type: Boolean, default: false },
  // 额外的行属性（如 data-testid），返回对象会被 v-bind 到 <tr>
  rowAttrs: { type: Function, default: null },
});

const emit = defineEmits(["update:selectedIds", "sort", "row-click"]);

const columnCount = computed(
  () => props.columns.length + (props.selectable ? 1 : 0),
);
// 只按当前页判断全选，跨页已选的行不应影响本页表头复选框
const isAllSelected = computed(
  () =>
    props.data.length > 0 &&
    props.data.every((r) => props.selectedIds.includes(r[props.rowKey])),
);

const wrapperClass = computed(() =>
  props.embedded
    ? ""
    : "bg-surface rounded-xl border border-line shadow-xs overflow-hidden",
);

function toggleSelectAll() {
  const pageIds = props.data.map((r) => r[props.rowKey]);
  if (isAllSelected.value) {
    // 取消全选只清掉本页，保留其它页面的勾选
    emit(
      "update:selectedIds",
      props.selectedIds.filter((id) => !pageIds.includes(id)),
    );
    return;
  }
  // 勾选全页与已有选择合并去重
  emit(
    "update:selectedIds",
    Array.from(new Set([...props.selectedIds, ...pageIds])),
  );
}

function toggleSelect(id) {
  const ids = [...props.selectedIds];
  const idx = ids.indexOf(id);
  if (idx > -1) ids.splice(idx, 1);
  else ids.push(id);
  emit("update:selectedIds", ids);
}

function handleSort(key) {
  emit("sort", {
    key,
    order: props.sortKey === key && props.sortOrder === "asc" ? "desc" : "asc",
  });
}

function isStickyRight(col) {
  return col?.stickyRight === true;
}

function isSelected(row) {
  return props.selectedIds.includes(row[props.rowKey]);
}

function rowClass(row) {
  if (props.isRowActive && props.isRowActive(row)) {
    return "bg-accent/5 border-l-accent";
  }
  if (isSelected(row)) {
    return "bg-accent/10 border-l-transparent";
  }
  return "hover:bg-surface-raised/50 border-l-transparent";
}
</script>

<template>
  <div :class="wrapperClass">
    <div class="overflow-x-auto">
      <table class="w-full text-left border-collapse" :class="minWidth">
        <thead>
          <tr
            class="bg-surface-muted border-b border-line font-semibold text-secondary uppercase tracking-wider"
          >
            <th v-if="selectable" class="px-4 w-12 text-center">
              <input
                type="checkbox"
                :aria-label="$tv('Seleccionar todo')"
                :checked="isAllSelected"
                class="rounded border-line-strong text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                @change="toggleSelectAll"
              />
            </th>
            <th
              v-for="col in columns"
              :key="col.key"
              :class="[
                col.headerClass || 'px-4',
                col.sortable
                  ? 'cursor-pointer select-none hover:bg-surface-muted transition-colors'
                  : '',
                isStickyRight(col) ? 'sticky right-0 z-20 bg-surface-muted' : '',
              ]"
              @click="col.sortable ? handleSort(col.key) : null"
            >
              <div
                :class="[
                  'flex items-center gap-1',
                  col.align === 'right'
                    ? 'justify-end'
                    : col.align === 'center'
                      ? 'justify-center'
                      : '',
                ]"
              >
                <slot :name="'header-' + col.key">{{ col.label }}</slot>
                <component
                  :is="sortOrder === 'asc' ? ArrowUp : ArrowDown"
                  v-if="col.sortable && sortKey === col.key"
                  :size="14"
                  class="text-accent"
                />
              </div>
            </th>
          </tr>
        </thead>

        <tbody class="divide-y divide-line">
          <tr v-if="data.length === 0">
            <td :colspan="columnCount" class="!py-0">
              <AppEmptyState size="sm" :icon="emptyIcon" :title="emptyText" />
            </td>
          </tr>

          <tr
            v-for="row in data"
            :key="row[rowKey]"
            v-bind="rowAttrs ? rowAttrs(row) : {}"
            :class="[
              'transition-colors cursor-pointer border-l-4 align-middle',
              rowClass(row),
            ]"
            @click="$emit('row-click', row)"
          >
            <td v-if="selectable" class="px-4 text-center" @click.stop>
              <input
                type="checkbox"
                :aria-label="$tv('Seleccionar fila')"
                :checked="isSelected(row)"
                class="rounded border-line-strong text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                @change="toggleSelect(row[rowKey])"
              />
            </td>
            <td
              v-for="col in columns"
              :key="col.key"
              :class="[
                col.cellClass || 'px-4',
                col.align === 'right'
                  ? 'text-right'
                  : col.align === 'center'
                    ? 'text-center'
                    : '',
                isStickyRight(col)
                  ? 'sticky right-0 z-10 bg-surface shadow-[-6px_0_8px_-6px_rgba(15,23,42,0.18)]'
                  : '',
              ]"
            >
              <slot :name="'cell-' + col.key" :row="row" :value="row[col.key]">
                {{ row[col.key] }}
              </slot>
            </td>
          </tr>
        </tbody>

        <!-- 合计行：financial / cash register 这类表需要表尾汇总 -->
        <tfoot v-if="$slots.footer" class="bg-surface-raised border-t border-line-strong">
          <tr>
            <td
              v-if="selectable"
              class="px-4"
            ></td>
            <td
              v-for="col in columns"
              :key="'ft-' + col.key"
              :class="[
                col.cellClass || 'px-4',
                col.align === 'right'
                  ? 'text-right'
                  : col.align === 'center'
                    ? 'text-center'
                    : '',
                'font-bold text-primary',
              ]"
            >
              <slot name="footer" :column="col.key"></slot>
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  </div>
</template>
