<template>
  <div v-show="!focusCanvas" class="min-h-0 min-w-0 space-y-3 overflow-y-auto border-b border-line p-3 xl:border-b-0 xl:border-r">
    <div v-if="loadingDetail" class="py-8 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>
    <template v-else-if="draft">
      <div
        v-if="presets.length"
        class="rounded-lg border border-line bg-surface-raised p-2.5"
        data-testid="print-template-presets"
      >
        <button
          type="button"
          class="flex w-full items-center justify-between gap-2 text-left"
          data-testid="print-presets-toggle"
          :aria-expanded="openPresets"
          @click="$emit('toggle-presets')"
        >
          <span class="flex min-w-0 flex-1 flex-col items-start gap-1">
            <span class="text-[11px] font-bold uppercase leading-tight tracking-wide text-muted">{{ $tv("Diseños predefinidos") }}</span>
            <span v-if="activePreset" class="max-w-full truncate rounded-full bg-accent/10 px-1.5 py-0.5 text-[10px] font-bold text-accent">{{ $tv(activePreset.label) }}</span>
            <span
              v-else
              class="rounded-full border border-line bg-surface px-1.5 py-0.5 text-[10px] font-semibold text-muted"
              data-testid="print-preset-custom"
            >{{ $tv("Personalizado") }}</span>
          </span>
          <ChevronDown class="h-4 w-4 shrink-0 text-muted transition-transform" :class="openPresets ? '' : '-rotate-90'" />
        </button>
        <div v-if="openPresets" class="mt-2 space-y-2">
          <div class="grid grid-cols-2 gap-1.5">
            <button
              v-for="preset in presets"
              :key="preset.id"
              type="button"
              class="flex flex-col items-center justify-center gap-1.5 rounded-lg border px-1.5 py-2 text-center transition-colors"
              :class="activePresetId === preset.id ? 'border-accent bg-accent/10 text-accent' : 'border-line bg-surface text-muted hover:border-accent/40 hover:bg-surface'"
              :aria-pressed="activePresetId === preset.id"
              :data-testid="`print-preset-${preset.id}`"
              @click="$emit('apply-preset', preset)"
            >
              <span
                class="flex h-8 w-7 shrink-0 flex-col justify-center gap-[2px] rounded-[3px] border border-current/25 bg-surface p-1"
                aria-hidden="true"
              >
                <span
                  v-for="(lineWidth, index) in presetPreviewLines(preset.id)"
                  :key="index"
                  class="block h-[2px] rounded-sm bg-current opacity-40"
                  :style="{ width: `${lineWidth}%` }"
                ></span>
              </span>
              <span class="w-full break-words text-[11px] font-bold leading-tight">{{ $tv(preset.label) }}</span>
            </button>
          </div>
          <p class="text-[10px] leading-snug text-muted" data-testid="print-preset-hint">
            {{ activePreset ? $tv(activePreset.description) : $tv("Elija un diseño para aplicar al borrador; puede deshacerlo con Ctrl+Z.") }}
          </p>
        </div>
      </div>
      <button
        type="button"
        class="flex w-full items-center justify-between gap-2 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-left"
        data-testid="print-basic-toggle"
        :aria-expanded="openBasic"
        @click="$emit('toggle-basic')"
      >
        <span class="text-xs font-bold uppercase tracking-wide text-muted">{{ $tv("Ajustes básicos") }}</span>
        <ChevronDown class="h-4 w-4 text-muted transition-transform" :class="openBasic ? '' : '-rotate-90'" />
      </button>
      <div v-if="openBasic" class="space-y-3">
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-muted">{{ $tv("Nombre de la plantilla (opcional)") }}</span>
          <input
            :value="nameInput"
            type="text"
            maxlength="120"
            class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent"
            :placeholder="$tv('Ej: Recibo con código de artículo')"
            data-testid="print-template-name"
            @input="$emit('update-name', $event.target.value)"
          />
        </label>
        <label class="block space-y-1">
          <span class="text-xs font-semibold text-muted">{{ $tv("Nota de la plantilla (opcional)") }}</span>
          <input
            :value="noteInput"
            type="text"
            maxlength="200"
            class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent"
            :placeholder="$tv('Ej: versión para caja 2')"
            data-testid="print-template-note"
            @input="$emit('update-note', $event.target.value)"
          />
        </label>

        <div
          v-if="orientationSupported"
          class="space-y-2 rounded-lg border border-line bg-surface-raised p-3"
          data-testid="print-template-orientation"
        >
          <p class="text-xs font-bold text-primary">{{ $tv("Orientación de página") }}</p>
          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="choice in orientationChoices"
              :key="choice.key"
              type="button"
              class="flex items-center justify-center gap-2 rounded-lg border px-2 py-2 text-xs font-bold transition-colors"
              :class="draft.orientation === choice.key ? 'border-accent bg-accent/10 text-accent' : 'border-line bg-surface text-muted hover:border-accent/50 hover:text-primary'"
              :data-testid="`print-orientation-${choice.key}`"
              :aria-pressed="draft.orientation === choice.key"
              @click="$emit('set-orientation', choice.key)"
            >
              <span
                class="inline-block rounded-[2px] border border-current"
                :class="choice.key === 'landscape' ? 'h-3 w-5' : 'h-5 w-3'"
                aria-hidden="true"
              ></span>
              {{ $tv(choice.label) }}
            </button>
          </div>
        </div>
        <div
          v-else-if="family !== 'label'"
          class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-[11px] leading-snug text-muted"
          data-testid="print-template-orientation-fixed"
        >
          {{ $tv("Orientación fija: Vertical (papel fijo)") }}
        </div>

        <div
          v-if="family === 'label' && draft.paper_size"
          class="space-y-2 rounded-lg border border-line bg-surface-raised p-3"
          data-testid="print-template-paper-size"
        >
          <p class="text-xs font-bold text-primary">{{ $tv("Tamaño de etiqueta (mm)") }}</p>
          <div class="grid grid-cols-2 gap-2" data-testid="print-label-orientation">
            <button
              v-for="choice in orientationChoices"
              :key="choice.key"
              type="button"
              class="flex items-center justify-center gap-2 rounded-lg border px-2 py-1.5 text-xs font-bold transition-colors"
              :class="labelOrientation === choice.key ? 'border-accent bg-accent/10 text-accent' : 'border-line bg-surface text-muted hover:border-accent/50 hover:text-primary'"
              :data-testid="`print-label-orientation-${choice.key}`"
              :aria-pressed="labelOrientation === choice.key"
              @click="$emit('set-label-orientation', choice.key)"
            >
              <span
                class="inline-block rounded-[2px] border border-current"
                :class="choice.key === 'landscape' ? 'h-3 w-5' : 'h-5 w-3'"
                aria-hidden="true"
              ></span>
              {{ $tv(choice.label) }}
            </button>
          </div>
          <div class="flex flex-wrap items-center gap-3">
            <label class="flex items-center gap-1.5 text-xs text-muted">
              {{ $tv("Ancho") }}
              <input
                :value="draft.paper_size.width_mm"
                @input="$emit('patch-draft', ['paper_size', 'width_mm'], numberFromInput($event))"
                type="number"
                step="1"
                :min="labelLimits.width_mm.min"
                :max="labelLimits.width_mm.max"
                class="w-20 rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-primary outline-none focus:border-accent"
              />
            </label>
            <label class="flex items-center gap-1.5 text-xs text-muted">
              {{ $tv("Alto") }}
              <input
                :value="draft.paper_size.height_mm"
                @input="$emit('patch-draft', ['paper_size', 'height_mm'], numberFromInput($event))"
                type="number"
                step="1"
                :min="labelLimits.height_mm.min"
                :max="labelLimits.height_mm.max"
                class="w-20 rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-primary outline-none focus:border-accent"
              />
            </label>
          </div>
        </div>

        <div
          v-if="family === 'label' && draft.layout"
          class="space-y-2 rounded-lg border border-line bg-surface-raised p-3"
          data-testid="print-template-label-layout"
        >
          <p class="text-xs font-bold text-primary">{{ $tv("Diseño de etiqueta") }}</p>
          <div class="grid grid-cols-2 gap-2">
            <label v-for="opt in labelLayoutOptions" :key="opt.key" class="space-y-1">
              <span class="block text-[11px] leading-tight text-muted">{{ $tv(opt.label) }}</span>
              <select
                v-if="opt.type === 'enum'"
                :value="draft.layout[opt.key]"
                @change="$emit('patch-draft', ['layout', opt.key], $event.target.value)"
                :data-testid="`print-layout-${opt.key}`"
                class="w-full rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
              >
                <option v-for="choice in opt.choices" :key="choice" :value="choice">
                  {{ $tv(layoutChoiceName(choice)) }}
                </option>
              </select>
              <input
                v-else
                :value="draft.layout[opt.key]"
                @input="$emit('patch-draft', ['layout', opt.key], numberFromInput($event))"
                type="number"
                step="1"
                :min="opt.min"
                :max="opt.max"
                :data-testid="`print-layout-${opt.key}`"
                class="w-full rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
              />
            </label>
          </div>
        </div>

        <div v-if="draft.settings" class="space-y-2 rounded-lg border border-line bg-surface-raised p-3" data-testid="print-template-settings">
          <p class="text-xs font-bold text-primary">{{ $tv("Ajustes generales de impresión") }}</p>
          <div class="space-y-2">
            <div
              v-for="opt in templateSettingsOptions"
              :key="opt.key"
              :class="opt.type === 'bool' ? 'flex items-start justify-between gap-2' : 'flex flex-wrap items-center justify-between gap-2'"
            >
              <label
                :for="`print-setting-${opt.key}`"
                class="text-[11px] leading-tight text-muted"
                :class="opt.type === 'bool' ? 'min-w-0 flex-1' : ''"
              >{{ $tv(opt.label) }}</label>
              <input
                v-if="opt.type === 'bool'"
                :id="`print-setting-${opt.key}`"
                :checked="Boolean(draft.settings[opt.key])"
                @change="$emit('patch-draft', ['settings', opt.key], $event.target.checked)"
                type="checkbox"
                class="mt-0.5 h-4 w-4 shrink-0 accent-accent"
                :data-testid="`print-setting-${opt.key}`"
              />
              <input
                v-else
                :id="`print-setting-${opt.key}`"
                :value="draft.settings[opt.key]"
                @input="$emit('patch-draft', ['settings', opt.key], numberFromInput($event))"
                type="number"
                step="1"
                :min="opt.min"
                :max="opt.max"
                class="w-20 rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
                :data-testid="`print-setting-${opt.key}`"
              />
            </div>
          </div>
        </div>
      </div>

      <TemplateEditorBlockList
        :draft="draft"
        :any-block-open="anyBlockOpen"
        :open-blocks="openBlocks"
        :block-menu-type="blockMenuType"
        :drag-over-index="dragOverIndex"
        :flash-block="flashBlock"
        :column-drag-key="columnDragKey"
        :column-drop-key="columnDropKey"
        :table-column-defs="tableColumnDefs"
        :block-api="blockApi"
        @block-menu-change="$emit('block-menu-change', $event)"
      />

      <slot name="elements" />
      <slot name="versions" />
    </template>
  </div>
