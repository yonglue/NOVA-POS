<!-- 设置 → Formatos de impresión：单据 × 纸张 × 渲染器的版式编辑器（税控发票不在内） -->
<template>
  <div class="space-y-5" data-testid="print-templates-panel">
    <div class="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
      <!-- 左栏：纸张偏好 + 单据列表 -->
      <TemplateListSidebar
        :loading-list="loadingList"
        :combo-groups="comboGroups"
        :pdf-paper="pdfPaper"
        :pdf-paper-options="pdfPaperOptions"
        :thermal-paper="thermalPaper"
        :thermal-paper-options="thermalPaperOptions"
        :exporting-package="exportingPackage"
        :previewing-package="previewingPackage"
        :doc-icon="docIcon"
        @export-package="exportTemplatePackage"
        @import-package-file="onPackageImportFile"
        @choose-pdf-paper="choosePdfPaper"
        @choose-thermal-paper="chooseThermalPaper"
        @select-doc="selectDoc"
      />

      <!-- 右栏：教程提示（卡片尺寸与系统设置其他页签保持一致） -->
      <TemplateQuickGuide />
    </div>

    <!-- 大弹窗编辑器 -->
    <BaseModal :visible="editorOpen" size="3xl" hide-header body-class="p-0" panel-class="print-editor-modal" @update:visible="onEditorVisible">
      <div v-if="current" class="relative flex h-[94vh] max-h-[1100px] min-h-[360px] flex-col overflow-hidden">
        <!-- 悬浮窗口操作：不占用画布高度，普通模式浮在右栏上方，仅画布模式浮在画布右上角 -->
        <div
          class="absolute right-3 top-2 z-50 flex max-w-[calc(100%-1.5rem)] flex-wrap items-center justify-end gap-1.5"
          data-testid="print-editor-window-controls"
        >
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-xs font-bold shadow-sm backdrop-blur transition-colors"
            :class="focusCanvas ? 'border-accent bg-accent text-white' : 'border-line bg-surface/95 text-muted hover:border-accent hover:text-primary'"
            :title="focusCanvas ? $tv('Mostrar paneles') : $tv('Solo lienzo')"
            :aria-pressed="focusCanvas"
            data-testid="print-focus-toggle"
            @click="toggleFocusCanvas"
          >
            <Minimize2 v-if="focusCanvas" class="h-3.5 w-3.5" />
            <Maximize2 v-else class="h-3.5 w-3.5" />
            <span class="hidden lg:inline">{{ focusCanvas ? $tv("Mostrar paneles") : $tv("Solo lienzo") }}</span>
          </button>
          <div class="flex items-center gap-0.5 rounded-lg border border-line bg-surface/95 p-0.5 shadow-sm backdrop-blur" data-testid="print-template-history">
            <button
              type="button"
              class="flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-muted transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:bg-transparent"
              :disabled="!canUndo || saving"
              :title="$tv('Deshacer (Ctrl+Z)')"
              :aria-label="$tv('Deshacer')"
              data-testid="print-template-undo"
              @click="undoDraft"
            >
              <Undo2 class="h-3.5 w-3.5" />
              <span class="hidden sm:inline">{{ $tv("Deshacer") }}</span>
            </button>
            <button
              type="button"
              class="flex items-center gap-1 rounded px-2 py-1 text-xs font-semibold text-muted transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:bg-transparent"
              :disabled="!canRedo || saving"
              :title="$tv('Rehacer (Ctrl+Shift+Z)')"
              :aria-label="$tv('Rehacer')"
              data-testid="print-template-redo"
              @click="redoDraft"
            >
              <Redo2 class="h-3.5 w-3.5" />
              <span class="hidden sm:inline">{{ $tv("Rehacer") }}</span>
            </button>
          </div>
          <span v-if="dirty" class="rounded-full border border-warning/30 bg-warning/15 px-2 py-0.5 text-[11px] font-bold text-warning shadow-sm backdrop-blur">{{ $tv("Cambios sin guardar") }}</span>
          <button
            type="button"
            class="inline-flex h-7 items-center gap-1 rounded-lg border px-2 text-xs font-bold shadow-sm backdrop-blur transition-colors"
            :class="preflightErrorCount ? 'border-danger/40 bg-danger/10 text-danger' : preflightIssues.length ? 'border-warning/40 bg-warning/10 text-warning' : 'border-line bg-surface/95 text-muted hover:border-accent hover:text-primary'"
            :title="$tv('Revisión previa')"
            :aria-label="$tv('Revisión previa')"
            :aria-expanded="preflightOpen"
            data-testid="print-preflight-toggle"
            @click="preflightOpen = !preflightOpen"
          >
            <ClipboardList class="h-3.5 w-3.5" />
            <span class="hidden xl:inline">{{ $tv("Revisión") }}</span>
            <span v-if="preflightIssues.length" class="inline-flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[9px] font-black text-white" :class="preflightErrorCount ? 'bg-danger' : 'bg-warning'">{{ preflightIssues.length }}</span>
            <Check v-else class="h-3 w-3" />
          </button>
          <button
            type="button"
            class="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-surface/95 text-muted shadow-sm backdrop-blur hover:border-accent hover:text-primary"
            :title="$tv('Atajos de teclado')"
            :aria-label="$tv('Atajos de teclado')"
            :aria-expanded="shortcutsOpen"
            data-testid="print-shortcuts-toggle"
            @click="shortcutsOpen = !shortcutsOpen"
          ><Keyboard class="h-3.5 w-3.5" /></button>
          <button
            type="button"
            class="rounded-lg border border-line bg-surface/95 px-2 py-0.5 text-lg leading-none text-muted shadow-sm backdrop-blur hover:bg-surface-raised"
            :aria-label="$tv('Cerrar')"
            data-testid="print-editor-close"
            @click="closeEditor"
          >×</button>
        </div>

        <div
          class="grid min-h-0 flex-1 overflow-y-auto xl:overflow-hidden"
          :class="focusCanvas ? 'xl:grid-cols-[minmax(0,1fr)]' : 'xl:grid-cols-[264px_minmax(0,1fr)_304px]'"
        >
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
                @click="openPresets = !openPresets"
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
                    @click="applyPreset(preset)"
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
              @click="openBasic = !openBasic"
            >
              <span class="text-xs font-bold uppercase tracking-wide text-muted">{{ $tv("Ajustes básicos") }}</span>
              <ChevronDown class="h-4 w-4 text-muted transition-transform" :class="openBasic ? '' : '-rotate-90'" />
            </button>
            <div v-if="openBasic" class="space-y-3">
            <label class="block space-y-1">
              <span class="text-xs font-semibold text-muted">{{ $tv("Nombre de la plantilla (opcional)") }}</span>
              <input
                v-model="nameInput"
                type="text"
                maxlength="120"
                class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent"
                :placeholder="$tv('Ej: Recibo con código de artículo')"
                data-testid="print-template-name"
              />
            </label>
            <label class="block space-y-1">
              <span class="text-xs font-semibold text-muted">{{ $tv("Nota de la plantilla (opcional)") }}</span>
              <input
                v-model="noteInput"
                type="text"
                maxlength="200"
                class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent"
                :placeholder="$tv('Ej: versión para caja 2')"
                data-testid="print-template-note"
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
                  @click="setTemplateOrientation(choice.key)"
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
                  @click="setLabelOrientation(choice.key)"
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
                    v-model.number="draft.paper_size.width_mm"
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
                    v-model.number="draft.paper_size.height_mm"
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
                    v-model="draft.layout[opt.key]"
                    :data-testid="`print-layout-${opt.key}`"
                    class="w-full rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
                  >
                    <option v-for="choice in opt.choices" :key="choice" :value="choice">
                      {{ $tv(layoutChoiceName(choice)) }}
                    </option>
                  </select>
                  <input
                    v-else
                    v-model.number="draft.layout[opt.key]"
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
                    v-model="draft.settings[opt.key]"
                    type="checkbox"
                    class="mt-0.5 h-4 w-4 shrink-0 accent-accent"
                    :data-testid="`print-setting-${opt.key}`"
                  />
                  <input
                    v-else
                    :id="`print-setting-${opt.key}`"
                    v-model.number="draft.settings[opt.key]"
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

            <!-- 区块 -->
            <div class="space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Bloques del documento") }}</p>
                <button
                  type="button"
                  class="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary"
                  :title="$tv(anyBlockOpen ? 'Contraer todo' : 'Expandir todo')"
                  :aria-label="$tv(anyBlockOpen ? 'Contraer todo' : 'Expandir todo')"
                  :aria-expanded="anyBlockOpen"
                  data-testid="print-blocks-toggle-all"
                  @click="toggleAllBlocks"
                ><component :is="anyBlockOpen ? ChevronsDownUp : ChevronsUpDown" class="h-4 w-4" /></button>
              </div>
              <div
                v-for="(block, index) in draft.blocks"
                :key="block.type"
                class="relative rounded-lg border bg-surface-raised transition-colors"
                :class="dragOverIndex === index || flashBlock === block.type ? 'border-accent ring-1 ring-accent/50' : 'border-line'"
                :data-testid="`print-block-${block.type}`"
                @dragover.prevent="onDragOver(index, $event)"
                @drop.prevent="onDrop(index)"
              >
                <div class="flex items-center gap-1.5 px-2 py-1.5">
                  <span
                    class="inline-flex h-7 w-6 shrink-0 cursor-grab select-none items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary active:cursor-grabbing"
                    draggable="true"
                    :title="$tv('Arrastrar para ordenar')"
                    :aria-label="$tv('Arrastrar para ordenar')"
                    :data-testid="`print-block-drag-${block.type}`"
                    @dragstart="onDragStart(index, $event)"
                    @dragend="resetDrag"
                  ><GripVertical class="h-4 w-4" /></span>
                  <input
                    :id="`print-block-on-${block.type}`"
                    v-model="block.enabled"
                    type="checkbox"
                    class="h-[18px] w-[18px] shrink-0 accent-accent"
                    :aria-label="$tv(blockLabel(block.type))"
                  />
                  <button
                    type="button"
                    class="min-w-0 flex-1 py-0.5 text-left text-xs font-semibold leading-snug"
                    :class="[block.enabled ? 'text-primary' : 'text-muted line-through', block.enabled && blockOptions(block.type).length ? 'cursor-pointer hover:text-accent' : 'cursor-default']"
                    :disabled="!block.enabled || !blockOptions(block.type).length"
                    :aria-expanded="blockOptions(block.type).length ? openBlocks[block.type] === true : undefined"
                    :data-testid="`print-block-label-${block.type}`"
                    @click="toggleBlock(block.type); blockMenuType = ''"
                  >
                    <span class="break-words">{{ $tv(blockLabel(block.type)) }}</span>
                    <ChevronRight
                      v-if="block.enabled && blockOptions(block.type).length"
                      class="ml-1 inline-block h-3.5 w-3.5 align-[-2px] text-muted transition-transform"
                      :class="openBlocks[block.type] === true ? 'rotate-90' : ''"
                      aria-hidden="true"
                    />
                  </button>
                  <button
                    type="button"
                    class="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary"
                    :title="$tv('Acciones')"
                    :aria-label="$tv('Acciones')"
                    :aria-expanded="blockMenuType === block.type"
                    :data-testid="`print-block-menu-${block.type}`"
                    @click.stop="blockMenuType = blockMenuType === block.type ? '' : block.type"
                  ><MoreHorizontal class="h-4 w-4" /></button>
                  <div v-if="blockMenuType === block.type" class="fixed inset-0 z-20" @click="blockMenuType = ''"></div>
                  <div
                    v-if="blockMenuType === block.type"
                    class="absolute right-1 z-30 w-48 rounded-lg border border-line bg-surface p-1 shadow-xl"
                    :class="index >= draft.blocks.length - 2 ? 'bottom-9' : 'top-9'"
                  >
                    <button
                      v-if="block.enabled && blockOptions(block.type).length"
                      type="button"
                      class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised"
                      :data-testid="`print-block-toggle-${block.type}`"
                      @click="toggleBlock(block.type); blockMenuType = ''"
                    ><component :is="openBlocks[block.type] === true ? ChevronDown : ChevronRight" class="h-3.5 w-3.5 text-muted" /> {{ $tv(openBlocks[block.type] === true ? 'Contraer' : 'Expandir') }}</button>
                    <button
                      v-if="blockOptions(block.type).length"
                      type="button"
                      class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised"
                      :data-testid="`print-block-reset-${block.type}`"
                      @click="resetBlock(block); blockMenuType = ''"
                    ><RotateCcw class="h-3.5 w-3.5 text-muted" /> {{ $tv("Restablecer opciones del bloque") }}</button>
                    <button
                      type="button"
                      class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35"
                      :disabled="index === 0"
                      @click="moveBlock(index, -1); blockMenuType = ''"
                    ><ArrowUp class="h-3.5 w-3.5 text-muted" /> {{ $tv("Subir") }}</button>
                    <button
                      type="button"
                      class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35"
                      :disabled="index === draft.blocks.length - 1"
                      @click="moveBlock(index, 1); blockMenuType = ''"
                    ><ArrowDown class="h-3.5 w-3.5 text-muted" /> {{ $tv("Bajar") }}</button>
                  </div>
                </div>
                <div
                  v-if="block.enabled && blockOptions(block.type).length && openBlocks[block.type] === true"
                  class="space-y-1.5 border-t border-line px-2 py-2"
                >
                  <div
                    v-for="opt in genericBlockOptions(block.type)"
                    :key="opt.key"
                    :class="opt.type === 'bool' ? 'flex items-start justify-between gap-2' : 'flex flex-wrap items-center justify-between gap-2'"
                  >
                    <label
                      :for="`opt-${block.type}-${opt.key}`"
                      class="text-xs text-muted"
                      :class="opt.type === 'bool' ? 'min-w-0 flex-1 leading-snug' : ''"
                    >{{ $tv(opt.label) }}</label>
                    <input
                      v-if="opt.type === 'bool'"
                      :id="`opt-${block.type}-${opt.key}`"
                      v-model="block.options[opt.key]"
                      type="checkbox"
                      class="mt-0.5 h-4 w-4 shrink-0 accent-accent"
                    />
                    <input
                      v-else-if="opt.type === 'int' || opt.type === 'float'"
                      :id="`opt-${block.type}-${opt.key}`"
                      v-model.number="block.options[opt.key]"
                      type="number"
                      :step="opt.step || (opt.type === 'float' ? 0.5 : 1)"
                      :min="opt.min"
                      :max="opt.max"
                      class="w-20 rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
                    />
                    <select
                      v-else-if="opt.type === 'enum'"
                      :id="`opt-${block.type}-${opt.key}`"
                      v-model="block.options[opt.key]"
                      class="max-w-[130px] rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
                    >
                      <option v-for="choice in opt.choices" :key="choice" :value="choice">{{ $tv(layoutChoiceName(choice)) }}</option>
                    </select>
                    <span v-else-if="opt.type === 'color'" class="flex items-center gap-2">
                      <input
                        :id="`opt-${block.type}-${opt.key}`"
                        type="color"
                        :value="block.options[opt.key] || '#000000'"
                        class="h-8 w-10 cursor-pointer rounded border border-line bg-surface"
                        @input="block.options[opt.key] = $event.target.value"
                      />
                      <button
                        type="button"
                        class="text-[11px] text-muted underline hover:text-primary"
                        @click="block.options[opt.key] = ''"
                      >{{ $tv("Quitar color") }}</button>
                    </span>
                    <input
                      v-else
                      :id="`opt-${block.type}-${opt.key}`"
                      v-model="block.options[opt.key]"
                      type="text"
                      :maxlength="opt.max_len || 200"
                      class="min-w-0 flex-1 rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
                    />
                  </div>
                  <div
                    v-if="block.type === 'items' && tableColumnDefs.length"
                    class="mt-2 space-y-1.5 rounded-lg border border-line bg-surface p-2"
                    data-testid="print-items-columns"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <span class="text-[11px] font-bold text-primary">{{ $tv("Columnas de la tabla") }}</span>
                      <span class="text-[10px] text-muted">{{ $tv("Arrastrar para ordenar") }}</span>
                    </div>
                    <div
                      v-for="col in blockColumnEntries(block)"
                      :key="col.key"
                      class="rounded-md border bg-surface-raised p-1.5 transition-colors"
                      :class="columnDragKey && columnDropKey === col.key && columnDragKey !== col.key ? 'border-accent ring-1 ring-accent/40' : 'border-line'"
                      :data-testid="`print-column-${col.key}`"
                      @dragover.prevent="onColumnDragOver(col.key, $event)"
                      @drop.prevent="onColumnDrop(block, col.key)"
                    >
                      <div class="flex items-center gap-1.5">
                        <span
                          class="inline-flex h-6 w-5 shrink-0 cursor-grab select-none items-center justify-center rounded text-muted hover:bg-surface hover:text-primary active:cursor-grabbing"
                          draggable="true"
                          :title="$tv('Arrastrar para ordenar')"
                          :aria-label="$tv('Arrastrar para ordenar')"
                          :data-testid="`print-column-drag-${col.key}`"
                          @dragstart="onColumnDragStart(col.key, $event)"
                          @dragend="resetColumnDrag"
                        ><GripVertical class="h-3.5 w-3.5" /></span>
                        <input
                          :id="`col-on-${block.type}-${col.key}`"
                          type="checkbox"
                          class="h-4 w-4 shrink-0 accent-accent"
                          :checked="columnVisible(block, col)"
                          :data-testid="`print-column-visible-${col.key}`"
                          @change="setColumnVisible(block, col, $event.target.checked)"
                        />
                        <label
                          :for="`col-on-${block.type}-${col.key}`"
                          class="min-w-0 flex-1 cursor-pointer select-none truncate text-[11px] font-semibold text-primary"
                        >{{ $tv(columnDefFor(col.key).label) }}</label>
                        <input
                          type="number"
                          min="0"
                          max="60"
                          step="1"
                          :value="col.width || 0"
                          :title="$tv('Ancho relativo (0 = automático)')"
                          :aria-label="$tv('Ancho relativo (0 = automático)')"
                          class="w-11 rounded border border-line bg-surface px-1 py-0.5 text-[11px] text-primary outline-none focus:border-accent"
                          :data-testid="`print-column-width-${col.key}`"
                          @input="col.width = Math.max(0, Math.min(60, Number($event.target.value) || 0))"
                        />
                      </div>
                      <div class="mt-1 grid grid-cols-[minmax(0,1fr)_82px] gap-1">
                        <input
                          type="text"
                          maxlength="30"
                          :value="col.label || ''"
                          :placeholder="$tv(columnDefFor(col.key).label)"
                          class="min-w-0 rounded border border-line bg-surface px-1.5 py-0.5 text-[11px] text-primary outline-none focus:border-accent"
                          :data-testid="`print-column-label-${col.key}`"
                          @input="setColumnLabel(block, col, $event.target.value)"
                        />
                        <select
                          :value="col.align || 'auto'"
                          class="min-w-0 rounded border border-line bg-surface px-1 py-0.5 text-[11px] text-primary outline-none focus:border-accent"
                          :data-testid="`print-column-align-${col.key}`"
                          @change="col.align = $event.target.value"
                        >
                          <option value="auto">{{ $tv("Automático") }}</option>
                          <option value="left">{{ $tv("Izquierda") }}</option>
                          <option value="center">{{ $tv("Centro") }}</option>
                          <option value="right">{{ $tv("Derecha") }}</option>
                        </select>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
            <!-- A4 原子元素 / 自由模块 -->
            <TemplateElementsSection
              v-if="elementsAvailable"
              v-model:snippet-name="snippetName"
              :element-list="elementList"
              :element-limit="elementLimit"
              :element-type-defs="elementTypeDefs"
              :selected-element-ids="selectedElementIds"
              :has-unlocked-selected="hasUnlockedSelected"
              :has-locked-selected="hasLockedSelected"
              :element-snippets="elementSnippets"
              :ordered-element-rows="orderedElementRows"
              :element-label="elementLabel"
              :is-element-locked="isElementLocked"
              @add-element="addElement"
              @clear-selection="clearElementSelection"
              @align-selected="alignSelectedElements"
              @distribute-selected="distributeSelectedElements"
              @set-selected-locked="setSelectedElementsLocked"
              @remove-selected="removeSelectedElements"
              @save-snippet="saveSelectionAsSnippet"
              @export-snippets="exportElementSnippets"
              @import-snippets-file="onSnippetImportFile"
              @insert-snippet="insertSnippet"
              @delete-snippet="deleteSnippet"
              @update-element="updateElement"
              @select-element="selectElement"
              @toggle-element-lock="toggleElementLock"
              @move-element="moveElement"
              @duplicate-element="duplicateElement"
              @remove-element="removeElement"
            />
            <!-- 版本历史（可折叠） -->
            <TemplateVersionHistory
              v-model:open-versions="openVersions"
              v-model:diff-open="diffOpen"
              :versions="versions"
              :activating="activating"
              :deleting-draft-version="deletingDraftVersion"
              :diff-version="diffVersion"
              :diff-rows="diffRows"
              :status-class="statusClass"
              :status-label="statusLabel"
              @load="loadVersion"
              @diff="diffWithVersion"
              @activate="activateVersion"
              @delete-draft="requestDeleteDraft"
            />
          </template>
          </div>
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
                  @click="comboMenuOpen = !comboMenuOpen; if (comboMenuOpen) zoomMenuOpen = false"
                >
                  <span class="truncate">{{ $tv(current.doc_label) }} · {{ paperShort(current.paper) }}</span>
                  <span class="hidden text-[10px] font-semibold text-muted sm:inline">{{ $tv(rendererKindLabel(current.renderer)) }}</span>
                  <ChevronDown class="h-3.5 w-3.5 shrink-0 text-muted transition-transform" :class="comboMenuOpen ? 'rotate-180' : ''" />
                </button>
                <div v-if="comboMenuOpen" class="fixed inset-0 z-40" @click="comboMenuOpen = false"></div>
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
                ref="previewFrame"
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
                  @click="zoomMenuOpen = !zoomMenuOpen; if (zoomMenuOpen) comboMenuOpen = false"
                >{{ previewZoom }}%</button>
                <button
                  type="button"
                  class="relative z-50 rounded px-1.5 py-1 text-xs font-bold text-muted hover:bg-surface"
                  :aria-label="$tv('Ampliar')"
                  :title="$tv('Ampliar')"
                  data-testid="print-preview-zoom-in"
                  @click="stepZoom(10)"
                >+</button>
                <div v-if="zoomMenuOpen" class="fixed inset-0 z-40" @click="zoomMenuOpen = false"></div>
                <div
                  v-if="zoomMenuOpen"
                  class="absolute bottom-full left-1/2 z-50 mb-2 w-52 -translate-x-1/2 rounded-xl border border-line bg-surface p-2 shadow-2xl"
                  data-testid="print-preview-zoom-menu"
                >
                  <p class="px-1 pb-1.5 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Zoom") }}</p>
                  <div class="grid grid-cols-3 gap-1">
                    <button
                      v-for="preset in ZOOM_PRESETS"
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

          <!-- 右侧属性面板：当前单据信息，或自由排版时的区块与样式设置 -->
          <TemplateInspectorPanel
            v-model:copy-layout-menu-open="copyLayoutMenuOpen"
            :focus-canvas="focusCanvas"
            :loading-detail="loadingDetail"
            :draft="draft"
            :current="current"
            :active-preset="activePreset"
            :is-layout-active="isLayoutActive"
            :is-layout-target="isLayoutTarget"
            :is-label-layout-target="isLabelLayoutTarget"
            :elements-available="elementsAvailable"
            :copy-layout-targets="copyLayoutTargets"
            :copying-layout="copyingLayout"
            :layout-overlap="layoutOverlap"
            :a4-content-size="a4ContentSize"
            :visible-layout-blocks="visibleLayoutBlocks"
            :selected-layout-block="selectedLayoutBlock"
            :selected-layout-box="selectedLayoutBox"
            :selected-layout-style="selectedLayoutStyle"
            :selected-layout-style-block="selectedLayoutStyleBlock"
            :selected-element="selectedElement"
            :selected-element-parent="selectedElementParent"
            :selected-element-locked="selectedElementLocked"
            :selected-element-auto-layout="selectedElementAutoLayout"
            :selected-element-is-root-or-free="selectedElementIsRootOrFree"
            :selected-element-bounds="selectedElementBounds"
            :selected-element-box="selectedElementBox"
            :selected-element-layer-info="selectedElementLayerInfo"
            :selected-qr-too-small="selectedQrTooSmall"
            :selected-qr-text-too-long="selectedQrTextTooLong"
            :element-field-defs="elementFieldDefs"
            :element-qr-content-defs="elementQrContentDefs"
            :element-layout-defs="elementLayoutDefs"
            :element-page-scope-defs="elementPageScopeDefs"
            :element-shape-defs="elementShapeDefs"
            :paper-short="paperShort"
            :renderer-kind-label="rendererKindLabel"
            :doc-type-label="docTypeLabel"
            :block-label="blockLabel"
            :element-label="elementLabel"
            :element-type-label="elementTypeLabel"
            :element-choice-label="elementChoiceLabel"
            :is-symbol-shape="isSymbolShape"
            @clear-layout-positions="clearLayoutPositions"
            @copy-layout-to="copyLayoutTo"
            @update-element="updateElement"
            @add-element="addElement"
            @update-element-geometry="updateElementGeometry"
            @center-selected-element="centerSelectedElement"
            @reset-selected-element-position="resetSelectedElementPosition"
            @move-selected-element-layer="moveSelectedElementLayer"
            @select-layout-block="selectLayoutBlock"
            @set-layout-geometry="setLayoutGeometry"
            @reset-layout-style="resetLayoutStyle"
            @set-layout-style="setLayoutStyle"
            @toggle-layout="toggleLayout"
          />
        </div>

        <div class="border-t border-line px-4 py-2">
            <!-- 操作：主操作靠右，低频/危险操作收进更多菜单 -->
            <div class="flex flex-wrap items-center gap-2">
              <div class="relative">
                <div v-if="moreMenuOpen" class="fixed inset-0 z-20" @click="moreMenuOpen = false"></div>
                <AppButton
                  variant="ghost"
                  size="sm"
                  :icon="MoreHorizontal"
                  :aria-expanded="moreMenuOpen"
                  data-testid="print-template-more"
                  @click="moreMenuOpen = !moreMenuOpen"
                >{{ $tv("Más") }}</AppButton>
                <div
                  v-if="moreMenuOpen"
                  class="absolute bottom-full left-0 z-30 mb-2 w-60 rounded-xl border border-line bg-surface p-1.5 shadow-xl"
                  data-testid="print-template-more-menu"
                >
                  <button
                    type="button"
                    class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="!draft"
                    data-testid="print-template-export"
                    @click="moreMenuOpen = false; exportJson()"
                  >{{ $tv("Exportar JSON") }}</button>
                  <button
                    type="button"
                    class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="!draft"
                    data-testid="print-template-import"
                    @click="moreMenuOpen = false; pickImportFile()"
                  >{{ $tv("Importar JSON") }}</button>
                  <div
                    v-if="draftVersions.length || current.source === 'custom'"
                    class="my-1 border-t border-line"
                  ></div>
                  <button
                    v-if="draftVersions.length"
                    type="button"
                    class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-danger hover:bg-danger/10 disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="saving || resetting || deletingDraft"
                    data-testid="print-template-delete-draft"
                    @click="moreMenuOpen = false; requestDeleteDraft()"
                  >{{ $tv("Eliminar borrador") }}</button>
                  <button
                    v-if="current.source === 'custom'"
                    type="button"
                    class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-danger hover:bg-danger/10 disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="saving || resetting"
                    data-testid="print-template-reset"
                    @click="moreMenuOpen = false; resetToDefault()"
                  >{{ $tv("Restablecer predeterminado") }}</button>
                </div>
                <input
                  ref="importInput"
                  type="file"
                  accept=".json,application/json"
                  class="hidden"
                  data-testid="print-template-import-input"
                  @change="onImportFile"
                />
              </div>
              <span class="flex-1"></span>
              <AppButton
                variant="secondary"
                size="sm"
                :loading="saving"
                :disabled="saving || resetting"
                data-testid="print-template-save-draft"
                @click="save(false)"
              >{{ $tv("Guardar borrador") }}</AppButton>
              <AppButton
                variant="primary"
                size="sm"
                :loading="saving"
                :disabled="saving || resetting"
                data-testid="print-template-publish"
                @click="save(true)"
              >{{ $tv("Guardar y publicar") }}</AppButton>
            </div>
        </div>
        <TemplateShortcutsModal
          :visible="shortcutsOpen"
          @close="shortcutsOpen = false"
        />
        <TemplatePreflightPanel
          :visible="preflightOpen"
          :issues="preflightIssues"
          :error-count="preflightErrorCount"
          :warning-count="preflightWarningCount"
          @close="preflightOpen = false"
          @focus-issue="focusPreflightIssue"
        />
      </div>
    </BaseModal>

    <TemplateImportReviewModal
      :review="importReview"
      :busy="importReviewBusy"
      :item-label="packageItemLabel"
      :action-label="packageActionLabel"
      :action-class="packageActionClass"
      @cancel="cancelImportReview"
      @confirm="confirmImportReview"
    />

    <!-- 删除草稿确认：统一使用项目确认弹窗规范 -->
    <ConfirmDialog
      write-action
      :visible="deleteDraftDialogVisible"
      :title="deleteDraftTargetVersion ? $tv('Eliminar borrador') : $tv('Eliminar borradores')"
      :message="
        deleteDraftTargetVersion
          ? $tv('¿Eliminar este borrador? Los cambios sin guardar se descartarán; esta acción no se puede deshacer.')
          : $tv('¿Eliminar los borradores guardados? Los cambios sin guardar se descartarán; esta acción no se puede deshacer.')
      "
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Eliminar')"
      @cancel="cancelDeleteDraft"
      @confirm="confirmDeleteDraft"
    />

    <!-- 切换组合放弃未保存修改确认 -->
    <ConfirmDialog
      :visible="discardDialogVisible"
      :title="$tv('Descartar cambios')"
      :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Descartar')"
      @cancel="cancelDiscardCombo"
      @confirm="confirmDiscardCombo"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { AlertTriangle, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, BookOpenText, CalendarClock, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronsDownUp, ChevronsUpDown, ClipboardList, Clock, Copy, Download, FileBarChart, FileText, GripVertical, Hand, Keyboard, Lock, LockOpen, Maximize2, Minimize2, MoreHorizontal, Move, Printer, ReceiptText, Redo2, RotateCcw, ShoppingCart, Tag, Trash2, Undo2, Upload, Wallet } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import { printTemplatesApi } from "../api/printTemplates";
