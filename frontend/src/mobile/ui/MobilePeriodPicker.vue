<template>
  <div ref="rootRef" class="relative min-w-0">
    <!-- 周期预设全部使用本地化文字；窄屏横向滚动兜底，不截断文字 -->
    <div ref="presetRowRef" class="flex min-w-0 gap-1.5 overflow-x-auto pb-0.5" data-testid="period-presets">
      <MobileChip
        v-for="preset in presetButtons"
        :key="preset.key"
        :data-testid="`period-preset-${preset.key}`"
        :active="isPresetActive(preset.key)"
        :aria-label="preset.ariaLabel"
        :title="preset.ariaLabel"
        class="period-preset-chip !h-9 !justify-center !px-1 !text-[11px]"
        @click="choosePreset(preset.key)"
      >
        <span class="text-center text-[11px] font-black leading-none tabular-nums">{{ preset.label }}</span>
      </MobileChip>
    </div>

    <Teleport to="body">
      <Transition name="period-pop">
        <div
          v-if="customOpen"
          class="fixed inset-0 z-[var(--mobile-z-bottom-sheet)] flex items-end justify-center bg-scrim p-2 pb-[calc(8px+env(safe-area-inset-bottom))] pt-[calc(8px+env(safe-area-inset-top))] sm:items-center"
        >
          <div
            ref="panelRef"
            data-testid="period-custom-panel"
            class="flex max-h-full w-full max-w-md flex-col overflow-hidden rounded-2xl border-2 border-accent/35 bg-surface shadow-2xl ring-1 ring-black/5"
          >
            <div class="min-h-0 flex-1 overflow-y-auto overscroll-contain p-3">
              <div class="mb-2.5 flex items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent/10 text-accent">
                  <CalendarDays :size="16" />
                </span>
                <div class="min-w-0">
                  <p class="text-[13px] font-black leading-tight text-primary">{{ $tv("Rango personalizado") }}</p>
                  <p class="mt-0.5 text-[10px] font-semibold text-muted">{{ $tv("Elija la fecha de inicio y la fecha final") }}</p>
                </div>
              </div>

              <div class="space-y-2.5">
                <div>
                  <span class="mb-1 flex items-center gap-1 text-[10px] font-black uppercase tracking-wider text-secondary">
                    <span class="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true"></span>
                    {{ $tv("Fecha inicial") }}
                  </span>
                  <button
                    type="button"
                    data-testid="period-custom-start"
                    aria-haspopup="dialog"
                    :aria-expanded="activeField === 'start'"
                    class="period-date-trigger flex h-11 w-full items-center justify-between gap-2 rounded-xl border-2 px-3 text-left transition-colors"
                    :class="activeField === 'start' ? 'border-accent bg-surface ring-2 ring-accent/15' : 'border-line bg-surface-raised'"
                    @click="openCalendar('start')"
                  >
                    <span class="flex min-w-0 items-center gap-2">
                      <CalendarDays :size="15" class="shrink-0 text-accent" />
                      <span class="truncate font-mono text-[15px] font-bold text-primary">{{ formatRangeDate(draftStart) }}</span>
                    </span>
                    <ChevronDown
                      :size="16"
                      class="shrink-0 transition-transform"
                      :class="activeField === 'start' ? 'rotate-180 text-accent' : 'text-muted'"
                    />
                  </button>
                </div>

                <div>
                  <span class="mb-1 flex items-center gap-1 text-[10px] font-black uppercase tracking-wider text-secondary">
                    <span class="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true"></span>
                    {{ $tv("Fecha final") }}
                  </span>
                  <button
                    type="button"
                    data-testid="period-custom-end"
                    aria-haspopup="dialog"
                    :aria-expanded="activeField === 'end'"
                    class="period-date-trigger flex h-11 w-full items-center justify-between gap-2 rounded-xl border-2 px-3 text-left transition-colors"
                    :class="activeField === 'end' ? 'border-accent bg-surface ring-2 ring-accent/15' : 'border-line bg-surface-raised'"
                    @click="openCalendar('end')"
                  >
                    <span class="flex min-w-0 items-center gap-2">
                      <CalendarDays :size="15" class="shrink-0 text-accent" />
                      <span class="truncate font-mono text-[15px] font-bold text-primary">{{ formatRangeDate(draftEnd) }}</span>
                    </span>
                    <ChevronDown
                      :size="16"
                      class="shrink-0 transition-transform"
                      :class="activeField === 'end' ? 'rotate-180 text-accent' : 'text-muted'"
                    />
                  </button>
                </div>
              </div>

              <div
                v-if="activeField"
                data-testid="period-calendar"
                class="mt-2.5 rounded-xl border border-line bg-surface p-1.5 shadow-sm"
              >
                <div class="mb-1.5 flex items-center justify-between gap-2">
                  <button
                    type="button"
                    data-testid="calendar-prev-month"
                    :aria-label="$tv('Mes anterior')"
                    class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-line bg-surface text-primary transition-transform active:scale-95"
                    @click="shiftCalendarMonth(-1)"
                  >
                    <ChevronLeft :size="18" />
                  </button>
                  <span class="min-w-0 flex-1 truncate text-center text-[13px] font-black text-primary">{{ calendarTitle }}</span>
                  <button
                    type="button"
                    data-testid="calendar-next-month"
                    :aria-label="$tv('Mes siguiente')"
                    :disabled="!canNextMonth"
                    class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-line bg-surface text-primary transition-transform active:scale-95 disabled:pointer-events-none disabled:opacity-30"
                    @click="shiftCalendarMonth(1)"
                  >
                    <ChevronRight :size="18" />
                  </button>
                </div>
                <div class="grid grid-cols-7 gap-0.5 text-center">
                  <span
                    v-for="label in weekdayLabels"
                    :key="label"
                    class="py-1 text-[10px] font-bold uppercase text-muted"
                  >{{ label }}</span>
                  <template v-for="cell in calendarDays" :key="cell.key">
                    <span v-if="cell.blank" aria-hidden="true"></span>
                    <button
                      v-else
                      type="button"
                      :data-date="cell.key"
                      :disabled="cell.disabled"
                      :aria-label="formatLongDate(cell.key)"
                      :aria-pressed="cell.selected"
                      class="flex h-10 min-w-0 w-full items-center justify-center rounded-lg text-[13px] font-bold transition-colors disabled:pointer-events-none disabled:opacity-25"
                      :class="
                        cell.selected
                          ? 'bg-accent text-white shadow-sm'
                          : cell.today
                            ? 'border border-accent/50 text-accent'
                            : 'text-primary active:bg-accent/10'
                      "
                      @click="chooseDate(cell)"
                    >{{ cell.day }}</button>
                  </template>
                </div>
              </div>

              <p v-if="customError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ customError }}</p>
            </div>

            <div class="shrink-0 border-t border-line bg-surface px-3 py-2.5">
              <div class="grid grid-cols-2 gap-2">
                <MobileButton variant="secondary" size="md" block @click="closeCustom">{{ $tv("Cancelar") }}</MobileButton>
                <MobileButton size="md" block data-testid="period-custom-apply" @click="applyCustom">{{ $tv("Aplicar") }}</MobileButton>
              </div>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <p
      v-if="showRangeLabel"
      data-testid="period-range-label"
      class="mt-1.5 min-h-[15px] truncate font-mono text-[11px] leading-[15px] text-muted"
      aria-live="polite"
    >{{ displayRangeLabel }}</p>
  </div>
