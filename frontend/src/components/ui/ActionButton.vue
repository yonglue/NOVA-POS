<template>
  <button
    type="button"
    :aria-label="tooltip"
    :class="[
      'p-1.5 rounded-lg transition-colors cursor-pointer flex items-center justify-center',
      colorClasses,
    ]"
    @click="$emit('click', $event)"
    @mouseenter="showTooltip"
    @mouseleave="hideTooltip"
    @focus="showTooltip"
    @blur="hideTooltip"
  >
    <component :is="iconComponent" :size="16" />
    <Teleport to="body">
      <span
        v-if="tooltipVisible"
        role="tooltip"
        class="fixed z-[9999] -translate-x-1/2 -translate-y-full rounded bg-slate-900 px-2 py-1 text-xs font-medium text-white shadow-lg pointer-events-none"
        :style="{ left: `${tooltipPosition.x}px`, top: `${tooltipPosition.y}px` }"
      >
        {{ tooltip }}
      </span>
    </Teleport>
  </button>
</template>

<script setup>
import { computed, onUnmounted, ref } from "vue";
import {
  Banknote,
  ClipboardList,
  Eye,
  FileText,
  HelpCircle,
  PackageCheck,
  Pencil,
  Trash2,
  XCircle,
} from "lucide-vue-next";

const props = defineProps({
  icon: { type: String, required: true },
  tooltip: { type: String, required: true },
  color: { type: String, default: "gray" },
});

defineEmits(["click"]);

const ICONS = {
  Banknote,
  ClipboardList,
  Eye,
  FileText,
  PackageCheck,
  Pencil,
  Trash2,
  XCircle,
};
const iconComponent = computed(() => ICONS[props.icon] || HelpCircle);
const colorClasses = computed(() => {
  const map = {
    emerald:
      "bg-emerald-50 text-emerald-600 hover:bg-emerald-100 dark:bg-emerald-900/30 dark:hover:bg-emerald-900/50",
    blue: "bg-blue-50 text-blue-600 hover:bg-blue-100 dark:bg-blue-900/30 dark:hover:bg-blue-900/50",
    rose: "bg-rose-50 text-rose-600 hover:bg-rose-100 dark:bg-rose-900/30 dark:hover:bg-rose-900/50",
    gray: "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700",
  };
  return map[props.color] || map.gray;
});

const tooltipVisible = ref(false);
const tooltipPosition = ref({ x: 0, y: 0 });
let tooltipTimer;

const showTooltip = (event) => {
  clearTimeout(tooltipTimer);
  const bounds = event.currentTarget.getBoundingClientRect();
  tooltipPosition.value = {
    x: bounds.left + bounds.width / 2,
    y: bounds.top - 8,
  };
  tooltipTimer = setTimeout(() => {
    tooltipVisible.value = true;
  }, 200);
};

const hideTooltip = () => {
  clearTimeout(tooltipTimer);
  tooltipVisible.value = false;
};

onUnmounted(hideTooltip);
</script>
