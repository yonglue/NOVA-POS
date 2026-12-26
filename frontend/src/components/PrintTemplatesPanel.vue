<!-- 设置 → Formatos de impresión：单据 × 纸张 × 渲染器的版式编辑器（税控发票不在内） -->
<template>
  <div class="space-y-5" data-testid="print-templates-panel">
    <div class="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
      <!-- 左栏：纸张偏好 + 单据列表 -->
      <div class="min-w-0 space-y-5">
        <!-- 页头 + 默认纸张 -->
        <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
          <div class="flex items-start gap-3">
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
              <Printer :size="20" />
            </div>
            <div class="min-w-0">
              <h3 class="text-base font-bold text-primary">{{ $tv("Formatos de impresión") }}</h3>
              <p class="mt-1 max-w-2xl text-xs leading-relaxed text-muted">
                {{ $tv("Elija qué bloques y opciones salen en cada documento, por papel y tipo de impresión. La factura fiscal no se configura aquí.") }}
              </p>
            </div>
          </div>
          <div class="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 border-t border-line pt-4">
            <div class="flex items-center gap-2" data-testid="pdf-paper-picker">
              <span class="text-xs font-semibold text-muted">{{ $tv("Papel PDF") }}</span>
              <div class="inline-flex overflow-hidden rounded-lg border border-line bg-surface-raised p-0.5">
                <button
                  v-for="opt in pdfPaperOptions"
                  :key="opt.value"
                  type="button"
                  class="rounded-md px-3 py-1.5 text-xs font-bold transition-colors"
                  :class="pdfPaper === opt.value ? 'bg-accent text-white shadow-sm' : 'text-muted hover:bg-surface hover:text-primary'"
                  :data-testid="`pdf-paper-${opt.value}`"
                  @click="choosePdfPaper(opt.value)"
                >
                  {{ $tv(opt.label) }}
                </button>
              </div>
            </div>
            <div class="flex items-center gap-2" data-testid="thermal-paper-picker">
              <span class="text-xs font-semibold text-muted">{{ $tv("Papel térmico") }}</span>
              <div class="inline-flex overflow-hidden rounded-lg border border-line bg-surface-raised p-0.5">
                <button
                  v-for="opt in thermalPaperOptions"
                  :key="opt.value"
                  type="button"
                  class="rounded-md px-3 py-1.5 text-xs font-bold transition-colors"
                  :class="thermalPaper === opt.value ? 'bg-accent text-white shadow-sm' : 'text-muted hover:bg-surface hover:text-primary'"
                  :data-testid="`thermal-paper-${opt.value}`"
                  @click="chooseThermalPaper(opt.value)"
                >
                  {{ $tv(opt.label) }}
                </button>
              </div>
            </div>
          </div>
        </section>

        <!-- 单据卡片：点击打开大窗口编辑 -->
        <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-2 pb-4">
            <h4 class="text-sm font-bold text-primary">{{ $tv("Documento") }}</h4>
            <p class="text-xs text-muted">{{ $tv("Haga clic en un documento para editarlo") }}</p>
          </div>
          <div v-if="loadingList" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>
          <div v-else class="grid gap-3 sm:grid-cols-2" data-testid="print-doc-groups">
            <button
              v-for="group in comboGroups"
              :key="group.doc_type"
              type="button"
              class="group flex w-full items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised px-4 py-3.5 text-left transition-all hover:border-accent hover:bg-accent/5 hover:shadow-sm"
              :data-testid="`print-doc-group-${group.doc_type}`"
              @click="selectDoc(group)"
            >
              <span class="min-w-0 flex-1">
                <span class="flex min-w-0 items-center gap-3">
                  <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-line bg-surface text-muted transition-colors group-hover:border-accent/40 group-hover:bg-accent/10 group-hover:text-accent">
                    <component :is="docIcon(group.doc_type)" :size="18" />
                  </span>
                  <span class="block min-w-0 flex-1 truncate text-sm font-semibold text-primary" :title="$tv(group.label)">
                    {{ $tv(group.label) }}
                  </span>
                </span>
                <span class="mt-2 flex flex-wrap items-center gap-1.5 pl-12">
                  <span class="inline-flex items-center rounded-md border border-line bg-surface px-2 py-0.5 text-[10px] font-semibold text-muted">{{ group.summary }}</span>
                  <span v-if="group.customCount" class="rounded-full bg-accent/15 px-1.5 py-0.5 text-[10px] font-bold text-accent">{{ group.customCount }}</span>
                  <span v-if="group.hasDraft" class="h-1.5 w-1.5 rounded-full bg-warning" :title="$tv('Borrador')"></span>
                </span>
              </span>
              <ChevronRight :size="16" class="shrink-0 text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-accent" />
            </button>
          </div>
        </section>
      </div>

      <!-- 右栏：教程提示（卡片尺寸与系统设置其他页签保持一致） -->
      <aside class="min-w-0 space-y-6" data-testid="print-guide">
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
          <h3 class="font-bold text-primary text-base">{{ $tv("Guía rápida") }}</h3>
          <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Elija el documento que desea configurar. Cada documento guarda su propio formato para cada papel y motor de impresión.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("En el editor, active los bloques y ajuste sus opciones a la izquierda; la vista previa se actualiza al instante.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Use «Probar muestra» para revisar el resultado y luego «Guardar y publicar» para aplicar el formato en la caja.") }}</span></li>
          </ol>
        </div>
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
          <h3 class="font-bold text-primary text-base">{{ $tv("Qué tener en cuenta") }}</h3>
          <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
            <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("Guardar borrador solo guarda un cambio temporal: la caja sigue usando la versión publicada.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Al publicar, la caja actualiza el formato al instante; si tiene otra ventana de caja abierta, actualícela para ver el cambio.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Puede comparar, cargar o eliminar versiones desde el historial de versiones del editor.") }}</span></li>
            <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("En A4, use «Diseño libre» para mover y redimensionar bloques; «Ajustar a la página» le muestra el resultado completo.") }}</span></li>
          </ul>
        </div>
        <div class="bg-warning/10 p-4 rounded-xl border border-warning/20">
          <p class="text-xs text-warning leading-relaxed font-medium flex items-start gap-2">
            <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ $tv("Los cambios sin publicar no afectan los tickets ni los documentos de la caja.") }}
          </p>
        </div>
      </aside>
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
              v-if="family === 'label' && draft.paper_size"
              class="space-y-2 rounded-lg border border-line bg-surface-raised p-3"
              data-testid="print-template-paper-size"
            >
              <p class="text-xs font-bold text-primary">{{ $tv("Tamaño de etiqueta (mm)") }}</p>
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
            <!-- 版本历史（可折叠） -->
            <div class="space-y-2 border-t border-line pt-4">
              <button
                type="button"
                class="flex w-full items-center justify-between gap-2 text-left"
                data-testid="print-versions-toggle"
                :aria-expanded="openVersions"
                @click="openVersions = !openVersions"
              >
                <span class="text-xs font-bold uppercase tracking-wide text-muted">
                  {{ $tv("Historial de versiones") }}
                  <template v-if="versions.length">· {{ versions.length }}</template>
                </span>
                <ChevronDown class="h-4 w-4 text-muted transition-transform" :class="openVersions ? '' : '-rotate-90'" />
              </button>
              <p v-if="!versions.length" class="text-xs text-muted">{{ $tv("Sin versiones personalizadas todavía.") }}</p>
              <ul v-else-if="openVersions" class="space-y-1.5">
                <li
                  v-for="ver in versions"
                  :key="ver.version"
                  class="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs"
                >
                  <span class="font-bold text-primary">v{{ ver.version }}</span>
                  <span class="rounded-full px-2 py-0.5 text-[10px] font-bold" :class="statusClass(ver.status)">{{ statusLabel(ver.status) }}</span>
                  <span class="min-w-0 max-w-full flex-1 truncate text-muted">
                    {{ ver.name || "—" }}<template v-if="ver.note"> · {{ ver.note }}</template>
                  </span>
                  <span class="w-full text-[10px] text-muted sm:w-auto">{{ ver.updated_at || ver.created_at }} · {{ ver.updated_by || "—" }}</span>
                  <button
                    type="button"
                    class="rounded px-2 py-1 font-semibold text-accent hover:bg-accent/10"
                    @click="loadVersion(ver.version)"
                  >{{ $tv("Cargar") }}</button>
                  <button
                    type="button"
                    class="rounded px-2 py-1 font-semibold text-accent hover:bg-accent/10"
                    data-testid="print-template-diff-btn"
                    @click="diffWithVersion(ver.version)"
                  >{{ $tv("Comparar") }}</button>
                  <button
                    v-if="ver.status !== 'active'"
                    type="button"
                    class="rounded px-2 py-1 font-semibold text-accent hover:bg-accent/10 disabled:opacity-40"
                    :disabled="activating === ver.version"
                    @click="activateVersion(ver.version)"
                  >{{ $tv("Publicar") }}</button>
                  <button
                    v-if="ver.status === 'draft'"
                    type="button"
                    class="rounded px-2 py-1 font-semibold text-danger hover:bg-danger/10 disabled:opacity-40"
                    :disabled="deletingDraftVersion === ver.version"
                    :data-testid="`print-version-delete-draft-${ver.version}`"
                    @click="requestDeleteDraft(ver.version)"
                  >{{ $tv("Eliminar") }}</button>
                </li>
              </ul>
              <div
                v-if="diffOpen"
                class="space-y-1.5 rounded-lg border border-line bg-surface px-3 py-2 text-xs"
                data-testid="print-template-diff"
              >
                <div class="flex items-center justify-between gap-2">
                  <p class="font-bold text-primary">{{ $tv("Diferencias con la versión") }} v{{ diffVersion }}</p>
                  <button type="button" class="text-[11px] text-muted underline" @click="diffOpen = false">{{ $tv("Cerrar") }}</button>
                </div>
                <p v-if="!diffRows.length" class="text-muted">{{ $tv("Sin diferencias") }}</p>
                <ul v-else class="space-y-1">
                  <li v-for="row in diffRows" :key="row.label" class="flex flex-wrap gap-x-2 text-muted">
                    <span class="font-mono text-primary">{{ row.label }}</span>
                    <span class="line-through">{{ row.from }}</span>
                    <span>→</span>
                    <span class="font-semibold text-primary">{{ row.to }}</span>
                  </li>
                </ul>
              </div>
            </div>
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
                    ? $tv("Arrastre los elementos en la etiqueta; use la esquina para cambiar el tamaño · doble clic = restablecer")
                    : $tv("Arrastre los bloques en cualquier dirección; use la esquina para cambiar ancho y alto · doble clic = restablecer") }}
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
            <div
              v-if="isCalibrationActive"
              class="absolute inset-x-0 bottom-14 z-40 mx-auto flex w-fit max-w-[calc(100%-1rem)] flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-accent/40 bg-surface/95 px-3 py-2 shadow-2xl backdrop-blur"
              data-testid="print-calibration-bar"
            >
              <div class="min-w-0 flex-1">
                <p class="text-xs font-bold text-primary">{{ $tv("Calibrar posición de impresión") }}</p>
                <p class="text-[11px] text-muted">{{ $tv("Arrastre la vista previa o use la cruceta (0.5 mm) · doble clic = centrar") }}</p>
              </div>
              <div class="flex items-center gap-2">
                <span class="font-mono text-xs font-bold text-primary" data-testid="print-calibration-value">X {{ formatCalibration(calibrationX) }} · Y {{ formatCalibration(calibrationY) }} mm</span>
                <div class="grid grid-cols-3 gap-0.5" data-testid="print-calibration-pad">
                  <span></span>
                  <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover arriba')" :title="$tv('Mover arriba')" data-testid="print-calibration-up" @click="nudgeCalibration(0, -0.5)"><ArrowUp class="h-3.5 w-3.5" /></button>
                  <span></span>
                  <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover izquierda')" :title="$tv('Mover izquierda')" data-testid="print-calibration-left" @click="nudgeCalibration(-0.5, 0)"><ArrowLeft class="h-3.5 w-3.5" /></button>
                  <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Restablecer a 0,0')" :title="$tv('Restablecer a 0,0')" data-testid="print-calibration-reset" @click="resetCalibration"><RotateCcw class="h-3.5 w-3.5" /></button>
                  <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover derecha')" :title="$tv('Mover derecha')" data-testid="print-calibration-right" @click="nudgeCalibration(0.5, 0)"><ArrowRight class="h-3.5 w-3.5" /></button>
                  <span></span>
                  <button type="button" class="inline-flex h-6 w-6 items-center justify-center rounded border border-line bg-surface text-muted hover:border-accent hover:text-primary" :aria-label="$tv('Mover abajo')" :title="$tv('Mover abajo')" data-testid="print-calibration-down" @click="nudgeCalibration(0, 0.5)"><ArrowDown class="h-3.5 w-3.5" /></button>
                  <span></span>
                </div>
              </div>
            </div>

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
                  <button
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] font-bold text-muted hover:border-accent hover:text-primary"
                    data-testid="print-layout-reset-all"
                    @click="clearLayoutPositions"
                  ><RotateCcw class="h-3 w-3" /> {{ $tv("Restablecer diseño") }}</button>
                </div>
                <div
                  v-if="layoutOverlap > 0"
                  class="flex items-center gap-1.5 rounded-lg border border-danger/30 bg-danger/10 px-2.5 py-1.5 text-[11px] font-bold text-danger"
                  data-testid="print-layout-overlap"
                >{{ $tv("Bloques superpuestos") }}: {{ layoutOverlap }}</div>

                <template v-if="!isLabelLayoutTarget">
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
                        @click="selectedLayoutBlock = block.type"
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
                            @change="setLayoutGeometry('x_mm', $event.target.value)"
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
                            @change="setLayoutGeometry('y_mm', $event.target.value)"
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
                            @change="setLayoutGeometry('w_mm', $event.target.value)"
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
                            @change="setLayoutGeometry('h_mm', $event.target.value)"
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
                          @click="resetLayoutStyle"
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
                          @change="setLayoutStyle('font_scale', $event.target.value)"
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
                          @change="setLayoutStyle('padding_mm', $event.target.value)"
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
                            @click="setLayoutStyle('align', opt.value)"
                          >{{ $tv(opt.label) }}</button>
                        </div>
                      </div>

                      <div class="col-span-2 rounded-lg border border-line bg-surface p-2.5">
                        <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                          <input
                            type="checkbox"
                            :checked="selectedLayoutStyle.border"
                            data-testid="print-style-border"
                            @change="setLayoutStyle('border', $event.target.checked)"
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
                            @change="setLayoutStyle('border_width_mm', $event.target.value)"
                          />
                          <span class="text-[10px] font-normal text-muted">{{ $tv("Grosor (mm)") }}</span>
                          <input
                            type="color"
                            class="h-8 w-9 cursor-pointer rounded border border-line bg-surface disabled:opacity-40"
                            :value="selectedLayoutStyle.border_color"
                            :disabled="!selectedLayoutStyle.border"
                            data-testid="print-style-border-color"
                            @change="setLayoutStyle('border_color', $event.target.value)"
                          />
                        </div>
                      </div>

                      <div class="col-span-2 rounded-lg border border-line bg-surface p-2.5">
                        <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                          <input
                            type="checkbox"
                            :checked="Boolean(selectedLayoutStyle.background_color)"
                            data-testid="print-style-bg-toggle"
                            @change="setLayoutStyle('background_color', $event.target.checked ? '#f8fafc' : '')"
                          />
                          <span>{{ $tv("Color de fondo") }}</span>
                        </label>
                        <input
                          type="color"
                          class="mt-2 h-8 w-full cursor-pointer rounded border border-line bg-surface disabled:opacity-40"
                          :value="selectedLayoutStyle.background_color || '#ffffff'"
                          :disabled="!selectedLayoutStyle.background_color"
                          data-testid="print-style-bg-color"
                          @change="setLayoutStyle('background_color', $event.target.value)"
                        />
                      </div>
                    </div>

                    </div>
                  </div>
                </template>
                <p v-else class="rounded-lg border border-dashed border-line bg-surface-raised px-3 py-2.5 text-[11px] leading-relaxed text-muted">
                  {{ $tv("Arrastre los elementos en la etiqueta; use la esquina para cambiar el tamaño · doble clic = restablecer") }}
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
                    @click="toggleLayout"
                  ><GripVertical class="h-3.5 w-3.5" /> {{ $tv("Editar diseño libre") }}</button>
                </div>
                <p v-else class="text-[11px] leading-relaxed text-muted">{{ $tv("Este formato se ajusta desde los bloques y opciones del panel izquierdo.") }}</p>
              </template>
            </div>
          </aside>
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
      </div>
    </BaseModal>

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
import { AlertTriangle, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, BookOpenText, CalendarClock, Check, ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown, ClipboardList, Clock, FileBarChart, FileText, GripVertical, Hand, Maximize2, Minimize2, MoreHorizontal, Move, Printer, ReceiptText, Redo2, RotateCcw, ShoppingCart, Tag, Undo2, Wallet } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import { printTemplatesApi } from "../api/printTemplates";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { refreshPrintTemplate } from "../composables/usePrintTemplate";
import { renderThermalHtml } from "../utils/print/receipt";
import { paginateItemRows, renderPdfPreviewHtml } from "../utils/print/pdfPreview";
import {
  buildPreviewSwitcher,
  previewPaperShort,
  printComboKey,
  rendererKindLabel,
} from "../utils/print/previewSwitcher";
import { applyPresetToDraft, presetMatchesDraft } from "../utils/print/templatePresets";
import { allocateColumnWidths, dragColumnWidths } from "../utils/print/columnResize";
import { createEditHistory } from "../utils/print/editHistory";
import { getThermalPaper, setThermalPaper } from "../utils/print/thermalPaper";
import { getPdfPaper, setPdfPaper } from "../utils/print/pdfPaper";
import { LABEL_PRESETS, buildLabelPrintDocument } from "../mobile/labelPrint";

