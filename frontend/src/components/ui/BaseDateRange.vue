<!-- src/components/ui/BaseDateRange.vue -->
<!-- 全站统一日期控件：区间 / 单日期（as-of）。A 骨架 + C 预设 + D 单日期。 -->
<template>
  <div
    ref="rootRef"
    class="relative shrink-0"
    :class="[fluid ? 'flex w-full' : 'inline-flex', disabled ? 'opacity-50 pointer-events-none' : '']"
  >
    <button
      type="button"
      ref="triggerRef"
      :aria-expanded="panelOpen"
      aria-haspopup="dialog"
      :aria-label="ariaLabel"
      :data-testid="testId"
      class="group flex items-center gap-2 rounded-lg border bg-surface transition-colors outline-none"
      :class="[
        fluid ? 'w-full justify-between' : '',
        size === 'md' ? 'h-10 pl-3 pr-2.5' : 'h-9 pl-2.5 pr-2',
        panelOpen
          ? 'border-accent ring-2 ring-accent/15'
          : 'border-line hover:border-line-strong focus-visible:border-accent focus-visible:ring-2 focus-visible:ring-accent/15',
      ]"
      @click="togglePanel"
    >
      <CalendarDays
        :size="14"
        class="shrink-0 transition-colors"
        :class="panelOpen || hasValue ? 'text-accent' : 'text-muted group-hover:text-accent'"
      />

      <span v-if="!hasValue" class="text-xs font-medium text-muted whitespace-nowrap">
        {{ labels.placeholder }}
      </span>

      <span v-else class="flex items-baseline gap-1.5 whitespace-nowrap">
        <template v-if="mode === 'single'">
          <span class="text-[10px] font-semibold uppercase tracking-[0.06em] text-muted">{{ labels.asOf }}</span>
          <span class="font-mono text-xs font-semibold text-primary">{{ displayStart }}</span>
        </template>
        <template v-else>
          <span class="font-mono text-xs font-semibold text-primary">{{ displayStart }}</span>
          <span class="text-[11px] text-muted">→</span>
          <span class="font-mono text-xs font-semibold" :class="displayEnd ? 'text-primary' : 'text-muted'">
            {{ displayEnd || "dd/mm/aaaa" }}
          </span>
        </template>
      </span>

      <span
        v-if="hasValue && clearable"
        role="button"
        tabindex="0"
        :aria-label="labels.clear"
        class="ml-0.5 flex h-5 w-5 items-center justify-center rounded text-muted hover:bg-surface-raised hover:text-danger transition-colors"
        @click.stop="clear"
        @keydown.enter.stop.prevent="clear"
        @keydown.space.stop.prevent="clear"
      >
        <X :size="12" />
      </span>

      <ChevronDown
        :size="14"
        class="shrink-0 text-muted transition-transform"
        :class="panelOpen ? 'rotate-180' : ''"
      />
    </button>

    <Teleport to="body">
      <div
        v-if="panelOpen"
        class="fixed inset-0"
        :class="isMobile ? 'pointer-events-auto bg-black/40' : 'pointer-events-none'"
        :style="{ zIndex: panelZ }"
        @click.self="closePanel"
      >
        <div
          ref="panelRef"
          role="dialog"
          :aria-label="labels.dialog"
          data-erp-floating-layer
          class="pointer-events-auto bg-surface border border-line shadow-2xl overflow-hidden"
          :class="
            isMobile
              ? 'absolute inset-x-0 bottom-0 rounded-t-2xl border-b-0 max-h-[88dvh] overflow-y-auto overscroll-contain'
              : 'absolute rounded-xl'
          "
          :style="isMobile ? {} : panelStyle"
          @click.stop
        >
          <div class="flex items-center justify-between px-4 pt-3 pb-2 border-b border-line/60">
            <span class="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
              {{ mode === "single" ? labels.asOfTitle : labels.rangeTitle }}
            </span>
            <button
              type="button"
              class="flex h-7 w-7 items-center justify-center rounded-md text-muted hover:bg-surface-raised hover:text-primary"
              :aria-label="labels.close"
              @click="closePanel"
            >
              <X :size="14" />
            </button>
          </div>

          <div v-if="showPresets" class="px-4 pt-3">
            <div class="grid grid-cols-3 gap-1.5">
              <button
                v-for="preset in presets"
                :key="preset.key"
                type="button"
                class="h-8 rounded-md border px-2 text-[11px] font-semibold transition-colors"
                :class="
                  isPresetActive(preset)
                    ? 'border-accent/40 bg-accent/10 text-accent'
                    : 'border-line bg-surface text-secondary hover:border-line-strong hover:bg-surface-raised'
                "
                @click="applyPreset(preset)"
              >
                {{ preset.label }}
              </button>
            </div>
          </div>

          <div class="px-4 pt-3 pb-2">
            <div class="flex items-center justify-between mb-1.5">
              <button
                type="button"
                class="flex items-center justify-center rounded-md text-muted hover:bg-surface-raised hover:text-primary"
                :class="isMobile ? 'h-10 w-10' : 'h-7 w-7'"
                :aria-label="labels.prevMonth"
                @click="shiftMonth(-1)"
              >
                <ChevronLeft :size="15" />
              </button>

              <div class="flex flex-1 items-center" :class="isMobile ? 'justify-center' : 'justify-around'">
                <span
                  v-for="m in visibleMonths"
                  :key="m.key"
                  class="text-xs font-semibold text-primary"
                >
                  {{ m.label }}
                </span>
              </div>

              <button
                type="button"
                class="flex items-center justify-center rounded-md text-muted hover:bg-surface-raised hover:text-primary"
                :class="isMobile ? 'h-10 w-10' : 'h-7 w-7'"
                :aria-label="labels.nextMonth"
                @click="shiftMonth(1)"
              >
                <ChevronRight :size="15" />
              </button>
            </div>

            <div class="flex gap-4" :class="isMobile ? 'flex-col' : 'flex-row'">
              <div v-for="m in visibleMonths" :key="m.key" class="flex-1 min-w-0">
                <div class="grid grid-cols-7 gap-1 mb-1">
                  <span
                    v-for="(d, idx) in weekDays"
                    :key="`${m.key}-wd-${idx}`"
                    class="h-6 flex items-center justify-center text-[10px] font-semibold uppercase text-muted"
                  >
                    {{ d }}
                  </span>
                </div>
                <div class="grid grid-cols-7 gap-1">
                  <span v-for="n in m.offset" :key="`${m.key}-empty-${n}`" class="h-8" />
                  <button
                    v-for="day in m.days"
                    :key="day.iso"
                    type="button"
                    class="relative flex items-center justify-center rounded-md font-mono text-[11px] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
                    :class="[isMobile ? 'h-10' : 'h-9', dayClass(day.iso)]"
                    :aria-label="day.iso"
                    :aria-pressed="isSelected(day.iso)"
                    @mouseenter="hoverIso = day.iso"
                    @mouseleave="hoverIso = ''"
                    @click="selectDate(day.iso)"
                  >
                    {{ day.day }}
                    <span
                      v-if="day.iso === todayIso"
                      class="absolute bottom-1 left-1/2 h-1 w-1 -translate-x-1/2 rounded-full"
                      :class="isSelected(day.iso) ? 'bg-surface' : 'bg-accent'"
                    />
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div
            class="flex items-center justify-between gap-2 border-t border-line/60 px-4 pt-2.5"
            :class="isMobile ? 'pb-[calc(10px+env(safe-area-inset-bottom))]' : 'pb-2.5'"
          >
            <div class="min-w-0 text-[11px] text-muted font-mono truncate">
              <template v-if="mode === 'single'">
                {{ displayStart || labels.noDate }}
              </template>
              <template v-else-if="startDate && endDate">
                {{ displayStart }} → {{ displayEnd }}
              </template>
              <template v-else-if="startDate">
                {{ displayStart }} → <span class="text-muted">{{ labels.selectEnd }}</span>
              </template>
              <template v-else>{{ labels.noRange }}</template>
            </div>

            <div class="flex items-center gap-1.5 shrink-0">
              <button
                v-if="clearable"
                type="button"
                class="h-8 rounded-md px-2 text-[11px] font-semibold text-muted hover:bg-surface-raised hover:text-primary"
                @click="clear"
              >
                {{ labels.clear }}
              </button>
              <button
                type="button"
                class="h-8 rounded-md border border-line px-2.5 text-[11px] font-semibold text-secondary hover:bg-surface-raised"
                @click="closePanel"
              >
                {{ labels.cancel }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import {
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  X,
} from "lucide-vue-next";
import { localize, useI18n } from "../../composables/useI18n";
import { useMobileBack } from "../../mobile/ui/overlay";

const props = defineProps({
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
  /** range：起止区间；single：单日期 / 截至日期 */
  mode: { type: String, default: "range" },
  /** sm：36px 工具栏；md：40px 表单 */
  size: { type: String, default: "sm" },
  align: { type: String, default: "right" },
  showPresets: { type: Boolean, default: true },
  placeholder: { type: String, default: "" },
  disabled: { type: Boolean, default: false },
  fluid: { type: Boolean, default: false },
  clearable: { type: Boolean, default: true },
  includeAll: { type: Boolean, default: true },
  testId: { type: String, default: "date-range" },
  panelZ: { type: Number, default: 1000 }, // 高于 DialogShell 的 200/201，日期面板不能落到弹窗后面
});

const emit = defineEmits(["update:startDate", "update:endDate", "change"]);

const { currentLang } = useI18n();

const VE_TZ = "America/Caracas";
const todayIso = new Date().toLocaleDateString("en-CA", { timeZone: VE_TZ });

const rootRef = ref(null);
const triggerRef = ref(null);
const panelRef = ref(null);
const panelOpen = ref(false);
const viewYear = ref(Number(todayIso.slice(0, 4)));
const viewMonth = ref(Number(todayIso.slice(5, 7)) - 1);
const hoverIso = ref("");
const isMobile = ref(false);
const panelStyle = ref({ top: "0px", left: "0px", width: "640px" });

const locale = computed(() =>
  currentLang.value === "zh" ? "zh-CN" : currentLang.value === "en" ? "en-US" : "es-VE",
);

const labels = computed(() => ({
  placeholder: props.placeholder || localize("Seleccionar fechas"),
  asOf: localize("Al"),
  asOfTitle: localize("Fecha de corte"),
  rangeTitle: localize("Rango de fechas"),
  clear: localize("Limpiar"),
  cancel: localize("Cancelar"),
  close: localize("Cerrar"),
  prevMonth: localize("Mes anterior"),
  nextMonth: localize("Mes siguiente"),
  selectEnd: localize("seleccione fecha final"),
  noRange: localize("Sin rango seleccionado"),
  noDate: localize("Sin fecha"),
  dialog: localize("Selector de fechas"),
}));

const ariaLabel = computed(() =>
  props.mode === "single"
    ? `${labels.value.asOfTitle}: ${displayStart.value || labels.value.noDate}`
    : `${labels.value.rangeTitle}: ${displayStart.value || labels.value.noDate} → ${displayEnd.value || labels.value.noDate}`,
);

const hasValue = computed(() =>
  props.mode === "single" ? !!props.startDate : !!(props.startDate || props.endDate),
);

const displayStart = computed(() => formatDisplay(props.startDate));
const displayEnd = computed(() => formatDisplay(props.endDate));

function pad(n) {
  return String(n).padStart(2, "0");
}

function formatDisplay(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  if (!y || !m || !d) return iso;
  if (currentLang.value === "zh") return `${y}/${m}/${d}`;
  if (currentLang.value === "en") return `${m}/${d}/${y}`;
  return `${d}/${m}/${y}`;
}

function addDays(iso, delta) {
  if (!iso) return "";
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
}

function monthStart(iso) {
  return `${iso.slice(0, 7)}-01`;
}

function monthEnd(iso) {
  const [y, m] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10);
}