</template>
<script setup>
// 移动端统一时间筛选：今天 / 7天 / 本月 / 全部 / 自定义区间。
// 首页报表和订单页共用，避免两处预设和自定义交互不一致。
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight } from "lucide-vue-next";
import MobileChip from "./MobileChip.vue";
import MobileButton from "./MobileButton.vue";
import { useMobileBack } from "./overlay";
import { localize, useI18n } from "../../composables/useI18n";
import { veAddDays, veDateKey, veMonthStart } from "../../utils/veDate";

const props = defineProps({
  preset: { type: String, default: "today" },
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
  showRangeLabel: { type: Boolean, default: true },
});
const emit = defineEmits(["change"]);

const { currentLang } = useI18n();
const today = veDateKey();
const rootRef = ref(null);
const presetRowRef = ref(null);
const panelRef = ref(null);
const customOpen = ref(false);
const activeField = ref(null);
const calendarMonth = ref("");
const draftStart = ref("");
const draftEnd = ref("");
const customError = ref("");

const locale = computed(() => {
  const map = { es: "es-VE", zh: "zh-CN", en: "en-US" };
  return map[currentLang.value] || "es-VE";
});
const currentPreset = computed(() => props.preset || "today");

// 5 个预设全部使用可见文字：中文「1天 / 7天 / 本月 / 全部 / 自定义」，
// 西语「1d / 7d / 1m / Todo / Rango」，英语「1d / 7d / 1m / All / Custom」。
// 完整名称放 aria-label / title。注意：本月仍沿用自然月至今口径，不是滚动 30 天。
const presetButtons = computed(() => {
  void currentLang.value;
  const lang = currentLang.value;
  const visible =
    lang === "zh"
      ? ["1天", "7天", "本月", "全部", "自定义"]
      : lang === "en"
        ? ["1d", "7d", "1m", "All", "Custom"]
        : ["1d", "7d", "1m", "Todo", "Rango"];
  return [
    { key: "today", label: visible[0], ariaLabel: localize("Hoy") },
    { key: "7d", label: visible[1], ariaLabel: localize("7 días") },
    { key: "month", label: visible[2], ariaLabel: localize("Este mes") },
    { key: "all", label: visible[3], ariaLabel: localize("Todo") },
    { key: "custom", label: visible[4], ariaLabel: localize("Personalizar") },
  ];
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
  try {
    const text = new Date(year, month - 1, day).toLocaleDateString(locale.value, {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
    return text.charAt(0).toUpperCase() + text.slice(1);
  } catch {
    return iso;
  }
};

const formatLongDate = (iso) => {
  const [year, month, day] = iso.split("-").map(Number);
  try {
    return new Date(year, month - 1, day).toLocaleDateString(locale.value, {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  } catch {
    return iso;
  }
};

const calendarTitle = computed(() => {
  if (!calendarMonth.value) return "";
  const [year, month] = calendarMonth.value.split("-").map(Number);
  if (!year || !month) return calendarMonth.value;
  try {
    const text = new Date(year, month - 1, 1).toLocaleDateString(locale.value, {
      month: "long",
      year: "numeric",
    });
    return text.charAt(0).toUpperCase() + text.slice(1);
  } catch {
    return calendarMonth.value;
  }
});

// 周一为一周起点，和西语地区日历习惯一致。
const weekdayLabels = computed(() =>
  Array.from({ length: 7 }, (_, index) => {
    const text = new Date(2024, 0, 1 + index)
      .toLocaleDateString(locale.value, { weekday: "short" })
      .replace(/\./g, "");
    return text.length > 3 ? text.slice(0, 3) : text;
  }),
);

const calendarDays = computed(() => {
  if (!activeField.value || !calendarMonth.value) return [];
  const [year, month] = calendarMonth.value.split("-").map(Number);
  if (!year || !month) return [];
  const offset = (new Date(year, month - 1, 1).getDay() + 6) % 7;
  const daysInMonth = new Date(year, month, 0).getDate();
  const selected = activeField.value === "start" ? draftStart.value : draftEnd.value;
  const minKey = activeField.value === "end" ? draftStart.value : "";
  const cells = [];
  for (let index = 0; index < offset; index += 1) {
    cells.push({ key: `blank-${index}`, blank: true });
  }
  for (let day = 1; day <= daysInMonth; day += 1) {
    const key = `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    cells.push({
      key,
      day,
      blank: false,
      selected: key === selected,
      today: key === today,
      disabled: key > today || Boolean(minKey && key < minKey),
    });
  }
  return cells;
});

const canNextMonth = computed(() => Boolean(calendarMonth.value) && calendarMonth.value < today.slice(0, 7));

const rangeLabel = computed(() =>
  props.startDate && props.endDate ? `${formatRangeDate(props.startDate)} → ${formatRangeDate(props.endDate)}` : "",
);
// 今天只显示单日，但始终保持同一行高度，切换预设时不会把下方内容顶下去。
const displayRangeLabel = computed(() => {
  if (!rangeLabel.value) return "";
  if (currentPreset.value === "today" && props.startDate && props.startDate === props.endDate) {
    return formatRangeDate(props.startDate);
  }
  return rangeLabel.value;
});

function isPresetActive(key) {
  if (key === "custom") return customOpen.value || currentPreset.value === "custom";
  return !customOpen.value && currentPreset.value === key;
}

function openCalendar(field) {
  if (activeField.value === field) {
    activeField.value = null;
    return;
  }
  customError.value = "";
  const seed = field === "start" ? draftStart.value : draftEnd.value;
  calendarMonth.value = (seed || today).slice(0, 7);
  activeField.value = field;
}

function shiftCalendarMonth(delta) {
  if (!calendarMonth.value) return;
  const [year, month] = calendarMonth.value.split("-").map(Number);
  const shifted = new Date(year, month - 1 + delta, 1);
  calendarMonth.value = `${shifted.getFullYear()}-${String(shifted.getMonth() + 1).padStart(2, "0")}`;
}

function chooseDate(cell) {
  if (!cell || cell.blank || cell.disabled) return;
  if (activeField.value === "start") {
    draftStart.value = cell.key;
    if (!draftEnd.value || draftStart.value > draftEnd.value) draftEnd.value = cell.key;
  } else {
    draftEnd.value = cell.key;
    if (!draftStart.value) draftStart.value = cell.key;
  }
  // 点选日期后立即收起日历，只保留自定义面板。
  activeField.value = null;
  customError.value = "";
}

function choosePreset(key) {
  if (key === "custom") {
    if (customOpen.value) {
      closeCustom();
      return;
    }
    customError.value = "";
    activeField.value = null;
    draftStart.value = props.startDate || veAddDays(veDateKey(), -6);
    draftEnd.value = props.endDate || veDateKey();
    customOpen.value = true;
    return;
  }
  customOpen.value = false;
  activeField.value = null;
  customError.value = "";
  const range = presetRange(key);
  emit("change", { preset: key, start: range.start, end: range.end });
}

function closeCustom() {
  customOpen.value = false;
  activeField.value = null;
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
  activeField.value = null;
  customError.value = "";
  emit("change", { preset: "custom", start: draftStart.value, end: draftEnd.value });
}

watch(
  () => props.preset,
  (preset) => {
    if (preset !== "custom") {
      customOpen.value = false;
      activeField.value = null;
    }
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
  const inRoot = rootRef.value?.contains(event.target);
  const inPanel = panelRef.value?.contains(event.target);
  if (!inRoot && !inPanel) {
    closeCustom();
    // 这次点按只用来收起面板：吞掉随后的 click，避免误触下面的按钮或卡片。
    cleanupClickSuppressor();
    document.addEventListener("click", swallowNextOutsideClick, true);
    swallowTimer = setTimeout(cleanupClickSuppressor, 1500);
  }
}

function ensureActivePresetVisible() {
  nextTick(() => {
    const row = presetRowRef.value;
    if (!row) return;
    const key = currentPreset.value;
    const el = row.querySelector(`[data-testid="period-preset-${key}"]`);
    if (!el) return;
    const left = el.offsetLeft;
    const right = left + el.offsetWidth;
    if (left < row.scrollLeft) {
      row.scrollLeft = Math.max(0, left - 4);
    } else if (right > row.scrollLeft + row.clientWidth) {
      row.scrollLeft = right - row.clientWidth + 4;
    }
  });
}

watch(() => [props.preset, currentLang.value], ensureActivePresetVisible);

onMounted(() => {
  document.addEventListener("pointerdown", handleOutsidePress, true);
  ensureActivePresetVisible();
});

onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", handleOutsidePress, true);
  cleanupClickSuppressor();
});

useMobileBack(
  () => customOpen.value,
  () => {
    if (activeField.value) {
      activeField.value = null;
      return true;
    }
    closeCustom();
    return true;
  },
);
</script>

<style scoped>
/* 有富余宽度时预设胶囊等比例伸展撑满整行，避免右侧留出空位；空间不足时仍按原宽横向滚动 */
.period-preset-chip {
  flex: 1 1 0;
  min-width: max-content;
}
.period-date-trigger {
  -webkit-tap-highlight-color: transparent;
}
.period-pop-enter-active,
.period-pop-leave-active {
  transition: opacity 0.14s ease, transform 0.14s ease;
}
.period-pop-enter-from,
.period-pop-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
@media (prefers-reduced-motion: reduce) {
  .period-pop-enter-active,
  .period-pop-leave-active {
    transition: none;
  }
}
</style>
