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
        class="fixed z-[9999] -translate-x-1/2 -translate-y-full rounded bg-surface-sunken px-2 py-1 text-xs font-medium text-white shadow-lg pointer-events-none"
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
      "bg-success/15 text-success hover:bg-success/15  ",
    blue: "bg-accent/15 text-accent hover:bg-accent/15  ",
    rose: "bg-danger/15 text-danger hover:bg-danger/15  ",
    gray: "bg-surface-raised text-secondary hover:bg-surface-muted  ",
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
