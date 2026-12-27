<script setup>
import { AlertTriangle, Copy, GripVertical, RotateCcw } from "lucide-vue-next";

const ELEMENT_ALIGN_OPTIONS = ["left", "center", "right"];
const ELEMENT_VALIGN_OPTIONS = ["top", "middle", "bottom"];
const ELEMENT_LINE_STYLE_OPTIONS = ["solid", "dashed", "dotted"];
const ELEMENT_QR_EC_OPTIONS = ["L", "M", "Q", "H"];
const LAYOUT_ALIGN_OPTIONS = [
  { value: "auto", label: "Automático" },
  { value: "left", label: "Izquierda" },
  { value: "center", label: "Centro" },
  { value: "right", label: "Derecha" },
];

defineProps({
  focusCanvas: { type: Boolean, default: false },
  loadingDetail: { type: Boolean, default: false },
  draft: { type: Object, default: null },
  current: { type: Object, default: null },
  activePreset: { type: Object, default: null },
  isLayoutActive: { type: Boolean, default: false },
  isLayoutTarget: { type: Boolean, default: false },
  isLabelLayoutTarget: { type: Boolean, default: false },
  elementsAvailable: { type: Boolean, default: false },
  copyLayoutMenuOpen: { type: Boolean, default: false },
  copyLayoutTargets: { type: Array, default: () => [] },
  copyingLayout: { type: Boolean, default: false },
  layoutOverlap: { type: Number, default: 0 },
  a4ContentSize: { type: Object, required: true },
  visibleLayoutBlocks: { type: Array, default: () => [] },
  selectedLayoutBlock: { type: String, default: "" },
  selectedLayoutBox: { type: Object, default: null },
  selectedLayoutStyle: { type: Object, default: null },
  selectedLayoutStyleBlock: { type: String, default: "" },
  selectedElement: { type: Object, default: null },
  selectedElementParent: { type: Object, default: null },
  selectedElementLocked: { type: Boolean, default: false },
  selectedElementAutoLayout: { type: Boolean, default: false },
  selectedElementIsRootOrFree: { type: Boolean, default: false },
  selectedElementBounds: { type: Object, default: () => ({ w: 0, h: 0 }) },
  selectedElementBox: { type: Object, default: null },
  selectedElementLayerInfo: { type: Object, default: () => ({ isTop: true, isBottom: true }) },
  selectedQrTooSmall: { type: Boolean, default: false },
  selectedQrTextTooLong: { type: Boolean, default: false },
  elementFieldDefs: { type: Array, default: () => [] },
  elementQrContentDefs: { type: Array, default: () => [] },
  elementLayoutDefs: { type: Array, default: () => [] },
  elementPageScopeDefs: { type: Array, default: () => [] },
  elementShapeDefs: { type: Array, default: () => [] },
  paperShort: { type: Function, required: true },
  rendererKindLabel: { type: Function, required: true },
  docTypeLabel: { type: Function, required: true },
  blockLabel: { type: Function, required: true },
  elementLabel: { type: Function, required: true },
  elementTypeLabel: { type: Function, required: true },
  elementChoiceLabel: { type: Function, required: true },
  isSymbolShape: { type: Function, required: true },
});

const emit = defineEmits([
  "update:copyLayoutMenuOpen",
  "clear-layout-positions",
  "copy-layout-to",
  "update-element",
  "add-element",
  "update-element-geometry",
  "center-selected-element",
  "reset-selected-element-position",
  "move-selected-element-layer",
  "select-layout-block",
  "set-layout-geometry",
  "reset-layout-style",
  "set-layout-style",
  "toggle-layout",
]);
</script>

