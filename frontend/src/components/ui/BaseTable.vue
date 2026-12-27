<!-- src/components/ui/BaseTable.vue -->
<!--
  统一数据表（全站唯一表格实现）。
  - 纵向密度由 style.css 的 @layer base 统一（表头 9px / 正文 5px / 行高 34px），
    这里不要再写 py-*。
  - embedded: 嵌在已有卡片里时关掉自身的边框/圆角/阴影，避免双重描边。
-->
<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue";
import { ArrowLeft, ArrowRight, ArrowUp, ArrowDown } from "lucide-vue-next";
import AppEmptyState from "./AppEmptyState.vue";

const props = defineProps({
  columns: { type: Array, required: true },
  data: { type: Array, required: true },
  minWidth: { type: String, default: "min-w-[900px]" },
  selectable: { type: Boolean, default: false },
  selectedIds: { type: Array, default: () => [] },
  rowKey: { type: String, default: "id" },
  emptyText: { type: String, default: "Sin datos" },
  // 空态下的下一步提示（例如"先注册一个客户"），比单说"没有数据"有用
  emptyDescription: { type: String, default: "" },
  emptyIcon: { type: [Object, Function], default: null },
  sortKey: { type: String, default: "" },
  sortOrder: { type: String, default: "asc" },
  isRowActive: { type: Function, default: null },
  embedded: { type: Boolean, default: false },
  // 冻结第一列（含全选列）。默认开启：只在横向滚动时才有视觉差异，
  // 不滚动的表不受影响。需要整行展开/自定义行布局的表可显式关闭。
  stickyFirstColumn: { type: Boolean, default: true },
  // 额外的行属性（如 data-testid），返回对象会被 v-bind 到 <tr>
  rowAttrs: { type: Function, default: null },
  // 额外的行 class（如按行状态着色），返回字符串会拼到 <tr> 的 class 上
  rowClass: { type: Function, default: null },
  // 卡片内滚动：给一个 max-height（如 calc(100vh - 340px)），表体自己滚，
  // 表头吸顶、分页条留在卡片底部——长列表不用一路滚到底找翻页。
  maxHeight: { type: String, default: "" },
  // 固定列宽布局：列宽按 headerClass 里的 w-[..] 生效，长文案走 truncate，
  // 适合列多、需要一次排开的表（流水/日志）。
  fixed: { type: Boolean, default: false },
  // 填满父级 flex 列容器：表体自己纵向滚动、表头吸顶（弹窗 tab 内整块表格用），
  // 与 maxHeight 不同，高度由外层 flex 布局决定而不是写死 calc。
  fill: { type: Boolean, default: false },
});

const emit = defineEmits(["update:selectedIds", "sort", "row-click"]);

const scrollRef = ref(null);
const hasOverflow = ref(false);
const canScrollLeft = ref(false);
const canScrollRight = ref(false);
let resizeObserver = null;

function updateScrollState() {
  const el = scrollRef.value;
  if (!el) return;
  hasOverflow.value = el.scrollWidth > el.clientWidth + 1;
  canScrollLeft.value = el.scrollLeft > 1;
  canScrollRight.value =
    el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
}

onMounted(() => {
  nextTick(updateScrollState);
  if (typeof ResizeObserver === "undefined" || !scrollRef.value) return;
  resizeObserver = new ResizeObserver(updateScrollState);
  resizeObserver.observe(scrollRef.value);
  const table = scrollRef.value.querySelector("table");
  if (table) resizeObserver.observe(table);
});

onUnmounted(() => {
  resizeObserver?.disconnect();
  resizeObserver = null;
});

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
    : "bg-surface rounded-xl border border-line/80 overflow-hidden",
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

function isStickyLeft(col) {
  if (!props.stickyFirstColumn) return false;
  return col?.key === props.columns[0]?.key;
}

function stickyLeftStyle(col) {
  if (!isStickyLeft(col)) return undefined;
  return { left: props.selectable ? "48px" : "0px" };
}

function isSelected(row) {
  return props.selectedIds.includes(row[props.rowKey]);
}