const { showToast } = useNotifications();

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
const deleteDraftDialogVisible = ref(false);
const deleteDraftTargetVersion = ref(null);
const discardDialogVisible = ref(false);
const discardTargetCombo = ref(null);
const activating = ref(0);
const importInput = ref(null);
const diffOpen = ref(false);
const diffVersion = ref(0);
const diffRows = ref([]);
const history = createEditHistory(60);
const canUndo = ref(false);
const canRedo = ref(false);
let historyTimer = null;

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
  document_title: "Recibo de venta",
  copy_label: "COPIA CLIENTE",
  exchange_rate: 36.5,
  items: [
    { name: "Producto de ejemplo A", code: "SKU-1001", quantity: 2, unit_label: "Unidad", price: 10 },
    { name: "Producto de ejemplo B", code: "SKU-1002", quantity: 1, unit_label: "Paquete", price: 25 },
  ],
  gross_amount_usd: 50,
  discount_amount_usd: 5,
  client_discount_percent: 10,
  base_usd: 40.68,
  tax_usd: 4.32,
  igtf_amount_usd: 1.5,
  total_usd: 45,
  total_bs: 1642.5,
  payment: { cardPos: 1000, cashBs: 642.5 },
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
  frozenPreviewHtml.value = null;
  calibrationMode.value = false;
  layoutMode.value = false;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  const next = applyPresetToDraft(draft.value, preset.body, family.value);
  draft.value = next;
  history.record(JSON.stringify(next));
  syncHistoryFlags();
  openBlocks.value = {};
  showToast(`${localize("Diseño aplicado")}: ${localize(preset.label)}`, "success");
}

const ZOOM_KEY = "novapos_print_preview_zoom";
const ZOOM_PRESETS = [50, 75, 100, 125, 150, 200];
const ZOOM_MIN = 50;
const ZOOM_MAX = 250;
const ZOOM_STEP = 10;
function readPreviewZoom() {
  try {
    const n = Number(localStorage.getItem(ZOOM_KEY));
    return Number.isFinite(n) && n >= ZOOM_MIN && n <= ZOOM_MAX ? Math.round(n / 5) * 5 : 100;
  } catch {
    return 100;
  }
}
const previewZoom = ref(readPreviewZoom());
const fitMode = ref(null); // 'width' | 'page' | null；手动缩放后不随窗口/面板变化自动改动
const zoomMenuOpen = ref(false);
const comboMenuOpen = ref(false);
let zoomResizeRaf = null;

function applyPreviewZoom() {
  const doc = previewFrame.value?.contentDocument;
  if (doc?.documentElement) doc.documentElement.style.zoom = String(previewZoom.value / 100);
}

function setPreviewZoom(value, persist = true) {
  previewZoom.value = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, Math.round(value)));
  if (persist) {
    try {
      localStorage.setItem(ZOOM_KEY, String(previewZoom.value));
    } catch {
      /* 隐私模式等忽略 */
    }
  }
  applyPreviewZoom();
}
const stepZoom = (delta) => {
  fitMode.value = null;
  zoomMenuOpen.value = false;
  setPreviewZoom(previewZoom.value + delta);
};
const resetZoom = () => {
  fitMode.value = null;
  zoomMenuOpen.value = false;
  setPreviewZoom(100);
};
function pickZoomPreset(preset) {
  fitMode.value = null;
  setPreviewZoom(preset);
  zoomMenuOpen.value = false;
}

function resetPreviewScroll(doc = previewFrame.value?.contentDocument) {
  const scroller = doc?.scrollingElement || doc?.documentElement;
  if (!scroller) return;
  scroller.scrollLeft = 0;
  scroller.scrollTop = 0;
}

function fitPreviewToWidth(persist = true, resetScroll = false) {
  const frame = previewFrame.value;
  const doc = frame?.contentDocument;
  if (!frame || !doc || current.value?.renderer !== "pdf") return;
  const sheet = doc.querySelector(".sheet");
  if (!sheet) return;
  const baseWidth = Math.max(200, Number(sheet.offsetWidth) || 794);
  const available = Math.max(200, (Number(frame.clientWidth) || 800) - 28);
  const target = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, Math.round((available / baseWidth) * 100 / 5) * 5));
  fitMode.value = "width";
  setPreviewZoom(target, persist);
  if (resetScroll) resetPreviewScroll(doc);
}

function fitPreviewToPage(persist = true, resetScroll = false) {
  const frame = previewFrame.value;
  const doc = frame?.contentDocument;
  if (!frame || !doc || current.value?.renderer !== "pdf") return;
  const sheet = doc.querySelector(".sheet");
  if (!sheet) return;
  const baseWidth = Math.max(200, Number(sheet.offsetWidth) || 794);
  const baseHeight = Math.max(200, Number(sheet.offsetHeight) || 1123);
  const availableW = Math.max(200, (Number(frame.clientWidth) || 800) - 28);
  const availableH = Math.max(200, (Number(frame.clientHeight) || 800) - 28);
  const target = Math.max(
    ZOOM_MIN,
    Math.min(ZOOM_MAX, Math.floor(Math.min(availableW / baseWidth, availableH / baseHeight) * 100 / 5) * 5),
  );
  fitMode.value = "page";
  setPreviewZoom(target, persist);
  if (resetScroll) resetPreviewScroll(doc);
}
function pickFitWidth() {
  zoomMenuOpen.value = false;
  fitPreviewToWidth(true, true);
}
function pickFitPage() {
  zoomMenuOpen.value = false;
  fitPreviewToPage(true, true);
}
function refitIfFollowing(persist = false) {
  if (fitMode.value === "width") fitPreviewToWidth(persist);
  else if (fitMode.value === "page") fitPreviewToPage(persist);
}
function onEditorWindowResize() {
  if (!editorOpen.value || !fitMode.value) return;
  if (zoomResizeRaf) cancelAnimationFrame(zoomResizeRaf);
  zoomResizeRaf = requestAnimationFrame(() => {
    zoomResizeRaf = null;
    refitIfFollowing(false);
  });
}

const autoFitAttempted = ref(false);
const focusCanvas = ref(false);
const panMode = ref(false);
const spaceHeld = ref(false);

function syncPanCursor() {
  const doc = previewFrame.value?.contentDocument;
  if (!doc?.body) return;
  doc.body.classList.toggle("is-pan-ready", panMode.value || spaceHeld.value);
  if (!panMode.value && !spaceHeld.value) doc.body.classList.remove("is-panning");
}

function togglePanMode() {
  panMode.value = !panMode.value;
  syncPanCursor();
}

function isSpaceKey(e) {
  return e?.code === "Space" || e?.key === " " || e?.key === "Spacebar";
}

function onPanKeyDown(e) {
  if (!editorOpen.value || isEditableTarget(e.target) || !isSpaceKey(e)) return;
  e.preventDefault();
  if (!spaceHeld.value) {
    spaceHeld.value = true;
    syncPanCursor();
  }
}

function onPanKeyUp(e) {
  if (!isSpaceKey(e)) return;
  if (spaceHeld.value) e.preventDefault();
  if (spaceHeld.value) {
    spaceHeld.value = false;
    syncPanCursor();
  }
}

function onPanWindowBlur() {
  if (!spaceHeld.value) return;
  spaceHeld.value = false;
  syncPanCursor();
}

watch([panMode, spaceHeld], () => syncPanCursor());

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
  frozenPreviewHtml.value = null;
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
  editorOpen.value = false;
}