function prevMonthRange() {
  const [y, m] = todayIso.split("-").map(Number);
  const prevY = m === 1 ? y - 1 : y;
  const prevM = m === 1 ? 12 : m - 1;
  const first = `${prevY}-${pad(prevM)}-01`;
  return [first, monthEnd(first)];
}

/** 本周一 → 今天（周一为首日，与日历网格一致） */
function currentWeekRange() {
  const d = new Date(`${todayIso}T12:00:00Z`);
  const offset = (d.getUTCDay() + 6) % 7;
  return [addDays(todayIso, -offset), todayIso];
}

const presets = computed(() => {
  const [prevStart, prevEnd] = prevMonthRange();
  if (props.mode === "single") {
    return [
      { key: "today", label: localize("Hoy"), start: todayIso, end: todayIso },
      { key: "yesterday", label: localize("Ayer"), start: addDays(todayIso, -1), end: addDays(todayIso, -1) },
    ];
  }
  const [weekStart, weekEnd] = currentWeekRange();
  const list = [
    { key: "today", label: localize("Hoy"), start: todayIso, end: todayIso },
    { key: "yesterday", label: localize("Ayer"), start: addDays(todayIso, -1), end: addDays(todayIso, -1) },
    { key: "week", label: localize("Esta semana"), start: weekStart, end: weekEnd },
    { key: "7d", label: localize("Últimos 7 días"), start: addDays(todayIso, -6), end: todayIso },
    { key: "month", label: localize("Este mes"), start: monthStart(todayIso), end: todayIso },
    // 「整月」和「本月至今」不是一回事：税务台账按整月申报，缺了它就
    // 只能手点日历两下，每次都要确认月末是 30 还是 31。
    { key: "fullMonth", label: localize("Mes completo"), start: monthStart(todayIso), end: monthEnd(todayIso) },
    { key: "lastMonth", label: localize("Mes anterior"), start: prevStart, end: prevEnd },
  ];
  if (props.includeAll === true) {
    list.push({ key: "all", label: localize("Todo"), start: "", end: "" });
  }
  return list;
});