</template>

<script setup>
import { ChevronDown } from "lucide-vue-next";
import TemplateEditorBlockList from "./TemplateEditorBlockList.vue";

defineProps({
  focusCanvas: { type: Boolean, default: false },
  loadingDetail: { type: Boolean, default: false },
  draft: { type: Object, default: null },
  presets: { type: Array, default: () => [] },
  activePreset: { type: Object, default: null },
  activePresetId: { type: String, default: "" },
  openPresets: { type: Boolean, default: false },
  presetPreviewLines: { type: Function, required: true },
  nameInput: { type: String, default: "" },
  noteInput: { type: String, default: "" },
  openBasic: { type: Boolean, default: false },
  orientationSupported: { type: Boolean, default: false },
  family: { type: String, default: "" },
  orientationChoices: { type: Array, default: () => [] },
  labelOrientation: { type: String, default: "" },
  labelLimits: { type: Object, required: true },
  labelLayoutOptions: { type: Array, default: () => [] },
  templateSettingsOptions: { type: Array, default: () => [] },
  layoutChoiceName: { type: Function, required: true },
  anyBlockOpen: { type: Boolean, default: false },
  openBlocks: { type: Object, default: () => ({}) },
  blockMenuType: { type: String, default: "" },
  dragOverIndex: { type: Number, default: -1 },
  flashBlock: { type: String, default: "" },
  columnDragKey: { type: String, default: "" },
  columnDropKey: { type: String, default: "" },
  tableColumnDefs: { type: Array, default: () => [] },
  blockApi: { type: Object, required: true },
});

defineEmits([
  "toggle-presets",
  "apply-preset",
  "update-name",
  "update-note",
  "toggle-basic",
  "set-orientation",
  "set-label-orientation",
  "block-menu-change",
  "patch-draft",
]);

/** 复刻 v-model.number 的转换：能 parseFloat 就用数字，否则保留原字符串（空输入）。 */
const numberFromInput = (event) => {
  const raw = event.target.value;
  const n = parseFloat(raw);
  return Number.isNaN(n) ? raw : n;
};
</script>