<template>
  <div class="relative flex min-h-0 min-w-0 flex-col overflow-hidden bg-[#e8ecf2]">
    <!-- 左上角悬浮单据/纸张切换：默认只显示一枚胶囊，展开后再选纸张与引擎 -->
    <div class="pointer-events-none absolute left-2.5 top-2 z-40 flex max-w-[calc(100%-1rem)] items-start gap-1.5">
      <div class="pointer-events-auto relative z-50">
        <button
          type="button"
          class="relative z-50 inline-flex max-w-full items-center gap-1.5 rounded-full border border-line/70 bg-surface/95 px-3 py-1.5 text-xs font-bold text-primary shadow-lg backdrop-blur transition-colors hover:border-accent"
          :aria-expanded="comboMenuOpen"
          :title="$tv('Formato de impresión')"
          data-testid="print-preview-switcher-toggle"
          @click="toggleComboMenu"
        >
          <span class="truncate">{{ $tv(current.doc_label) }} · {{ paperShort(current.paper) }}</span>
          <span class="hidden text-[10px] font-semibold text-muted sm:inline">{{ $tv(rendererKindLabel(current.renderer)) }}</span>
          <ChevronDown class="h-3.5 w-3.5 shrink-0 text-muted transition-transform" :class="comboMenuOpen ? 'rotate-180' : ''" />
        </button>
        <div v-if="comboMenuOpen" class="fixed inset-0 z-40" @click="$emit('combo-menu-change', false)"></div>
        <div
          v-if="comboMenuOpen"
          class="absolute left-0 top-full z-50 mt-1.5 w-[min(360px,calc(100vw-3rem))] rounded-xl border border-line bg-surface p-3 shadow-2xl"
          data-testid="print-preview-switcher-popover"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="truncate text-sm font-bold text-primary">{{ $tv(current.doc_label) }} · {{ paperShort(current.paper) }}</p>
              <p class="mt-0.5 text-[11px] text-muted">
                {{ $tv(current.renderer_label) }}
                <span v-if="current.source === 'custom' && current.version"> · v{{ current.version }}</span>
                <span v-else> · {{ $tv("Predeterminada") }}</span>
              </p>
            </div>
            <span
              v-if="current"
              class="shrink-0 rounded-full border border-line bg-surface px-2 py-0.5 text-[10px] font-bold text-muted"
              data-testid="print-preview-format-badge"
            >{{ paperShort(current.paper) }} · {{ $tv(rendererKindLabel(current.renderer)) }}</span>
          </div>
          <div
            v-if="previewSwitcher.papers.length > 1 || previewSwitcher.renderers.length > 1"
            class="mt-3 space-y-2.5"
            data-testid="print-preview-switcher"
          >
            <div v-if="previewSwitcher.papers.length > 1" class="space-y-1" data-testid="print-paper-chips">
              <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Formato de impresión") }}</p>
              <div class="flex flex-wrap items-center gap-1">
                <button
                  v-for="entry in previewSwitcher.papers"
                  :key="comboKey(entry.combo)"
                  type="button"
                  class="rounded-full border px-2.5 py-1 text-[11px] font-bold transition-colors"
                  :class="isSelected(entry.combo) ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted hover:bg-surface-raised'"
                  :title="`${$tv(entry.combo.doc_label)} · ${$tv(entry.label)}`"
                  :data-testid="`print-combo-${entry.combo.doc_type}-${entry.combo.paper}-${entry.combo.renderer}`"
                  @click="pickCombo(entry.combo)"
                >
                  {{ $tv(entry.label) }}
                  <span v-if="entry.combo.source === 'custom' || entry.combo.has_draft">•</span>
                </button>
              </div>
            </div>
            <div v-if="previewSwitcher.renderers.length > 1" class="space-y-1" data-testid="print-renderer-chips">
              <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Motor de impresión") }}</p>
              <div class="flex flex-wrap items-center gap-1">
                <button
                  v-for="combo in previewSwitcher.renderers"
                  :key="comboKey(combo)"
                  type="button"
                  class="rounded-full border px-2.5 py-1 text-[11px] font-bold transition-colors"
                  :class="isSelected(combo) ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted hover:bg-surface-raised'"
                  :data-testid="`print-renderer-${combo.doc_type}-${combo.paper}-${combo.renderer}`"
                  @click="pickCombo(combo)"
                >
                  {{ $tv(rendererKindLabel(combo.renderer)) }}
                  <span v-if="combo.source === 'custom' || combo.has_draft">•</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
      <span
        v-if="current?.renderer === 'escpos'"
        class="pointer-events-auto mt-0.5 rounded-full border border-warning/30 bg-warning/15 px-2 py-1 text-[10px] font-bold text-warning shadow-sm backdrop-blur"
        data-testid="print-preview-approximate"
      >{{ $tv("Vista aproximada") }}</span>
    </div>

    <!-- 顶部居中悬浮提示（自由排版说明 / 超框警告），不占据画布高度 -->
    <div class="pointer-events-none absolute inset-x-0 top-2 z-30 mx-auto hidden w-fit max-w-[min(560px,calc(100%-400px))] flex-col items-center gap-1.5 xl:flex">
      <div
        v-if="isLayoutActive"
        class="pointer-events-auto flex max-w-full items-center gap-1.5 rounded-full border border-accent/30 bg-surface/95 px-3 py-1.5 shadow-lg backdrop-blur"
        data-testid="print-layout-bar"
      >
        <GripVertical class="h-3.5 w-3.5 shrink-0 text-accent" />
        <span class="truncate text-[11px] leading-snug text-muted">
          {{ isLabelLayoutTarget
            ? $tv("Arrastre los elementos en la etiqueta; arrastre bordes o esquinas para cambiar el tamaño · doble clic = restablecer")
            : $tv("Arrastre los bloques en cualquier dirección; arrastre bordes o esquinas para cambiar ancho y alto · doble clic = restablecer · Alt = desactivar imán") }}
        </span>
      </div>
      <div
        v-if="previewOverflow > 0"
        class="flex items-center gap-1.5 rounded-full border border-warning/40 bg-surface/95 px-3 py-1.5 text-[11px] font-bold text-warning shadow-lg backdrop-blur"
        data-testid="print-preview-overflow"
      >{{ $tv("Excede el bloque") }}: {{ previewOverflow }}</div>
    </div>

    <div v-if="previewHtml" class="relative min-h-[60vh] flex-1 overflow-hidden xl:min-h-0">
      <iframe
        :ref="setPreviewFrameElement"
        :srcdoc="previewHtml"
        class="h-full w-full border-0 bg-[#e8ecf2]"
        sandbox="allow-same-origin"
        :title="$tv('Vista previa')"
        data-testid="print-template-preview"
        @load="onPreviewLoad"
      ></iframe>
    </div>
    <div v-else-if="isPdfSample" class="flex flex-1 items-center justify-center p-6">
      <p class="rounded-lg border border-dashed border-line bg-surface/90 px-4 py-3 text-center text-xs text-muted">
        {{ $tv("PDF: pulse «Probar muestra» para generar una muestra en una pestaña nueva.") }}
      </p>
    </div>
    <div v-else class="flex flex-1 items-center justify-center p-6">
      <p class="rounded-lg border border-dashed border-line bg-surface/90 px-4 py-3 text-center text-xs text-muted">
        {{ $tv("Seleccione un formato para ver la vista previa.") }}
      </p>
    </div>

    <!-- 校准条：浮在画布底部工具条上方 -->
    <TemplateCalibrationBar
      v-if="isCalibrationActive"
      :x="calibrationX"
      :y="calibrationY"
      :format-value="formatCalibration"
      @nudge="nudgeCalibration"
      @reset="resetCalibration"
    />

    <!-- 画布底部悬浮工具条：缩放菜单 + 适应宽度/页面 + 自由排版/校准/试打 -->
    <div
      class="absolute inset-x-0 bottom-2.5 z-40 mx-auto flex w-fit max-w-[calc(100%-1rem)] flex-wrap items-center justify-center gap-1.5 rounded-xl border border-line/80 bg-surface/95 px-1.5 py-1.5 shadow-2xl backdrop-blur"
      data-testid="print-preview-toolbar"
    >
      <button
        type="button"
        class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border transition-colors"
        :class="panMode ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
        :title="$tv('Mover lienzo')"
        :aria-label="$tv('Mover lienzo')"
        :aria-pressed="panMode"
        data-testid="print-pan-toggle"
        @click="togglePanMode"
      ><Hand class="h-4 w-4" /></button>
      <div v-if="previewHtml" class="relative z-50 flex items-center gap-0.5 rounded-lg border border-line bg-surface-raised px-0.5" data-testid="print-preview-zoom">
        <button
          type="button"
          class="relative z-50 rounded px-1.5 py-1 text-xs font-bold text-muted hover:bg-surface"
          :aria-label="$tv('Reducir')"
          :title="$tv('Reducir')"
          data-testid="print-preview-zoom-out"
          @click="stepZoom(-10)"
        >−</button>
        <button
          type="button"
          class="relative z-50 min-w-[46px] rounded px-1 py-1 text-[11px] font-bold text-primary hover:bg-surface"
          :title="$tv('Restablecer zoom')"
          data-testid="print-preview-zoom-value"
          :aria-expanded="zoomMenuOpen"
          @click="toggleZoomMenu"
        >{{ previewZoom }}%</button>
        <button
          type="button"
          class="relative z-50 rounded px-1.5 py-1 text-xs font-bold text-muted hover:bg-surface"
          :aria-label="$tv('Ampliar')"
          :title="$tv('Ampliar')"
          data-testid="print-preview-zoom-in"
          @click="stepZoom(10)"
        >+</button>
        <div v-if="zoomMenuOpen" class="fixed inset-0 z-40" @click="$emit('zoom-menu-change', false)"></div>
        <div
          v-if="zoomMenuOpen"
          class="absolute bottom-full left-1/2 z-50 mb-2 w-52 -translate-x-1/2 rounded-xl border border-line bg-surface p-2 shadow-2xl"
          data-testid="print-preview-zoom-menu"
        >
          <p class="px-1 pb-1.5 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Zoom") }}</p>
          <div class="grid grid-cols-3 gap-1">
            <button
              v-for="preset in zoomPresets"
              :key="preset"
              type="button"
              class="rounded-md border px-1 py-1 text-[11px] font-bold transition-colors"
              :class="fitMode === null && previewZoom === preset ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
              :data-testid="`print-preview-zoom-preset-${preset}`"
              @click="pickZoomPreset(preset)"
            >{{ preset }}%</button>
          </div>
          <div class="my-1.5 border-t border-line"></div>
          <button
            type="button"
            class="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-[11px] font-bold text-muted hover:bg-surface-raised"
            data-testid="print-preview-zoom-menu-fit-width"
            @click="pickFitWidth()"
          >
            <span>{{ $tv("Ajustar al ancho") }}</span>
            <Check v-if="fitMode === 'width'" class="h-3.5 w-3.5 text-accent" />
          </button>
          <button
            type="button"
            class="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-[11px] font-bold text-muted hover:bg-surface-raised"
            data-testid="print-preview-zoom-menu-fit-page"
            @click="pickFitPage()"
          >
            <span>{{ $tv("Ajustar a la página") }}</span>
            <Check v-if="fitMode === 'page'" class="h-3.5 w-3.5 text-accent" />
          </button>
        </div>
      </div>
      <button
        v-if="previewHtml && current?.renderer === 'pdf'"
        type="button"
        class="inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-[11px] font-bold transition-colors"
        :class="fitMode === 'width' ? 'border-accent bg-accent/15 text-accent' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
        :title="$tv('Ajustar al ancho')"
        data-testid="print-preview-fit-width"
        @click="pickFitWidth()"
      >{{ $tv("Ajustar al ancho") }}</button>
      <button
        v-if="previewHtml && current?.renderer === 'pdf'"
        type="button"
        class="inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-[11px] font-bold transition-colors"
        :class="fitMode === 'page' ? 'border-accent bg-accent/15 text-accent' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
        :title="$tv('Ajustar a la página')"
        data-testid="print-preview-fit-page"
        @click="pickFitPage()"
      >{{ $tv("Ajustar a la página") }}</button>
      <div
        v-if="isLayoutActive && isA4LayoutTarget && previewPageCount > 1"
        class="flex items-center gap-0.5 rounded-lg border border-line bg-surface-raised px-0.5"
        data-testid="print-edit-page-nav"
      >
        <button
          type="button"
          class="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary disabled:cursor-not-allowed disabled:opacity-30"
          :disabled="previewEditPage <= 1"
          :aria-label="$tv('Página anterior')"
          :title="$tv('Página anterior')"
          data-testid="print-edit-page-prev"
          @click="stepPreviewEditPage(-1)"
        ><ChevronLeft class="h-3.5 w-3.5" /></button>
        <span class="min-w-[38px] text-center text-[11px] font-bold text-primary" data-testid="print-edit-page-label">{{ previewEditPage }} / {{ previewPageCount }}</span>
        <button
          type="button"
          class="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary disabled:cursor-not-allowed disabled:opacity-30"
          :disabled="previewEditPage >= previewPageCount"
          :aria-label="$tv('Página siguiente')"
          :title="$tv('Página siguiente')"
          data-testid="print-edit-page-next"
          @click="stepPreviewEditPage(1)"
        ><ChevronRight class="h-3.5 w-3.5" /></button>
      </div>
      <button
        v-if="isLayoutTarget"
        type="button"
        class="inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-xs font-bold transition-colors"
        :class="isLayoutActive ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted hover:bg-surface-raised'"
        :title="$tv('Editar diseño libre')"
        data-testid="print-layout-toggle"
        @click="toggleLayout"
      ><GripVertical class="h-3.5 w-3.5" /> {{ $tv("Diseño libre") }}</button>
      <button
        v-if="isCalibrationTarget"
        type="button"
        class="inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-xs font-bold transition-colors"
        :class="isCalibrationActive ? 'border-accent bg-accent text-white' : 'border-line bg-surface text-muted hover:bg-surface-raised'"
        :title="$tv('Calibrar posición de impresión')"
        data-testid="print-calibration-toggle"
        @click="toggleCalibration"
      ><Move class="h-3.5 w-3.5" /> {{ $tv("Calibrar") }}</button>
      <AppButton
        v-if="previewHtml || isPdfSample"
        variant="secondary"
        size="sm"
        :disabled="samplePdfBusy"
        data-testid="print-template-sample"
        @click="isPdfSample ? printPdfSample() : printSample()"
      >{{ $tv("Probar muestra") }}</AppButton>
    </div>
  </div>