function isPresetActive(preset) {
  if (!preset.start && !preset.end) return !props.startDate && !props.endDate;
  return props.startDate === preset.start && props.endDate === preset.end;
}

function applyPreset(preset) {
  emitValue(preset.start, preset.end);
  closePanel();
}

function emitValue(start, end, { notify = true } = {}) {
  if (props.mode === "single") {
    emit("update:startDate", start);
    emit("update:endDate", start);
  } else {
    emit("update:startDate", start);
    emit("update:endDate", end);
  }
  if (notify) {
    emit("change", { start, end: props.mode === "single" ? start : end });
  }
}

const weekDays = computed(() => {
  const base = new Date(Date.UTC(2024, 0, 1)); // Monday
  const fmt = new Intl.DateTimeFormat(locale.value, {
    weekday: "short",
    timeZone: "UTC",
  });
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(base);
    d.setUTCDate(base.getUTCDate() + i);
    return fmt.format(d).replace(".", "");
  });
});

function buildMonth(year, month) {
  const first = new Date(Date.UTC(year, month, 1));
  const offset = (first.getUTCDay() + 6) % 7; // Monday first
  const daysInMonth = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const days = Array.from({ length: daysInMonth }, (_, i) => ({
    day: i + 1,
    iso: `${year}-${pad(month + 1)}-${pad(i + 1)}`,
  }));
  const monthName = new Intl.DateTimeFormat(locale.value, {
    month: "long",
    timeZone: "UTC",
  }).format(first);
  const label =
    currentLang.value === "zh"
      ? `${year}年${month + 1}月`
      : `${monthName.charAt(0).toUpperCase() + monthName.slice(1)} ${year}`;
  return {
    key: `${year}-${month}`,
    label,
    offset,
    days,
  };
}