function computeRowClass(row) {
  let base;
  if (props.isRowActive && props.isRowActive(row)) {
    base = "erp-table-row is-active border-l-accent";
  } else if (isSelected(row)) {
    base = "erp-table-row is-selected border-l-transparent";
  } else {
    base = "erp-table-row border-l-transparent";
  }
  const extra = props.rowClass ? props.rowClass(row) : "";
  return extra ? `${base} ${extra}` : base;
}
</script>

<template>
  <div :class="[wrapperClass, 'relative', fill ? 'flex min-h-0 flex-1 flex-col' : '']">
    <div
      ref="scrollRef"
      class="overflow-x-auto"
      :class="[
        maxHeight ? 'erp-table-scroll overflow-y-auto' : '',
        fill ? 'min-h-0 flex-1 overflow-y-auto' : '',
      ]"
      :style="maxHeight ? { maxHeight } : undefined"
      @scroll="updateScrollState"
    >
      <table
        class="w-full text-left border-collapse"
        :class="[minWidth, maxHeight || fill ? 'erp-table-sticky' : '', fixed ? 'table-fixed' : '']"
      >
        <thead>
          <tr class="font-semibold text-secondary">
            <th
              v-if="selectable"
              class="px-4 w-12 text-center"
              :class="stickyFirstColumn ? 'sticky left-0 z-20 bg-surface' : ''"
            >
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
                  ? 'cursor-pointer select-none hover:bg-surface-raised/60 transition-colors'
                  : '',
                isStickyRight(col) ? 'sticky right-0 z-20 bg-surface' : '',
                isStickyLeft(col)
                  ? 'sticky z-20 bg-surface shadow-[6px_0_8px_-6px_rgba(15,23,42,0.18)]'
                  : '',
              ]"
              :style="stickyLeftStyle(col)"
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

        <tbody>
          <tr v-if="data.length === 0">
            <td :colspan="columnCount" class="!py-0">
              <AppEmptyState size="sm" :icon="emptyIcon" :title="emptyText" :description="emptyDescription">
                <slot name="empty-action" />
              </AppEmptyState>
            </td>
          </tr>

          <tr
            v-for="(row, rowIndex) in data"
            :key="row[rowKey]"
            v-bind="rowAttrs ? rowAttrs(row) : {}"
            :class="[
              'transition-colors cursor-pointer border-l-2 align-middle',
              computeRowClass(row),
            ]"
            @click="$emit('row-click', row)"
          >
            <td
              v-if="selectable"
              class="px-4 text-center"
              :class="stickyFirstColumn ? 'sticky left-0 z-10 bg-inherit' : ''"
              @click.stop
            >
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
                  ? 'sticky right-0 z-10 bg-inherit shadow-[-6px_0_8px_-6px_rgba(15,23,42,0.18)]'
                  : '',
                isStickyLeft(col)
                  ? 'sticky z-10 bg-inherit shadow-[6px_0_8px_-6px_rgba(15,23,42,0.18)]'
                  : '',
              ]"
              :style="stickyLeftStyle(col)"
            >
              <slot :name="'cell-' + col.key" :row="row" :value="row[col.key]" :index="rowIndex">
                {{ row[col.key] }}
              </slot>
            </td>
          </tr>
        </tbody>

        <!-- 合计行：financial / cash register 这类表需要表尾汇总 -->
        <tfoot v-if="$slots.footer" class="bg-surface-raised/50 border-t border-line/80">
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

    <div
      v-if="hasOverflow && canScrollLeft"
      class="pointer-events-none absolute inset-y-0 left-0 z-30 w-8 bg-gradient-to-r from-surface to-transparent"
    ></div>
    <div
      v-if="hasOverflow && canScrollRight"
      class="pointer-events-none absolute inset-y-0 right-0 z-30 w-8 bg-gradient-to-l from-surface to-transparent"
    ></div>

    <div
      v-if="hasOverflow"
      class="flex items-center justify-center gap-1.5 border-t border-line/60 bg-surface-raised/40 px-3 py-1 text-[10px] font-medium text-muted"
    >
      <ArrowLeft :size="11" class="shrink-0" />
      <span>{{ $tv("Desliza para ver más columnas") }}</span>
      <ArrowRight :size="11" class="shrink-0" />
    </div>
  </div>
</template>
