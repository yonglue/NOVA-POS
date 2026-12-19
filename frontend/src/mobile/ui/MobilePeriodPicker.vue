<template>
  <div ref="rootRef" class="relative z-30">
    <div class="grid grid-cols-5 gap-0.5">
      <MobileChip
        v-for="preset in presetButtons"
        :key="preset.key"
        :active="isPresetActive(preset.key)"
        class="!w-full !justify-center !whitespace-nowrap !px-0.5 !text-[9px] !tracking-tight"
        @click="choosePreset(preset.key)"
      >
        {{ preset.key === "custom" ? customPresetLabel : preset.label }}
      </MobileChip>
    </div>

    <Transition name="period-pop">
      <div
        v-if="customOpen"
        data-testid="period-custom-panel"
        class="absolute left-0 right-0 top-full z-30 mt-2 rounded-2xl border-2 border-accent/35 bg-surface p-3 shadow-2xl ring-1 ring-black/5"
      >
        <div class="mb-2.5 flex items-center gap-2">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
            <CalendarDays :size="16" />
          </span>
          <div class="min-w-0">
            <p class="text-[13px] font-black leading-tight text-primary">{{ $tv("Rango personalizado") }}</p>
            <p class="mt-0.5 text-[10px] font-semibold text-muted">{{ $tv("Elija la fecha de inicio y la fecha final") }}</p>
          </div>
        </div>
        <div class="grid grid-cols-1 gap-2.5">
          <label class="min-w-0">
            <span class="mb-1 flex items-center gap-1 text-[10px] font-black uppercase tracking-wider text-secondary">
              <span class="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true"></span>
              {{ $tv("Fecha inicial") }}
            </span>
            <input
              v-model="draftStart"
              type="date"
              :max="today"
              data-testid="period-custom-start"
              class="period-date-input h-11 w-full min-w-0 rounded-xl border-2 border-line bg-surface-raised px-3 font-mono text-[15px] font-bold text-primary outline-none transition-colors focus:border-accent focus:bg-surface focus:ring-2 focus:ring-accent/15"
            />
          </label>
          <label class="min-w-0">
            <span class="mb-1 flex items-center gap-1 text-[10px] font-black uppercase tracking-wider text-secondary">
              <span class="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true"></span>
              {{ $tv("Fecha final") }}
            </span>
            <input
              v-model="draftEnd"
              type="date"
              :min="draftStart || undefined"
              :max="today"
              data-testid="period-custom-end"
              class="period-date-input h-11 w-full min-w-0 rounded-xl border-2 border-line bg-surface-raised px-3 font-mono text-[15px] font-bold text-primary outline-none transition-colors focus:border-accent focus:bg-surface focus:ring-2 focus:ring-accent/15"
            />
          </label>
        </div>
        <p v-if="customError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ customError }}</p>
        <div class="mt-3 grid grid-cols-2 gap-2">
          <MobileButton variant="secondary" size="md" block @click="closeCustom">{{ $tv("Cancelar") }}</MobileButton>
          <MobileButton size="md" block data-testid="period-custom-apply" @click="applyCustom">{{ $tv("Aplicar") }}</MobileButton>
        </div>
      </div>
    </Transition>

    <p v-if="currentPreset !== 'today' && rangeLabel" class="mt-1.5 font-mono text-[10px] text-muted">{{ rangeLabel }}</p>
  </div>
</template>

<script setup>
// 移动端统一时间筛选：今天 / 7天 / 本月 / 全部 / 自定义区间。
// 首页报表和订单页共用，避免两处预设和自定义交互不一致。
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { CalendarDays } from "lucide-vue-next";
import MobileChip from "./MobileChip.vue";
import MobileButton from "./MobileButton.vue";
import { useMobileBack } from "./overlay";
import { localize, useI18n } from "../../composables/useI18n";
import { veAddDays, veDateKey, veMonthStart } from "../../utils/veDate";

const props = defineProps({
  preset: { type: String, default: "today" },
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
});
const emit = defineEmits(["change"]);

const { currentLang } = useI18n();
const today = veDateKey();
const rootRef = ref(null);
const customOpen = ref(false);
const draftStart = ref("");
const draftEnd = ref("");
const customError = ref("");

const currentPreset = computed(() => props.preset || "today");