const visibleMonths = computed(() => {
  const count = isMobile.value || props.mode === "single" ? 1 : 2;
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(Date.UTC(viewYear.value, viewMonth.value + i, 1));
    return buildMonth(d.getUTCFullYear(), d.getUTCMonth());
  });
});

function shiftMonth(delta) {
  const d = new Date(Date.UTC(viewYear.value, viewMonth.value + delta, 1));
  viewYear.value = d.getUTCFullYear();
  viewMonth.value = d.getUTCMonth();
}

function isSelected(iso) {
  return iso === props.startDate || (props.mode === "range" && iso === props.endDate);
}

function isInRange(iso) {
  if (props.mode !== "range" || !props.startDate) return false;
  const end = props.endDate || hoverIso.value;
  if (!end) return false;
  return iso > props.startDate && iso < end;
}

function dayClass(iso) {
  if (isSelected(iso)) return "bg-accent text-white shadow-sm";
  if (isInRange(iso)) return "bg-accent/10 text-primary";
  if (iso === todayIso) return "text-primary ring-1 ring-accent/40 hover:bg-surface-raised";
  return "text-secondary hover:bg-surface-raised";
}

function selectDate(iso) {
  if (props.mode === "single") {
    emitValue(iso, iso);
    closePanel();
    return;
  }
  if (!props.startDate || (props.startDate && props.endDate)) {
    // 第一次点选只更新起始日期，不触发查询；等用户选中结束日期再一次性通知。
    emitValue(iso, "", { notify: false });
    return;
  }
  // 只有开始日期，选择结束日期
  if (iso < props.startDate) {
    emitValue(iso, props.startDate);
  } else {
    emitValue(props.startDate, iso);
  }
  closePanel();
}