function onEditorVisible(visible) {
  if (!visible) {
    frozenPreviewHtml.value = null;
    revertUnchangedLayoutOnExit();
    layoutMode.value = false;
    layoutBaseline.value = {};
    clearLayoutEntryState();
    focusCanvas.value = false;
    panMode.value = false;
    spaceHeld.value = false;
    comboMenuOpen.value = false;
    zoomMenuOpen.value = false;
  }
  editorOpen.value = visible;
}

function onDragStart(index, event) {
  dragIndex.value = index;
  try {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(index));
  } catch {
    /* 某些环境不支持 dataTransfer，忽略 */
  }
}

function onDragOver(index) {
  if (dragIndex.value >= 0) dragOverIndex.value = index;
}

function resetDrag() {
  dragIndex.value = -1;
  dragOverIndex.value = -1;
}

function onDrop(index) {
  const from = dragIndex.value;
  resetDrag();
  if (!draft.value || from < 0 || from === index) return;
  const list = draft.value.blocks;
  if (from >= list.length || index >= list.length) return;
  const [moved] = list.splice(from, 1);
  list.splice(index, 0, moved);
}

function toggleBlock(type) {
  openBlocks.value = { ...openBlocks.value, [type]: !openBlocks.value[type] };
}

/** 只要有任一区块展开着，就显示「全部收起」；全部收起时点一下则全部展开。 */
const anyBlockOpen = computed(() => {
  if (!draft.value) return false;
  return draft.value.blocks.some(
    (b) => b.enabled && openBlocks.value[b.type] === true && blockOptions(b.type).length > 0,
  );
});

function toggleAllBlocks() {
  if (!draft.value) return;
  const open = !anyBlockOpen.value;
  const next = {};
  for (const block of draft.value.blocks) next[block.type] = open;
  openBlocks.value = next;
}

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

const blockLabel = (type) => blockDefs.value[type]?.label || type;
const blockOptions = (type) =>
  Object.entries(blockDefs.value[type]?.options || {}).map(([key, spec]) => ({ key, ...spec }));
const genericBlockOptions = (type) => {
  const legacyKeys = new Set(
    tableColumnDefs.value.flatMap((def) => [def.show_key, def.label_key].filter(Boolean)),
  );
  return blockOptions(type).filter((opt) => opt.type !== "columns" && !legacyKeys.has(opt.key));
};

const columnDefFor = (key) =>
  tableColumnDefs.value.find((def) => def.key === key) || { key, label: key };
const blockColumnEntries = (block) =>
  Array.isArray(block?.options?.columns) ? block.options.columns : [];
const columnVisible = (block, col) => {
  if (col.visible === false) return false;
  const showKey = columnDefFor(col.key).show_key;
  if (showKey && block.options?.[showKey] === false) return false;
  return true;
};
function setColumnVisible(block, col, checked) {
  col.visible = Boolean(checked);
  const showKey = columnDefFor(col.key).show_key;
  if (showKey) block.options[showKey] = Boolean(checked);
}
function setColumnLabel(block, col, value) {
  col.label = String(value || "").slice(0, 30);
  const labelKey = columnDefFor(col.key).label_key;
  if (labelKey) block.options[labelKey] = col.label;
}
function defaultColumnsFor(docType) {
  const defs = meta.value?.table_columns?.[docType] || [];
  return defs.map((def) => ({ key: def.key, visible: true, width: 0, align: "auto", label: "" }));
}
function ensureBodyColumns(body, docType) {
  const defs = meta.value?.table_columns?.[docType] || [];
  if (!body || !defs.length) return;
  const items = (body.blocks || []).find((block) => block && block.type === "items");
  if (!items) return;
  const opts = items.options || (items.options = {});
  const raw = Array.isArray(opts.columns) ? opts.columns : [];
  const byKey = new Map();
  for (const entry of raw) {
    if (entry && typeof entry === "object" && defs.some((def) => def.key === entry.key)) {
      byKey.set(entry.key, { ...entry });
    }
  }
  const next = [];
  for (const def of defs) {
    const legacyVisible = def.show_key && opts[def.show_key] === false ? false : true;
    const legacyLabel = def.label_key ? String(opts[def.label_key] || "").trim() : "";
    const existing = byKey.get(def.key);
    if (existing) {
      next.push({
        key: def.key,
        visible: existing.visible !== false && legacyVisible,
        width: Math.max(0, Math.min(60, Number(existing.width) || 0)),
        align: ["auto", "left", "center", "right"].includes(existing.align) ? existing.align : "auto",
        label: String(existing.label || legacyLabel || "").trim().slice(0, 30),
      });
    } else {
      next.push({
        key: def.key,
        visible: legacyVisible,
        width: 0,
        align: "auto",
        label: legacyLabel,
      });
    }
  }
  opts.columns = next;
}
function onColumnDragStart(key, event) {
  columnDragKey.value = key;
  columnDropKey.value = "";
  if (event?.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", key);
  }
}
function onColumnDragOver(key, event) {
  event?.preventDefault?.();
  columnDropKey.value = key;
}
function onColumnDrop(block, targetKey) {
  const list = block?.options?.columns;
  if (!Array.isArray(list) || !columnDragKey.value) return;
  const from = list.findIndex((entry) => entry.key === columnDragKey.value);
  const to = list.findIndex((entry) => entry.key === targetKey);
  if (from < 0 || to < 0 || from === to) {
    resetColumnDrag();
    return;
  }
  const [moved] = list.splice(from, 1);
  list.splice(to, 0, moved);
  resetColumnDrag();
}
function resetColumnDrag() {
  columnDragKey.value = "";
  columnDropKey.value = "";
}

function resetBlock(block) {
  const specs = blockDefs.value[block.type]?.options || {};
  const next = {};
  for (const [key, spec] of Object.entries(specs)) {
    next[key] = JSON.parse(JSON.stringify(spec.default));
  }
  if (block.type === "items" && tableColumnDefs.value.length) {
    next.columns = defaultColumnsFor(current.value?.doc_type);
  }
  block.options = next;
}

function moveBlock(index, delta) {
  if (!draft.value) return;
  const to = index + delta;
  const list = draft.value.blocks;
  if (to < 0 || to >= list.length) return;
  [list[index], list[to]] = [list[to], list[index]];
}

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

const frozenPreviewHtml = ref(null);
const calibrationMode = ref(false);
const CALIBRATION_LIMIT = 10;
const CALIBRATION_STEP = 0.5;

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

function calibrationMetaBlock() {
  if (!draft.value || !Array.isArray(draft.value.blocks)) return null;
  return draft.value.blocks.find((block) => block && block.type === "meta") || null;
}

function ensureCalibrationMetaBlock() {
  if (!draft.value) return null;
  if (!Array.isArray(draft.value.blocks)) draft.value.blocks = [];
  let block = calibrationMetaBlock();
  if (!block) {
    block = { type: "meta", enabled: true, options: { offset_x_mm: 0, offset_y_mm: 0 } };
    draft.value.blocks.push(block);
  }
  if (!block.options || typeof block.options !== "object") block.options = {};
  return block;
}

function clampCalibration(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return 0;
  return Math.round(Math.max(-CALIBRATION_LIMIT, Math.min(CALIBRATION_LIMIT, number)) * 100) / 100;
}

function snapCalibration(value) {
  return clampCalibration(Math.round(value / CALIBRATION_STEP) * CALIBRATION_STEP);
}

function currentCalibration(key) {
  const block = calibrationMetaBlock();
  return clampCalibration(block?.options?.[key]);
}

function setCalibrationOffsets(x, y) {
  const block = ensureCalibrationMetaBlock();
  if (!block) return;
  block.options.offset_x_mm = clampCalibration(x);
  block.options.offset_y_mm = clampCalibration(y);
}

const calibrationX = computed(() => currentCalibration("offset_x_mm"));
const calibrationY = computed(() => currentCalibration("offset_y_mm"));

function nudgeCalibration(dx, dy) {
  setCalibrationOffsets(calibrationX.value + dx, calibrationY.value + dy);
}

function resetCalibration() {
  setCalibrationOffsets(0, 0);
}

function formatCalibration(value) {
  const number = Number(value) || 0;
  if (Math.abs(number) < 0.001) return "0.0";
  return `${number > 0 ? "+" : ""}${number.toFixed(1)}`;
}

function toggleCalibration() {
  calibrationMode.value = !calibrationMode.value;
}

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

function layoutPositions(create = false) {
  if (!draft.value) return null;
  if (!draft.value.positions || typeof draft.value.positions !== "object") {
    if (!create) return null;
    draft.value.positions = {};
  }
  return draft.value.positions;
}

function layoutBox(type) {
  const map = layoutPositions(false);
  const box = map ? map[type] : null;
  return box && typeof box === "object" ? box : null;
}

function saveLabelLayoutBox(type, box) {
  const map = layoutPositions(true);
  if (!map) return;
  map[type] = {
    x_mm: Math.round(box.x * 10) / 10,
    y_mm: Math.round(box.y * 10) / 10,
    w_mm: Math.round(box.w * 10) / 10,
    h_mm: Math.round(box.h * 10) / 10,
  };
}

function saveA4LayoutBox(type, box) {
  const map = layoutPositions(true);
  if (!map) return;
  const prev = map[type] && typeof map[type] === "object" ? map[type] : {};
  map[type] = {
    ...prev,
    x_mm: Math.round(Math.max(0, Number(box.x) || 0) * 10) / 10,
    y_mm: Math.round(Math.max(0, Number(box.y) || 0) * 10) / 10,
    w_mm: Math.round(Math.max(5, Number(box.w) || 5) * 10) / 10,
    h_mm: Math.round(Math.max(3, Number(box.h) || 3) * 10) / 10,
  };
}

const visibleLayoutBlocks = computed(() => {
  if (!draft.value) return [];
  return (draft.value.blocks || []).filter(
    (block) => block && block.enabled !== false && A4_LAYOUT_BLOCKS.includes(block.type),
  );
});

const selectedLayoutStyleBlock = computed(() => {
  if (!isLayoutActive.value || isLabelLayoutTarget.value || !selectedLayoutBlock.value) return "";
  return visibleLayoutBlocks.value.some((block) => block.type === selectedLayoutBlock.value)
    ? selectedLayoutBlock.value
    : "";
});

const selectedLayoutStyle = computed(() => layoutStyleFor(selectedLayoutStyleBlock.value || ""));

/** 与 pdfPreview 的页面边距/内容区算法保持一致（订单类 PDF 自由排版逻辑内容区）。 */
const a4ContentSize = computed(() => {
  const headerBlock = (draft.value?.blocks || []).find((block) => block && block.type === "header");
  const rawMargin = Number(headerBlock?.options?.page_margin_mm) || 0;
  const margin = rawMargin >= 5 && rawMargin <= 20 ? rawMargin : 16;
  return {
    w: Math.max(20, 210 - 2 * margin),
    h: Math.max(20, 297 - margin - 34),
  };
});
const selectedLayoutBox = computed(() => {
  const type = selectedLayoutStyleBlock.value;
  if (!type) return null;
  const raw = layoutBox(type) || {};
  const minW = 12;
  const minH = type === "items" ? 15 : 5;
  const maxW = a4ContentSize.value.w;
  const maxH = a4ContentSize.value.h;
  const round = (n) => Math.round(n * 10) / 10;
  return {
    x_mm: round(Math.max(0, Math.min(maxW, Number(raw.x_mm) || 0))),
    y_mm: round(Math.max(0, Math.min(maxH, Number(raw.y_mm) || 0))),
    w_mm: round(Math.max(minW, Math.min(maxW, Number(raw.w_mm) || maxW))),
    h_mm: round(Math.max(minH, Math.min(maxH, Number(raw.h_mm) || minH))),
  };
});

function setLayoutGeometry(key, value) {
  const type = selectedLayoutStyleBlock.value;
  if (!type) return;
  const raw = Number(value);
  if (!Number.isFinite(raw)) return;
  const box = { ...(selectedLayoutBox.value || {}) };
  const maxW = a4ContentSize.value.w;
  const maxH = a4ContentSize.value.h;
  const minW = 12;
  const minH = type === "items" ? 15 : 5;
  if (key === "x_mm") {
    // 输入 X 时按右边界留白收窄宽度，避免整宽区块被卡在 0 无法右移。
    box.x_mm = Math.max(0, Math.min(maxW - minW, raw));
    box.w_mm = Math.min(box.w_mm, maxW - box.x_mm);
  } else if (key === "y_mm") {
    box.y_mm = Math.max(0, Math.min(maxH - minH, raw));
    box.h_mm = Math.min(box.h_mm, maxH - box.y_mm);
  } else if (key === "w_mm") {
    box.w_mm = Math.max(minW, Math.min(maxW - box.x_mm, raw));
  } else if (key === "h_mm") {
    box.h_mm = Math.max(minH, Math.min(maxH - box.y_mm, raw));
  } else {
    return;
  }
  saveA4LayoutBox(type, {
    x: box.x_mm,
    y: box.y_mm,
    w: box.w_mm,
    h: box.h_mm,
  });
  frozenPreviewHtml.value = null;
}