<template>
  <aside v-show="!focusCanvas" class="min-h-0 min-w-0 border-t border-line bg-surface p-3 pt-12 xl:overflow-y-auto xl:border-l xl:border-t-0" data-testid="print-inspector">
    <div v-if="loadingDetail" class="py-8 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>
    <div v-else-if="draft" class="space-y-3">
      <div class="flex items-center justify-between gap-2">
        <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Propiedades") }}</p>
        <span v-if="current" class="truncate text-[10px] text-muted">{{ paperShort(current.paper) }} · {{ $tv(rendererKindLabel(current.renderer)) }}</span>
      </div>

      <template v-if="isLayoutActive">
        <div class="flex items-center justify-between gap-2">
          <p class="text-xs font-bold text-primary">{{ $tv("Diseño libre") }}</p>
          <div class="flex items-center gap-1">
            <button
              v-if="elementsAvailable"
              type="button"
              class="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] font-bold text-muted hover:border-accent hover:text-primary"
              :aria-expanded="copyLayoutMenuOpen"
              data-testid="print-layout-copy-toggle"
              @click="emit('update:copyLayoutMenuOpen', !copyLayoutMenuOpen)"
            ><Copy class="h-3 w-3" /> {{ $tv("Copiar diseño") }}</button>
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] font-bold text-muted hover:border-accent hover:text-primary"
              data-testid="print-layout-reset-all"
              @click="emit('clear-layout-positions')"
            ><RotateCcw class="h-3 w-3" /> {{ $tv("Restablecer diseño") }}</button>
          </div>
        </div>
        <div
          v-if="elementsAvailable && copyLayoutMenuOpen"
          class="space-y-1.5 rounded-lg border border-line bg-surface p-2"
          data-testid="print-layout-copy-menu"
        >
          <p class="text-[10px] font-bold text-muted">{{ $tv("Copiar diseño a otra plantilla (se guarda como borrador)") }}</p>
          <div class="grid gap-1">
            <button
              v-for="target in copyLayoutTargets"
              :key="target"
              type="button"
              class="rounded-lg border border-line bg-surface-raised px-2 py-1 text-left text-[11px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
              :disabled="copyingLayout"
              :data-testid="`print-layout-copy-${target}`"
              @click="emit('copy-layout-to', target)"
            >{{ $tv("Copiar a") }} {{ docTypeLabel(target) }}</button>
          </div>
        </div>
        <div
          v-if="layoutOverlap > 0"
          class="flex items-center gap-1.5 rounded-lg border border-danger/30 bg-danger/10 px-2.5 py-1.5 text-[11px] font-bold text-danger"
          data-testid="print-layout-overlap"
        >{{ $tv("Bloques superpuestos") }}: {{ layoutOverlap }}</div>

        <template v-if="!isLabelLayoutTarget">
          <template v-if="selectedElement">
            <div class="space-y-3 rounded-xl border border-accent/30 bg-surface-raised p-3" data-testid="print-element-panel">
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0">
                  <p class="text-[10px] font-bold uppercase leading-tight tracking-wide text-muted">{{ $tv("Elemento libre") }} · {{ $tv(elementTypeLabel(selectedElement.type)) }}</p>
                  <p class="mt-0.5 break-words text-xs font-bold leading-snug text-primary">{{ elementLabel(selectedElement) }}</p>
                </div>
                <div class="flex shrink-0 items-center gap-2">
                  <label class="flex items-center gap-1 text-[11px] font-bold text-muted">
                    <input
                      type="checkbox"
                      :checked="selectedElement.enabled !== false"
                      data-testid="print-element-enabled"
                      @change="emit('update-element', selectedElement.id, 'enabled', $event.target.checked)"
                    />
                    <span>{{ $tv("Visible") }}</span>
                  </label>
                  <label v-if="!selectedElementParent" class="flex items-center gap-1 text-[11px] font-bold text-muted">
                    <input
                      type="checkbox"
                      :checked="Boolean(selectedElement.locked)"
                      data-testid="print-element-locked"
                      @change="emit('update-element', selectedElement.id, 'locked', $event.target.checked)"
                    />
                    <span>{{ $tv("Bloquear") }}</span>
                  </label>
                </div>
              </div>
              <p v-if="selectedElementParent" class="rounded-lg border border-line bg-surface px-2 py-1.5 text-[11px] text-muted">
                {{ $tv("Dentro de") }}: <span class="font-semibold text-primary">{{ elementLabel(selectedElementParent) }}</span>
              </p>

              <label v-if="selectedElement.type === 'text'" class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                <span>{{ $tv("Texto") }}</span>
                <textarea
                  rows="3"
                  maxlength="300"
                  class="min-h-[64px] resize-y rounded-lg border border-line bg-surface px-2 py-1.5 text-xs text-primary outline-none focus:border-accent"
                  :value="selectedElement.text || ''"
                  data-testid="print-element-text"
                  @input="emit('update-element', selectedElement.id, 'text', $event.target.value)"
                ></textarea>
              </label>
              <template v-if="selectedElement.type === 'field'">
                <label class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Campo de datos") }}</span>
                  <select
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                    :value="selectedElement.field"
                    data-testid="print-element-field"
                    @change="emit('update-element', selectedElement.id, 'field', $event.target.value)"
                  >
                    <option v-for="field in elementFieldDefs" :key="field.key" :value="field.key">{{ $tv(field.label) }}</option>
                  </select>
                </label>
                <div v-if="selectedElement.field === 'qr_code'" class="space-y-2.5 rounded-lg border border-line bg-surface p-2.5" data-testid="print-element-qr-panel">
                  <p class="text-[11px] font-bold text-muted">{{ $tv("Código QR") }}</p>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Contenido del QR") }}</span>
                    <select
                      class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                      :value="selectedElement.qr_content || 'summary'"
                      data-testid="print-element-qr-content"
                      @change="emit('update-element', selectedElement.id, 'qr_content', $event.target.value)"
                    >
                      <option v-for="item in elementQrContentDefs" :key="item.key" :value="item.key">{{ $tv(item.label) }}</option>
                    </select>
                  </label>
                  <label v-if="(selectedElement.qr_content || 'summary') === 'custom'" class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Texto del QR") }}</span>
                    <textarea
                      rows="2"
                      maxlength="500"
                      class="min-h-[48px] resize-y rounded-lg border border-line bg-surface px-2 py-1.5 text-xs text-primary outline-none focus:border-accent"
                      :value="selectedElement.qr_text || ''"
                      data-testid="print-element-qr-text"
                      @input="emit('update-element', selectedElement.id, 'qr_text', $event.target.value)"
                    ></textarea>
                  </label>
                  <div class="grid grid-cols-2 gap-2">
                    <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                      <span>{{ $tv("Alineación") }}</span>
                      <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.align" data-testid="print-element-qr-align" @change="emit('update-element', selectedElement.id, 'align', $event.target.value)">
                        <option v-for="opt in ELEMENT_ALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                      </select>
                    </label>
                    <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                      <span>{{ $tv("Alineación vertical") }}</span>
                      <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.valign" data-testid="print-element-qr-valign" @change="emit('update-element', selectedElement.id, 'valign', $event.target.value)">
                        <option v-for="opt in ELEMENT_VALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                      </select>
                    </label>
                  </div>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Nivel de corrección de errores del QR") }}</span>
                    <select
                      class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                      :value="selectedElement.qr_ec || 'M'"
                      data-testid="print-element-qr-ec"
                      @change="emit('update-element', selectedElement.id, 'qr_ec', $event.target.value)"
                    >
                      <option v-for="ec in ELEMENT_QR_EC_OPTIONS" :key="ec" :value="ec">{{ ec }}</option>
                    </select>
                  </label>
                  <p class="text-[10px] leading-relaxed text-muted">{{ $tv("El código QR se genera con los datos reales del documento.") }}</p>
                  <div v-if="selectedQrTextTooLong" class="flex items-start gap-1.5 rounded-lg border border-danger/30 bg-danger/10 px-2 py-1.5 text-[10px] font-bold text-danger" data-testid="print-element-qr-too-long">
                    <AlertTriangle class="mt-0.5 h-3 w-3 shrink-0" />
                    <span>{{ $tv("二维码内容过长，无法生成，请缩短内容或降低纠错级别。") }}</span>
                  </div>
                  <div v-if="selectedQrTooSmall" class="flex items-start gap-1.5 rounded-lg border border-warning/30 bg-warning/10 px-2 py-1.5 text-[10px] font-bold text-warning" data-testid="print-element-qr-too-small">
                    <AlertTriangle class="mt-0.5 h-3 w-3 shrink-0" />
                    <span>{{ $tv("二维码尺寸小于 18 mm，打印后可能难以扫码。") }}</span>
                  </div>
                </div>
              </template>
              <template v-if="selectedElement.type === 'group'">
                <label class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Tipo de contenedor") }}</span>
                  <select
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                    :value="selectedElement.group_layout || 'free'"
                    data-testid="print-element-group-layout"
                    @change="emit('update-element', selectedElement.id, 'group_layout', $event.target.value)"
                  >
                    <option v-for="layout in elementLayoutDefs" :key="layout.key" :value="layout.key">{{ $tv(layout.label) }}</option>
                  </select>
                </label>
                <label v-if="(selectedElement.group_layout || 'free') !== 'free'" class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Separación (mm)") }}</span>
                  <input
                    type="number"
                    min="0"
                    max="20"
                    step="0.5"
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                    :value="selectedElement.gap_mm"
                    data-testid="print-element-gap"
                    @change="emit('update-element', selectedElement.id, 'gap_mm', $event.target.value)"
                  />
                </label>
                <div class="space-y-1.5 rounded-lg border border-line bg-surface p-2.5">
                  <p class="text-[11px] font-bold text-muted">{{ $tv("Añadir dentro del contenedor") }}</p>
                  <div class="grid grid-cols-2 gap-1">
                    <button
                      v-for="childType in ['text', 'field', 'line', 'rect', 'shape']"
                      :key="childType"
                      type="button"
                      class="rounded-lg border border-line bg-surface-raised px-2 py-1.5 text-[11px] font-bold text-muted hover:border-accent hover:text-primary"
                      :data-testid="`print-element-child-add-${childType}`"
                      @click="emit('add-element', childType, selectedElement.id)"
                    >+ {{ $tv(elementTypeLabel(childType)) }}</button>
                  </div>
                </div>
              </template>

              <div class="space-y-1.5 border-t border-line pt-3" data-testid="print-element-geometry">
                <p class="text-[11px] font-bold text-muted">{{ $tv("Posición y tamaño") }} (mm)</p>
                <p v-if="selectedElementAutoLayout" class="text-[10px] leading-relaxed text-muted">{{ $tv("El contenedor coloca este elemento automáticamente; use 0 en ancho o alto para reparto flexible.") }}</p>
                <p v-else-if="selectedElementParent" class="text-[10px] leading-relaxed text-muted">{{ $tv("Coordenadas relativas al área interior del contenedor.") }}</p>
                <div class="grid grid-cols-2 gap-2">
                  <label v-if="selectedElementIsRootOrFree" class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>X</span>
                    <input type="number" min="0" :max="selectedElementBounds.w" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.x_mm" data-testid="print-element-geometry-x" @change="emit('update-element-geometry', selectedElement.id, 'x_mm', $event.target.value)" />
                  </label>
                  <label v-if="selectedElementIsRootOrFree" class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>Y</span>
                    <input type="number" min="0" :max="selectedElementBounds.h" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.y_mm" data-testid="print-element-geometry-y" @change="emit('update-element-geometry', selectedElement.id, 'y_mm', $event.target.value)" />
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Ancho") }}</span>
                    <input type="number" :min="selectedElementAutoLayout ? 0 : 1" :max="selectedElementBounds.w" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.w_mm" data-testid="print-element-geometry-w" @change="emit('update-element-geometry', selectedElement.id, 'w_mm', $event.target.value)" />
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Alto") }}</span>
                    <input type="number" :min="selectedElementAutoLayout ? 0 : 0.5" :max="selectedElementBounds.h" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.h_mm" data-testid="print-element-geometry-h" @change="emit('update-element-geometry', selectedElement.id, 'h_mm', $event.target.value)" />
                  </label>
                </div>
                <div v-if="selectedElementIsRootOrFree" class="grid grid-cols-3 gap-1" data-testid="print-element-quick-position">
                  <button
                    type="button"
                    class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="selectedElementLocked"
                    data-testid="print-element-center-h"
                    @click="emit('center-selected-element', 'h')"
                  >{{ $tv("Centrar horizontal") }}</button>
                  <button
                    type="button"
                    class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="selectedElementLocked"
                    data-testid="print-element-center-v"
                    @click="emit('center-selected-element', 'v')"
                  >{{ $tv("Centrar vertical") }}</button>
                  <button
                    type="button"
                    class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="selectedElementLocked"
                    data-testid="print-element-reset-position"
                    @click="emit('reset-selected-element-position')"
                  >{{ $tv("Restablecer posición") }}</button>
                </div>
                <div class="space-y-1" data-testid="print-element-layer-panel">
                  <p class="text-[10px] font-bold text-muted">{{ $tv("Orden de capa") }}</p>
                  <div class="grid grid-cols-2 gap-1">
                    <button
                      type="button"
                      class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                      :disabled="selectedElementLocked || selectedElementLayerInfo.isTop"
                      data-testid="print-element-layer-top"
                      @click="emit('move-selected-element-layer', 'front')"
                    >{{ $tv("Traer al frente") }}</button>
                    <button
                      type="button"
                      class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                      :disabled="selectedElementLocked || selectedElementLayerInfo.isBottom"
                      data-testid="print-element-layer-bottom"
                      @click="emit('move-selected-element-layer', 'back')"
                    >{{ $tv("Enviar al fondo") }}</button>
                    <button
                      type="button"
                      class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                      :disabled="selectedElementLocked || selectedElementLayerInfo.isTop"
                      data-testid="print-element-layer-up"
                      @click="emit('move-selected-element-layer', 'forward')"
                    >{{ $tv("Subir una capa") }}</button>
                    <button
                      type="button"
                      class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                      :disabled="selectedElementLocked || selectedElementLayerInfo.isBottom"
                      data-testid="print-element-layer-down"
                      @click="emit('move-selected-element-layer', 'backward')"
                    >{{ $tv("Bajar una capa") }}</button>
                  </div>
                </div>
                <label v-if="!selectedElementParent" class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                  <span>{{ $tv("Mostrar en") }}</span>
                  <select
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                    :value="selectedElement.page_scope || 'first'"
                    data-testid="print-element-page-scope"
                    @change="emit('update-element', selectedElement.id, 'page_scope', $event.target.value)"
                  >
                    <option v-for="scope in elementPageScopeDefs" :key="scope.key" :value="scope.key">{{ $tv(scope.label) }}</option>
                  </select>
                  <span class="text-[10px] font-normal leading-relaxed text-muted">{{ $tv("Con varias páginas, use el selector de página de la barra inferior para editar cada una.") }}</span>
                </label>
              </div>

              <div v-if="selectedElement.type === 'text' || (selectedElement.type === 'field' && selectedElement.field !== 'qr_code')" class="space-y-2.5 border-t border-line pt-3">
                <p class="text-[11px] font-bold text-muted">{{ $tv("Tipografía") }}</p>
                <div class="grid grid-cols-2 gap-2">
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Tamaño (pt)") }}</span>
                    <input type="number" min="5" max="40" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.font_size" data-testid="print-element-font-size" @change="emit('update-element', selectedElement.id, 'font_size', $event.target.value)" />
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Peso") }}</span>
                    <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.font_weight" data-testid="print-element-font-weight" @change="emit('update-element', selectedElement.id, 'font_weight', $event.target.value)">
                      <option value="normal">{{ $tv(elementChoiceLabel("normal")) }}</option>
                      <option value="bold">{{ $tv(elementChoiceLabel("bold")) }}</option>
                    </select>
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Alineación") }}</span>
                    <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.align" data-testid="print-element-align" @change="emit('update-element', selectedElement.id, 'align', $event.target.value)">
                      <option v-for="opt in ELEMENT_ALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                    </select>
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Alineación vertical") }}</span>
                    <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.valign" data-testid="print-element-valign" @change="emit('update-element', selectedElement.id, 'valign', $event.target.value)">
                      <option v-for="opt in ELEMENT_VALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                    </select>
                  </label>
                </div>
                <div class="flex flex-wrap items-center gap-3 text-[11px] font-bold text-muted">
                  <label class="flex items-center gap-1.5"><input type="checkbox" :checked="selectedElement.font_weight === 'bold'" data-testid="print-element-bold" @change="emit('update-element', selectedElement.id, 'font_weight', $event.target.checked ? 'bold' : 'normal')" /><span>{{ $tv("Negrita") }}</span></label>
                  <label class="flex items-center gap-1.5"><input type="checkbox" :checked="selectedElement.underline" data-testid="print-element-underline" @change="emit('update-element', selectedElement.id, 'underline', $event.target.checked)" /><span>{{ $tv("Subrayado") }}</span></label>
                  <label class="flex items-center gap-1.5"><input type="checkbox" :checked="selectedElement.uppercase" data-testid="print-element-uppercase" @change="emit('update-element', selectedElement.id, 'uppercase', $event.target.checked)" /><span>{{ $tv("Mayúsculas") }}</span></label>
                </div>
                <div class="flex items-center gap-2">
                  <span class="text-[11px] font-bold text-muted">{{ $tv("Color del texto") }}</span>
                  <input type="color" class="h-8 w-10 cursor-pointer rounded border border-line bg-surface" :value="selectedElement.color || '#0f172a'" data-testid="print-element-color" @change="emit('update-element', selectedElement.id, 'color', $event.target.value)" />
                </div>
              </div>

              <div v-if="selectedElement.type === 'line'" class="space-y-2.5 border-t border-line pt-3">
                <p class="text-[11px] font-bold text-muted">{{ $tv("Línea") }}</p>
                <div class="grid grid-cols-2 gap-2">
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Estilo") }}</span>
                    <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.line_style" data-testid="print-element-line-style" @change="emit('update-element', selectedElement.id, 'line_style', $event.target.value)">
                      <option v-for="opt in ELEMENT_LINE_STYLE_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                    </select>
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Grosor (mm)") }}</span>
                    <input type="number" min="0.1" max="2" step="0.1" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.border_width_mm" data-testid="print-element-line-width" @change="emit('update-element', selectedElement.id, 'border_width_mm', $event.target.value)" />
                  </label>
                </div>
                <div class="flex items-center gap-2">
                  <span class="text-[11px] font-bold text-muted">{{ $tv("Color de línea") }}</span>
                  <input type="color" class="h-8 w-10 cursor-pointer rounded border border-line bg-surface" :value="selectedElement.color || '#0f172a'" data-testid="print-element-line-color" @change="emit('update-element', selectedElement.id, 'color', $event.target.value)" />
                </div>
              </div>

              <div v-if="selectedElement.type === 'shape'" class="space-y-2.5 border-t border-line pt-3">
                <p class="text-[11px] font-bold text-muted">{{ $tv("Forma y símbolo") }}</p>
                <label class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Forma") }}</span>
                  <select
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                    :value="selectedElement.shape || 'rectangle'"
                    data-testid="print-element-shape"
                    @change="emit('update-element', selectedElement.id, 'shape', $event.target.value)"
                  >
                    <option v-for="shape in elementShapeDefs" :key="shape.key" :value="shape.key">{{ $tv(shape.label) }}</option>
                  </select>
                </label>
                <label v-if="(selectedElement.shape || 'rectangle') === 'rounded_rect'" class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Radio del borde (mm)") }}</span>
                  <input
                    type="number"
                    min="0"
                    max="20"
                    step="0.5"
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                    :value="selectedElement.corner_radius_mm"
                    data-testid="print-element-corner-radius"
                    @change="emit('update-element', selectedElement.id, 'corner_radius_mm', $event.target.value)"
                  />
                </label>
                <div v-if="isSymbolShape(selectedElement)" class="grid grid-cols-2 gap-2">
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Color del símbolo") }}</span>
                    <input
                      type="color"
                      class="h-8 w-full cursor-pointer rounded border border-line bg-surface"
                      :value="selectedElement.color || '#0f172a'"
                      data-testid="print-element-symbol-color"
                      @change="emit('update-element', selectedElement.id, 'color', $event.target.value)"
                    />
                  </label>
                  <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                    <span>{{ $tv("Grosor (mm)") }}</span>
                    <input
                      type="number"
                      min="0.1"
                      max="2"
                      step="0.1"
                      class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                      :value="selectedElement.border_width_mm"
                      data-testid="print-element-symbol-width"
                      @change="emit('update-element', selectedElement.id, 'border_width_mm', $event.target.value)"
                    />
                  </label>
                </div>
                <div class="flex flex-wrap gap-2">
                  <button
                    type="button"
                    class="rounded-lg border px-2.5 py-1.5 text-[11px] font-bold transition-colors"
                    :class="selectedElement.flip_h ? 'border-accent bg-accent/15 text-primary' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
                    :aria-pressed="Boolean(selectedElement.flip_h)"
                    data-testid="print-element-flip-h"
                    @click="emit('update-element', selectedElement.id, 'flip_h', !selectedElement.flip_h)"
                  >{{ $tv("Voltear horizontal") }}</button>
                  <button
                    type="button"
                    class="rounded-lg border px-2.5 py-1.5 text-[11px] font-bold transition-colors"
                    :class="selectedElement.flip_v ? 'border-accent bg-accent/15 text-primary' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
                    :aria-pressed="Boolean(selectedElement.flip_v)"
                    data-testid="print-element-flip-v"
                    @click="emit('update-element', selectedElement.id, 'flip_v', !selectedElement.flip_v)"
                  >{{ $tv("Voltear vertical") }}</button>
                </div>
              </div>

              <div class="space-y-2.5 border-t border-line pt-3">
                <p class="text-[11px] font-bold text-muted">{{ $tv("Fondo y borde") }}</p>
                <div class="rounded-lg border border-line bg-surface p-2.5">
                  <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                    <input type="checkbox" :checked="Boolean(selectedElement.background_color)" data-testid="print-element-bg-toggle" @change="emit('update-element', selectedElement.id, 'background_color', $event.target.checked ? '#f8fafc' : '')" />
                    <span>{{ $tv("Color de fondo") }}</span>
                  </label>
                  <input type="color" class="mt-2 h-8 w-full cursor-pointer rounded border border-line bg-surface disabled:opacity-40" :value="selectedElement.background_color || '#ffffff'" :disabled="!selectedElement.background_color" data-testid="print-element-bg-color" @change="emit('update-element', selectedElement.id, 'background_color', $event.target.value)" />
                </div>
                <div v-if="selectedElement.type !== 'line'" class="rounded-lg border border-line bg-surface p-2.5">
                  <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                    <input type="checkbox" :checked="selectedElement.border" data-testid="print-element-border" @change="emit('update-element', selectedElement.id, 'border', $event.target.checked)" />
                    <span>{{ $tv("Borde") }}</span>
                  </label>
                  <div class="mt-2 flex items-center gap-1.5">
                    <input type="number" min="0.1" max="2" step="0.1" class="h-8 w-20 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :value="selectedElement.border_width_mm" :disabled="!selectedElement.border" data-testid="print-element-border-width" @change="emit('update-element', selectedElement.id, 'border_width_mm', $event.target.value)" />
                    <span class="text-[10px] font-normal text-muted">{{ $tv("Grosor (mm)") }}</span>
                    <input type="color" class="h-8 w-9 cursor-pointer rounded border border-line bg-surface disabled:opacity-40" :value="selectedElement.border_color || '#cbd5e1'" :disabled="!selectedElement.border" data-testid="print-element-border-color" @change="emit('update-element', selectedElement.id, 'border_color', $event.target.value)" />
                  </div>
                </div>
                <label v-if="['text', 'field', 'group', 'shape'].includes(selectedElement.type)" class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Relleno interior (mm)") }}</span>
                  <input type="number" min="0" max="8" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.padding_mm" data-testid="print-element-padding" @change="emit('update-element', selectedElement.id, 'padding_mm', $event.target.value)" />
                </label>
              </div>
            </div>
          </template>
          <template v-else>
          <div v-if="visibleLayoutBlocks.length" class="space-y-1.5" data-testid="print-layout-block-picker">
            <p class="text-[11px] font-bold text-muted">{{ $tv("Bloque") }}</p>
            <div class="grid grid-cols-2 gap-1.5">
              <button
                v-for="block in visibleLayoutBlocks"
                :key="block.type"
                type="button"
                class="truncate rounded-lg border px-2 py-1.5 text-left text-[11px] font-bold transition-colors"
                :class="selectedLayoutBlock === block.type
                  ? 'border-accent bg-accent/10 text-accent'
                  : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
                :title="$tv(blockLabel(block.type))"
                :data-testid="`print-layout-pick-${block.type}`"
                @click="emit('select-layout-block', block.type)"
              >{{ $tv(blockLabel(block.type)) }}</button>
            </div>
          </div>

          <p
            v-if="!selectedLayoutStyleBlock"
            class="rounded-lg border border-dashed border-line bg-surface-raised px-3 py-2.5 text-[11px] leading-relaxed text-muted"
            data-testid="print-layout-style-hint"
          >{{ $tv("Seleccione un bloque para ajustar su estilo") }}</p>

          <div
            v-else
            class="space-y-3 rounded-xl border border-line bg-surface-raised p-3"
            data-testid="print-block-style-panel"
          >
            <div class="space-y-1.5 " data-testid="print-layout-geometry">
              <p class="text-[11px] font-bold text-muted">{{ $tv("Posición y tamaño") }} (mm)</p>
              <div class="grid grid-cols-2 gap-2">
                <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                  <span>X</span>
                  <input
                    type="number"
                    min="0"
                    :max="a4ContentSize.w"
                    step="0.5"
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                    :value="selectedLayoutBox?.x_mm"
                    data-testid="print-geometry-x"
                    @change="emit('set-layout-geometry', 'x_mm', $event.target.value)"
                  />
                </label>
                <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                  <span>Y</span>
                  <input
                    type="number"
                    min="0"
                    :max="a4ContentSize.h"
                    step="0.5"
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                    :value="selectedLayoutBox?.y_mm"
                    data-testid="print-geometry-y"
                    @change="emit('set-layout-geometry', 'y_mm', $event.target.value)"
                  />
                </label>
                <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                  <span>{{ $tv("Ancho") }}</span>
                  <input
                    type="number"
                    min="5"
                    :max="a4ContentSize.w"
                    step="0.5"
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                    :value="selectedLayoutBox?.w_mm"
                    data-testid="print-geometry-w"
                    @change="emit('set-layout-geometry', 'w_mm', $event.target.value)"
                  />
                </label>
                <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                  <span>{{ $tv("Alto") }}</span>
                  <input
                    type="number"
                    min="3"
                    :max="a4ContentSize.h"
                    step="0.5"
                    class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                    :value="selectedLayoutBox?.h_mm"
                    data-testid="print-geometry-h"
                    @change="emit('set-layout-geometry', 'h_mm', $event.target.value)"
                  />
                </label>
              </div>
            </div>
            <div class="space-y-3 border-t border-line pt-3">
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0">
                  <p class="text-[10px] font-bold uppercase leading-tight tracking-wide text-muted">{{ $tv("Estilo del bloque") }}</p>
                  <p class="mt-0.5 break-words text-xs font-bold leading-snug text-primary">{{ $tv(blockLabel(selectedLayoutStyleBlock)) }}</p>
                </div>
                <button
                  type="button"
                  class="inline-flex shrink-0 items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] font-bold text-muted hover:border-accent hover:text-primary"
                  data-testid="print-block-style-reset"
                  @click="emit('reset-layout-style')"
                ><RotateCcw class="h-3 w-3" /> {{ $tv("Restablecer estilo") }}</button>
              </div>
            <div class="grid grid-cols-2 gap-2.5">
              <label class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                <span>{{ $tv("Tamaño de fuente") }} (%)</span>
                <input
                  type="number"
                  min="70"
                  max="150"
                  step="5"
                  class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                  :value="selectedLayoutStyle.font_scale"
                  data-testid="print-style-font-scale"
                  @change="emit('set-layout-style', 'font_scale', $event.target.value)"
                />
              </label>
              <label class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                <span>{{ $tv("Relleno interior (mm)") }}</span>
                <input
                  type="number"
                  min="0"
                  max="10"
                  step="0.5"
                  class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary"
                  :value="selectedLayoutStyle.padding_mm"
                  data-testid="print-style-padding"
                  @change="emit('set-layout-style', 'padding_mm', $event.target.value)"
                />
              </label>
              <div class="col-span-2 flex flex-col gap-1 text-[11px] font-bold text-muted">
                <span>{{ $tv("Alineación") }}</span>
                <div class="grid grid-cols-2 gap-1" data-testid="print-style-align">
                  <button
                    v-for="opt in LAYOUT_ALIGN_OPTIONS"
                    :key="opt.value"
                    type="button"
                    class="rounded-lg border px-1.5 py-1.5 text-[11px] font-bold transition-colors"
                    :class="selectedLayoutStyle.align === opt.value
                      ? 'border-accent bg-accent text-white'
                      : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
                    :data-testid="`print-style-align-${opt.value}`"
                    @click="emit('set-layout-style', 'align', opt.value)"
                  >{{ $tv(opt.label) }}</button>
                </div>
              </div>

              <div class="col-span-2 rounded-lg border border-line bg-surface p-2.5">
                <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                  <input
                    type="checkbox"
                    :checked="selectedLayoutStyle.border"
                    data-testid="print-style-border"
                    @change="emit('set-layout-style', 'border', $event.target.checked)"
                  />
                  <span>{{ $tv("Borde") }}</span>
                </label>
                <div class="mt-2 flex items-center gap-1.5">
                  <input
                    type="number"
                    min="0.1"
                    max="2"
                    step="0.1"
                    class="h-8 w-20 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40"
                    :value="selectedLayoutStyle.border_width_mm"
                    :disabled="!selectedLayoutStyle.border"
                    data-testid="print-style-border-width"
                    @change="emit('set-layout-style', 'border_width_mm', $event.target.value)"
                  />
                  <span class="text-[10px] font-normal text-muted">{{ $tv("Grosor (mm)") }}</span>
                  <input
                    type="color"
                    class="h-8 w-9 cursor-pointer rounded border border-line bg-surface disabled:opacity-40"
                    :value="selectedLayoutStyle.border_color"
                    :disabled="!selectedLayoutStyle.border"
                    data-testid="print-style-border-color"
                    @change="emit('set-layout-style', 'border_color', $event.target.value)"
                  />
                </div>
              </div>

              <div class="col-span-2 rounded-lg border border-line bg-surface p-2.5">
                <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                  <input
                    type="checkbox"
                    :checked="Boolean(selectedLayoutStyle.background_color)"
                    data-testid="print-style-bg-toggle"
                    @change="emit('set-layout-style', 'background_color', $event.target.checked ? '#f8fafc' : '')"
                  />
                  <span>{{ $tv("Color de fondo") }}</span>
                </label>
                <input
                  type="color"
                  class="mt-2 h-8 w-full cursor-pointer rounded border border-line bg-surface disabled:opacity-40"
                  :value="selectedLayoutStyle.background_color || '#ffffff'"
                  :disabled="!selectedLayoutStyle.background_color"
                  data-testid="print-style-bg-color"
                  @change="emit('set-layout-style', 'background_color', $event.target.value)"
                />
              </div>
            </div>

            </div>
          </div>
          </template>
        </template>
        <p v-else class="rounded-lg border border-dashed border-line bg-surface-raised px-3 py-2.5 text-[11px] leading-relaxed text-muted">
          {{ $tv("Arrastre los elementos en la etiqueta; arrastre bordes o esquinas para cambiar el tamaño · doble clic = restablecer") }}
        </p>
      </template>

      <template v-else>
        <div class="space-y-1.5 rounded-lg border border-line bg-surface-raised p-3">
          <p class="truncate text-xs font-bold text-primary">{{ $tv(current?.doc_label || '') }}</p>
          <p class="text-[11px] text-muted">
            {{ current ? `${paperShort(current.paper)} · ${$tv(rendererKindLabel(current.renderer))} · ${current.source === 'custom' && current.version ? `v${current.version}` : $tv('Predeterminada')}` : '' }}
          </p>
          <p v-if="activePreset" class="text-[11px] text-muted">
            {{ $tv("Diseños predefinidos") }}: <span class="font-semibold text-primary">{{ $tv(activePreset.label) }}</span>
          </p>
        </div>
        <div v-if="isLayoutTarget" class="space-y-2 rounded-lg border border-accent/30 bg-accent/5 p-3">
          <p class="text-xs font-bold text-primary">{{ $tv("Diseño libre") }}</p>
          <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Active «Diseño libre» para mover bloques y ajustar su estilo.") }}</p>
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-lg border border-accent/40 bg-surface px-2.5 py-1.5 text-[11px] font-bold text-accent hover:bg-accent/10"
            data-testid="print-inspector-layout-toggle"
            @click="emit('toggle-layout')"
          ><GripVertical class="h-3.5 w-3.5" /> {{ $tv("Editar diseño libre") }}</button>
        </div>
        <p v-else class="text-[11px] leading-relaxed text-muted">{{ $tv("Este formato se ajusta desde los bloques y opciones del panel izquierdo.") }}</p>
      </template>
    </div>
  </aside>
</template>