function clear() {
  emitValue("", "");
  closePanel();
}

function togglePanel() {
  panelOpen.value ? closePanel() : openPanel();
}

function openPanel() {
  const base = props.startDate || todayIso;
  viewYear.value = Number(base.slice(0, 4));
  viewMonth.value = Number(base.slice(5, 7)) - 1;
  hoverIso.value = "";
  panelOpen.value = true;
  nextTick(() => {
    updatePosition();
    panelRef.value?.focus?.();
  });
}

function closePanel() {
  panelOpen.value = false;
  hoverIso.value = "";
}

// 移动端日历面板打开时，系统返回键先收起日历面板。
useMobileBack(
  () => panelOpen.value && isMobile.value,
  () => closePanel(),
);

function updatePosition() {
  if (!triggerRef.value || isMobile.value) return;
  const rect = triggerRef.value.getBoundingClientRect();
  const preferredWidth = props.mode === "single" ? 360 : 660;
  const width = Math.min(preferredWidth, window.innerWidth - 24);
  const maxLeft = window.innerWidth - width - 12;
  let left = props.align === "left" ? rect.left : rect.right - width;
  // 右侧空间不足时改为从触发器左侧向右展开，避免弹层贴到屏幕最左边。
  if (left < 12) left = Math.min(rect.left, maxLeft);
  left = Math.max(12, Math.min(left, maxLeft));
  let top = rect.bottom + 8;
  const panelHeight = props.mode === "single" ? 360 : 430;
  if (top + panelHeight > window.innerHeight - 12) {
    top = Math.max(12, rect.top - panelHeight - 8);
  }
  panelStyle.value = { top: `${top}px`, left: `${left}px`, width: `${width}px` };
}

function syncViewport() {
  isMobile.value = window.innerWidth < 640;
  if (panelOpen.value) updatePosition();
}

function onKeydown(e) {
  if (e.key !== "Escape" || !panelOpen.value) return;
  // 捕获阶段先收起日期面板，避免同一次 ESC 又把后面的弹窗/抽屉关掉。
  e.preventDefault();
  e.stopPropagation();
  closePanel();
}

function onDocumentPointerDown(e) {
  if (!panelOpen.value || isMobile.value) return;
  const target = e.target;
  if (rootRef.value?.contains(target) || panelRef.value?.contains(target)) return;
  // 外层是 pointer-events-none，点击会继续落到下面的按钮，所以点退出/返回时
  // 日期面板收起且按钮动作照常执行。
  closePanel();
}

watch(
  () => [props.startDate, props.endDate],
  () => {
    if (panelOpen.value) updatePosition();
  },
);

onMounted(() => {
  syncViewport();
  window.addEventListener("resize", syncViewport);
  window.addEventListener("scroll", updatePosition, true);
  window.addEventListener("keydown", onKeydown, true);
  document.addEventListener("pointerdown", onDocumentPointerDown, true);
});

onUnmounted(() => {
  window.removeEventListener("resize", syncViewport);
  window.removeEventListener("scroll", updatePosition, true);
  window.removeEventListener("keydown", onKeydown, true);
  document.removeEventListener("pointerdown", onDocumentPointerDown, true);
});
</script>