</template>

<script setup>
import { Check, ChevronDown, ChevronLeft, ChevronRight, GripVertical, Hand, Move } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import TemplateCalibrationBar from "./TemplateCalibrationBar.vue";

const props = defineProps({
  current: { type: Object, required: true },
  comboMenuOpen: { type: Boolean, default: false },
  previewSwitcher: { type: Object, required: true },
  comboKey: { type: Function, required: true },
  isSelected: { type: Function, required: true },
  paperShort: { type: Function, required: true },
  pickCombo: { type: Function, required: true },
  rendererKindLabel: { type: Function, required: true },
  isLayoutActive: { type: Boolean, default: false },
  isLabelLayoutTarget: { type: Boolean, default: false },
  previewOverflow: { type: Number, default: 0 },
  previewHtml: { type: String, default: "" },
  setPreviewFrameElement: { type: Function, required: true },
  onPreviewLoad: { type: Function, required: true },
  isPdfSample: { type: Boolean, default: false },
  isCalibrationActive: { type: Boolean, default: false },
  calibrationX: { type: Number, default: 0 },
  calibrationY: { type: Number, default: 0 },
  formatCalibration: { type: Function, required: true },
  nudgeCalibration: { type: Function, required: true },
  resetCalibration: { type: Function, required: true },
  panMode: { type: Boolean, default: false },
  togglePanMode: { type: Function, required: true },
  previewZoom: { type: Number, default: 100 },
  zoomMenuOpen: { type: Boolean, default: false },
  stepZoom: { type: Function, required: true },
  zoomPresets: { type: Array, default: () => [] },
  fitMode: { type: String, default: null },
  pickZoomPreset: { type: Function, required: true },
  pickFitWidth: { type: Function, required: true },
  pickFitPage: { type: Function, required: true },
  previewPageCount: { type: Number, default: 1 },
  previewEditPage: { type: Number, default: 1 },
  isA4LayoutTarget: { type: Boolean, default: false },
  stepPreviewEditPage: { type: Function, required: true },
  isLayoutTarget: { type: Boolean, default: false },
  toggleLayout: { type: Function, required: true },
  isCalibrationTarget: { type: Boolean, default: false },
  toggleCalibration: { type: Function, required: true },
  samplePdfBusy: { type: Boolean, default: false },
  printPdfSample: { type: Function, required: true },
  printSample: { type: Function, required: true },
});

const emit = defineEmits(["combo-menu-change", "zoom-menu-change"]);

function toggleComboMenu() {
  const next = !props.comboMenuOpen;
  emit("combo-menu-change", next);
  if (next) emit("zoom-menu-change", false);
}

function toggleZoomMenu() {
  const next = !props.zoomMenuOpen;
  emit("zoom-menu-change", next);
  if (next) emit("combo-menu-change", false);
}
</script>