import { localize, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { clearPrintTemplateCache, refreshPrintTemplate } from "../composables/usePrintTemplate";
import { usePrintAgent } from "../composables/usePrintAgent";
import { renderThermalHtml } from "../utils/print/receipt";
import { qrMatrix } from "../utils/print/qr";
import { paginateItemRows, renderPdfPreviewHtml } from "../utils/print/pdfPreview";
import {
  buildPreviewSwitcher,
  previewPaperShort,
  printComboKey,
  rendererKindLabel,
} from "../utils/print/previewSwitcher";
import { applyPresetToDraft, presetMatchesDraft } from "../utils/print/templatePresets";
import {
  normalizeImportedBody as normalizeTemplateBody,
} from "../utils/print/templateImport";
import { allocateColumnWidths, dragColumnWidths } from "../utils/print/columnResize";
import { diffBodies as diffTemplateBodies } from "../utils/print/templateDiff";
import { PACKAGE_ACTION_KEYS, packageActionClass, downloadJsonPayload } from "../utils/print/templatePackage";
import { isEditableTarget, useDraftHistory } from "../composables/useDraftHistory";
import { ZOOM_PRESETS, ZOOM_STEP, usePreviewViewport } from "../composables/usePreviewViewport";
import TemplateCalibrationBar from "./print/TemplateCalibrationBar.vue";
import TemplateImportReviewModal from "./print/TemplateImportReviewModal.vue";
import TemplateListSidebar from "./print/TemplateListSidebar.vue";
import TemplateQuickGuide from "./print/TemplateQuickGuide.vue";
import TemplateVersionHistory from "./print/TemplateVersionHistory.vue";
import TemplateShortcutsModal from "./print/TemplateShortcutsModal.vue";
import TemplatePreflightPanel from "./print/TemplatePreflightPanel.vue";
import TemplateElementsSection from "./print/TemplateElementsSection.vue";
import TemplateInspectorPanel from "./print/TemplateInspectorPanel.vue";
import { useCalibration } from "../composables/useCalibration";
import { useBlockLayout } from "../composables/useBlockLayout";
import { createPreviewIframeBridge } from "../composables/usePreviewIframeBridge";
import { useElementSnippets } from "../composables/useElementSnippets";
import { useElementActions } from "../composables/useElementActions";
import { useFreeLayout } from "../composables/useFreeLayout";
import {
  readColumnPercents,
  paginateA4Preview as paginateA4PreviewDoc,
  fitPositionedBlocks,
  measurePreviewOverflow,
} from "../utils/print/previewDom";
import { getThermalPaper, setThermalPaper } from "../utils/print/thermalPaper";
import { getPdfPaper, setPdfPaper } from "../utils/print/pdfPaper";
import { LABEL_PRESETS, buildLabelPrintDocument } from "../mobile/labelPrint";

const { showToast } = useNotifications();
const { printReceipt } = usePrintAgent();

const meta = ref(null);
const combos = ref([]);
const loadingList = ref(true);
const current = ref(null);
const loadingDetail = ref(false);
const draft = ref(null);
const savedSnapshot = ref("");
const nameInput = ref("");
const noteInput = ref("");
const versions = ref([]);
const saving = ref(false);
const resetting = ref(false);
const deletingDraft = ref(false);
const deletingDraftVersion = ref(0);
const copyLayoutMenuOpen = ref(false);
const copyingLayout = ref(false);
const deleteDraftDialogVisible = ref(false);
const deleteDraftTargetVersion = ref(null);
const discardDialogVisible = ref(false);
const discardTargetCombo = ref(null);
const activating = ref(0);
const importInput = ref(null);
const snippetImportInput = ref(null);
const exportingPackage = ref(false);
const previewingPackage = ref(false);
const importReviewBusy = ref(false);
const pendingPackage = ref(null);
const shortcutsOpen = ref(false);
const preflightOpen = ref(false);
const importReview = ref(null);
const diffOpen = ref(false);
const diffVersion = ref(0);
const diffRows = ref([]);

const DOC_ICONS = {
  sales_order: FileText,
  quotation: BookOpenText,
  control_interno: ClipboardList,
  purchase_order: ShoppingCart,
  sales_receipt: ReceiptText,
  label: Tag,
  client_statement: FileBarChart,
  shift_close: Clock,
  daily_close: CalendarClock,
  payroll_slip: Wallet,
};
const docIcon = (docType) => DOC_ICONS[docType] || FileText;
const docTypeLabel = (docType) => localize(meta.value?.doc_types?.[docType]?.label || docType);

const thermalPaper = ref(getThermalPaper());
const thermalPaperOptions = [
  { value: "thermal80", label: "80 mm" },
  { value: "thermal58", label: "58 mm" },
];

const pdfPaper = ref(getPdfPaper());
const pdfPaperOptions = [
  { value: "a4", label: "A4" },
  { value: "a5", label: "A5" },
  { value: "letter", label: "Carta" },
];

const sampleReceipt = {
  order_no: "D-EJEMPLO-1",
  company_name: "Comercial Ejemplo, C.A.",
  rif: "J-12345678-9",
  address: "Av. Principal, Valencia",
  phone: "0414-1234567",
  client_name: "Juan Pérez",
  cashier: "María",
  date: "23/12/2026",
  print_time: "10:45",
  copy_label: "COPIA CLIENTE",
  exchange_rate: 36.5,
  items: [
    { name: "Producto de ejemplo A", code: "SKU-1001", quantity: 2, unit_label: "Unidad", price: 10 },
    { name: "Producto de ejemplo B", code: "SKU-1002", quantity: 1, unit_label: "Paquete", price: 30 },
  ],
  // 小计 38,79 + IVA 6,21 = 45（商品合计 50 − 10% 折扣 5）+ IGTF 0,60（现金美元 20 × 3%）= 45,60
  gross_amount_usd: 50,
  discount_amount_usd: 5,
  client_discount_percent: 10,
  base_usd: 38.79,
  tax_usd: 6.21,
  igtf_amount_usd: 0.6,
  total_usd: 45.6,
  total_bs: 1664.4,
  payment: { cashUsd: 20, cardPos: 934.4 },
  reference: "REF-001",
};

const samplePart = {
  id: 1,
  code: "SKU-1001",
  internal_code: "INT-001",
  name: "Producto de ejemplo",
  brand: "GENÉRICA",
  price: 10,
  discount_percent: 10,
};

const comboKey = (c) => printComboKey(c);
const isSelected = (c) => Boolean(current.value) && comboKey(current.value) === comboKey(c);

const family = computed(() => {
  if (!meta.value || !current.value) return "pdf";
  return (
    meta.value.doc_families?.[current.value.doc_type] ||
    meta.value.papers?.[current.value.paper]?.family ||
    "pdf"
  );
});
const blockDefs = computed(() => meta.value?.block_defs?.[family.value] || {});
const labelLimits = computed(
  () =>
    meta.value?.label_limits || {
      width_mm: { min: 20, max: 100 },
      height_mm: { min: 15, max: 100 },
    },
);
const labelLayoutOptions = computed(() => meta.value?.label_layout?.options || []);
const orientationChoices = computed(
  () =>
    meta.value?.orientation?.choices || [
      { key: "portrait", label: "Vertical" },
      { key: "landscape", label: "Horizontal" },
    ],
);
const orientationSupported = computed(() => {
  const families = meta.value?.orientation?.supported_families || ["pdf", "statement", "report", "payslip"];
  return families.includes(family.value);
});
const orientationDefault = computed(
  () => meta.value?.orientation?.defaults?.[current.value?.doc_type] || (current.value?.doc_type === "client_statement" ? "landscape" : "portrait"),
);
const labelOrientation = computed(() => {
  const w = Number(draft.value?.paper_size?.width_mm) || 0;
  const h = Number(draft.value?.paper_size?.height_mm) || 0;
  return w > h ? "landscape" : "portrait";
});
function setTemplateOrientation(orientation) {
  if (!draft.value || !orientationSupported.value) return;
  if (orientation !== "portrait" && orientation !== "landscape") return;
  if (draft.value.orientation === orientation) return;
  invalidatePreview();
  draft.value.orientation = orientation;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  selectedLayoutBlock.value = "";
  clearElementSelection();
}
function setLabelOrientation(orientation) {
  if (!draft.value?.paper_size) return;
  const current = labelOrientation.value;
  if (orientation === current) return;
  const limits = labelLimits.value;
  const wMin = Number(limits.width_mm?.min ?? 20);
  const wMax = Number(limits.width_mm?.max ?? 120);
  const hMin = Number(limits.height_mm?.min ?? 20);
  const hMax = Number(limits.height_mm?.max ?? 150);
  const rawW = Number(draft.value.paper_size.width_mm) || 40;
  const rawH = Number(draft.value.paper_size.height_mm) || 60;
  let nextW = rawH;
  let nextH = rawW;
  if (orientation === "landscape" && !(nextW > nextH)) {
    nextW = Math.max(nextH + 1, rawH);
  }
  if (orientation === "portrait" && !(nextH > nextW)) {
    nextH = Math.max(nextW + 1, rawH);
  }
  if (orientation === "landscape") {
    nextW = Math.min(wMax, Math.max(wMin, nextW));
    nextH = Math.min(hMax, Math.max(hMin, nextH));
    if (nextW <= nextH) nextW = Math.min(wMax, nextH + 1);
  } else {
    nextH = Math.min(hMax, Math.max(hMin, nextH));
    nextW = Math.min(wMax, Math.max(wMin, nextW));
    if (nextH <= nextW) nextH = Math.min(hMax, nextW + 1);
  }
  invalidatePreview();
  draft.value.paper_size.width_mm = Math.round(nextW * 10) / 10;
  draft.value.paper_size.height_mm = Math.round(nextH * 10) / 10;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  selectedLayoutBlock.value = "";
  clearElementSelection();
}
const templateSettingsOptions = computed(() => meta.value?.template_settings?.options || []);
const tableColumnDefs = computed(() => meta.value?.table_columns?.[current.value?.doc_type] || []);
const columnDragKey = ref("");
const columnDropKey = ref("");

const layoutChoiceName = (choice) =>
  ({
    auto: "Automático",
    solid: "Línea continua",
    dashed: "Línea discontinua",
    dotted: "Línea de puntos",
    none: "Sin borde",
    small: "Pequeño",
    normal: "Normal",
    large: "Grande",
    show: "Mostrar",
    hide: "No mostrar",
    left: "Izquierda",
    center: "Centro",
    right: "Derecha",
    equal: "Iguales",
    first_wide: "Primera más ancha",
    doc_no: "Número de documento",
    total: "Total",
    custom: "Personalizado",
  })[choice] || choice;

const comboGroups = computed(() => {
  const groups = [];
  const index = new Map();
  for (const combo of combos.value) {
    if (!index.has(combo.doc_type)) {
      const group = { doc_type: combo.doc_type, label: combo.doc_label, items: [], customCount: 0, hasDraft: false };
      index.set(combo.doc_type, group);
      groups.push(group);
    }
    const group = index.get(combo.doc_type);
    group.items.push(combo);
    if (combo.source === "custom") group.customCount += 1;
    if (combo.has_draft) group.hasDraft = true;
  }
  for (const group of groups) {
    const seen = new Set();
    group.summary = group.items
      .map((combo) => paperShort(combo.paper))
      .filter((label) => {
        if (seen.has(label)) return false;
        seen.add(label);
        return true;
      })
      .join(" · ");
  }
  return groups;
});

const editorOpen = ref(false);
const openBasic = ref(false);
const openPresets = ref(false);
const openBlocks = ref({});
const openVersions = ref(false);
const blockMenuType = ref("");
const moreMenuOpen = ref(false);
const dragIndex = ref(-1);
const dragOverIndex = ref(-1);

const paperShort = (paper) => localize(previewPaperShort(paper));

const previewSwitcher = computed(() => buildPreviewSwitcher(combos.value, current.value));

const presets = ref([]);
const PRESET_PREVIEW_LINES = {
  classic: [70, 100, 86, 62],
  compact: [75, 100, 100, 100, 70, 88],
  minimal: [68, 100, 55],
  detailed: [65, 100, 82, 100, 74, 100, 62, 88],
};
const presetPreviewLines = (id) => PRESET_PREVIEW_LINES[id] || PRESET_PREVIEW_LINES.classic;
const activePresetId = computed(() => {
  if (!draft.value) return null;
  const match = presets.value.find((preset) => presetMatchesDraft(draft.value, preset.body, family.value));
  return match?.id || null;
});
const activePreset = computed(() => presets.value.find((preset) => preset.id === activePresetId.value) || null);
const draftVersions = computed(() => versions.value.filter((ver) => ver && ver.status === "draft"));

function applyPreset(preset) {
  if (!preset?.body || !draft.value || saving.value) return;
  if (activePresetId.value === preset.id) return;
  commitPendingHistory();
  invalidatePreview();
  calibrationMode.value = false;
  layoutMode.value = false;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  const next = applyPresetToDraft(draft.value, preset.body, family.value);
  draft.value = next;
  commitPendingHistory();
  syncHistoryFlags();
  openBlocks.value = {};
  showToast(`${localize("Diseño aplicado")}: ${localize(preset.label)}`, "success");
}

const comboMenuOpen = ref(false);
const previewFrame = ref(null);
const previewScrollMemory = { context: "", left: 0, top: 0 };

const {
  previewZoom,
  fitMode,
  zoomMenuOpen,
  autoFitAttempted,
  focusCanvas,
  panMode,
  spaceHeld,
  applyPreviewZoom,
  setPreviewZoom,
  stepZoom,
  resetZoom,
  pickZoomPreset,
  resetPreviewScroll,
  fitPreviewToWidth,
  fitPreviewToPage,
  pickFitWidth,
  pickFitPage,
  refitIfFollowing,
  onEditorWindowResize,
  cancelZoomResizeRaf,
  syncPanCursor,
  togglePanMode,
  onPanKeyDown,
  onPanKeyUp,
  onPanWindowBlur,
} = usePreviewViewport({
  previewFrame,
  current,
  editorOpen,
  shortcutsOpen,
  importReview,
  previewScroller,
  previewScrollMemory,
  currentPreviewContext,
});

function pickCombo(combo) {
  comboMenuOpen.value = false;
  switchCombo(combo);
}

async function toggleFocusCanvas() {
  focusCanvas.value = !focusCanvas.value;
  await nextTick();
  refitIfFollowing();
}

function selectDoc(group) {
  editorOpen.value = true;
  if (current.value && current.value.doc_type === group.doc_type) return;
  const keepPaper = current.value
    ? group.items.find((combo) => combo.paper === current.value.paper)
    : null;
  const target = keepPaper || group.items[0];
  if (target) selectCombo(target);
}

function closeEditor() {
  invalidatePreview();
  calibrationMode.value = false;
  revertUnchangedLayoutOnExit();
  layoutMode.value = false;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  focusCanvas.value = false;
  panMode.value = false;
  spaceHeld.value = false;
  blockMenuType.value = "";
  comboMenuOpen.value = false;
  zoomMenuOpen.value = false;
  moreMenuOpen.value = false;
  shortcutsOpen.value = false;
  preflightOpen.value = false;
  importReview.value = null;
  editorOpen.value = false;
}

function onEditorVisible(visible) {
  if (!visible) {
    invalidatePreview();
    revertUnchangedLayoutOnExit();
    layoutMode.value = false;
    layoutBaseline.value = {};
    clearLayoutEntryState();
    focusCanvas.value = false;
    panMode.value = false;
    spaceHeld.value = false;
    comboMenuOpen.value = false;
    zoomMenuOpen.value = false;
    shortcutsOpen.value = false;
    preflightOpen.value = false;
    importReview.value = null;
  }
  editorOpen.value = visible;
}

const {
  onDragStart,
  onDragOver,
  resetDrag,
  onDrop,
  toggleBlock,
  anyBlockOpen,
  toggleAllBlocks,
  blockLabel,
  blockOptions,
  genericBlockOptions,
  columnDefFor,
  blockColumnEntries,
  columnVisible,
  setColumnVisible,
  setColumnLabel,
  defaultColumnsFor,
  ensureBodyColumns,
  onColumnDragStart,
  onColumnDragOver,
  onColumnDrop,
  resetColumnDrag,
  resetBlock,
  moveBlock,
} = useBlockLayout({
  draft,
  current,
  meta,
  blockDefs,
  tableColumnDefs,
  dragIndex,
  dragOverIndex,
  openBlocks,
  columnDragKey,
  columnDropKey,
});

const dirty = computed(() => {
  if (!draft.value) return false;
  // 进入自由排版时自动采集坐标属于预览态：即使已写入 draft.positions，
  // 只要几何未变、仅做进入时的临时采集，就不应显示「未保存的更改」。
  if (
    layoutMode.value &&
    layoutAutoCaptured.value &&
    layoutEntryDraft.value &&
    JSON.stringify(draft.value.positions ?? null) === layoutCapturedPositions.value
  ) {
    const probe = JSON.parse(JSON.stringify(draft.value));
    if (layoutEntryPositions.value == null) delete probe.positions;
    else probe.positions = JSON.parse(JSON.stringify(layoutEntryPositions.value));
    if (JSON.stringify(probe) === layoutEntryDraft.value) {
      return JSON.stringify(probe) !== savedSnapshot.value;
    }
  }
  return JSON.stringify(draft.value) !== savedSnapshot.value;
});


function statusLabel(status) {
  if (status === "active") return localize("Activa");
  if (status === "draft") return localize("Borrador");
  return localize("Archivada");
}
function statusClass(status) {
  if (status === "active") return "bg-success/15 text-success";
  if (status === "draft") return "bg-warning/15 text-warning";
  return "bg-surface text-muted";
}

let previewScrollCleanup = null;
function clampPreviewEditPage(page) {
  return Math.max(1, Math.min(Math.max(1, previewPageCount.value || 1), Math.round(Number(page) || 1)));
}
function editPageForElement(el) {
  if (!el) return 0;
  let root = el;
  let guard = 0;
  while (root.parent_id && guard < 8) {
    const parent = elementList.value.find((item) => item && item.id === root.parent_id);
    if (!parent) break;
    root = parent;
    guard += 1;
  }
  const scope = ["first", "all", "last"].includes(root.page_scope) ? root.page_scope : "first";
  if (scope === "first") return 1;
  if (scope === "last") return Math.max(1, previewPageCount.value || 1);
  return 0;
}
function setPreviewEditPage(page, { force = false, keepSelection = false } = {}) {
  const next = clampPreviewEditPage(page);
  if (!force && next === previewEditPage.value) return;
  previewEditPage.value = next;
  if (!keepSelection) {
    selectedLayoutBlock.value = "";
    clearElementSelection();
  }
  if (!editorOpen.value) return;
  const doc = previewFrame.value?.contentDocument;
  if (!doc || !doc.querySelector(".page-wrap[data-page-wrap]")) return;
  onPreviewLoad();
  requestAnimationFrame(() => {
    const targetDoc = previewFrame.value?.contentDocument;
    const wrap = targetDoc?.querySelector(`.page-wrap[data-page-wrap="${next}"]`);
    if (!wrap || !targetDoc) return;
    wrap.style.scrollMarginTop = "18px";
    wrap.scrollIntoView({ block: "start", inline: "nearest" });
    capturePreviewScroll(targetDoc);
  });
}
function stepPreviewEditPage(delta) {
  setPreviewEditPage(clampPreviewEditPage(previewEditPage.value + delta));
}
function ensurePreviewPageForElement(el) {
  if (!el || !isA4LayoutTarget.value) return;
  const total = previewPageCount.value || 1;
  if (total <= 1) return;
  const target = editPageForElement(el);
  if (!target || target === previewEditPage.value) return;
  if (isLayoutActive.value && previewFrame.value?.contentDocument) setPreviewEditPage(target, { keepSelection: true });
  else previewEditPage.value = target;
}
function currentPreviewContext() {
  const c = current.value;
  if (!c) return "";
  return `${c.doc_type}|${c.paper}|${c.renderer}|${c.version || ""}|${c.source || ""}`;
}
function previewScroller(doc) {
  return doc?.scrollingElement || doc?.documentElement || null;
}
function invalidatePreview() {
  frozenPreviewHtml.value = null;
}
function capturePreviewScroll(doc) {
  const scroller = previewScroller(doc);
  if (!scroller) return;
  previewScrollMemory.left = scroller.scrollLeft || 0;
  previewScrollMemory.top = scroller.scrollTop || 0;
}
function bindPreviewScroll(doc) {
  previewScrollCleanup?.();
  previewScrollCleanup = null;
  const scroller = previewScroller(doc);
  if (!scroller) return;
  const context = currentPreviewContext();
  if (previewScrollMemory.context !== context) {
    previewScrollMemory.context = context;
    previewScrollMemory.left = 0;
    previewScrollMemory.top = 0;
  }
  const targetLeft = previewScrollMemory.left;
  const targetTop = previewScrollMemory.top;
  let restoring = true;
  const apply = () => {
    if (previewFrame.value?.contentDocument !== doc) return;
    scroller.scrollLeft = targetLeft;
    scroller.scrollTop = targetTop;
  };
  apply();
  requestAnimationFrame(() => {
    apply();
    restoring = false;
  });
  const win = doc.defaultView;
  const handler = () => {
    if (restoring || previewFrame.value?.contentDocument !== doc) return;
    capturePreviewScroll(doc);
  };
  win?.addEventListener("scroll", handler, { passive: true });
  previewScrollCleanup = () => {
    try {
      win?.removeEventListener("scroll", handler);
    } catch {
      /* iframe 已销毁 */
    }
    previewScrollCleanup = null;
  };
}
const frozenPreviewHtml = ref(null);
const {
  calibrationMode,
  calibrationX,
  calibrationY,
  calibrationMetaBlock,
  ensureCalibrationMetaBlock,
  clampCalibration,
  snapCalibration,
  currentCalibration,
  setCalibrationOffsets,
  nudgeCalibration,
  resetCalibration,
  formatCalibration,
  toggleCalibration,
} = useCalibration(draft);

const previewHtml = computed(() => {
  if (frozenPreviewHtml.value !== null) return frozenPreviewHtml.value;
  if (!draft.value || !current.value) return "";
  const combo = current.value;
  if (combo.renderer === "pdf") {
    // A4/A5/Carta/预印单：用样例数据生成与模板区块同步的纸面预览，支持纸面直拖。
    return renderPdfPreviewHtml(combo.doc_type, combo.paper, draft.value);
  }
  if (family.value === "thermal") {
    // HTML 浏览器打印与 ESC/POS 共用同一份热敏模板结构，统一用热敏 HTML 做近似预览。
    return renderThermalHtml(sampleReceipt, { template: draft.value, paper: combo.paper });
  }
  if (family.value === "label") {
    return buildLabelPrintDocument({
      parts: [samplePart],
      preset: LABEL_PRESETS[1],
      mode: "thermal",
      currency: "BOTH",
      bcvRate: 36.5,
      template: draft.value,
    });
  }
  return "";
});

const isCalibrationTarget = computed(
  () => Boolean(draft.value && current.value && current.value.doc_type === "control_interno" && family.value === "preprint" && previewHtml.value),
);
const isCalibrationActive = computed(() => calibrationMode.value && isCalibrationTarget.value);

watch(isCalibrationActive, () => {
  nextTick(() => {
    if (!editorOpen.value) return;
    onPreviewLoad();
  });
});

const layoutMode = ref(false);
const layoutBaseline = ref({});
// 进入自由排版时临时生成的坐标：若未手动改动几何/样式，退出时自动还原，不计入未保存更改。
const layoutEntryDraft = ref("");
const layoutEntryPositions = ref(null);
const layoutCapturedPositions = ref("");
const layoutAutoCaptured = ref(false);
const layoutOverlap = ref(0);
const previewOverflow = ref(0);
const previewOverflowBlockTypes = ref([]);
const A4_LAYOUT_BLOCKS = ["header", "parties", "items", "totals", "payments", "notes", "signatures"];
const A4_POSITION_DOCS = ["sales_order", "quotation", "purchase_order"];
const PDF_FREE_LAYOUT_PAPERS = ["a4", "a5", "letter"];
const LABEL_LAYOUT_BLOCKS = ["name", "barcode", "price", "product_code", "type"];
const LAYOUT_STYLE_DEFAULTS = {
  font_scale: 100,
  align: "auto",
  padding_mm: 0,
  border: false,
  border_width_mm: 0.3,
  border_color: "#94a3b8",
  background_color: "",
};
const LAYOUT_STYLE_KEYS = Object.keys(LAYOUT_STYLE_DEFAULTS);
const LAYOUT_ALIGN_OPTIONS = [
  { value: "auto", label: "Automático" },
  { value: "left", label: "Izquierda" },
  { value: "center", label: "Centro" },
  { value: "right", label: "Derecha" },
];
const selectedLayoutBlock = ref("");
const selectedElementId = ref("");
const selectedElementIds = ref([]);
const previewEditPage = ref(1);
const previewPageCount = ref(1);
const elementSnippets = ref([]);
const snippetName = ref("");
let syncLayoutSelection = null;
let applyElementNudgeDom = null;
let elementNudgeTimer = null;
const ELEMENT_SNIPPET_STORAGE_KEY = "nova.print-element-snippets.v1";
const ELEMENT_SNIPPET_LIMIT = 20;
const ELEMENT_FALLBACK_DEFAULTS = {
  enabled: true,
  locked: false,
  page_scope: "first",
  parent_id: "",
  x_mm: 0,
  y_mm: 0,
  w_mm: 40,
  h_mm: 8,
  text: "",
  field: "",
  qr_content: "summary",
  qr_text: "",
  qr_ec: "M",
  line_style: "solid",
  group_layout: "free",
  shape: "rectangle",
  corner_radius_mm: 2,
  flip_h: false,
  flip_v: false,
  gap_mm: 2,
  font_size: 10,
  font_weight: "normal",
  underline: false,
  uppercase: false,
  align: "left",
  valign: "top",
  color: "#0f172a",
  background_color: "",
  border: false,
  border_width_mm: 0.3,
  border_color: "#cbd5e1",
  padding_mm: 0,
};
const ELEMENT_FALLBACK_TYPES = [
  { key: "text", label: "Texto libre" },
  { key: "field", label: "Campo de datos" },
  { key: "line", label: "Línea" },
  { key: "rect", label: "Rectángulo / fondo" },
  { key: "shape", label: "Forma / símbolo" },
  { key: "group", label: "Contenedor" },
];
const ELEMENT_SHAPE_FALLBACKS = [
  { key: "rectangle", label: "Rectángulo" },
  { key: "rounded_rect", label: "Rectángulo redondeado" },
  { key: "circle", label: "Círculo" },
  { key: "ellipse", label: "Elipse" },
  { key: "triangle", label: "Triángulo" },
  { key: "diamond", label: "Rombo" },
  { key: "check", label: "Marca de verificación" },
  { key: "cross", label: "Cruz" },
  { key: "arrow_right", label: "Flecha derecha" },
];
const ELEMENT_SYMBOL_SHAPES = ["check", "cross", "arrow_right"];
const ELEMENT_QR_CONTENT_FALLBACKS = [
  { key: "summary", label: "Resumen del documento" },
  { key: "doc_no", label: "Solo número de documento" },
  { key: "items", label: "Resumen de artículos" },
  { key: "company", label: "Datos de la empresa" },
  { key: "client", label: "Datos del cliente" },
  { key: "totals", label: "Totales" },
  { key: "payment", label: "Datos de pago" },
  { key: "custom", label: "Texto personalizado" },
];
const ELEMENT_QR_EC_OPTIONS = ["L", "M", "Q", "H"];
const ELEMENT_PAGE_SCOPE_FALLBACKS = [
  { key: "first", label: "Solo primera página" },
  { key: "all", label: "Todas las páginas" },
  { key: "last", label: "Solo última página" },
];
const ELEMENT_LAYOUT_FALLBACKS = [
  { key: "free", label: "Libre (coordenadas)" },
  { key: "row", label: "Fila horizontal" },
  { key: "column", label: "Columna vertical" },
];
const ELEMENT_ALIGN_OPTIONS = ["left", "center", "right"];
const ELEMENT_VALIGN_OPTIONS = ["top", "middle", "bottom"];
const ELEMENT_LINE_STYLE_OPTIONS = ["solid", "dashed", "dotted"];
let elementIdSeq = 0;

const elementMeta = computed(() => meta.value?.elements || {});
const elementTypeDefs = computed(() => elementMeta.value.types || ELEMENT_FALLBACK_TYPES);
const elementShapeDefs = computed(() => elementMeta.value.shapes || ELEMENT_SHAPE_FALLBACKS);
const elementFieldDefs = computed(() => elementMeta.value.fields || []);
const elementQrContentDefs = computed(() => elementMeta.value.qr_contents || ELEMENT_QR_CONTENT_FALLBACKS);
const elementPageScopeDefs = computed(() => elementMeta.value.page_scopes || ELEMENT_PAGE_SCOPE_FALLBACKS);
const elementLayoutDefs = computed(() => elementMeta.value.group_layouts || ELEMENT_LAYOUT_FALLBACKS);
const elementLimit = computed(() => Math.max(1, Number(elementMeta.value.limit) || 80));
const copyLayoutTargets = computed(() => {
  const cur = current.value;
  if (!cur || !elementsAvailable.value) return [];
  return A4_POSITION_DOCS.filter((docType) => {
    if (docType === cur.doc_type) return false;
    const def = meta.value?.doc_types?.[docType];
    if (!def) return false;
    const papers = def.papers || PDF_FREE_LAYOUT_PAPERS;
    const renderers = def.renderers || ["pdf"];
    return papers.includes(cur.paper) && renderers.includes(cur.renderer);
  });
});
const elementList = computed(() => {
  if (!draft.value || !Array.isArray(draft.value.elements)) return [];
  return draft.value.elements;
});
const elementsAvailable = computed(
  () =>
    Boolean(
      draft.value &&
        current.value &&
        current.value.renderer === "pdf" &&
        family.value === "pdf" &&
        PDF_FREE_LAYOUT_PAPERS.includes(current.value.paper) &&
        (elementMeta.value.doc_types || A4_POSITION_DOCS).includes(current.value.doc_type),
    ),
);
const orderedElementRows = computed(() => {
  const list = elementList.value;
  const ids = new Set(list.map((el) => el?.id));
  const roots = list.filter((el) => el && (!el.parent_id || !ids.has(el.parent_id)));
  const rows = [];
  for (const root of roots) {
    rows.push({ el: root, isChild: false });
    if (root.type === "group") {
      for (const child of list) {
        if (child && child.parent_id === root.id) rows.push({ el: child, isChild: true });
      }
    }
  }
  return rows;
});
const selectedElement = computed(() => {
  const id = selectedElementId.value;
  if (!id) return null;
  return elementList.value.find((el) => el && el.id === id) || null;
});
const selectedElementParent = computed(() => {
  const parentId = selectedElement.value?.parent_id;
  if (!parentId) return null;
  return elementList.value.find((el) => el && el.id === parentId) || null;
});
const isElementLocked = (el) => {
  if (!el) return false;
  if (el.locked) return true;
  if (!el.parent_id) return false;
  const parent = elementList.value.find((item) => item && item.id === el.parent_id);
  return Boolean(parent?.locked);
};
const selectedElementLocked = computed(() => isElementLocked(selectedElement.value));
const selectedElementAutoLayout = computed(() => {
  const parent = selectedElementParent.value;
  return Boolean(parent && ["row", "column"].includes(parent.group_layout));
});
const selectedElementIsRootOrFree = computed(() => {
  if (!selectedElement.value) return false;
  const parent = selectedElementParent.value;
  return !parent || parent.group_layout === "free";
});
const selectedElementLayerInfo = computed(() => {
  const el = selectedElement.value;
  if (!el) return { pos: -1, total: 0, isTop: true, isBottom: true };
  const parentId = el.parent_id || "";
  const siblings = elementList.value.filter((item) => item && (item.parent_id || "") === parentId);
  const pos = siblings.findIndex((item) => item.id === el.id);
  return {
    pos,
    total: siblings.length,
    isTop: pos < 0 || pos >= siblings.length - 1,
    isBottom: pos <= 0,
  };
});
const selectedElementBox = computed(() => {
  const el = selectedElement.value;
  if (!el) return null;
  const round = (n) => Math.round(n * 10) / 10;
  return {
    x_mm: round(Math.max(0, Number(el.x_mm) || 0)),
    y_mm: round(Math.max(0, Number(el.y_mm) || 0)),
    w_mm: round(Math.max(0, Number(el.w_mm) || 0)),
    h_mm: round(Math.max(0, Number(el.h_mm) || 0)),
  };
});
const elementTypeLabel = (type) => elementTypeDefs.value.find((item) => item.key === type)?.label || type;
const elementShapeLabel = (key) => elementShapeDefs.value.find((item) => item.key === key)?.label || key;
const elementFieldLabel = (key) => elementFieldDefs.value.find((item) => item.key === key)?.label || key;
const elementQrContentLabel = (key) => elementQrContentDefs.value.find((item) => item.key === key)?.label || key;
const isSymbolShape = (el) => Boolean(el && el.type === "shape" && ELEMENT_SYMBOL_SHAPES.includes(el.shape || "rectangle"));
const selectedQrTooSmall = computed(() => {
  const el = selectedElement.value;
  if (!el || el.type !== "field" || el.field !== "qr_code") return false;
  if (selectedElementAutoLayout.value) return false;
  const w = Number(selectedElementBox.value?.w_mm) || 0;
  const h = Number(selectedElementBox.value?.h_mm) || 0;
  return w > 0 && h > 0 && Math.min(w, h) < 18;
});
const selectedQrTextTooLong = computed(() => {
  const el = selectedElement.value;
  if (!el || el.type !== "field" || el.field !== "qr_code") return false;
  if ((el.qr_content || "summary") !== "custom") return false;
  const text = String(el.qr_text || "").trim();
  if (!text) return false;
  const ec = ELEMENT_QR_EC_OPTIONS.includes(el.qr_ec) ? el.qr_ec : "M";
  return !qrMatrix(text, ec);
});
const elementLayoutLabel = (key) => elementLayoutDefs.value.find((item) => item.key === key)?.label || key;
const elementChoiceLabel = (value) =>
  ({
    solid: "Línea continua",
    dashed: "Línea discontinua",
    dotted: "Línea de puntos",
    free: "Libre (coordenadas)",
    row: "Fila horizontal",
    column: "Columna vertical",
    left: "Izquierda",
    center: "Centro",
    right: "Derecha",
    top: "Arriba",
    middle: "Medio",
    bottom: "Abajo",
    normal: "Normal",
    bold: "Negrita",
  })[value] || value;
const elementLabel = (el) => {
  if (!el) return "";
  if (el.type === "text") {
    const raw = String(el.text || "").trim().replace(/\s+/g, " ");
    return raw ? (raw.length > 22 ? `${raw.slice(0, 22)}…` : raw) : localize("Texto libre");
  }
  if (el.type === "field") {
    const label = localize(elementFieldLabel(el.field || "doc_no"));
    if (el.field === "qr_code") return `${label} · ${localize(elementQrContentLabel(el.qr_content || "summary"))}`;
    return label;
  }
  if (el.type === "shape") return `${localize(elementTypeLabel("shape"))} · ${localize(elementShapeLabel(el.shape || "rectangle"))}`;
  if (el.type === "group") return `${localize(elementTypeLabel("group"))} · ${localize(elementLayoutLabel(el.group_layout || "free"))}`;
  return localize(elementTypeLabel(el.type || "text"));
};
const nextElementId = (type) => {
  const existing = new Set(elementList.value.map((el) => el?.id));
  let id = "";
  do {
    elementIdSeq += 1;
    id = `el_${type}_${Date.now().toString(36)}_${elementIdSeq}`;
  } while (existing.has(id));
  return id;
};
const clampElementNumber = (value, min, max, fallback) => {
  const raw = Number(value);
  if (!Number.isFinite(raw)) return fallback;
  return Math.round(Math.max(min, Math.min(max, raw)) * 10) / 10;
};
function createElementRecord(type, parentId = "") {
  const defaults = { ...ELEMENT_FALLBACK_DEFAULTS, ...(elementMeta.value.defaults || {}) };
  const el = {
    ...defaults,
    id: nextElementId(type),
    type,
    enabled: true,
    parent_id: parentId || "",
  };
  el.text = type === "text" ? "Texto" : "";
  el.field = type === "field" ? "doc_no" : "";
  el.w_mm = type === "line" ? 80 : type === "rect" ? 50 : type === "shape" ? 18 : type === "group" ? 90 : 55;
  el.h_mm = type === "line" ? 4 : type === "rect" ? 14 : type === "shape" ? 18 : type === "group" ? 28 : 8;
  if (type === "shape") {
    el.shape = "rectangle";
    el.background_color = "#f1f5f9";
    el.border = true;
    el.border_color = "#94a3b8";
    el.border_width_mm = 0.3;
  }
  const parent = parentId ? elementList.value.find((item) => item && item.id === parentId) : null;
  if (parent) {
    const layoutMode = parent.group_layout || "free";
    if (layoutMode === "free") {
      const siblings = elementList.value.filter((item) => item && item.parent_id === parentId);
      const index = siblings.length;
      el.x_mm = 4 + (index % 4) * 4;
      el.y_mm = 4 + (index % 6) * 5;
      el.w_mm = type === "line" ? 32 : type === "rect" ? 28 : type === "shape" ? 12 : 35;
      el.h_mm = type === "line" ? 4 : type === "rect" ? 10 : type === "shape" ? 12 : 7;
    } else {
      el.x_mm = 0;
      el.y_mm = 0;
      el.w_mm = 0;
      el.h_mm = 0;
    }
  } else {
    const rootCount = elementList.value.filter((item) => item && !item.parent_id).length;
    const contentW = a4ContentSize.value.w;
    const contentH = a4ContentSize.value.h;
    el.x_mm = Math.max(0, Math.min(Math.max(0, contentW - el.w_mm), 10 + (rootCount % 5) * 7));
    el.y_mm = Math.max(0, Math.min(Math.max(0, contentH - el.h_mm), 10 + (rootCount % 7) * 9));
  }
  return el;
}
function activateElementLayout() {
  if (!layoutMode.value && isLayoutTarget.value) toggleLayout();
  calibrationMode.value = false;
}
function addElement(type, parentId = "") {
  if (!draft.value || !elementsAvailable.value) return;
  if (elementList.value.length >= elementLimit.value) {
    showToast(`${localize("Máximo de elementos")}: ${elementLimit.value}`, "error");
    return;
  }
  const parent = parentId ? elementList.value.find((el) => el && el.id === parentId) : null;
  if (parentId && (!parent || parent.type !== "group")) return;
  if (parentId && type === "group") return;
  if (!Array.isArray(draft.value.elements)) draft.value.elements = [];
  const el = createElementRecord(type, parentId);
  if (!parent && previewPageCount.value > 1 && previewEditPage.value > 1) {
    el.page_scope = previewEditPage.value >= previewPageCount.value ? "last" : "all";
  }
  draft.value.elements.push(el);
  selectedLayoutBlock.value = "";
  setElementSelection([el.id], el.id);
  activateElementLayout();
  invalidatePreview();
}
function duplicateElement(id) {
  const source = elementList.value.find((el) => el && el.id === id);
  if (!source || elementList.value.length >= elementLimit.value) return;
  const cloneOne = (el, parentId) => {
    const copy = JSON.parse(JSON.stringify(el));
    copy.id = nextElementId(el.type);
    copy.parent_id = parentId || "";
    copy.locked = false;
    if (!el.parent_id || parentId === el.parent_id) {
      copy.x_mm = Math.max(0, Number(copy.x_mm) || 0) + 4;
      copy.y_mm = Math.max(0, Number(copy.y_mm) || 0) + 4;
    }
    return copy;
  };
  const copy = cloneOne(source, source.parent_id || "");
  const inserts = [copy];
  if (source.type === "group") {
    for (const child of elementList.value.filter((el) => el && el.parent_id === source.id)) {
      inserts.push(cloneOne(child, copy.id));
    }
  }
  const index = elementList.value.findIndex((el) => el && el.id === id);
  elementList.value.splice(index + 1, 0, ...inserts.slice(0, Math.max(0, elementLimit.value - elementList.value.length)));
  selectedLayoutBlock.value = "";
  setElementSelection([copy.id], copy.id);
  invalidatePreview();
}
function toggleElementLock(id) {
  const el = elementList.value.find((item) => item && item.id === id);
  if (!el) return;
  updateElement(id, "locked", !el.locked);
}
function removeElement(id) {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  const target = elementList.value.find((el) => el && el.id === id);
  if (isElementLocked(target)) {
    showToast(localize("El elemento está bloqueado. Desbloquéelo antes de eliminarlo."), "error");
    return;
  }
  draft.value.elements = draft.value.elements.filter((el) => el && el.id !== id && el.parent_id !== id);
  const remaining = (selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : []).filter((item) => item !== id);
  setElementSelection(remaining, selectedElementId.value === id ? remaining[remaining.length - 1] || "" : selectedElementId.value);
  invalidatePreview();
}
function moveElement(id, delta) {
  const list = elementList.value;
  const target = list.find((el) => el && el.id === id);
  if (!target) return;
  const parentId = target.parent_id || "";
  const siblings = list.filter((el) => el && (el.parent_id || "") === parentId);
  const pos = siblings.findIndex((el) => el.id === id);
  const nextPos = pos + delta;
  if (nextPos < 0 || nextPos >= siblings.length) return;
  const aIndex = list.indexOf(siblings[pos]);
  const bIndex = list.indexOf(siblings[nextPos]);
  [list[aIndex], list[bIndex]] = [list[bIndex], list[aIndex]];
  invalidatePreview();
}
function setElementSelection(ids, primaryId = "") {
  const validSet = new Set(elementList.value.filter((el) => el && el.id).map((el) => el.id));
  const next = [];
  for (const id of ids || []) {
    if (id && validSet.has(id) && !next.includes(id)) next.push(id);
  }
  selectedElementIds.value = next;
  const primary = primaryId && next.includes(primaryId) ? primaryId : next[next.length - 1] || "";
  selectedElementId.value = primary;
}
function clearElementSelection() {
  setElementSelection([], "");
}
function toggleElementSelection(id) {
  if (!id) return;
  const cur = selectedElementIds.value;
  if (cur.includes(id)) {
    if (cur.length <= 1) {
      setElementSelection(cur, id);
      return;
    }
    const next = cur.filter((item) => item !== id);
    setElementSelection(next, next[next.length - 1] || "");
    return;
  }
  setElementSelection([...cur, id], id);
}
function selectElement(id, ev = null) {
  if (!id) {
    clearElementSelection();
    return;
  }
  selectedLayoutBlock.value = "";
  const additive = Boolean(ev && (ev.shiftKey || ev.metaKey || ev.ctrlKey));
  if (additive) toggleElementSelection(id);
  else setElementSelection([id], id);
  if (selectedElementId.value) {
    activateElementLayout();
    ensurePreviewPageForElement(elementList.value.find((el) => el && el.id === selectedElementId.value));
  }
}
function selectLayoutBlock(type) {
  selectedLayoutBlock.value = type || "";
  clearElementSelection();
  syncLayoutSelection?.([]);
  if (type && isA4LayoutTarget.value && previewEditPage.value > 1) setPreviewEditPage(1);
}
watch(
  () => [selectedElementId.value, selectedElementIds.value.join(",")],
  () => {
    const ids = selectedElementIds.value.length
      ? selectedElementIds.value
      : selectedElementId.value
        ? [selectedElementId.value]
        : [];
    if (selectedElementIds.value.length && selectedElementId.value && !selectedElementIds.value.includes(selectedElementId.value)) {
      setElementSelection([...selectedElementIds.value, selectedElementId.value], selectedElementId.value);
      return;
    }
    if (selectedElementId.value && !selectedElementIds.value.includes(selectedElementId.value)) {
      setElementSelection([selectedElementId.value], selectedElementId.value);
      return;
    }
    syncLayoutSelection?.(ids);
  },
);
const selectedElements = computed(() => {
  const ids = selectedElementIds.value.length
    ? selectedElementIds.value
    : selectedElementId.value
      ? [selectedElementId.value]
      : [];
  return ids.map((id) => elementList.value.find((el) => el && el.id === id)).filter(Boolean);
});
const hasUnlockedSelected = computed(() => selectedElements.value.some((el) => !isElementLocked(el)));
const hasLockedSelected = computed(() => selectedElements.value.some((el) => isElementLocked(el)));
const elementPaddingMm = (el) => Math.max(0, Math.min(8, Number(el?.padding_mm) || 0));
const elementBorderMm = (el) => (el?.border ? Math.max(0.1, Math.min(2, Number(el.border_width_mm) || 0.3)) : 0);
function elementBoundsFor(el) {
  if (!el || !el.parent_id) return { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
  const parent = elementList.value.find((item) => item && item.id === el.parent_id);
  if (!parent) return { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
  const inset = elementPaddingMm(parent) + elementBorderMm(parent);
  return {
    w: Math.max(1, (Number(parent.w_mm) || 0) - inset * 2),
    h: Math.max(0.5, (Number(parent.h_mm) || 0) - inset * 2),
  };
}
const selectedElementBounds = computed(() => elementBoundsFor(selectedElement.value));
const selectedElementCanFreeMove = computed(() => {
  const el = selectedElement.value;
  if (!el) return false;
  if (!el.parent_id) return true;
  const parent = selectedElementParent.value;
  return Boolean(parent && (parent.group_layout || "free") === "free");
});
const preflightIssues = computed(() => {
  const issues = [];
  if (!draft.value || !current.value) return issues;
  const visibleBlockTypes = new Set(
    (draft.value.blocks || [])
      .filter((block) => block && block.enabled !== false && A4_LAYOUT_BLOCKS.includes(block.type))
      .map((block) => block.type),
  );
  for (const blockType of previewOverflowBlockTypes.value) {
    if (!visibleBlockTypes.has(blockType)) continue;
    issues.push({
      id: `block-overflow:${blockType}`,
      severity: "warning",
      kind: "block",
      blockType,
      messageKey: "El bloque se desborda del área asignada",
      detail: localize(blockLabel(blockType)),
    });
  }
  const allElements = Array.isArray(draft.value.elements) ? draft.value.elements.filter((el) => el && typeof el === "object") : [];
  const enabledElements = allElements.filter((el) => el.enabled !== false);
  if (elementsAvailable.value) {
    const byId = new Map(allElements.map((el) => [el.id, el]));
    for (const el of enabledElements) {
      const parent = el.parent_id ? byId.get(el.parent_id) : null;
      const autoLayout = Boolean(parent && ["row", "column"].includes(parent.group_layout));
      if (!autoLayout) {
        const bounds = elementBoundsFor(el);
        const x = Number(el.x_mm) || 0;
        const y = Number(el.y_mm) || 0;
        const w = Math.max(0, Number(el.w_mm) || 0);
        const h = Math.max(0, Number(el.h_mm) || 0);
        const outside = x < -0.05 || y < -0.05 || x + w > bounds.w + 0.25 || y + h > bounds.h + 0.25;
        if (outside) {
          issues.push({
            id: `${parent ? "element-container" : "element-page"}:${el.id}`,
            severity: "error",
            kind: "element",
            elementId: el.id,
            messageKey: parent ? "El elemento se sale de su contenedor" : "El elemento sale del área imprimible de la página",
            detail: elementLabel(el),
          });
        }
      }
      if (el.type === "field" && el.field === "qr_code") {
        if ((el.qr_content || "summary") === "custom") {
          const text = String(el.qr_text || "").trim();
          if (text) {
            const ec = ELEMENT_QR_EC_OPTIONS.includes(el.qr_ec) ? el.qr_ec : "M";
            if (!qrMatrix(text, ec)) {
              issues.push({
                id: `element-qr-long:${el.id}`,
                severity: "error",
                kind: "element",
                elementId: el.id,
                messageKey: "二维码内容过长，无法生成，请缩短内容或降低纠错级别。",
                detail: elementLabel(el),
              });
            }
          }
        }
        if (!autoLayout) {
          const minSide = Math.min(Number(el.w_mm) || 0, Number(el.h_mm) || 0);
          if (minSide > 0 && minSide < 18) {
            issues.push({
              id: `element-qr-small:${el.id}`,
              severity: "warning",
              kind: "element",
              elementId: el.id,
              messageKey: "二维码尺寸小于 18 mm，打印后可能难以扫码。",
              detail: elementLabel(el),
              meta: `${Math.round(minSide * 10) / 10} mm`,
            });
          }
        }
      }
      if (el.type === "text" || (el.type === "field" && el.field !== "qr_code")) {
        const fontSize = Number(el.font_size);
        if (Number.isFinite(fontSize) && fontSize > 0 && fontSize < 6) {
          issues.push({
            id: `element-font:${el.id}`,
            severity: "warning",
            kind: "element",
            elementId: el.id,
            messageKey: "El tamaño de letra es muy pequeño para imprimir",
            detail: elementLabel(el),
            meta: `${fontSize} pt`,
          });
        }
      }
    }
    for (const group of enabledElements.filter((el) => el.type === "group")) {
      const layout = group.group_layout || "free";
      if (layout !== "row" && layout !== "column") continue;
      const children = enabledElements.filter((child) => child.parent_id === group.id);
      if (children.length < 2) continue;
      const sizes = children.map((child) => Number(layout === "row" ? child.w_mm : child.h_mm) || 0);
      if (!sizes.every((size) => size > 0)) continue;
      const inset = elementPaddingMm(group) + elementBorderMm(group);
      const innerW = Math.max(1, (Number(group.w_mm) || 0) - inset * 2);
      const innerH = Math.max(0.5, (Number(group.h_mm) || 0) - inset * 2);
      const gap = Math.max(0, Math.min(20, Number(group.gap_mm) || 0));
      const total = sizes.reduce((sum, size) => sum + size, 0) + gap * (children.length - 1);
      const limit = layout === "row" ? innerW : innerH;
      if (total > limit + 0.25) {
        issues.push({
          id: `group-overflow:${group.id}`,
          severity: "warning",
          kind: "element",
          elementId: group.id,
          messageKey: "El contenido del contenedor supera su tamaño",
          detail: elementLabel(group),
        });
      }
    }
  }
  const hasVisibleBlock = (draft.value.blocks || []).some((block) => block && block.enabled !== false);
  if (!hasVisibleBlock && !enabledElements.length) {
    issues.push({
      id: "template-empty",
      severity: "warning",
      kind: "template",
      messageKey: "La plantilla no tiene contenido visible",
      detail: "",
    });
  }
  issues.sort((a, b) => (a.severity === "error" ? 0 : 1) - (b.severity === "error" ? 0 : 1));
  return issues;
});
const preflightErrorCount = computed(() => preflightIssues.value.filter((issue) => issue.severity === "error").length);
const preflightWarningCount = computed(() => preflightIssues.value.filter((issue) => issue.severity === "warning").length);
function focusPreflightIssue(issue) {
  if (!issue) return;
  if (issue.kind === "element" && issue.elementId) {
    selectElement(issue.elementId);
    return;
  }
  if (issue.kind === "block" && issue.blockType) {
    activateElementLayout();
    selectLayoutBlock(issue.blockType);
    focusBlock(issue.blockType);
  }
}
const {
  deleteSnippet,
  exportElementSnippets,
  importElementContext,
  insertSnippet,
  loadElementSnippets,
  normalizeImportedSnippets,
  onSnippetImportFile,
  persistElementSnippets,
  pickSnippetImportFile,
  saveSelectionAsSnippet,
} = useElementSnippets({
  ELEMENT_FALLBACK_DEFAULTS,
  ELEMENT_SNIPPET_LIMIT,
  ELEMENT_SNIPPET_STORAGE_KEY,
  a4ContentSize: computed(() => a4ContentSize.value),
  activateElementLayout,
  draft,
  elementFieldDefs,
  elementLimit,
  elementList,
  elementMeta,
  elementSnippets,
  elementTypeDefs,
  elementsAvailable,
  importReview,
  invalidatePreview,
  nextElementId,
  previewEditPage,
  previewPageCount,
  selectedElementId,
  selectedElementIds,
  selectedLayoutBlock,
  setElementSelection,
  showToast,
  snippetImportInput,
  snippetName,
});

const {
  alignSelectedElements,
  centerSelectedElement,
  distributeSelectedElements,
  duplicateSelectedElements,
  elementCanFreeMove,
  moveSelectedElementLayer,
  removeSelectedElements,
  resetSelectedElementPosition,
  setSelectedElementsLocked,
} = useElementActions({
  a4ContentSize: computed(() => a4ContentSize.value),
  clearElementSelection,
  draft,
  elementBoundsFor,
  elementLimit,
  elementList,
  flushElementNudgeTimer,
  invalidatePreview,
  isElementLocked,
  nextElementId,
  roundLayoutHalf: (...args) => roundLayoutHalf(...args),
  selectedElement,
  selectedElementIsRootOrFree,
  selectedElements,
  selectedLayoutBlock,
  setElementSelection,
  showToast,
});

function scheduleElementPreviewRefresh() {
  if (elementNudgeTimer) clearTimeout(elementNudgeTimer);
  elementNudgeTimer = setTimeout(() => {
    elementNudgeTimer = null;
    invalidatePreview();
  }, 260);
}
function flushElementNudgeTimer() {
  if (elementNudgeTimer) {
    clearTimeout(elementNudgeTimer);
    elementNudgeTimer = null;
  }
}
function nudgeSelectedElements(dx, dy) {
  if (!draft.value || !Array.isArray(draft.value.elements)) return false;
  const selected = selectedElements.value;
  if (!selected.length) return false;
  const selectedIds = new Set(selected.map((el) => el.id));
  const frozenHtmlBefore = frozenPreviewHtml.value === null ? previewHtml.value : frozenPreviewHtml.value;
  const moves = [];
  for (const el of selected) {
    if (!elementCanFreeMove(el)) continue;
    if (el.parent_id && selectedIds.has(el.parent_id)) continue;
    const bounds = elementBoundsFor(el);
    const w = Math.max(1, Number(el.w_mm) || 1);
    const h = Math.max(0.5, Number(el.h_mm) || 0.5);
    const maxX = Math.max(0, bounds.w - Math.min(w, bounds.w));
    const maxY = Math.max(0, bounds.h - Math.min(h, bounds.h));
    const oldX = Number(el.x_mm) || 0;
    const oldY = Number(el.y_mm) || 0;
    const nx = Math.round(Math.max(0, Math.min(maxX, oldX + dx)) * 10) / 10;
    const ny = Math.round(Math.max(0, Math.min(maxY, oldY + dy)) * 10) / 10;
    if (nx === oldX && ny === oldY) continue;
    el.x_mm = nx;
    el.y_mm = ny;
    moves.push({ el, x: nx, y: ny, w, h });
  }
  if (!moves.length) return false;
  // 连续方向键微调期间冻结 iframe 重载，先原位更新画布与选中框，停止按键后再统一刷新。
  frozenPreviewHtml.value = frozenHtmlBefore;
  if (applyElementNudgeDom) applyElementNudgeDom(moves);
  scheduleElementPreviewRefresh();
  return true;
}
function onShortcutsKeydown(e) {
  if (!editorOpen.value || importReview.value || isEditableTarget(e.target)) return;
  const key = String(e.key || "");
  const isQuestionMark = key === "?" || (e.code === "Slash" && e.shiftKey);
  if (isQuestionMark && !e.ctrlKey && !e.metaKey && !e.altKey) {
    e.preventDefault();
    if (!e.repeat) shortcutsOpen.value = !shortcutsOpen.value;
    return;
  }
  if (key === "Escape" && shortcutsOpen.value) {
    e.preventDefault();
    shortcutsOpen.value = false;
    return;
  }
  if (key === "Escape" && preflightOpen.value) {
    e.preventDefault();
    preflightOpen.value = false;
  }
}
function onElementKeydown(e) {
  if (!editorOpen.value || shortcutsOpen.value || importReview.value || !isLayoutActive.value || isLabelLayoutTarget.value) return;
  if (isEditableTarget(e.target)) return;
  const mod = Boolean(e.ctrlKey || e.metaKey);
  const key = String(e.key || "").toLowerCase();
  if (preflightOpen.value && key === "escape") return;
  if (mod && !e.altKey && key === "d") {
    if (!selectedElements.value.length) return;
    e.preventDefault();
    if (!e.repeat) duplicateSelectedElements();
    return;
  }
  if (mod || e.altKey) return;
  if (key === "escape") {
    if (!selectedElements.value.length && !selectedLayoutBlock.value) return;
    e.preventDefault();
    selectedLayoutBlock.value = "";
    clearElementSelection();
    syncLayoutSelection?.([]);
    return;
  }
  if (key === "delete" || key === "backspace") {
    if (!selectedElements.value.length) return;
    e.preventDefault();
    if (!e.repeat) removeSelectedElements();
    return;
  }
  const arrows = {
    arrowleft: [-1, 0],
    arrowright: [1, 0],
    arrowup: [0, -1],
    arrowdown: [0, 1],
  };
  const dir = arrows[key];
  if (!dir) return;
  if (!selectedElements.value.length) return;
  e.preventDefault();
  const step = e.shiftKey ? 2.5 : 0.5;
  nudgeSelectedElements(dir[0] * step, dir[1] * step);
}
function updateElement(id, key, value) {
  const el = elementList.value.find((item) => item && item.id === id);
  if (!el) return;
  if (key === "text") el.text = String(value ?? "").slice(0, 300);
  else if (key === "page_scope") {
    el.page_scope = ["first", "all", "last"].includes(value) ? value : "first";
    if (previewPageCount.value > 1) {
      const targetPage = editPageForElement(el);
      if (targetPage) previewEditPage.value = targetPage;
    }
  }
  else if (key === "field") {
    el.field = String(value || "");
    if (el.type === "field" && el.field === "qr_code") {
      const parent = el.parent_id ? elementList.value.find((item) => item && item.id === el.parent_id) : null;
      const autoLayout = Boolean(parent && ["row", "column"].includes(parent.group_layout));
      if (!autoLayout && Number(el.w_mm) <= 55 && Number(el.h_mm) <= 10) {
        const contentW = a4ContentSize.value.w;
        const contentH = a4ContentSize.value.h;
        const side = Math.min(24, contentW, contentH);
        el.w_mm = side;
        el.h_mm = side;
        if (!parent) {
          el.x_mm = Math.min(Math.max(0, Number(el.x_mm) || 0), Math.max(0, contentW - side));
          el.y_mm = Math.min(Math.max(0, Number(el.y_mm) || 0), Math.max(0, contentH - side));
        }
      }
    }
  }
  else if (key === "qr_content") el.qr_content = ["summary", "doc_no", "items", "company", "client", "totals", "payment", "custom"].includes(value) ? value : "summary";
  else if (key === "qr_ec") el.qr_ec = ELEMENT_QR_EC_OPTIONS.includes(value) ? value : "M";
  else if (key === "qr_text") el.qr_text = String(value ?? "").slice(0, 500);
  else if (key === "line_style") el.line_style = ELEMENT_LINE_STYLE_OPTIONS.includes(value) ? value : "solid";
  else if (key === "group_layout") el.group_layout = ["free", "row", "column"].includes(value) ? value : "free";
  else if (key === "shape") {
    const keys = elementShapeDefs.value.map((item) => item.key);
    const nextShape = keys.includes(value) ? value : "rectangle";
    el.shape = nextShape;
    if (ELEMENT_SYMBOL_SHAPES.includes(nextShape)) {
      el.background_color = "";
      el.border = false;
    } else if (!el.background_color && !el.border) {
      el.background_color = "#f1f5f9";
      el.border = true;
    }
  }
  else if (key === "font_weight") el.font_weight = value === "bold" ? "bold" : "normal";
  else if (key === "align") el.align = ELEMENT_ALIGN_OPTIONS.includes(value) ? value : "left";
  else if (key === "valign") el.valign = ELEMENT_VALIGN_OPTIONS.includes(value) ? value : "top";
  else if (["underline", "uppercase", "border", "enabled", "locked", "flip_h", "flip_v"].includes(key)) el[key] = Boolean(value);
  else if (key === "color" || key === "border_color") {
    if (/^#[0-9a-fA-F]{6}$/.test(String(value || ""))) el[key] = String(value).toLowerCase();
  } else if (key === "background_color") {
    if (value === "") el.background_color = "";
    else if (/^#[0-9a-fA-F]{6}$/.test(String(value))) el.background_color = String(value).toLowerCase();
  } else if (key === "font_size") el.font_size = clampElementNumber(value, 5, 40, 10);
  else if (key === "gap_mm") el.gap_mm = clampElementNumber(value, 0, 20, 2);
  else if (key === "corner_radius_mm") el.corner_radius_mm = clampElementNumber(value, 0, 20, 2);
  else if (key === "padding_mm") el.padding_mm = clampElementNumber(value, 0, 8, 0);
  else if (key === "border_width_mm") el.border_width_mm = clampElementNumber(value, 0.1, 2, 0.3);
  else return;
  invalidatePreview();
}
function updateElementGeometry(id, key, value) {
  const el = elementList.value.find((item) => item && item.id === id);
  if (!el || isElementLocked(el)) return;
  const parent = el.parent_id ? elementList.value.find((item) => item && item.id === el.parent_id) : null;
  const autoLayout = Boolean(parent && ["row", "column"].includes(parent.group_layout));
  const bounds = elementBoundsFor(el);
  const maxW = bounds.w;
  const maxH = bounds.h;
  if (autoLayout) {
    if (key === "w_mm") el.w_mm = clampElementNumber(value, 0, maxW, 0);
    else if (key === "h_mm") el.h_mm = clampElementNumber(value, 0, maxH, 0);
    else return;
    invalidatePreview();
    return;
  }
  const box = {
    x_mm: Math.max(0, Number(el.x_mm) || 0),
    y_mm: Math.max(0, Number(el.y_mm) || 0),
    w_mm: Math.max(1, Number(el.w_mm) || 1),
    h_mm: Math.max(0.5, Number(el.h_mm) || 0.5),
  };
  if (key === "x_mm") {
    box.x_mm = Math.max(0, Math.min(maxW - 1, Number(value) || 0));
    box.w_mm = Math.min(box.w_mm, maxW - box.x_mm);
  } else if (key === "y_mm") {
    box.y_mm = Math.max(0, Math.min(maxH - 0.5, Number(value) || 0));
    box.h_mm = Math.min(box.h_mm, maxH - box.y_mm);
  } else if (key === "w_mm") {
    box.w_mm = Math.max(1, Math.min(maxW - box.x_mm, Number(value) || 1));
  } else if (key === "h_mm") {
    box.h_mm = Math.max(0.5, Math.min(maxH - box.y_mm, Number(value) || 0.5));
  } else return;
  el.x_mm = Math.round(box.x_mm * 10) / 10;
  el.y_mm = Math.round(box.y_mm * 10) / 10;
  el.w_mm = Math.round(box.w_mm * 10) / 10;
  el.h_mm = Math.round(box.h_mm * 10) / 10;
  invalidatePreview();
}

const isLabelLayoutTarget = computed(
  () => Boolean(draft.value && current.value && current.value.doc_type === "label" && family.value === "label" && previewHtml.value),
);
const isA4LayoutTarget = computed(
  () => Boolean(
    draft.value &&
      current.value &&
      PDF_FREE_LAYOUT_PAPERS.includes(current.value.paper) &&
      current.value.renderer === "pdf" &&
      family.value === "pdf" &&
      A4_POSITION_DOCS.includes(current.value.doc_type) &&
      previewHtml.value,
  ),
);
const isLayoutTarget = computed(() => isLabelLayoutTarget.value || isA4LayoutTarget.value);
const isLayoutActive = computed(() => layoutMode.value && isLayoutTarget.value);

const {
  a4ContentSize,
  captureA4LayoutPositions,
  captureLabelLayoutPositions,
  clearLayoutEntryState,
  clearLayoutPositions,
  layoutBox,
  layoutPositions,
  resetLayoutStyle,
  restoreLayoutBlock,
  revertUnchangedLayoutOnExit,
  roundLayoutHalf,
  saveA4LayoutBox,
  saveLabelLayoutBox,
  selectedLayoutBox,
  selectedLayoutStyle,
  selectedLayoutStyleBlock,
  setLayoutGeometry,
  setLayoutStyle,
  toggleLayout,
  visibleLayoutBlocks,
} = useFreeLayout({
  A4_LAYOUT_BLOCKS,
  LABEL_LAYOUT_BLOCKS,
  LAYOUT_STYLE_DEFAULTS,
  LAYOUT_STYLE_KEYS,
  clearElementSelection,
  draft,
  editorOpen,
  invalidatePreview,
  isLabelLayoutTarget,
  isLayoutActive,
  layoutAutoCaptured,
  layoutBaseline,
  layoutCapturedPositions,
  layoutEntryDraft,
  layoutEntryPositions,
  layoutMode,
  layoutOverlap,
  onPreviewLoad,
  orientationSupported,
  previewEditPage,
  resetHistory: (...args) => resetHistory(...args),
  savedSnapshot,
  selectedLayoutBlock,
  stopHistoryTimer: (...args) => stopHistoryTimer(...args),
});

function chooseThermalPaper(value) {
  thermalPaper.value = setThermalPaper(value);
  showToast(localize("Papel térmico actualizado"), "success");
}

function choosePdfPaper(value) {
  pdfPaper.value = setPdfPaper(value);
  showToast(localize("Papel PDF actualizado"), "success");
}

async function loadList() {
  loadingList.value = true;
  try {
    const res = await printTemplatesApi.list();
    combos.value = res.items || [];
  } catch (err) {
    showToast(err?.message || localize("No se pudieron cargar los formatos"), "error");
  } finally {
    loadingList.value = false;
  }
}

async function loadVersions(combo, requestId = null) {
  const expectedKey = combo ? comboKey(combo) : "";
  try {
    const res = await printTemplatesApi.versions(combo.doc_type, combo.paper, combo.renderer);
    if (requestId !== null && requestId !== comboRequestId) return;
    if (!current.value || comboKey(current.value) !== expectedKey) return;
    versions.value = res.items || [];
  } catch {
    if (requestId !== null && requestId !== comboRequestId) return;
    if (!current.value || comboKey(current.value) !== expectedKey) return;
    versions.value = [];
  }
}

const {
  canUndo,
  canRedo,
  stopHistoryTimer,
  syncHistoryFlags,
  resetHistory,
  commitPendingHistory,
  undoDraft,
  redoDraft,
  syncHistoryButtonsForDraft,
} = useDraftHistory({
  draft,
  saving,
  onBeforeApply: invalidatePreview,
});

function onHistoryKeydown(e) {
  if (!editorOpen.value || shortcutsOpen.value || importReview.value || !(e.ctrlKey || e.metaKey)) return;
  if (isEditableTarget(e.target)) return;
  const key = String(e.key || "").toLowerCase();
  if (key === "=" || key === "+") {
    e.preventDefault();
    stepZoom(ZOOM_STEP);
    return;
  }
  if (key === "-") {
    e.preventDefault();
    stepZoom(-ZOOM_STEP);
    return;
  }
  if (key === "0") {
    e.preventDefault();
    resetZoom();
    return;
  }
  if (key !== "z" && key !== "y") return;
  e.preventDefault();
  if (key === "y" || (key === "z" && e.shiftKey)) redoDraft();
  else undoDraft();
}


function applyDetail(detail) {
  invalidatePreview();
  previewEditPage.value = 1;
  previewPageCount.value = 1;
  calibrationMode.value = false;
  layoutMode.value = false;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  const body = JSON.parse(JSON.stringify(detail.body || detail.default_body || {}));
  if (!body.settings) {
    body.settings = { ...(meta.value?.template_settings?.defaults || { copies: 1, hide_empty_blocks: false }) };
  }
  if (current.value?.doc_type === "label" && !body.layout) {
    body.layout = { ...(meta.value?.label_layout?.defaults || {}) };
  }
  if (orientationSupported.value && body.orientation !== "portrait" && body.orientation !== "landscape") {
    body.orientation = orientationDefault.value;
  }
  ensureBodyColumns(body, current.value?.doc_type || detail.doc_type);
  draft.value = body;
  savedSnapshot.value = JSON.stringify(draft.value);
  resetHistory(draft.value);
  nameInput.value = detail.name || "";
  noteInput.value = detail.note || "";
  openBasic.value = false;
  openPresets.value = false;
  openBlocks.value = {};
  openVersions.value = false;
  blockMenuType.value = "";
  moreMenuOpen.value = false;
  clearElementSelection();
  selectedLayoutBlock.value = "";
}

let comboRequestId = 0;

function switchCombo(combo) {
  if (!combo || isSelected(combo)) return;
  revertUnchangedLayoutOnExit();
  if (dirty.value) {
    discardTargetCombo.value = combo;
    discardDialogVisible.value = true;
    return;
  }
  selectCombo(combo);
}

function cancelDiscardCombo() {
  discardDialogVisible.value = false;
  discardTargetCombo.value = null;
}

function confirmDiscardCombo() {
  const combo = discardTargetCombo.value;
  discardDialogVisible.value = false;
  discardTargetCombo.value = null;
  if (combo) selectCombo(combo);
}

async function selectCombo(combo) {
  const requestId = ++comboRequestId;
  autoFitAttempted.value = false;
  fitMode.value = null;
  clearLayoutEntryState();
  spaceHeld.value = false;
  comboMenuOpen.value = false;
  zoomMenuOpen.value = false;
  blockMenuType.value = "";
  moreMenuOpen.value = false;
  copyLayoutMenuOpen.value = false;
  current.value = { ...combo };
  loadingDetail.value = true;
  draft.value = null;
  presets.value = [];
  versions.value = [];
  diffOpen.value = false;
  diffRows.value = [];
  try {
    const [detail, presetPayload] = await Promise.all([
      printTemplatesApi.get(combo.doc_type, combo.paper, combo.renderer),
      printTemplatesApi
        .presets(combo.doc_type, combo.paper, combo.renderer)
        .catch(() => ({ items: [] })),
    ]);
    if (requestId !== comboRequestId) return;
    presets.value = presetPayload?.items || [];
    applyDetail(detail);
    current.value = {
      ...combo,
      source: detail.source || combo.source,
      version: detail.version || null,
      name: detail.name || "",
    };
    await loadVersions(combo, requestId);
  } catch (err) {
    if (requestId !== comboRequestId) return;
    showToast(err?.message || localize("No se pudo cargar el formato"), "error");
  } finally {
    if (requestId === comboRequestId) loadingDetail.value = false;
  }
}

async function afterWrite(preferVersion = null) {
  if (!current.value) return;
  const requestId = comboRequestId;
  const key = comboKey(current.value);
  const combo = { ...current.value };
  await loadList();
  refreshPrintTemplate(combo.doc_type, combo.paper, combo.renderer, { force: true }).catch(() => {});
  if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
  const fresh = combos.value.find((c) => comboKey(c) === key);
  if (fresh) Object.assign(combo, fresh);
  await loadVersions(combo, requestId);
  if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
  try {
    // 保存草稿后编辑区必须留在草稿内容上，否则会被当前生效版本覆盖回旧版式。
    const detail = await printTemplatesApi.get(
      combo.doc_type,
      combo.paper,
      combo.renderer,
      preferVersion || null,
    );
    if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
    applyDetail(detail);
    current.value = preferVersion
      ? { ...combo, version: preferVersion, name: detail.name || "", source: combo.source }
      : { ...combo, version: detail.version || null, name: detail.name || "", source: detail.source || combo.source };
  } catch (err) {
    if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
    showToast(err?.message || localize("No se pudo cargar el formato"), "error");
  }
}

async function copyLayoutTo(targetDocType) {
  if (!draft.value || !current.value || copyingLayout.value) return;
  if (!copyLayoutTargets.value.includes(targetDocType)) return;
  copyingLayout.value = true;
  try {
    const { paper, renderer, doc_type: sourceDocType } = current.value;
    const targetDetail = await printTemplatesApi.get(targetDocType, paper, renderer);
    const baseBody = JSON.parse(JSON.stringify(targetDetail.body || targetDetail.default_body || {}));
    const source = JSON.parse(JSON.stringify(draft.value));
    baseBody.blocks = source.blocks || [];
    if (source.orientation === "portrait" || source.orientation === "landscape") {
      baseBody.orientation = source.orientation;
    }
    if (source.positions && typeof source.positions === "object" && !Array.isArray(source.positions)) {
      baseBody.positions = source.positions;
    } else {
      delete baseBody.positions;
    }
    if (Array.isArray(source.elements)) baseBody.elements = source.elements;
    else delete baseBody.elements;
    await printTemplatesApi.save(targetDocType, paper, renderer, {
      body: baseBody,
      name: nameInput.value.trim() || targetDetail.name || "",
      note: `${localize("Diseño copiado desde")} ${docTypeLabel(sourceDocType)}`,
      activate: false,
    });
    showToast(`${localize("Diseño copiado a")} ${docTypeLabel(targetDocType)} · ${localize("Borrador guardado")}`, "success");
    copyLayoutMenuOpen.value = false;
    await loadList();
    refreshPrintTemplate(targetDocType, paper, renderer, { force: true }).catch(() => {});
  } catch (err) {
    showToast(err?.message || localize("No se pudo copiar el diseño"), "error");
  } finally {
    copyingLayout.value = false;
  }
}

async function save(activate) {
  if (!current.value || !draft.value || saving.value) return;
  saving.value = true;
  try {
    const saved = await printTemplatesApi.save(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      { body: draft.value, name: nameInput.value.trim(), note: noteInput.value.trim(), activate },
    );
    showToast(activate ? localize("Plantilla publicada") : localize("Borrador guardado"), "success");
    await afterWrite(activate ? null : saved?.version || null);
  } catch (err) {
    showToast(err?.message || localize("No se pudo guardar la plantilla"), "error");
  } finally {
    saving.value = false;
  }
}

const TEMPLATE_EXPORT_FORMAT = "nova-pos-print-template";
function exportJson() {
  if (!draft.value || !current.value) return;
  const payload = {
    format: TEMPLATE_EXPORT_FORMAT,
    format_version: 1,
    exported_at: new Date().toISOString(),
    doc_type: current.value.doc_type,
    paper: current.value.paper,
    renderer: current.value.renderer,
    name: nameInput.value.trim(),
    note: noteInput.value.trim(),
    ...JSON.parse(JSON.stringify(draft.value)),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `print-${current.value.doc_type}-${current.value.paper}-${current.value.renderer}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function pickImportFile() {
  importInput.value?.click();
}

function normalizeImportedBody(raw) {
  return normalizeTemplateBody(raw, {
    blockDefs: blockDefs.value || {},
    settingsDefaults: meta.value?.template_settings?.defaults || { copies: 1, hide_empty_blocks: false },
    layoutDefaults: meta.value?.label_layout?.defaults || {},
    family: family.value,
    orientationSupported: orientationSupported.value,
    orientationDefault: orientationDefault.value,
    elementsAvailable: elementsAvailable.value,
    elementLimit: elementLimit.value,
    elementCtx: importElementContext(),
    ensureBodyColumns: (body) => ensureBodyColumns(body, current.value?.doc_type),
  });
}

async function onImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed) && parsed.format && parsed.format !== TEMPLATE_EXPORT_FORMAT) {
      showToast(localize("Archivo JSON inválido: formato de plantilla no reconocido."), "error");
      return;
    }
    const result = normalizeImportedBody(parsed);
    if (result.errorKey) {
      const detail = result.errorDetail ? ` (${result.errorDetail})` : "";
      showToast(`${localize(result.errorKey)}${detail}`, "error");
      return;
    }
    const name = typeof parsed?.name === "string" ? parsed.name.slice(0, 120) : null;
    const note = typeof parsed?.note === "string" ? parsed.note.slice(0, 200) : null;
    const stats = [{ key: "Bloques", value: result.body.blocks.length }];
    if (elementsAvailable.value) stats.push({ key: "Elementos libres", value: result.body.elements?.length || 0 });
    importReview.value = {
      kind: "template",
      fileName: file.name || "",
      title: (name || current.value?.name || "").trim() || localize("Plantilla sin nombre"),
      subtitleKey: "Revise el resumen antes de aplicar los cambios al borrador.",
      stats,
      fixes: result.fixes,
      warnings: [],
      pendingTemplate: { body: result.body, name, note },
    };
  } catch {
    showToast(localize("No se pudo importar el archivo JSON"), "error");
  } finally {
    if (event?.target) event.target.value = "";
  }
}

const TEMPLATE_PACKAGE_FORMAT = "nova-pos-print-template-pack";
const TEMPLATE_PACKAGE_FORMAT_VERSION = 1;
function paperLabel(paper) {
  return localize(meta.value?.papers?.[paper]?.label || paper || "");
}

function packageItemLabel(item) {
  if (!item || typeof item !== "object") return "";
  const doc = docTypeLabel(item.doc_type);
  const paper = paperLabel(item.paper);
  const status = item.status === "draft" ? localize("Borrador") : localize("Publicado");
  return `${doc} · ${paper} · ${status}`;
}

function packageActionLabel(action) {
  return localize(PACKAGE_ACTION_KEYS[action] || action || "");
}

async function exportTemplatePackage() {
  if (exportingPackage.value || previewingPackage.value) return;
  exportingPackage.value = true;
  try {
    const data = await printTemplatesApi.exportPackage();
    const total = Number(data?.summary?.total || 0);
    if (!total) {
      showToast(localize("No hay formatos personalizados guardados para exportar"));
      return;
    }
    const stamp = String(data?.exported_at || new Date().toISOString()).replace(/[^0-9]/g, "").slice(0, 12);
    downloadJsonPayload(data, `nova-pos-print-templates-${stamp || "paquete"}.json`);
    showToast(localizeTemplate("Paquete exportado: {count} formatos", { count: total }), "success");
  } catch (err) {
    showToast(err?.message || localize("No se pudo exportar el paquete de plantillas"), "error");
  } finally {
    exportingPackage.value = false;
  }
}

async function onPackageImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  previewingPackage.value = true;
  try {
    let parsed = null;
    try {
      parsed = JSON.parse(await file.text());
    } catch {
      showToast(localize("No se pudo importar el archivo JSON"), "error");
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed) || parsed.format !== TEMPLATE_PACKAGE_FORMAT) {
      showToast(localize("Archivo inválido: no es un paquete de plantillas de NOVA POS."), "error");
      return;
    }
    if (parsed.format_version !== TEMPLATE_PACKAGE_FORMAT_VERSION) {
      showToast(localize("Versión de paquete no compatible"), "error");
      return;
    }
    const preview = await printTemplatesApi.previewPackage(parsed);
    const total = Number(preview?.total || 0);
    if (!total) {
      showToast(localize("El paquete no contiene formatos personalizados"));
      return;
    }
    pendingPackage.value = parsed;
    importReview.value = {
      kind: "package",
      fileName: file.name || "",
      title: localize("Importar paquete de plantillas"),
      subtitleKey: "Revise el resumen antes de importar: los formatos nuevos o modificados se guardarán como versiones nuevas y se publicarán los activos.",
      stats: [
        { key: "Total en el paquete", value: total },
        { key: "Nuevos", value: Number(preview.create || 0) },
        { key: "Se actualizarán", value: Number(preview.update || 0) },
        { key: "Sin cambios", value: Number(preview.skip || 0) },
      ],
      fixes: [],
      warnings: [],
      items: Array.isArray(preview.items) ? preview.items : [],
    };
  } catch (err) {
    showToast(err?.message || localize("No se pudo importar el paquete de plantillas"), "error");
  } finally {
    previewingPackage.value = false;
    if (event?.target) event.target.value = "";
  }
}

function cancelImportReview() {
  importReview.value = null;
  pendingPackage.value = null;
}

async function confirmImportReview() {
  const review = importReview.value;
  if (!review) return;
  if (review.kind === "package") {
    const payload = pendingPackage.value;
    if (!payload) {
      importReview.value = null;
      return;
    }
    if (importReviewBusy.value) return;
    importReviewBusy.value = true;
    try {
      const result = await printTemplatesApi.importPackage(payload);
      importReview.value = null;
      pendingPackage.value = null;
      clearPrintTemplateCache();
      await loadList();
      if (current.value) {
        const key = comboKey(current.value);
        const fresh = combos.value.find((c) => comboKey(c) === key) || current.value;
        await selectCombo(fresh);
      }
      showToast(localizeTemplate("Paquete importado: {count} formatos actualizados", { count: Number(result?.imported || 0) }), "success");
    } catch (err) {
      showToast(err?.message || localize("No se pudo importar el paquete de plantillas"), "error");
    } finally {
      importReviewBusy.value = false;
    }
    return;
  }
  if (review.kind === "template") {
    const pending = review.pendingTemplate || {};
    if (!pending.body) {
      importReview.value = null;
      return;
    }
    if (pending.name !== null && pending.name !== undefined) nameInput.value = pending.name;
    if (pending.note !== null && pending.note !== undefined) noteInput.value = pending.note;
    commitPendingHistory();
    previewEditPage.value = 1;
    selectedLayoutBlock.value = "";
    clearElementSelection();
    diffOpen.value = false;
    draft.value = pending.body;
    invalidatePreview();
    importReview.value = null;
    showToast(localize("Plantilla importada. Revise y guarde para aplicar."), "success");
    return;
  }
  if (review.kind === "snippets") {
    const accepted = Array.isArray(review.pendingSnippets) ? review.pendingSnippets : [];
    if (accepted.length) {
      elementSnippets.value = [...elementSnippets.value, ...accepted].slice(0, ELEMENT_SNIPPET_LIMIT);
      persistElementSnippets();
    }
    importReview.value = null;
    if (accepted.length) showToast(`${localize("Fragmentos importados")}: ${accepted.length}`, "success");
    return;
  }
  importReview.value = null;
}

function diffBodies(baseBody, nextBody) {
  return diffTemplateBodies(baseBody, nextBody, {
    templateSettingsOptions: templateSettingsOptions.value,
    labelLayoutOptions: labelLayoutOptions.value,
  });
}

async function diffWithVersion(version) {
  if (!current.value) return;
  try {
    const detail = await printTemplatesApi.get(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      version,
    );
    diffRows.value = diffBodies(detail.body || {}, draft.value || {});
    diffVersion.value = version;
    diffOpen.value = true;
  } catch (err) {
    showToast(err?.message || localize("No se pudo cargar la versión"), "error");
  }
}


/** 预览纸面直拖：同源 iframe 内按 data-block-type 命中区块，拖动改 draft.blocks 顺序，点击定位右侧区块。 */
function paginateA4Preview(doc) {
  return paginateA4PreviewDoc(doc, draft.value?.elements || []);
}

function refreshPreviewOverflow(doc) {
  const { count, overflowBlockTypes } = measurePreviewOverflow(doc, localize("Excede el bloque"));
  previewOverflow.value = count;
  previewOverflowBlockTypes.value = overflowBlockTypes;
}

function a4BoxesComplete(blocks) {
  const map = layoutPositions(false) || {};
  return blocks.every((el) => {
    const type = el.getAttribute("data-block-type") || "";
    if (!A4_LAYOUT_BLOCKS.includes(type)) return true;
    const box = map[type];
    return Boolean(
      box &&
        Number.isFinite(Number(box.x_mm)) &&
        Number.isFinite(Number(box.y_mm)) &&
        Number(box.w_mm) > 0 &&
        Number(box.h_mm) > 0,
    );
  });
}

/** 预览纸面直拖：同源 iframe 内按 data-block-type 命中区块，拖动改 draft.blocks 顺序，点击定位右侧区块。 */
const previewIframeBridge = createPreviewIframeBridge({
  A4_LAYOUT_BLOCKS,
  LABEL_LAYOUT_BLOCKS,
  a4BoxesComplete,
  activateElementLayout,
  setApplyElementNudgeDom: (fn) => { applyElementNudgeDom = fn; },
  applyPreviewZoom,
  autoFitAttempted,
  bindPreviewScroll,
  captureA4LayoutPositions,
  captureLabelLayoutPositions,
  clampPreviewEditPage,
  cleanupPreviewScroll: () => previewScrollCleanup?.(),
  clearElementSelection,
  current,
  currentCalibration,
  draft,
  elementBoundsFor,
  elementLabel,
  elementList,
  ensureCalibrationMetaBlock,
  fitPreviewToWidth,
  focusBlock,
  formatCalibration,
  frozenPreviewHtml,
  invalidatePreview,
  isA4LayoutTarget,
  isCalibrationActive,
  isElementLocked,
  isLabelLayoutTarget,
  isLayoutActive,
  layoutBox,
  layoutOverlap,
  layoutPositions,
  meta,
  onElementKeydown,
  onHistoryKeydown,
  onPanKeyDown,
  onPanKeyUp,
  onShortcutsKeydown,
  paginateA4Preview,
  panMode,
  previewEditPage,
  previewFrame,
  previewHtml,
  previewOverflow,
  previewOverflowBlockTypes,
  previewPageCount,
  refreshPreviewOverflow,
  reorderByType,
  restoreLayoutBlock,
  roundLayoutHalf,
  saveA4LayoutBox,
  saveLabelLayoutBox,
  selectElement,
  selectedElementId,
  selectedElementIds,
  selectedLayoutBlock,
  setCalibrationOffsets,
  setElementSelection,
  snapCalibration,
  spaceHeld,
  stepZoom,
  setSyncLayoutSelection: (fn) => { syncLayoutSelection = fn; },
  syncPanCursor,
  toggleElementSelection,
});

function onPreviewLoad() {
  previewIframeBridge.onPreviewLoad();
}

function reorderByType(fromType, targetType, below) {
  if (!draft.value) return;
  const list = draft.value.blocks;
  const from = list.findIndex((b) => b.type === fromType);
  const target = list.findIndex((b) => b.type === targetType);
  if (from < 0 || target < 0 || from === target) return;
  let to = below ? target + 1 : target;
  if (from < to) to -= 1;
  const [block] = list.splice(from, 1);
  list.splice(Math.max(0, Math.min(list.length, to)), 0, block);
}

const flashBlock = ref("");
let flashTimer = null;
function focusBlock(type) {
  openBlocks.value = { ...openBlocks.value, [type]: true };
  flashBlock.value = type;
  if (flashTimer) clearTimeout(flashTimer);
  flashTimer = setTimeout(() => {
    flashBlock.value = "";
  }, 1200);
  nextTick(() => {
    document
      .querySelector(`[data-testid="print-block-${type}"]`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
  });
}

onBeforeUnmount(() => {
  previewIframeBridge.cleanupPreview();
  if (elementNudgeTimer) clearTimeout(elementNudgeTimer);
  if (flashTimer) clearTimeout(flashTimer);
  if (samplePdfUrl.value) {
    URL.revokeObjectURL(samplePdfUrl.value);
    samplePdfUrl.value = "";
  }
  stopHistoryTimer();
  cancelZoomResizeRaf();
  window.removeEventListener("keydown", onHistoryKeydown);
  window.removeEventListener("keydown", onElementKeydown);
  window.removeEventListener("keydown", onPanKeyDown);
  window.removeEventListener("keydown", onShortcutsKeydown);
  window.removeEventListener("keyup", onPanKeyUp);
  window.removeEventListener("blur", onPanWindowBlur);
  window.removeEventListener("resize", onEditorWindowResize);
});

const samplePdfBusy = ref(false);
const samplePdfUrl = ref("");
const isPdfSample = computed(() => Boolean(draft.value && current.value?.renderer === "pdf"));

async function printPdfSample() {
  if (!draft.value || !current.value || samplePdfBusy.value) return;
  samplePdfBusy.value = true;
  try {
    const combo = current.value;
    const blob = await printTemplatesApi.sample(combo.doc_type, combo.paper, combo.renderer, draft.value);
    if (samplePdfUrl.value) URL.revokeObjectURL(samplePdfUrl.value);
    samplePdfUrl.value = URL.createObjectURL(blob);
    window.open(samplePdfUrl.value, "_blank");
  } catch (err) {
    showToast(err?.message || localize("No se pudo generar la muestra"), "error");
  } finally {
    samplePdfBusy.value = false;
  }
}

async function printSample() {
  // 试打样张：只用预览里的样例数据走真实输出通道，不落账、不占单据号。
  // 热敏纸必须走本地代理的 ESC/POS 实打：浏览器打印交给 RAW 队列后会被
  // Generic / Text Only 一类驱动重排，出现「一字符一行 + CJK 乱码」。
  if (!previewHtml.value) return;
  if (current.value && family.value === "thermal" && draft.value) {
    try {
      await printReceipt({
        ...sampleReceipt,
        lang: "es",
        paper: current.value.paper,
        template: draft.value,
      });
      showToast(localize("Ticket de prueba enviado"), "success");
    } catch (err) {
      showToast(
        err?.message ||
          localize("No se pudo imprimir en la impresora térmica. Revise el agente de impresión."),
        "error",
      );
    }
    return;
  }
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.position = "fixed";
  frame.style.right = "0";
  frame.style.bottom = "0";
  frame.style.width = "0";
  frame.style.height = "0";
  frame.style.border = "0";
  document.body.appendChild(frame);
  const doc = frame.contentWindow.document;
  doc.open();
  doc.write(previewHtml.value);
  doc.close();
  const previousFocus = document.activeElement;
  setTimeout(() => {
    try {
      frame.contentWindow.focus();
      frame.contentWindow.print();
    } finally {
      if (previousFocus && typeof previousFocus.focus === "function" && document.contains(previousFocus)) {
        previousFocus.focus({ preventScroll: true });
      } else if (typeof window.focus === "function") {
        window.focus();
      }
      setTimeout(() => frame.remove(), 1500);
    }
  }, 250);
}

function requestDeleteDraft(version = null) {
  if (!current.value || saving.value || resetting.value || deletingDraft.value) return;
  if (version && deletingDraftVersion.value) return;
  const targets = version
    ? draftVersions.value.filter((ver) => ver.version === version)
    : draftVersions.value;
  if (!targets.length) return;
  deleteDraftTargetVersion.value = version || null;
  deleteDraftDialogVisible.value = true;
}

function cancelDeleteDraft() {
  deleteDraftDialogVisible.value = false;
  deleteDraftTargetVersion.value = null;
}

async function confirmDeleteDraft() {
  const version = deleteDraftTargetVersion.value;
  deleteDraftDialogVisible.value = false;
  deleteDraftTargetVersion.value = null;
  await deleteDraft(version);
}

async function deleteDraft(version = null) {
  if (!current.value || saving.value || resetting.value || deletingDraft.value) return;
  if (version && deletingDraftVersion.value) return;
  const targets = version
    ? draftVersions.value.filter((ver) => ver.version === version)
    : draftVersions.value;
  if (!targets.length) return;
  if (version) deletingDraftVersion.value = version;
  else deletingDraft.value = true;
  try {
    const res = await printTemplatesApi.deleteDraft(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      version,
    );
    const count = Array.isArray(res?.deleted_versions) ? res.deleted_versions.length : targets.length;
    showToast(localize(count > 1 ? "Borradores eliminados" : "Borrador eliminado"), "success");
    await afterWrite();
  } catch (err) {
    showToast(err?.message || localize("No se pudo eliminar el borrador"), "error");
  } finally {
    deletingDraftVersion.value = 0;
    deletingDraft.value = false;
  }
}

async function resetToDefault() {
  if (!current.value || resetting.value) return;
  resetting.value = true;
  try {
    await printTemplatesApi.reset(current.value.doc_type, current.value.paper, current.value.renderer);
    showToast(localize("Plantilla restablecida al valor predeterminado"), "success");
    await afterWrite();
  } catch (err) {
    showToast(err?.message || localize("No se pudo restablecer la plantilla"), "error");
  } finally {
    resetting.value = false;
  }
}

async function activateVersion(version) {
  if (!current.value || activating.value) return;
  activating.value = version;
  try {
    await printTemplatesApi.activate(current.value.doc_type, current.value.paper, current.value.renderer, version);
    showToast(localize("Plantilla publicada"), "success");
    await afterWrite();
  } catch (err) {
    showToast(err?.message || localize("No se pudo publicar la versión"), "error");
  } finally {
    activating.value = 0;
  }
}

async function loadVersion(version) {
  if (!current.value) return;
  try {
    const detail = await printTemplatesApi.get(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      version,
    );
    applyDetail(detail);
    showToast(localize("Versión cargada en el editor"), "success");
  } catch (err) {
    showToast(err?.message || localize("No se pudo cargar la versión"), "error");
  }
}

onMounted(async () => {
  loadElementSnippets();
  window.addEventListener("keydown", onHistoryKeydown);
  window.addEventListener("keydown", onElementKeydown);
  window.addEventListener("keydown", onPanKeyDown);
  window.addEventListener("keydown", onShortcutsKeydown);
  window.addEventListener("keyup", onPanKeyUp);
  window.addEventListener("blur", onPanWindowBlur);
  window.addEventListener("resize", onEditorWindowResize);
  try {
    meta.value = await printTemplatesApi.meta();
  } catch (err) {
    showToast(err?.message || localize("No se pudo cargar la configuración de impresión"), "error");
  }
  await loadList();
  if (!current.value && combos.value.length) selectCombo(combos.value[0]);
});
</script>