const presetButtons = computed(() => {
  void currentLang.value;
  return [
    { key: "today", label: localize("Hoy") },
    { key: "7d", label: localize("7 días") },
    { key: "month", label: localize("Este mes") },
    { key: "all", label: localize("Todo") },
    { key: "custom", label: localize("Personalizado") },
  ];
});
const customPresetLabel = computed(() => {
  void currentLang.value;
  return localize("Personalizar");
});

const presetRange = (key) => {
  const base = veDateKey();
  if (key === "today") return { start: base, end: base };
  if (key === "7d") return { start: veAddDays(base, -6), end: base };
  if (key === "month") return { start: veMonthStart(base), end: base };
  if (key === "all") return { start: "", end: "" };
  return { start: props.startDate, end: props.endDate };
};

const formatRangeDate = (iso) => {
  if (!iso) return "";
  const [year, month, day] = iso.split("-").map(Number);
  if (!year || !month || !day) return iso;
  const map = { es: "es-VE", zh: "zh-CN", en: "en-US" };
  try {
    return new Date(year, month - 1, day).toLocaleDateString(map[currentLang.value] || "es-VE", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
};

const rangeLabel = computed(() =>
  props.startDate && props.endDate ? `${formatRangeDate(props.startDate)} → ${formatRangeDate(props.endDate)}` : "",
);

function isPresetActive(key) {
  if (key === "custom") return customOpen.value || currentPreset.value === "custom";
  return !customOpen.value && currentPreset.value === key;
}

function choosePreset(key) {
  if (key === "custom") {
    if (customOpen.value) {
      closeCustom();
      return;
    }
    customError.value = "";
    draftStart.value = props.startDate || veAddDays(veDateKey(), -6);
    draftEnd.value = props.endDate || veDateKey();
    customOpen.value = true;
    return;
  }
  customOpen.value = false;
  customError.value = "";
  const range = presetRange(key);
  emit("change", { preset: key, start: range.start, end: range.end });
}

function closeCustom() {
  customOpen.value = false;
  customError.value = "";
}

function applyCustom() {
  if (!draftStart.value || !draftEnd.value) {
    customError.value = localize("Seleccione un rango de fechas válido");
    return;
  }
  if (draftStart.value > draftEnd.value) {
    customError.value = localize("La fecha inicial no puede ser mayor que la final");
    return;
  }
  customOpen.value = false;
  customError.value = "";
  emit("change", { preset: "custom", start: draftStart.value, end: draftEnd.value });
}

watch(
  () => props.preset,
  (preset) => {
    if (preset !== "custom") customOpen.value = false;
  },
);

let swallowTimer = null;

function swallowNextOutsideClick(event) {
  event.preventDefault();
  event.stopPropagation();
  event.stopImmediatePropagation();
  cleanupClickSuppressor();
}

function cleanupClickSuppressor() {
  document.removeEventListener("click", swallowNextOutsideClick, true);
  if (swallowTimer) {
    clearTimeout(swallowTimer);
    swallowTimer = null;
  }
}

function handleOutsidePress(event) {
  if (!customOpen.value) return;
  if (rootRef.value && !rootRef.value.contains(event.target)) {
    closeCustom();
    // 这次点按只用来收起面板：吞掉随后的 click，避免误触下面的按钮或卡片。
    cleanupClickSuppressor();
    document.addEventListener("click", swallowNextOutsideClick, true);
    swallowTimer = setTimeout(cleanupClickSuppressor, 1500);
  }
}

onMounted(() => {
  document.addEventListener("pointerdown", handleOutsidePress, true);
});

onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleOutsidePress, true);
  cleanupClickSuppressor();
});

useMobileBack(
  () => customOpen.value,
  () => {
    customOpen.value = false;
    return true;
  },
);
</script>

<style scoped>
.period-date-input {
  display: block;
  max-width: 100%;
  box-sizing: border-box;
  -webkit-appearance: none;
  appearance: none;
}
.period-date-input::-webkit-date-and-time-value {
  text-align: left;
}
.period-pop-enter-active,
.period-pop-leave-active {
  transition: opacity 0.14s ease, transform 0.14s ease;
}
.period-pop-enter-from,
.period-pop-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
@media (prefers-reduced-motion: reduce) {
  .period-pop-enter-active,
  .period-pop-leave-active {
    transition: none;
  }
}
</style>
