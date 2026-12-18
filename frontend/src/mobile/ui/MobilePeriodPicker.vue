<template>
  <div>
    <div class="grid grid-cols-4 gap-1.5">
      <MobileChip
        v-for="preset in mainPresets"
        :key="preset.key"
        :active="currentPreset === preset.key"
        class="!w-full !justify-center !whitespace-nowrap !px-1 !text-[10px]"
        @click="choosePreset(preset.key)"
      >
        {{ preset.label }}
      </MobileChip>
      <MobileChip
        :active="currentPreset === 'custom'"
        class="col-span-4 !w-full !justify-center !px-1.5"
        @click="choosePreset('custom')"
      >
        {{ customPresetLabel }}
      </MobileChip>
    </div>

    <div v-if="customOpen" class="mt-2 rounded-xl border border-line bg-surface p-2.5 shadow-xs">
      <div class="grid grid-cols-2 gap-2">
        <label class="min-w-0">
          <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Desde") }}</span>
          <input
            v-model="draftStart"
            type="date"
            :max="today"
            data-testid="period-custom-start"
            class="mt-1 h-10 w-full min-w-0 rounded-lg border border-line bg-surface px-2 font-mono text-xs font-semibold text-primary outline-none focus:border-accent"
          />
        </label>
        <label class="min-w-0">
          <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Hasta") }}</span>
          <input
            v-model="draftEnd"
            type="date"
            :min="draftStart || undefined"
            :max="today"
            data-testid="period-custom-end"
            class="mt-1 h-10 w-full min-w-0 rounded-lg border border-line bg-surface px-2 font-mono text-xs font-semibold text-primary outline-none focus:border-accent"
          />
        </label>
      </div>
      <p v-if="customError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ customError }}</p>
      <div class="mt-2 grid grid-cols-2 gap-2">
        <MobileButton variant="ghost" size="sm" block @click="closeCustom">{{ $tv("Cancelar") }}</MobileButton>
        <MobileButton size="sm" block data-testid="period-custom-apply" @click="applyCustom">{{ $tv("Aplicar") }}</MobileButton>
      </div>
    </div>

    <p v-if="currentPreset !== 'today' && rangeLabel" class="mt-1.5 font-mono text-[10px] text-muted">{{ rangeLabel }}</p>
  </div>
</template>

<script setup>
// 移动端统一时间筛选：今天 / 7天 / 本月 / 上个月 / 自定义区间。
// 首页报表和订单页共用，避免两处预设和自定义交互不一致。
import { computed, ref, watch } from "vue";
import MobileChip from "./MobileChip.vue";
import MobileButton from "./MobileButton.vue";
import { useMobileBack } from "./overlay";
import { localize, useI18n } from "../../composables/useI18n";
import { veAddDays, veDateKey, veMonthStart, vePreviousMonthRange } from "../../utils/veDate";

const props = defineProps({
  preset: { type: String, default: "today" },
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
});
const emit = defineEmits(["change"]);

const { currentLang } = useI18n();
const today = veDateKey();
const customOpen = ref(false);
const draftStart = ref("");
const draftEnd = ref("");
const customError = ref("");

const currentPreset = computed(() => props.preset || "today");

const mainPresets = computed(() => {
  void currentLang.value;
  return [
    { key: "today", label: localize("Hoy") },
    { key: "7d", label: localize("7 días") },
    { key: "month", label: localize("Mes") },
    { key: "previous", label: localize("Mes anterior") },
  ];
});
const customPresetLabel = computed(() => {
  void currentLang.value;
  return localize("Personalizado");
});

const presetRange = (key) => {
  const base = veDateKey();
  if (key === "today") return { start: base, end: base };
  if (key === "7d") return { start: veAddDays(base, -6), end: base };
  if (key === "month") return { start: veMonthStart(base), end: base };
  if (key === "previous") return vePreviousMonthRange(base);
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

function choosePreset(key) {
  if (key === "custom") {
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

useMobileBack(
  () => customOpen.value,
  () => {
    customOpen.value = false;
    return true;
  },
);
</script>
