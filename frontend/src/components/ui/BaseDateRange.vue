<template>
  <div class="flex items-center gap-2 shrink-0 h-10">
    <!-- 自定义日期框 -->
    <div
      class="flex items-center bg-surface border border-line rounded-xl px-2 h-10 shadow-2xs relative focus-within:border-accent transition-colors shrink-0"
    >
      <!-- 开始日期 -->
      <div
        @click="triggerPicker('start')"
        class="relative h-full flex items-center cursor-pointer px-2 rounded-lg hover:bg-surface-raised hover:bg-surface-raised/50 transition-colors group"
      >
        <CalendarIcon
          class="w-3.5 h-3.5 text-muted mr-1.5 shrink-0 group-hover:text-accent dark:text-accent transition-colors"
        />
        <span
          class="text-xs font-mono font-bold"
          :class="localStart ? 'text-primary ' : 'text-muted'"
        >
          {{ localStart ? formatDisplayDate(localStart) : "dd/mm/aaaa" }}
        </span>
        <input
          ref="startInputRef"
          type="date"
          lang="es"
          v-model="localStart"
          @change="onManualChange"
          class="absolute inset-0 w-full h-full opacity-0 pointer-events-none"
          tabindex="-1"
        />
      </div>

      <span class="text-muted text-xs mx-0.5">~</span>

      <!-- 结束日期 -->
      <div
        @click="triggerPicker('end')"
        class="relative h-full flex items-center cursor-pointer px-2 rounded-lg hover:bg-surface-raised hover:bg-surface-raised/50 transition-colors group"
      >
        <CalendarIcon
          class="w-3.5 h-3.5 text-muted mr-1.5 shrink-0 group-hover:text-accent dark:text-accent transition-colors"
        />
        <span
          class="text-xs font-mono font-bold"
          :class="localEnd ? 'text-primary ' : 'text-muted'"
        >
          {{ localEnd ? formatDisplayDate(localEnd) : "dd/mm/aaaa" }}
        </span>
        <input
          ref="endInputRef"
          type="date"
          lang="es"
          v-model="localEnd"
          @change="onManualChange"
          class="absolute inset-0 w-full h-full opacity-0 pointer-events-none"
          tabindex="-1"
        />
      </div>

      <button
        v-if="localStart || localEnd"
        @click="clear"
        class="text-muted hover:text-rose-500 dark:text-rose-400 dark:text-rose-400 px-1.5 ml-1 shrink-0 cursor-pointer transition-colors text-xs font-bold"
        title="Limpiar fechas"
      >
        ×
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from "vue";
import { Calendar as CalendarIcon } from "lucide-vue-next";

const props = defineProps({
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
});
const emit = defineEmits(["update:startDate", "update:endDate"]);

const localStart = ref(props.startDate);
const localEnd = ref(props.endDate);

const startInputRef = ref(null);
const endInputRef = ref(null);

watch(
  () => props.startDate,
  (val) => {
    localStart.value = val;
  },
);
watch(
  () => props.endDate,
  (val) => {
    localEnd.value = val;
  },
);

function formatDisplayDate(dateStr) {
  if (!dateStr) return "";
  const parts = dateStr.split("-");
  if (parts.length === 3) return `${parts[2]}/${parts[1]}/${parts[0]}`;
  return dateStr;
}

function onManualChange() {
  emit("update:startDate", localStart.value);
  emit("update:endDate", localEnd.value);
}

function clear() {
  localStart.value = "";
  localEnd.value = "";
  emit("update:startDate", "");
  emit("update:endDate", "");
}

function triggerPicker(type) {
  const inputRef = type === "start" ? startInputRef : endInputRef;
  const el = inputRef.value;
  if (!el) return;

  if (typeof el.showPicker === "function") {
    try {
      el.showPicker();
    } catch (err) {
      console.warn("showPicker failed:", err);
    }
  } else {
    el.focus();
    el.click();
  }
}
</script>