function layoutStyleFor(type) {
  const raw = layoutBox(type) || {};
  const style = { ...LAYOUT_STYLE_DEFAULTS };
  if (Number(raw.font_scale) >= 70 && Number(raw.font_scale) <= 150) {
    style.font_scale = Math.round(Number(raw.font_scale));
  }
  if (["auto", "left", "center", "right"].includes(raw.align)) style.align = raw.align;
  if (Number.isFinite(Number(raw.padding_mm))) {
    style.padding_mm = Math.max(0, Math.min(10, Number(raw.padding_mm)));
  }
  style.border = raw.border === true;
  if (Number.isFinite(Number(raw.border_width_mm))) {
    style.border_width_mm = Math.max(0.1, Math.min(2, Number(raw.border_width_mm)));
  }
  if (typeof raw.border_color === "string" && /^#[0-9a-fA-F]{6}$/.test(raw.border_color)) {
    style.border_color = raw.border_color.toLowerCase();
  }
  if (typeof raw.background_color === "string" && /^#[0-9a-fA-F]{6}$/.test(raw.background_color)) {
    style.background_color = raw.background_color.toLowerCase();
  }
  return style;
}

function setLayoutStyle(key, value) {
  const type = selectedLayoutBlock.value;
  const box = type ? layoutBox(type) : null;
  if (!box) return;
  if (key === "font_scale") {
    box.font_scale = Math.max(70, Math.min(150, Math.round(Number(value) || 100)));
  } else if (key === "align") {
    box.align = ["auto", "left", "center", "right"].includes(value) ? value : "auto";
  } else if (key === "padding_mm") {
    const raw = Number(value);
    box.padding_mm = Number.isFinite(raw) ? Math.round(Math.max(0, Math.min(10, raw)) * 10) / 10 : 0;
  } else if (key === "border") {
    box.border = Boolean(value);
  } else if (key === "border_width_mm") {
    const raw = Number(value);
    box.border_width_mm = Number.isFinite(raw)
      ? Math.round(Math.max(0.1, Math.min(2, raw)) * 10) / 10
      : 0.3;
  } else if (key === "border_color") {
    if (/^#[0-9a-fA-F]{6}$/.test(String(value || ""))) box.border_color = String(value).toLowerCase();
  } else if (key === "background_color") {
    if (value === "") {
      delete box.background_color;
    } else if (/^#[0-9a-fA-F]{6}$/.test(String(value))) {
      box.background_color = String(value).toLowerCase();
    }
  }
  frozenPreviewHtml.value = null;
}

function resetLayoutStyle() {
  const type = selectedLayoutBlock.value;
  const box = type ? layoutBox(type) : null;
  if (!box) return;
  for (const key of LAYOUT_STYLE_KEYS) delete box[key];
  frozenPreviewHtml.value = null;
}

function removeLayoutBox(type) {
  const map = layoutPositions(false);
  if (!map) return;
  delete map[type];
  if (!Object.keys(map).length) delete draft.value.positions;
}

function clearLayoutEntryState() {
  layoutEntryDraft.value = "";
  layoutEntryPositions.value = null;
  layoutCapturedPositions.value = "";
  layoutAutoCaptured.value = false;
}

function markLayoutAutoCapture() {
  if (!layoutMode.value || !draft.value) return;
  layoutAutoCaptured.value = true;
  layoutCapturedPositions.value = JSON.stringify(draft.value.positions ?? null);
}

function revertUnchangedLayoutOnExit() {
  if (!layoutMode.value || !draft.value || !layoutAutoCaptured.value) {
    clearLayoutEntryState();
    return;
  }
  const currentPositions = draft.value.positions ?? null;
  if (JSON.stringify(currentPositions) !== layoutCapturedPositions.value) {
    clearLayoutEntryState();
    return;
  }
  const entryPositions = layoutEntryPositions.value;
  const entryDraft = layoutEntryDraft.value;
  const probe = JSON.parse(JSON.stringify(draft.value));
  if (entryPositions == null) delete probe.positions;
  else probe.positions = JSON.parse(JSON.stringify(entryPositions));
  if (entryDraft && JSON.stringify(probe) === entryDraft) {
    // 仅发生了进入自由排版时的自动坐标采集，还原到进入前状态。
    stopHistoryTimer();
    frozenPreviewHtml.value = null;
    draft.value = JSON.parse(entryDraft);
    layoutBaseline.value = entryPositions ? JSON.parse(JSON.stringify(entryPositions)) : {};
    if (savedSnapshot.value === entryDraft) resetHistory(draft.value);
  } else if (entryPositions == null) {
    delete draft.value.positions;
    layoutBaseline.value = {};
  } else {
    draft.value.positions = JSON.parse(JSON.stringify(entryPositions));
    layoutBaseline.value = JSON.parse(JSON.stringify(entryPositions));
  }
  clearLayoutEntryState();
}

function clearLayoutPositions() {
  if (draft.value && draft.value.positions) delete draft.value.positions;
  layoutBaseline.value = {};
  layoutOverlap.value = 0;
  selectedLayoutBlock.value = "";
  layoutMode.value = false;
  clearLayoutEntryState();
}

function restoreLayoutBlock(type) {
  if (isLabelLayoutTarget.value) {
    const base = layoutBaseline.value?.[type];
    if (base) {
      saveLabelLayoutBox(type, {
        x: Number(base.x_mm) || 0,
        y: Number(base.y_mm) || 0,
        w: Number(base.w_mm) || 5,
        h: Number(base.h_mm) || 3,
      });
      frozenPreviewHtml.value = null;
    }
    return;
  }
  const base = layoutBaseline.value?.[type];
  if (base && Number.isFinite(Number(base.y_mm)) && Number(base.h_mm) > 0) {
    saveA4LayoutBox(type, {
      x: Number(base.x_mm) || 0,
      y: Number(base.y_mm) || 0,
      w: Number(base.w_mm) || 160,
      h: Number(base.h_mm) || 20,
    });
    frozenPreviewHtml.value = null;
    return;
  }
  removeLayoutBox(type);
  frozenPreviewHtml.value = null;
}

function toggleLayout() {
  if (!layoutMode.value) {
    layoutBaseline.value = JSON.parse(JSON.stringify(draft.value?.positions || {}));
    layoutEntryDraft.value = JSON.stringify(draft.value ?? null);
    layoutEntryPositions.value = draft.value?.positions
      ? JSON.parse(JSON.stringify(draft.value.positions))
      : null;
    layoutCapturedPositions.value = "";
    layoutAutoCaptured.value = false;
  } else {
    revertUnchangedLayoutOnExit();
    selectedLayoutBlock.value = "";
  }
  layoutMode.value = !layoutMode.value;
}

function roundLayoutHalf(value) {
  return Math.round(value * 2) / 2;
}

function captureA4LayoutPositions(doc, blocks, fillMissingOnly = false) {
  if (!draft.value) return false;
  const canvas = doc.querySelector(".pdf-canvas");
  if (!canvas) return false;
  const rect = canvas.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return false;
  const contentW = Math.max(40, Number(canvas.getAttribute("data-content-w-mm")) || 178);
  const contentH = Math.max(40, Number(canvas.getAttribute("data-content-h-mm")) || 247);
  const pxPerMm = rect.width / contentW;
  const map = layoutPositions(true);
  if (!map) return false;
  let changed = false;
  for (const el of blocks) {
    const type = el.getAttribute("data-block-type") || "";
    if (!A4_LAYOUT_BLOCKS.includes(type)) continue;
    const existing = map[type];
    if (
      fillMissingOnly &&
      existing &&
      Number.isFinite(Number(existing.x_mm)) &&
      Number.isFinite(Number(existing.y_mm)) &&
      Number(existing.w_mm) > 0 &&
      Number(existing.h_mm) > 0
    ) continue;
    const br = el.getBoundingClientRect();
    if (br.width <= 0 || br.height <= 0) continue;
    let x = roundLayoutHalf((br.left - rect.left) / pxPerMm);
    let y = roundLayoutHalf((br.top - rect.top) / pxPerMm);
    x = Math.max(0, Math.min(Math.max(0, contentW - 5), x));
    y = Math.max(0, Math.min(Math.max(0, contentH - 3), y));
    const w = Math.max(5, Math.min(roundLayoutHalf(br.width / pxPerMm), contentW - x));
    const h = Math.max(3, Math.min(roundLayoutHalf(br.height / pxPerMm), contentH - y));
    const prev = map[type] && typeof map[type] === "object" ? map[type] : {};
    map[type] = { ...prev, x_mm: x, y_mm: y, w_mm: w, h_mm: h };
    changed = true;
  }
  if (!changed) return false;
  if (!Object.keys(map).length) delete draft.value.positions;
  layoutBaseline.value = JSON.parse(JSON.stringify(layoutPositions(false) || {}));
  markLayoutAutoCapture();
  return true;
}

function captureLabelLayoutPositions(doc, blocks) {
  if (!draft.value) return false;
  const labelEl = doc.querySelector(".label");
  if (!labelEl) return false;
  const rect = labelEl.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return false;
  const paperW = Math.max(10, Number(draft.value.paper_size?.width_mm) || 40);
  const paperH = Math.max(10, Number(draft.value.paper_size?.height_mm) || 60);
  const pxPerMm = rect.width / paperW;
  const positions = {};
  for (const el of blocks) {
    const type = el.getAttribute("data-block-type");
    if (!type || !LABEL_LAYOUT_BLOCKS.includes(type)) continue;
    const br = el.getBoundingClientRect();
    if (br.width <= 0 || br.height <= 0) continue;
    let x = roundLayoutHalf((br.left - rect.left) / pxPerMm);
    let y = roundLayoutHalf((br.top - rect.top) / pxPerMm);
    x = Math.max(0, Math.min(paperW - 5, x));
    y = Math.max(0, Math.min(paperH - 3, y));
    const w = Math.max(5, Math.min(paperW - x, roundLayoutHalf(br.width / pxPerMm)));
    const h = Math.max(3, Math.min(paperH - y, roundLayoutHalf(br.height / pxPerMm)));
    positions[type] = { x_mm: x, y_mm: y, w_mm: w, h_mm: h };
  }
  if (!Object.keys(positions).length) return false;
  draft.value.positions = positions;
  layoutBaseline.value = JSON.parse(JSON.stringify(positions));
  markLayoutAutoCapture();
  return true;
}

watch(isLayoutActive, () => {
  nextTick(() => {
    if (!editorOpen.value) return;
    onPreviewLoad();
  });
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

async function loadVersions(combo) {
  try {
    const res = await printTemplatesApi.versions(combo.doc_type, combo.paper, combo.renderer);
    versions.value = res.items || [];
  } catch {
    versions.value = [];
  }
}

function stopHistoryTimer() {
  if (historyTimer !== null) {
    clearTimeout(historyTimer);
    historyTimer = null;
  }
}

function syncHistoryFlags() {
  canUndo.value = history.canUndo();
  canRedo.value = history.canRedo();
}

function resetHistory(body) {
  stopHistoryTimer();
  history.reset(JSON.stringify(body ?? null));
  syncHistoryFlags();
}

function commitPendingHistory() {
  stopHistoryTimer();
  if (!draft.value) return false;
  const changed = history.record(JSON.stringify(draft.value));
  if (changed) syncHistoryFlags();
  return changed;
}

function applyHistorySnapshot(snapshot) {
  if (snapshot == null) return;
  frozenPreviewHtml.value = null;
  draft.value = JSON.parse(snapshot);
  syncHistoryFlags();
}

function undoDraft() {
  if (!draft.value || saving.value) return;
  commitPendingHistory();
  const snapshot = history.undo();
  if (snapshot == null) {
    syncHistoryFlags();
    return;
  }
  applyHistorySnapshot(snapshot);
}

function redoDraft() {
  if (!draft.value || saving.value) return;
  commitPendingHistory();
  const snapshot = history.redo();
  if (snapshot == null) {
    syncHistoryFlags();
    return;
  }
  applyHistorySnapshot(snapshot);
}

function syncHistoryButtonsForDraft(snapshotText) {
  if (snapshotText !== history.current()) {
    canUndo.value = true;
    canRedo.value = false;
  } else {
    canUndo.value = history.canUndo();
    canRedo.value = history.canRedo();
  }
}

function isEditableTarget(target) {
  return Boolean(
    target &&
      (target.isContentEditable ||
        ["INPUT", "TEXTAREA", "SELECT"].includes(String(target.tagName || "").toUpperCase())),
  );
}

function onHistoryKeydown(e) {
  if (!editorOpen.value || !(e.ctrlKey || e.metaKey)) return;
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

watch(
  draft,
  (value) => {
    if (!value) {
      stopHistoryTimer();
      return;
    }
    syncHistoryButtonsForDraft(JSON.stringify(value));
    stopHistoryTimer();
    historyTimer = setTimeout(() => {
      historyTimer = null;
      if (!draft.value) return;
      if (history.record(JSON.stringify(draft.value))) syncHistoryFlags();
    }, 220);
  },
  { deep: true },
);

function applyDetail(detail) {
  frozenPreviewHtml.value = null;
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
    await loadVersions(combo);
  } catch (err) {
    if (requestId !== comboRequestId) return;
    showToast(err?.message || localize("No se pudo cargar el formato"), "error");
  } finally {
    if (requestId === comboRequestId) loadingDetail.value = false;
  }
}

async function afterWrite(preferVersion = null) {
  if (!current.value) return;
  const key = comboKey(current.value);
  const combo = { ...current.value };
  await loadList();
  const fresh = combos.value.find((c) => comboKey(c) === key);
  if (fresh) Object.assign(combo, fresh);
  await loadVersions(combo);
  try {
    // 保存草稿后编辑区必须留在草稿内容上，否则会被当前生效版本覆盖回旧版式。
    const detail = await printTemplatesApi.get(
      combo.doc_type,
      combo.paper,
      combo.renderer,
      preferVersion || null,
    );
    applyDetail(detail);
    current.value = preferVersion
      ? { ...combo, version: combo.active_version || null, name: detail.name || "", source: combo.source }
      : { ...combo, version: detail.version || null, name: detail.name || "", source: detail.source || combo.source };
  } catch (err) {
    showToast(err?.message || localize("No se pudo cargar el formato"), "error");
  }
  refreshPrintTemplate(combo.doc_type, combo.paper, combo.renderer, { force: true }).catch(() => {});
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

function exportJson() {
  if (!draft.value || !current.value) return;
  const payload = {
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
  const source = raw && typeof raw === "object" && raw.body && typeof raw.body === "object" ? raw.body : raw;
  if (!source || typeof source !== "object" || !Array.isArray(source.blocks)) return null;
  const blocks = source.blocks
    .filter((block) => block && typeof block === "object" && typeof block.type === "string")
    .map((block) => ({
      type: block.type,
      enabled: block.enabled !== false,
      options: block.options && typeof block.options === "object" ? { ...block.options } : {},
    }));
  if (!blocks.length) return null;
  const body = { schema: source.schema ?? 1, blocks };
  if (source.paper_size && typeof source.paper_size === "object") {
    body.paper_size = {
      width_mm: Number(source.paper_size.width_mm),
      height_mm: Number(source.paper_size.height_mm),
    };
  }
  body.settings = {
    ...(meta.value?.template_settings?.defaults || { copies: 1, hide_empty_blocks: false }),
    ...(source.settings && typeof source.settings === "object" ? source.settings : {}),
  };
  if (family.value === "label") {
    body.layout = {
      ...(meta.value?.label_layout?.defaults || {}),
      ...(source.layout && typeof source.layout === "object" ? source.layout : {}),
    };
  }
  if (source.positions && typeof source.positions === "object" && !Array.isArray(source.positions)) {
    body.positions = JSON.parse(JSON.stringify(source.positions));
  }
  ensureBodyColumns(body, current.value?.doc_type);
  return body;
}

async function onImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    const body = normalizeImportedBody(parsed);
    if (!body) {
      showToast(localize("Archivo JSON inválido: falta la lista de bloques (blocks)."), "error");
      return;
    }
    if (typeof parsed?.name === "string") nameInput.value = parsed.name;
    if (typeof parsed?.note === "string") noteInput.value = parsed.note;
    frozenPreviewHtml.value = null;
    draft.value = body;
    diffOpen.value = false;
    showToast(localize("Plantilla importada. Revise y guarde para aplicar."), "success");
  } catch {
    showToast(localize("No se pudo importar el archivo JSON"), "error");
  } finally {
    if (event?.target) event.target.value = "";
  }
}

function diffBodies(baseBody, nextBody) {
  const rows = [];
  const base = baseBody || {};
  const next = nextBody || {};
  const baseSize = base.paper_size || {};
  const nextSize = next.paper_size || {};
  if (baseSize.width_mm !== nextSize.width_mm || baseSize.height_mm !== nextSize.height_mm) {
    rows.push({
      label: "paper_size",
      from: `${baseSize.width_mm || "-"}×${baseSize.height_mm || "-"} mm`,
      to: `${nextSize.width_mm || "-"}×${nextSize.height_mm || "-"} mm`,
    });
  }
  const baseSettings = base.settings || {};
  const nextSettings = next.settings || {};
  for (const opt of templateSettingsOptions.value) {
    if (JSON.stringify(baseSettings[opt.key]) !== JSON.stringify(nextSettings[opt.key])) {
      rows.push({
        label: `settings.${opt.key}`,
        from: String(baseSettings[opt.key] ?? "—"),
        to: String(nextSettings[opt.key] ?? "—"),
      });
    }
  }
  const baseLayout = base.layout || {};
  const nextLayout = next.layout || {};
  for (const opt of labelLayoutOptions.value) {
    if (JSON.stringify(baseLayout[opt.key]) !== JSON.stringify(nextLayout[opt.key])) {
      rows.push({
        label: `layout.${opt.key}`,
        from: String(baseLayout[opt.key] ?? "—"),
        to: String(nextLayout[opt.key] ?? "—"),
      });
    }
  }
  const basePositions = base.positions || {};
  const nextPositions = next.positions || {};
  for (const type of new Set([...Object.keys(basePositions), ...Object.keys(nextPositions)])) {
    const aBox = basePositions[type] || {};
    const bBox = nextPositions[type] || {};
    for (const key of [
      "x_mm",
      "y_mm",
      "w_mm",
      "h_mm",
      "font_scale",
      "align",
      "padding_mm",
      "border",
      "border_width_mm",
      "border_color",
      "background_color",
    ]) {
      if (JSON.stringify(aBox[key]) !== JSON.stringify(bBox[key])) {
        rows.push({
          label: `positions.${type}.${key}`,
          from: String(aBox[key] ?? "—"),
          to: String(bBox[key] ?? "—"),
        });
      }
    }
  }
  const orderOf = (body) =>
    (body.blocks || [])
      .filter((b) => b && b.enabled)
      .map((b) => b.type)
      .join(" → ");
  if (orderOf(base) !== orderOf(next)) {
    rows.push({ label: "orden", from: orderOf(base) || "—", to: orderOf(next) || "—" });
  }
  const byType = (body) => {
    const map = new Map();
    for (const b of body.blocks || []) if (b && b.type) map.set(b.type, b);
    return map;
  };
  const baseMap = byType(base);
  const nextMap = byType(next);
  const types = new Set([...baseMap.keys(), ...nextMap.keys()]);
  for (const type of types) {
    const a = baseMap.get(type);
    const b = nextMap.get(type);
    const aOn = Boolean(a?.enabled);
    const bOn = Boolean(b?.enabled);
    if (aOn !== bOn) {
      rows.push({ label: `${type}.enabled`, from: String(aOn), to: String(bOn) });
    }
    const keys = new Set([...Object.keys(a?.options || {}), ...Object.keys(b?.options || {})]);
    for (const key of keys) {
      const av = a?.options?.[key];
      const bv = b?.options?.[key];
      if (key === "columns" && Array.isArray(av) && Array.isArray(bv)) {
        const aCols = new Map(av.map((entry) => [entry.key, entry]));
        const bCols = new Map(bv.map((entry) => [entry.key, entry]));
        const aOrder = av.map((entry) => entry.key).join(" → ");
        const bOrder = bv.map((entry) => entry.key).join(" → ");
        if (aOrder !== bOrder) rows.push({ label: `${type}.columns.orden`, from: aOrder, to: bOrder });
        for (const colKey of new Set([...aCols.keys(), ...bCols.keys()])) {
          const left = aCols.get(colKey) || {};
          const right = bCols.get(colKey) || {};
          for (const field of ["visible", "width", "align", "label"]) {
            if (String(left[field] ?? "") !== String(right[field] ?? "")) {
              rows.push({
                label: `${type}.columns.${colKey}.${field}`,
                from: String(left[field] ?? "—"),
                to: String(right[field] ?? "—"),
              });
            }
          }
        }
        continue;
      }
      if (JSON.stringify(av) !== JSON.stringify(bv)) {
        rows.push({ label: `${type}.${key}`, from: String(av ?? "—"), to: String(bv ?? "—") });
      }
    }
  }
  return rows;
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

const previewFrame = ref(null);
let previewCleanup = null;

/** 预览纸面直拖：同源 iframe 内按 data-block-type 命中区块，拖动改 draft.blocks 顺序，点击定位右侧区块。 */
function readColumnPercents(colEls) {
  const pcts = colEls.map((el) => {
    const m = String(el.style.width || "").match(/([\d.]+)%/);
    return m ? Number(m[1]) : 0;
  });
  if (pcts.every((v) => v > 0) && pcts.reduce((a, b) => a + b, 0) > 0) return pcts;
  const px = colEls.map((el) => el.getBoundingClientRect().width || 1);
  const sum = px.reduce((a, b) => a + b, 0) || 1;
  return px.map((v) => (v / sum) * 100);
}

function paginateA4Preview(doc) {
  const canvas = doc.querySelector(".pdf-canvas.positioned");
  if (!canvas) return false;
  const items = canvas.querySelector('[data-block-type="items"]');
  const table = items?.querySelector("table.data");
  const tbody = table?.querySelector("tbody");
  if (!items || !table || !tbody) return false;
  const rows = Array.from(tbody.children).filter((row) => row.tagName === "TR");
  if (!rows.length) return false;
  const boxRect = items.getBoundingClientRect();
  const canvasRect = canvas.getBoundingClientRect();
  if (!(boxRect.height > 0) || !(canvasRect.height > 0)) return false;
  const headRow = table.querySelector("thead tr");
  const headerHeight = headRow ? headRow.getBoundingClientRect().height : 0;
  const rowHeights = rows.map((row) => row.getBoundingClientRect().height);
  // 留 2px 边框/子像素余量，避免拆分后第一页表格刚好压线被判为超框。
  const rowsPerPage = Number(items.getAttribute("data-rows-per-page")) || 0;
  const plan = paginateItemRows(
    rowHeights,
    headerHeight,
    Math.max(1, boxRect.height - 2),
    Math.max(1, canvasRect.height - 2),
    rowsPerPage,
  );
  if (!plan.laterCounts.length) return false;
  const overflowRows = rows.slice(plan.firstCount);
  for (const row of overflowRows) row.remove();
  const viewport = doc.querySelector(".viewport");
  const firstSheet = doc.querySelector(".sheet");
  if (!viewport || !firstSheet) return false;
  const contentWmm = canvas.getAttribute("data-content-w-mm") || "178";
  const contentHmm = canvas.getAttribute("data-content-h-mm") || "247";
  const parsedLeft = parseFloat(items.style.left);
  const parsedWidth = parseFloat(items.style.width);
  const left = Number.isFinite(parsedLeft) ? parsedLeft : 0;
  const width = Number.isFinite(parsedWidth) && parsedWidth > 0 ? parsedWidth : Number(contentWmm) || 178;
  const firstStage = firstSheet.querySelector(".paper-stage");
  const firstPaperPage = firstSheet.querySelector(".paper-page");
  const watermark = firstPaperPage?.querySelector(".watermark") || firstSheet.querySelector(".watermark");
  let cursor = 0;
  plan.laterCounts.forEach((count, pageIdx) => {
    const chunk = overflowRows.slice(cursor, cursor + count);
    cursor += count;
    if (!chunk.length) return;
    const wrap = doc.createElement("div");
    wrap.className = "page-wrap";
    wrap.setAttribute("data-page-wrap", String(pageIdx + 2));
    const label = doc.createElement("div");
    label.className = "page-label";
    label.setAttribute("data-page-label", "");
    wrap.appendChild(label);
    const sheet = firstSheet.cloneNode(false);
    const laterCanvas = doc.createElement("div");
    laterCanvas.className = "pdf-canvas positioned";
    laterCanvas.setAttribute("data-continuation-canvas", "1");
    laterCanvas.setAttribute("data-content-w-mm", String(contentWmm));
    laterCanvas.setAttribute("data-content-h-mm", String(contentHmm));
    laterCanvas.style.width = `${contentWmm}mm`;
    laterCanvas.style.height = `${contentHmm}mm`;
    const laterItems = doc.createElement("section");
    laterItems.className = "pdf-block continuation-block";
    laterItems.setAttribute("data-continuation", "items");
    laterItems.style.left = `${left}mm`;
    laterItems.style.top = "0mm";
    laterItems.style.width = `${width}mm`;
    laterItems.style.height = `${contentHmm}mm`;
    const newTable = table.cloneNode(true);
    const newTbody = newTable.querySelector("tbody");
    if (!newTbody) return;
    while (newTbody.firstChild) newTbody.removeChild(newTbody.firstChild);
    for (const row of chunk) newTbody.appendChild(row);
    laterItems.appendChild(newTable);
    laterCanvas.appendChild(laterItems);
    if (firstStage && firstPaperPage) {
      // 订单类 A5/Letter 预览：沿用逻辑 A4 画布的缩放舞台与页面容器。
      const stage = firstStage.cloneNode(false);
      const paperPage = firstPaperPage.cloneNode(false);
      if (watermark) paperPage.appendChild(watermark.cloneNode(true));
      paperPage.appendChild(laterCanvas);
      stage.appendChild(paperPage);
      sheet.appendChild(stage);
    } else {
      if (watermark) sheet.appendChild(watermark.cloneNode(true));
      sheet.appendChild(laterCanvas);
    }
    wrap.appendChild(sheet);
    viewport.appendChild(wrap);
  });
  const totalPages = 1 + plan.laterCounts.length;
  const labels = Array.from(viewport.querySelectorAll("[data-page-label]"));
  labels.forEach((label, idx) => {
    label.textContent = `Página ${idx + 1} / ${totalPages}`;
  });
  return true;
}

function refreshPreviewOverflow(doc) {
  let count = 0;
  const warningText = localize("Excede el bloque");
  for (const el of doc.querySelectorAll(".pdf-canvas.positioned .pdf-block")) {
    const overflow = el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
    el.classList.toggle("is-overflowing", overflow);
    let badge = Array.from(el.children).find((child) => child.classList?.contains("block-warning"));
    if (overflow) {
      count += 1;
      if (!badge) {
        badge = doc.createElement("span");
        badge.className = "block-warning";
        el.appendChild(badge);
      }
      badge.textContent = warningText;
    } else if (badge) {
      badge.remove();
    }
  }
  previewOverflow.value = count;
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
function onPreviewLoad() {
  if (previewCleanup) {
    previewCleanup();
    previewCleanup = null;
  }
  const doc = previewFrame.value?.contentDocument;
  if (!doc) return;
  previewOverflow.value = 0;
  syncPanCursor();
  const blocks = Array.from(doc.querySelectorAll("[data-block-type]"));
  if (!blocks.length) return;

  // 标签进入自由排版前：把当前流式区块坐标采集为初始盒模型，随后预览切换为绝对定位。
  if (isLayoutActive.value && isLabelLayoutTarget.value) {
    const labelEl = doc.querySelector(".label");
    const map = layoutPositions(false) || {};
    const complete = blocks.every((el) => {
      const type = el.getAttribute("data-block-type") || "";
      if (!LABEL_LAYOUT_BLOCKS.includes(type)) return true;
      const box = map[type];
      return Boolean(
        box &&
          Number.isFinite(Number(box.x_mm)) &&
          Number.isFinite(Number(box.y_mm)) &&
          Number(box.w_mm) > 0 &&
          Number(box.h_mm) > 0,
      );
    });
    if (labelEl && !labelEl.classList.contains("positioned") && !complete) {
      if (captureLabelLayoutPositions(doc, blocks)) return;
    }
  }

  // A4 进入自由排版前：把流式区块采集为 {x,y,w,h}，随后预览切换为二维绝对定位；
  // 已启用二维但个别后启用区块缺少坐标时，按当前渲染结果补齐并回到保存值。
  if (isLayoutActive.value && isA4LayoutTarget.value) {
    const canvas = doc.querySelector(".pdf-canvas");
    if (canvas) {
      const positioned = canvas.classList.contains("positioned");
      if (!positioned || !a4BoxesComplete(blocks)) {
        if (captureA4LayoutPositions(doc, blocks, positioned)) return;
      }
    }
  }

  const style = doc.createElement("style");
  style.textContent = `
    [data-block-type] { cursor: grab; outline: 1px dashed transparent; outline-offset: 1px; transition: outline-color .12s; touch-action: none; }
    [data-block-type]:hover { outline-color: rgba(79,140,255,.8); }
    [data-block-type].is-dragging { opacity: .4; }
    [data-block-type].drop-above { box-shadow: 0 -3px 0 0 #4f8cff; }
    [data-block-type].drop-below { box-shadow: 0 3px 0 0 #4f8cff; }
    [data-block-type="items"] table.data th { position: relative; }
    .col-resize-handle {
      position: absolute; top: 0; right: 0; width: 10px; height: 100%;
      cursor: col-resize; z-index: 6; touch-action: none;
    }
    .col-resize-handle::after {
      content: ""; position: absolute; right: 0; top: 14%; bottom: 14%; width: 2px;
      border-radius: 2px; background: transparent; transition: background .12s;
    }
    .col-resize-handle:hover::after, body.is-col-resizing .col-resize-handle::after { background: #4f8cff; }
    .col-resize-tip {
      position: fixed; z-index: 9999; display: none; pointer-events: none;
      padding: 2px 6px; border-radius: 4px; background: #111827; color: #fff;
      font-size: 11px; font-weight: 700; line-height: 1.35; box-shadow: 0 2px 6px rgba(15,23,42,.25);
    }
    body.is-col-resizing, body.is-col-resizing * { cursor: col-resize !important; user-select: none !important; }
    body.is-calibrating, body.is-calibrating * { cursor: move !important; user-select: none !important; }
    body.is-calibrating [data-block-type] { cursor: move !important; }
    body.is-calibrating [data-block-type]:hover { outline-color: transparent; }
    body.is-calibrating .col-resize-handle { display: none; }
    body.is-calibrating .print-layer { outline: 1px dashed rgba(79,140,255,.55); outline-offset: 4px; }
    body.is-layout-editing, body.is-layout-editing * { user-select: none !important; }
    body.is-layout-editing .col-resize-handle { display: none; }
    body.is-layout-editing [data-block-type] { cursor: move !important; }
    body.is-layout-editing [data-block-type]:hover { outline-color: transparent; }
    .layout-frame {
      position: absolute; pointer-events: none; box-sizing: border-box;
      border: 1px dashed rgba(79,140,255,.55); border-radius: 2px; z-index: 5;
    }
    .layout-frame.is-active { border-color: #4f8cff; background: rgba(79,140,255,.05); }
    .layout-frame.is-overlapping { border-color: #dc2626; background: rgba(220,38,38,.06); }
    .layout-guide { position: absolute; pointer-events: none; z-index: 7; background: #e11d48; opacity: .9; display: none; }
    .layout-guide.v { top: 0; width: 1px; height: 100%; }
    .layout-guide.h { left: 0; height: 1px; width: 100%; }
    .layout-resize-handle {
      position: absolute; pointer-events: auto; touch-action: none; box-sizing: border-box; z-index: 8;
    }
    .layout-resize-handle.xy {
      right: -1px; bottom: -1px; width: 11px; height: 11px; border-radius: 3px;
      background: #4f8cff; border: 1.5px solid #fff; box-shadow: 0 1px 4px rgba(15,23,42,.35);
      cursor: nwse-resize;
    }
    .pdf-block > .layout-resize-handle.x {
      top: 0; bottom: 0; right: -5px; width: 9px; cursor: ew-resize;
    }
    .pdf-block > .layout-resize-handle.x::after {
      content: ""; position: absolute; left: 3px; top: 25%; bottom: 25%; width: 3px;
      border-radius: 3px; background: #4f8cff; opacity: .75;
    }
    .pdf-block > .layout-resize-handle.x:hover::after { opacity: 1; }
    .viewport {
      padding: 10px 10px 76px !important;
      gap: 5px !important;
      align-items: flex-start !important;
    }
    .viewport > * { margin-left: auto !important; margin-right: auto !important; }
    body.is-pan-ready, body.is-pan-ready *, body.is-layout-editing body.is-pan-ready *, body.is-calibrating body.is-pan-ready * { cursor: grab !important; user-select: none !important; }
    body.is-panning, body.is-panning *, body.is-layout-editing body.is-panning *, body.is-calibrating body.is-panning * { cursor: grabbing !important; user-select: none !important; }
  `;
  doc.head.appendChild(style);

  // A4 二维排版：明细行超出当前区块框高时，把剩余行拆到后续整页预览，并在超框区块上给出提示。
  paginateA4Preview(doc);
  refreshPreviewOverflow(doc);

  let type = "";
  let moved = false;
  let startY = 0;
  let dropEl = null;
  let dropBelow = false;

  const clearMarks = () => {
    for (const el of blocks) el.classList.remove("is-dragging", "drop-above", "drop-below");
  };
  const reset = () => {
    clearMarks();
    doc.removeEventListener("pointermove", onMove);
    doc.removeEventListener("pointerup", onUp);
    type = "";
    moved = false;
    dropEl = null;
    dropBelow = false;
  };
  const targetAt = (y) => {
    let best = null;
    let bestDist = 96;
    for (const el of blocks) {
      if (el.getAttribute("data-block-type") === type) continue;
      const rect = el.getBoundingClientRect();
      if (y >= rect.top && y <= rect.bottom) return { el, below: y > rect.top + rect.height / 2 };
      const dist = y < rect.top ? rect.top - y : y - rect.bottom;
      if (dist < bestDist) {
        bestDist = dist;
        best = { el, below: y > rect.top + rect.height / 2 };
      }
    }
    return best;
  };
  const onMove = (e) => {
    if (!type) return;
    if (Math.abs(e.clientY - startY) > 4) moved = true;
    for (const el of blocks) el.classList.remove("drop-above", "drop-below");
    const hit = targetAt(e.clientY);
    if (!hit) {
      dropEl = null;
      return;
    }
    dropBelow = hit.below;
    hit.el.classList.add(dropBelow ? "drop-below" : "drop-above");
    dropEl = hit.el;
  };
  const onUp = () => {
    const fromType = type;
    const targetType = dropEl?.getAttribute("data-block-type") || "";
    const below = dropBelow;
    const wasMoved = moved;
    reset();
    if (!fromType) return;
    if (!wasMoved) {
      focusBlock(fromType);
      return;
    }
    if (targetType && targetType !== fromType) reorderByType(fromType, targetType, below);
  };
  const onPointerDown = (e) => {
    if (e.button !== 0) return;
    if (isCalibrationActive.value) return;
    if (isLayoutActive.value) return;
    if (e.target?.closest?.(".col-resize-handle")) return;
    const el = e.target?.closest?.("[data-block-type]");
    if (!el) return;
    type = el.getAttribute("data-block-type") || "";
    startY = e.clientY;
    moved = false;
    el.classList.add("is-dragging");
    doc.addEventListener("pointermove", onMove);
    doc.addEventListener("pointerup", onUp);
    e.preventDefault();
  };

  const onWheel = (e) => {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    stepZoom(e.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP);
  };

  // ── 画布平移：手形工具 / 空格临时平移 / 中键拖动 ──────────────────────
  let panState = null;
  const panRoot = doc.scrollingElement || doc.documentElement;
  const isPanGesture = (e) =>
    Boolean(e) && (panMode.value || spaceHeld.value || e.button === 1);
  const onPanPointerMove = (e) => {
    if (!panState) return;
    if (e.pointerId !== undefined && panState.pointerId !== undefined && e.pointerId !== panState.pointerId) return;
    e.preventDefault();
    const dx = e.clientX - panState.x;
    const dy = e.clientY - panState.y;
    panRoot.scrollLeft = Math.max(0, panState.left - dx);
    panRoot.scrollTop = Math.max(0, panState.top - dy);
  };
  const onPanPointerUp = (e) => {
    if (!panState) return;
    e?.preventDefault?.();
    panState = null;
    doc.body.classList.remove("is-panning");
    syncPanCursor();
    doc.removeEventListener("pointermove", onPanPointerMove, true);
    doc.removeEventListener("pointerup", onPanPointerUp, true);
    doc.removeEventListener("pointercancel", onPanPointerUp, true);
  };
  const onPanPointerDown = (e) => {
    if (!isPanGesture(e)) return;
    if (e.pointerType === "mouse" && e.button !== 0 && e.button !== 1) return;
    e.preventDefault();
    e.stopPropagation();
    panState = {
      x: e.clientX,
      y: e.clientY,
      left: panRoot.scrollLeft || 0,
      top: panRoot.scrollTop || 0,
      pointerId: e.pointerId,
    };
    doc.body.classList.remove("is-pan-ready");
    doc.body.classList.add("is-panning");
    doc.addEventListener("pointermove", onPanPointerMove, true);
    doc.addEventListener("pointerup", onPanPointerUp, true);
    doc.addEventListener("pointercancel", onPanPointerUp, true);
  };

  doc.addEventListener("pointerdown", onPanPointerDown, true);
  doc.addEventListener("pointerdown", onPointerDown);
  doc.addEventListener("keydown", onHistoryKeydown);
  doc.addEventListener("keydown", onPanKeyDown);
  doc.addEventListener("keyup", onPanKeyUp);
  doc.addEventListener("wheel", onWheel, { passive: false });
  applyPreviewZoom();
  if (!autoFitAttempted.value && current.value?.renderer === "pdf") {
    autoFitAttempted.value = true;
    fitPreviewToWidth(false);
  }

  // ── 纸面列宽拖拽（PDF 表格） ──────────────────────────────────────────
  const handles = [];
  let resizeTip = null;
  let activeColCleanup = null;
  let lastHandleTap = { key: "", at: 0 };
  const itemsBlock = draft.value?.blocks?.find((b) => b && b.type === "items");
  const table = doc.querySelector('[data-block-type="items"] table.data');
  const entries = Array.isArray(itemsBlock?.options?.columns) ? itemsBlock.options.columns : [];
  const entryByKey = new Map(
    entries.filter((entry) => entry && typeof entry.key === "string").map((entry) => [entry.key, entry]),
  );
  const ths = table ? Array.from(table.querySelectorAll("thead th")) : [];
  const colEls = table ? Array.from(table.querySelectorAll("colgroup col")) : [];
  const canResize =
    table &&
    ths.length >= 2 &&
    ths.length === colEls.length &&
    ths.every((th) => th?.dataset?.colKey && entryByKey.has(th.dataset.colKey));

  if (canResize && !isCalibrationActive.value && !isLayoutActive.value) {
    const win = doc.defaultView || doc;
    const showTip = (clientX, clientY, text) => {
      if (!resizeTip) {
        resizeTip = doc.createElement("div");
        resizeTip.className = "col-resize-tip";
        doc.body.appendChild(resizeTip);
      }
      resizeTip.textContent = text;
      resizeTip.style.display = "block";
      const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 70);
      resizeTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
      resizeTip.style.top = `${Math.max(8, clientY - 30)}px`;
    };
    const hideTip = () => {
      if (resizeTip) resizeTip.style.display = "none";
    };
    const resetAdjacent = (leftIdx) => {
      const leftKey = ths[leftIdx]?.dataset?.colKey;
      const rightKey = ths[leftIdx + 1]?.dataset?.colKey;
      const leftEntry = entryByKey.get(leftKey);
      const rightEntry = entryByKey.get(rightKey);
      if (leftEntry) leftEntry.width = 0;
      if (rightEntry) rightEntry.width = 0;
    };
    ths.forEach((th, index) => {
      if (index >= ths.length - 1) return;
      const handle = doc.createElement("span");
      handle.className = "col-resize-handle";
      handle.dataset.colResize = th.dataset.colKey;
      handle.title = localize("Arrastrar para ajustar ancho · doble clic = restablecer automático");
      th.appendChild(handle);
      handles.push(handle);

      const onColPointerDown = (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.stopPropagation();
        const key = th.dataset.colKey;
        const now = Date.now();
        const isDouble = lastHandleTap.key === key && now - lastHandleTap.at < 350;
        if (isDouble) {
          lastHandleTap = { key: "", at: 0 };
          resetAdjacent(index);
          return;
        }
        lastHandleTap = { key, at: now };

        const basePcts = readColumnPercents(colEls);
        if (basePcts.length !== colEls.length) return;
        const startX = e.clientX;
        const tableWidth = table.getBoundingClientRect().width || 1;
        let active = false;
        let currentPcts = [...basePcts];

        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          try {
            handle.releasePointerCapture?.(e.pointerId);
          } catch {
            /* 忽略 */
          }
          doc.body.classList.remove("is-col-resizing");
          hideTip();
          activeColCleanup = null;
          if (active) {
            active = false;
            frozenPreviewHtml.value = null;
          }
        };
        const move = (ev) => {
          const dx = ev.clientX - startX;
          if (!active && Math.abs(dx) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            doc.body.classList.add("is-col-resizing");
            try {
              handle.setPointerCapture?.(ev.pointerId);
            } catch {
              /* 忽略 */
            }
          }
          const deltaPct = (dx / tableWidth) * 100;
          currentPcts = dragColumnWidths(basePcts, index, deltaPct);
          colEls[index].style.width = `${currentPcts[index].toFixed(2)}%`;
          colEls[index + 1].style.width = `${currentPcts[index + 1].toFixed(2)}%`;
          const widths = allocateColumnWidths(currentPcts);
          for (let j = 0; j < ths.length; j += 1) {
            const entry = entryByKey.get(ths[j].dataset.colKey);
            if (entry) entry.width = widths[j];
          }
          showTip(ev.clientX, ev.clientY, `${currentPcts[index].toFixed(1)}%`);
        };
        activeColCleanup = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          doc.body.classList.remove("is-col-resizing");
          hideTip();
          if (active) {
            active = false;
            frozenPreviewHtml.value = null;
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };
      handle.addEventListener("pointerdown", onColPointerDown);
    });
  }

  // ── 预印纸可视化位置校准：纸面直拖 + 双击居中 ──────────────────────
  let activeCalibrationCleanup = null;
  if (isCalibrationActive.value) {
    const sheet = doc.querySelector(".sheet");
    const printLayer = doc.querySelector(".print-layer");
    if (sheet && printLayer) {
      const win = doc.defaultView || doc;
      doc.body.classList.add("is-calibrating");
      printLayer.title = localize("Arrastre para mover · doble clic = centrar");
      let calibrationTip = null;
      let activeCal = null;
      let lastCalTap = { at: 0, x: 0, y: 0 };

      const showCalTip = (clientX, clientY, text) => {
        if (!calibrationTip) {
          calibrationTip = doc.createElement("div");
          calibrationTip.className = "col-resize-tip";
          doc.body.appendChild(calibrationTip);
        }
        calibrationTip.textContent = text;
        calibrationTip.style.display = "block";
        const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 150);
        calibrationTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
        calibrationTip.style.top = `${Math.max(8, clientY - 30)}px`;
      };
      const hideCalTip = () => {
        if (calibrationTip) calibrationTip.style.display = "none";
      };

      const onCalPointerDown = (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.stopPropagation();
        const now = Date.now();
        if (now - lastCalTap.at < 350 && Math.hypot(e.clientX - lastCalTap.x, e.clientY - lastCalTap.y) < 6) {
          lastCalTap = { at: 0, x: 0, y: 0 };
          hideCalTip();
          setCalibrationOffsets(0, 0);
          printLayer.style.transform = "translate(0mm, 0mm)";
          frozenPreviewHtml.value = null;
          return;
        }
        lastCalTap = { at: now, x: e.clientX, y: e.clientY };
        const meta = ensureCalibrationMetaBlock();
        if (!meta) return;
        const startX = e.clientX;
        const startY = e.clientY;
        const baseX = currentCalibration("offset_x_mm");
        const baseY = currentCalibration("offset_y_mm");
        const sheetRect = sheet.getBoundingClientRect();
        const mmPerClientPx = 210 / (sheetRect.width || 1);
        let active = false;

        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          doc.body.classList.remove("is-calibrating-drag");
          hideCalTip();
          activeCal = null;
          if (active) {
            active = false;
            frozenPreviewHtml.value = null;
          }
        };
        const move = (ev) => {
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (!active && Math.hypot(dx, dy) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            doc.body.classList.add("is-calibrating-drag");
          }
          const nextX = snapCalibration(baseX + dx * mmPerClientPx);
          const nextY = snapCalibration(baseY + dy * mmPerClientPx);
          setCalibrationOffsets(nextX, nextY);
          printLayer.style.transform = `translate(${nextX}mm, ${nextY}mm)`;
          showCalTip(ev.clientX, ev.clientY, `X ${formatCalibration(nextX)} · Y ${formatCalibration(nextY)} mm`);
        };
        activeCal = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          doc.body.classList.remove("is-calibrating-drag");
          hideCalTip();
          if (active) {
            active = false;
            frozenPreviewHtml.value = null;
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      doc.addEventListener("pointerdown", onCalPointerDown);
      activeCalibrationCleanup = () => {
        try {
          activeCal?.();
          activeCal = null;
          printLayer.style.transform = "";
          calibrationTip?.remove();
          calibrationTip = null;
          doc.body.classList.remove("is-calibrating", "is-calibrating-drag");
          doc.removeEventListener("pointerdown", onCalPointerDown);
        } catch {
          /* iframe 已销毁 */
        }
      };
    }
  }

  // ── A4 / 标签自由排版：纸面 2D 拖动 + 右下角调宽高 + 吸附/重叠提示 + 双击还原 ──
  let activeLayoutCleanup = null;
  if (isLayoutActive.value) {
    const win = doc.defaultView || doc;
    const isLabel = isLabelLayoutTarget.value;
    const allowedBlocks = isLabel ? LABEL_LAYOUT_BLOCKS : A4_LAYOUT_BLOCKS;
    const targetEls = blocks.filter((el) => allowedBlocks.includes(el.getAttribute("data-block-type") || ""));
    const canvasEl = isLabel ? null : doc.querySelector(".pdf-canvas");
    const labelEl = isLabel ? doc.querySelector(".label") : null;
    const ready = isLabel
      ? Boolean(labelEl?.classList.contains("positioned"))
      : Boolean(canvasEl?.classList.contains("positioned"));
    if (targetEls.length && ready) {
      doc.body.classList.add("is-layout-editing");
      const labelRect = labelEl ? labelEl.getBoundingClientRect() : { width: 1, height: 1 };
      const canvasRect = canvasEl ? canvasEl.getBoundingClientRect() : { width: 1, height: 1 };
      const paperSize = draft.value?.paper_size || {};
      const paperW = isLabel ? Math.max(5, Number(paperSize.width_mm) || 40) : 0;
      const paperH = isLabel ? Math.max(5, Number(paperSize.height_mm) || 60) : 0;
      const a4ContentWidthMm = isLabel
        ? 0
        : Math.max(40, Number(canvasEl?.getAttribute?.("data-content-w-mm")) || 178);
      const a4ContentHeightMm = isLabel
        ? 0
        : Math.max(40, Number(canvasEl?.getAttribute?.("data-content-h-mm")) || 247);
      const mmPerPx = isLabel
        ? paperW / Math.max(1, labelRect.width || 1)
        : a4ContentWidthMm / Math.max(1, canvasRect.width || 1);
      const minSizeFor = (type) => {
        if (isLabel) return { w: 5, h: 3 };
        return { w: 12, h: type === "items" ? 15 : 5 };
      };

      const elByType = new Map();
      const frameByType = new Map();
      const boxByType = new Map();
      const layoutFrames = [];
      let layoutTip = null;
      let activeLayout = null;
      let guideV = null;
      let guideH = null;
      let lastLayoutTap = { type: "", at: 0, x: 0, y: 0 };

      const showLayoutTip = (clientX, clientY, text) => {
        if (!layoutTip) {
          layoutTip = doc.createElement("div");
          layoutTip.className = "col-resize-tip";
          doc.body.appendChild(layoutTip);
        }
        layoutTip.textContent = text;
        layoutTip.style.display = "block";
        const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 170);
        layoutTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
        layoutTip.style.top = `${Math.max(8, clientY - 30)}px`;
      };
      const hideLayoutTip = () => {
        if (layoutTip) layoutTip.style.display = "none";
      };

      const frameStyleFor = (box) =>
        `left:${box.x}mm;top:${box.y}mm;width:${box.w}mm;height:${box.h}mm;`;

      const applyBlockDom = (type, box) => {
        const el = elByType.get(type);
        if (!el) return;
        el.style.left = `${box.x}mm`;
        el.style.top = `${box.y}mm`;
        el.style.width = `${box.w}mm`;
        el.style.height = `${box.h}mm`;
        if (!isLabel) el.style.marginLeft = "";
        const frame = frameByType.get(type);
        if (frame) frame.setAttribute("style", frameStyleFor(box));
        boxByType.set(type, { ...box });
        refreshPreviewOverflow(doc);
      };

      const overlapSetFor = () => {
        const overlapping = new Set();
        if (isLabel) return overlapping;
        const entries = Array.from(boxByType.entries());
        for (let i = 0; i < entries.length; i += 1) {
          const [ta, a] = entries[i];
          for (let j = i + 1; j < entries.length; j += 1) {
            const [tb, b] = entries[j];
            const overlapX = a.x < b.x + b.w - 0.5 && a.x + a.w - 0.5 > b.x;
            const overlapY = a.y < b.y + b.h - 0.5 && a.y + a.h - 0.5 > b.y;
            if (overlapX && overlapY) {
              overlapping.add(ta);
              overlapping.add(tb);
            }
          }
        }
        return overlapping;
      };

      const updateOverlap = () => {
        const overlapping = overlapSetFor();
        for (const [type, frame] of frameByType) {
          frame.classList.toggle("is-overlapping", overlapping.has(type));
        }
        layoutOverlap.value = overlapping.size;
        return overlapping;
      };

      const hideGuides = () => {
        if (guideV) guideV.style.display = "none";
        if (guideH) guideH.style.display = "none";
      };
      const showGuides = (vx, hy) => {
        if (guideV) {
          if (vx == null) guideV.style.display = "none";
          else {
            guideV.style.display = "block";
            guideV.style.left = `${vx}mm`;
          }
        }
        if (guideH) {
          if (hy == null) guideH.style.display = "none";
          else {
            guideH.style.display = "block";
            guideH.style.top = `${hy}mm`;
          }
        }
      };
      const snapAxis = (anchors, targets, threshold = 2) => {
        let best = null;
        for (const anchor of anchors) {
          for (const target of targets) {
            const delta = target - anchor;
            if (Math.abs(delta) <= threshold && (!best || Math.abs(delta) < Math.abs(best.delta))) {
              best = { delta, target };
            }
          }
        }
        return best;
      };
      const snapTargetsFor = (excludeType) => {
        const xs = [0, a4ContentWidthMm / 2, a4ContentWidthMm];
        const ys = [0, a4ContentHeightMm / 2, a4ContentHeightMm];
        for (const [t, b] of boxByType) {
          if (t === excludeType) continue;
          xs.push(b.x, b.x + b.w / 2, b.x + b.w);
          ys.push(b.y, b.y + b.h / 2, b.y + b.h);
        }
        return { xs, ys };
      };

      for (const el of targetEls) {
        const type = el.getAttribute("data-block-type") || "";
        if (!type) continue;
        elByType.set(type, el);
        const raw = layoutBox(type) || {};
        const min = minSizeFor(type);
        let box;
        if (isLabel) {
          box = {
            x: Math.max(0, Number(raw.x_mm) || 0),
            y: Math.max(0, Number(raw.y_mm) || 0),
            w: Math.max(min.w, Number(raw.w_mm) || min.w),
            h: Math.max(min.h, Number(raw.h_mm) || min.h),
          };
        } else {
          box = {
            x: Math.max(0, Number(raw.x_mm) || 0),
            y: Math.max(0, Number(raw.y_mm) || 0),
            w: Math.max(min.w, Number(raw.w_mm) || a4ContentWidthMm),
            h: Math.max(min.h, Number(raw.h_mm) || min.h),
          };
          box.w = Math.max(min.w, Math.min(box.w, a4ContentWidthMm));
          box.h = Math.max(min.h, Math.min(box.h, a4ContentHeightMm));
          box.x = Math.max(0, Math.min(box.x, Math.max(0, a4ContentWidthMm - box.w)));
          box.y = Math.max(0, Math.min(box.y, Math.max(0, a4ContentHeightMm - box.h)));
        }
        boxByType.set(type, box);
        const frame = doc.createElement("div");
        frame.className = "layout-frame";
        frame.setAttribute("data-layout-frame", type);
        frame.setAttribute("style", frameStyleFor(box));
        const handle = doc.createElement("span");
        handle.className = "layout-resize-handle xy";
        handle.dataset.layoutResize = type;
        handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
        frame.appendChild(handle);
        (isLabel ? labelEl : canvasEl).appendChild(frame);
        frameByType.set(type, frame);
        layoutFrames.push(frame);
        if (!isLabel) applyBlockDom(type, box);
      }

      if (!isLabel && canvasEl) {
        guideV = doc.createElement("div");
        guideV.className = "layout-guide v";
        guideV.setAttribute("data-layout-guide", "v");
        guideH = doc.createElement("div");
        guideH.className = "layout-guide h";
        guideH.setAttribute("data-layout-guide", "h");
        canvasEl.appendChild(guideV);
        canvasEl.appendChild(guideH);
        layoutFrames.push(guideV, guideH);
        updateOverlap();
      }

      const onLayoutPointerDown = (e) => {
        if (e.button !== 0) return;
        const handle = e.target?.closest?.(".layout-resize-handle");
        const blockEl = e.target?.closest?.("[data-block-type]");
        const type = handle?.dataset?.layoutResize || blockEl?.getAttribute?.("data-block-type") || "";
        if (!type || !elByType.has(type)) return;
        e.preventDefault();
        e.stopPropagation();
        if (!isLabel) selectedLayoutBlock.value = type;
        const now = Date.now();
        if (
          lastLayoutTap.type === type &&
          now - lastLayoutTap.at < 350 &&
          Math.hypot(e.clientX - lastLayoutTap.x, e.clientY - lastLayoutTap.y) < 6
        ) {
          lastLayoutTap = { type: "", at: 0, x: 0, y: 0 };
          hideLayoutTip();
          hideGuides();
          restoreLayoutBlock(type);
          return;
        }
        lastLayoutTap = { type, at: now, x: e.clientX, y: e.clientY };
        const frame = frameByType.get(type);
        const current = boxByType.get(type);
        if (!frame || !current) return;
        const startBox = { ...current };
        const startX = e.clientX;
        const startY = e.clientY;
        const isResize = Boolean(handle);
        const min = minSizeFor(type);
        const limitText = localize("Límite de página");
        const overlapText = localize("Superpuesto");
        const box = { ...startBox };
        let active = false;

        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          frame.classList.remove("is-active");
          doc.body.classList.remove("is-layout-dragging");
          hideLayoutTip();
          hideGuides();
          activeLayout = null;
          if (!isLabel) updateOverlap();
          if (active) {
            active = false;
            frozenPreviewHtml.value = null;
          }
        };
        const move = (ev) => {
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (!active && Math.hypot(dx, dy) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            frame.classList.add("is-active");
            doc.body.classList.add("is-layout-dragging");
          }
          const dxMm = dx * mmPerPx;
          const dyMm = dy * mmPerPx;
          if (isLabel) {
            if (isResize) {
              box.w = Math.max(min.w, Math.min(paperW - startBox.x, roundLayoutHalf(startBox.w + dxMm)));
              box.h = Math.max(min.h, Math.min(paperH - startBox.y, roundLayoutHalf(startBox.h + dyMm)));
              saveLabelLayoutBox(type, box);
              applyBlockDom(type, box);
              showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm`);
            } else {
              box.x = Math.max(0, Math.min(paperW - startBox.w, roundLayoutHalf(startBox.x + dxMm)));
              box.y = Math.max(0, Math.min(paperH - startBox.h, roundLayoutHalf(startBox.y + dyMm)));
              saveLabelLayoutBox(type, box);
              applyBlockDom(type, box);
              showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm`);
            }
            return;
          }
          const targets = snapTargetsFor(type);
          let snappedX = null;
          let snappedY = null;
          let clamped = false;
          if (isResize) {
            const maxW = Math.max(min.w, a4ContentWidthMm - startBox.x);
            const maxH = Math.max(min.h, a4ContentHeightMm - startBox.y);
            const rawW = startBox.w + dxMm;
            const rawH = startBox.h + dyMm;
            if (rawW < min.w || rawW > maxW) clamped = true;
            if (rawH < min.h || rawH > maxH) clamped = true;
            let nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(rawW)));
            let nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(rawH)));
            const sx = snapAxis([startBox.x + nextW], targets.xs);
            if (sx) {
              nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(nextW + sx.delta)));
              snappedX = sx.target;
            }
            const sy = snapAxis([startBox.y + nextH], targets.ys);
            if (sy) {
              nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(nextH + sy.delta)));
              snappedY = sy.target;
            }
            box.x = startBox.x;
            box.y = startBox.y;
            box.w = nextW;
            box.h = nextH;
          } else {
            const maxX = Math.max(0, a4ContentWidthMm - startBox.w);
            const maxY = Math.max(0, a4ContentHeightMm - startBox.h);
            const rawX = startBox.x + dxMm;
            const rawY = startBox.y + dyMm;
            if (rawX < 0 || rawX > maxX) clamped = true;
            if (rawY < 0 || rawY > maxY) clamped = true;
            let nextX = roundLayoutHalf(rawX);
            let nextY = roundLayoutHalf(rawY);
            const sx = snapAxis([nextX, nextX + startBox.w / 2, nextX + startBox.w], targets.xs);
            if (sx) {
              nextX = roundLayoutHalf(nextX + sx.delta);
              snappedX = sx.target;
            }
            const sy = snapAxis([nextY, nextY + startBox.h / 2, nextY + startBox.h], targets.ys);
            if (sy) {
              nextY = roundLayoutHalf(nextY + sy.delta);
              snappedY = sy.target;
            }
            box.x = Math.max(0, Math.min(maxX, nextX));
            box.y = Math.max(0, Math.min(maxY, nextY));
            box.w = startBox.w;
            box.h = startBox.h;
            if (box.x !== nextX || box.y !== nextY) clamped = true;
          }
          showGuides(snappedX, snappedY);
          saveA4LayoutBox(type, box);
          applyBlockDom(type, box);
          const overlapping = updateOverlap();
          const suffixParts = [];
          if (clamped) suffixParts.push(limitText);
          if (overlapping.has(type)) suffixParts.push(overlapText);
          const suffix = suffixParts.length ? ` · ${suffixParts.join(" · ")}` : "";
          if (isResize) {
            showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm${suffix}`);
          } else {
            showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm${suffix}`);
          }
        };
        activeLayout = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          frame.classList.remove("is-active");
          doc.body.classList.remove("is-layout-dragging");
          hideLayoutTip();
          hideGuides();
          if (active) {
            active = false;
            frozenPreviewHtml.value = null;
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      doc.addEventListener("pointerdown", onLayoutPointerDown);
      activeLayoutCleanup = () => {
        try {
          activeLayout?.();
          activeLayout = null;
          layoutTip?.remove();
          layoutTip = null;
          doc.body.classList.remove("is-layout-editing", "is-layout-dragging");
          doc.removeEventListener("pointerdown", onLayoutPointerDown);
          for (const item of layoutFrames) item.remove();
          layoutFrames.length = 0;
          frameByType.clear();
          layoutOverlap.value = 0;
        } catch {
          /* iframe 已销毁 */
        }
      };
    }
  }

  previewCleanup = () => {
    try {
      activeLayoutCleanup?.();
      activeLayoutCleanup = null;
      activeCalibrationCleanup?.();
      activeCalibrationCleanup = null;
      activeColCleanup?.();
      activeColCleanup = null;
      doc.removeEventListener("pointerdown", onPanPointerDown, true);
      doc.removeEventListener("pointermove", onPanPointerMove, true);
      doc.removeEventListener("pointerup", onPanPointerUp, true);
      doc.removeEventListener("pointercancel", onPanPointerUp, true);
      doc.removeEventListener("pointerdown", onPointerDown);
      doc.removeEventListener("pointermove", onMove);
      doc.removeEventListener("pointerup", onUp);
      doc.removeEventListener("keydown", onHistoryKeydown);
      doc.removeEventListener("keydown", onPanKeyDown);
      doc.removeEventListener("keyup", onPanKeyUp);
      doc.removeEventListener("wheel", onWheel);
      doc.body.classList.remove("is-panning", "is-pan-ready");
      for (const handle of handles) handle.remove();
      resizeTip?.remove();
      resizeTip = null;
      style.remove();
    } catch {
      /* iframe 已销毁 */
    }
  };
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
  if (previewCleanup) previewCleanup();
  if (flashTimer) clearTimeout(flashTimer);
  stopHistoryTimer();
  if (zoomResizeRaf) cancelAnimationFrame(zoomResizeRaf);
  window.removeEventListener("keydown", onHistoryKeydown);
  window.removeEventListener("keydown", onPanKeyDown);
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

function printSample() {
  // 试打样张：只用预览里的样例数据走浏览器打印，不落账、不占单据号。
  if (!previewHtml.value) return;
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
  setTimeout(() => {
    try {
      frame.contentWindow.focus();
      frame.contentWindow.print();
    } finally {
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
  window.addEventListener("keydown", onHistoryKeydown);
  window.addEventListener("keydown", onPanKeyDown);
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