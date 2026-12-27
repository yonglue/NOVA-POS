<!-- 设置 → Formatos de impresión：单据 × 纸张 × 渲染器的版式编辑器（税控发票不在内） -->
<template>
  <div class="space-y-5" data-testid="print-templates-panel">
    <div class="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
      <!-- 左栏：纸张偏好 + 单据列表 -->
      <div class="min-w-0 space-y-5">
        <!-- 页头 + 默认纸张 -->
        <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
          <div class="flex flex-wrap items-start gap-3">
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
              <Printer :size="20" />
            </div>
            <div class="min-w-0 flex-1">
              <h3 class="text-base font-bold text-primary">{{ $tv("Formatos de impresión") }}</h3>
              <p class="mt-1 max-w-2xl text-xs leading-relaxed text-muted">
                {{ $tv("Elija qué bloques y opciones salen en cada documento, por papel y tipo de impresión. La factura fiscal no se configura aquí.") }}
              </p>
            </div>
            <div class="flex flex-wrap items-center gap-2" data-testid="print-package-actions">
              <AppButton
                variant="secondary"
                size="sm"
                :icon="Download"
                :loading="exportingPackage"
                :disabled="exportingPackage || previewingPackage"
                data-testid="print-package-export"
                @click="exportTemplatePackage"
              >{{ $tv("Exportar paquete") }}</AppButton>
              <AppButton
                variant="secondary"
                size="sm"
                :icon="Upload"
                :loading="previewingPackage"
                :disabled="exportingPackage || previewingPackage"
                data-testid="print-package-import"
                @click="pickPackageImportFile"
              >{{ $tv("Importar paquete") }}</AppButton>
              <input
                ref="packageImportInput"
                type="file"
                accept=".json,application/json"
                class="hidden"
                data-testid="print-package-import-input"
                @change="onPackageImportFile"
              />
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
            <div v-if="elementsAvailable" class="space-y-2 border-t border-line pt-4" data-testid="print-elements-section">
              <div class="flex items-center justify-between gap-2">
                <p class="text-xs font-bold uppercase tracking-wide text-muted">{{ $tv("Elementos libres (A4)") }}</p>
                <span class="text-[10px] text-muted">{{ elementList.length }}/{{ elementLimit }}</span>
              </div>
              <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Añada textos, campos, líneas, fondos y contenedores; arrastre en la vista previa para colocarlos.") }}</p>
              <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Mantenga Mayús o Ctrl y haga clic, o mantenga Mayús y arrastre sobre el lienzo para seleccionar varios elementos.") }}</p>
              <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Flechas mueven la selección (Mayús acelera); Supr elimina, Esc deselecciona y Ctrl+D duplica.") }}</p>
              <div class="grid grid-cols-2 gap-1">
                <button
                  v-for="typeDef in elementTypeDefs"
                  :key="typeDef.key"
                  type="button"
                  class="rounded-lg border border-line bg-surface px-2 py-1.5 text-[11px] font-bold text-muted transition-colors hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                  :disabled="elementList.length >= elementLimit"
                  :data-testid="`print-element-add-${typeDef.key}`"
                  @click="addElement(typeDef.key)"
                >+ {{ $tv(typeDef.label) }}</button>
              </div>
              <div v-if="selectedElementIds.length > 1" class="space-y-1.5 rounded-lg border border-accent/30 bg-accent/5 p-2" data-testid="print-element-batch">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[11px] font-bold text-primary">{{ $tv("Seleccionados") }}: {{ selectedElementIds.length }}</span>
                  <button type="button" class="rounded px-1.5 py-0.5 text-[10px] font-semibold text-muted hover:bg-surface hover:text-primary" data-testid="print-element-batch-clear" @click="clearElementSelection">{{ $tv("Limpiar selección") }}</button>
                </div>
                <div class="grid grid-cols-2 gap-1">
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-left" @click="alignSelectedElements('left')">{{ $tv("Alinear izquierda") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-hcenter" @click="alignSelectedElements('hcenter')">{{ $tv("Centrar horizontal") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-right" @click="alignSelectedElements('right')">{{ $tv("Alinear derecha") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-top" @click="alignSelectedElements('top')">{{ $tv("Alinear arriba") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-vcenter" @click="alignSelectedElements('vcenter')">{{ $tv("Centrar vertical") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-bottom" @click="alignSelectedElements('bottom')">{{ $tv("Alinear abajo") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-distribute-h" @click="distributeSelectedElements('h')">{{ $tv("Distribuir horizontal") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-distribute-v" @click="distributeSelectedElements('v')">{{ $tv("Distribuir vertical") }}</button>
                </div>
                <div class="grid grid-cols-3 gap-1">
                  <button type="button" class="rounded border border-line bg-surface px-1 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" :disabled="!hasUnlockedSelected" data-testid="print-element-batch-lock" @click="setSelectedElementsLocked(true)">{{ $tv("Bloquear") }}</button>
                  <button type="button" class="rounded border border-line bg-surface px-1 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" :disabled="!hasLockedSelected" data-testid="print-element-batch-unlock" @click="setSelectedElementsLocked(false)">{{ $tv("Desbloquear") }}</button>
                  <button type="button" class="rounded border border-danger/30 bg-surface px-1 py-1 text-[10px] font-semibold text-danger hover:bg-danger/10 disabled:opacity-40" :disabled="!hasUnlockedSelected" data-testid="print-element-batch-delete" @click="removeSelectedElements">{{ $tv("Eliminar") }}</button>
                </div>
              </div>
              <div class="space-y-1.5 rounded-lg border border-line bg-surface-raised p-2" data-testid="print-element-snippets">
                <div class="flex items-center justify-between gap-2">
                  <p class="text-[11px] font-bold text-muted">{{ $tv("Fragmentos de diseño") }}</p>
                  <span class="text-[10px] text-muted">{{ elementSnippets.length }}/{{ 20 }}</span>
                </div>
                <div class="flex items-center gap-1">
                  <input
                    v-model="snippetName"
                    type="text"
                    maxlength="30"
                    :placeholder="$tv('Nombre del fragmento')"
                    class="h-7 min-w-0 flex-1 rounded-lg border border-line bg-surface px-2 text-[11px] text-primary outline-none focus:border-accent"
                    data-testid="print-snippet-name"
                  />
                  <button
                    type="button"
                    class="h-7 shrink-0 rounded-lg border border-accent bg-accent px-2 text-[10px] font-bold text-white disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="!selectedElementIds.length || !snippetName.trim()"
                    data-testid="print-snippet-save"
                    @click="saveSelectionAsSnippet"
                  >{{ $tv("Guardar selección") }}</button>
                </div>
                <div class="flex items-center gap-1">
                  <button
                    type="button"
                    class="h-6 flex-1 rounded-lg border border-line bg-surface px-2 text-[10px] font-semibold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                    :disabled="!elementSnippets.length"
                    data-testid="print-snippet-export"
                    @click="exportElementSnippets"
                  >{{ $tv("Exportar fragmentos") }}</button>
                  <button
                    type="button"
                    class="h-6 flex-1 rounded-lg border border-line bg-surface px-2 text-[10px] font-semibold text-muted hover:border-accent hover:text-primary"
                    data-testid="print-snippet-import"
                    @click="pickSnippetImportFile"
                  >{{ $tv("Importar fragmentos") }}</button>
                  <input
                    ref="snippetImportInput"
                    type="file"
                    accept=".json,application/json"
                    class="hidden"
                    data-testid="print-snippet-import-input"
                    @change="onSnippetImportFile"
                  />
                </div>
                <p v-if="!elementSnippets.length" class="text-[10px] leading-relaxed text-muted">{{ $tv("Guarde los elementos seleccionados para reutilizarlos en cualquier plantilla.") }}</p>
                <div v-else class="max-h-28 space-y-1 overflow-auto">
                  <div v-for="snip in elementSnippets" :key="snip.id" class="flex items-center gap-1 rounded-lg border border-line bg-surface px-1.5 py-1">
                    <button type="button" class="min-w-0 flex-1 truncate text-left text-[11px] font-semibold text-primary" :title="$tv('Insertar fragmento')" :data-testid="`print-snippet-insert-${snip.id}`" @click="insertSnippet(snip.id)">{{ snip.name }} · {{ snip.elements.length }}</button>
                    <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-danger/10 hover:text-danger" :title="$tv('Eliminar')" :aria-label="$tv('Eliminar')" :data-testid="`print-snippet-delete-${snip.id}`" @click="deleteSnippet(snip.id)"><Trash2 class="h-3 w-3" /></button>
                  </div>
                </div>
              </div>
              <p v-if="!elementList.length" class="rounded-lg border border-dashed border-line bg-surface-raised px-2.5 py-2 text-[11px] leading-relaxed text-muted">
                {{ $tv("Sin elementos libres. El diseño actual usa solo los bloques de arriba.") }}
              </p>
              <div v-else class="space-y-1">
                <div
                  v-for="row in orderedElementRows"
                  :key="row.el.id"
                  class="flex items-center gap-1 rounded-lg border px-1.5 py-1 transition-colors"
                  :class="[selectedElementIds.includes(row.el.id) ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised', row.isChild ? 'ml-3' : '']"
                  :data-testid="`print-element-item-${row.el.id}`"
                >
                  <input
                    type="checkbox"
                    class="h-4 w-4 shrink-0 accent-accent"
                    :checked="row.el.enabled !== false"
                    :aria-label="$tv('Visible')"
                    @change="updateElement(row.el.id, 'enabled', $event.target.checked)"
                  />
                  <button
                    type="button"
                    class="min-w-0 flex-1 truncate text-left text-[11px] font-semibold"
                    :class="row.el.enabled === false ? 'text-muted line-through' : 'text-primary'"
                    :title="elementLabel(row.el)"
                    :data-testid="`print-element-select-${row.el.id}`"
                    @click="selectElement(row.el.id, $event)"
                  >{{ elementLabel(row.el) }}</button>
                  <button v-if="!row.isChild" type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded" :class="row.el.locked ? 'text-warning' : 'text-muted hover:bg-surface hover:text-primary'" :title="row.el.locked ? $tv('Desbloquear') : $tv('Bloquear')" :aria-label="row.el.locked ? $tv('Desbloquear') : $tv('Bloquear')" :aria-pressed="Boolean(row.el.locked)" :data-testid="`print-element-lock-${row.el.id}`" @click="toggleElementLock(row.el.id)"><LockOpen v-if="row.el.locked" class="h-3 w-3" /><Lock v-else class="h-3 w-3" /></button>
                  <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-surface hover:text-primary" :title="$tv('Subir')" :aria-label="$tv('Subir')" @click="moveElement(row.el.id, -1)"><ArrowUp class="h-3 w-3" /></button>
                  <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-surface hover:text-primary" :title="$tv('Bajar')" :aria-label="$tv('Bajar')" @click="moveElement(row.el.id, 1)"><ArrowDown class="h-3 w-3" /></button>
                  <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-surface hover:text-primary" :title="$tv('Duplicar')" :aria-label="$tv('Duplicar')" :data-testid="`print-element-duplicate-${row.el.id}`" @click="duplicateElement(row.el.id)"><Copy class="h-3 w-3" /></button>
                  <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-danger/10 hover:text-danger disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:bg-transparent disabled:hover:text-muted" :disabled="isElementLocked(row.el)" :title="$tv('Eliminar')" :aria-label="$tv('Eliminar')" :data-testid="`print-element-delete-${row.el.id}`" @click="removeElement(row.el.id)"><Trash2 class="h-3 w-3" /></button>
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
                      @click="copyLayoutMenuOpen = !copyLayoutMenuOpen"
                    ><Copy class="h-3 w-3" /> {{ $tv("Copiar diseño") }}</button>
                    <button
                      type="button"
                      class="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1 text-[11px] font-bold text-muted hover:border-accent hover:text-primary"
                      data-testid="print-layout-reset-all"
                      @click="clearLayoutPositions"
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
                      @click="copyLayoutTo(target)"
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
                              @change="updateElement(selectedElement.id, 'enabled', $event.target.checked)"
                            />
                            <span>{{ $tv("Visible") }}</span>
                          </label>
                          <label v-if="!selectedElementParent" class="flex items-center gap-1 text-[11px] font-bold text-muted">
                            <input
                              type="checkbox"
                              :checked="Boolean(selectedElement.locked)"
                              data-testid="print-element-locked"
                              @change="updateElement(selectedElement.id, 'locked', $event.target.checked)"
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
                          @input="updateElement(selectedElement.id, 'text', $event.target.value)"
                        ></textarea>
                      </label>
                      <template v-if="selectedElement.type === 'field'">
                        <label class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                          <span>{{ $tv("Campo de datos") }}</span>
                          <select
                            class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                            :value="selectedElement.field"
                            data-testid="print-element-field"
                            @change="updateElement(selectedElement.id, 'field', $event.target.value)"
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
                              @change="updateElement(selectedElement.id, 'qr_content', $event.target.value)"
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
                              @input="updateElement(selectedElement.id, 'qr_text', $event.target.value)"
                            ></textarea>
                          </label>
                          <div class="grid grid-cols-2 gap-2">
                            <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                              <span>{{ $tv("Alineación") }}</span>
                              <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.align" data-testid="print-element-qr-align" @change="updateElement(selectedElement.id, 'align', $event.target.value)">
                                <option v-for="opt in ELEMENT_ALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                              </select>
                            </label>
                            <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                              <span>{{ $tv("Alineación vertical") }}</span>
                              <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.valign" data-testid="print-element-qr-valign" @change="updateElement(selectedElement.id, 'valign', $event.target.value)">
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
                              @change="updateElement(selectedElement.id, 'qr_ec', $event.target.value)"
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
                            @change="updateElement(selectedElement.id, 'group_layout', $event.target.value)"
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
                            @change="updateElement(selectedElement.id, 'gap_mm', $event.target.value)"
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
                              @click="addElement(childType, selectedElement.id)"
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
                            <input type="number" min="0" :max="selectedElementBounds.w" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.x_mm" data-testid="print-element-geometry-x" @change="updateElementGeometry(selectedElement.id, 'x_mm', $event.target.value)" />
                          </label>
                          <label v-if="selectedElementIsRootOrFree" class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>Y</span>
                            <input type="number" min="0" :max="selectedElementBounds.h" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.y_mm" data-testid="print-element-geometry-y" @change="updateElementGeometry(selectedElement.id, 'y_mm', $event.target.value)" />
                          </label>
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Ancho") }}</span>
                            <input type="number" :min="selectedElementAutoLayout ? 0 : 1" :max="selectedElementBounds.w" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.w_mm" data-testid="print-element-geometry-w" @change="updateElementGeometry(selectedElement.id, 'w_mm', $event.target.value)" />
                          </label>
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Alto") }}</span>
                            <input type="number" :min="selectedElementAutoLayout ? 0 : 0.5" :max="selectedElementBounds.h" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :disabled="selectedElementLocked" :value="selectedElementBox?.h_mm" data-testid="print-element-geometry-h" @change="updateElementGeometry(selectedElement.id, 'h_mm', $event.target.value)" />
                          </label>
                        </div>
                        <div v-if="selectedElementIsRootOrFree" class="grid grid-cols-3 gap-1" data-testid="print-element-quick-position">
                          <button
                            type="button"
                            class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                            :disabled="selectedElementLocked"
                            data-testid="print-element-center-h"
                            @click="centerSelectedElement('h')"
                          >{{ $tv("Centrar horizontal") }}</button>
                          <button
                            type="button"
                            class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                            :disabled="selectedElementLocked"
                            data-testid="print-element-center-v"
                            @click="centerSelectedElement('v')"
                          >{{ $tv("Centrar vertical") }}</button>
                          <button
                            type="button"
                            class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                            :disabled="selectedElementLocked"
                            data-testid="print-element-reset-position"
                            @click="resetSelectedElementPosition"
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
                              @click="moveSelectedElementLayer('front')"
                            >{{ $tv("Traer al frente") }}</button>
                            <button
                              type="button"
                              class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                              :disabled="selectedElementLocked || selectedElementLayerInfo.isBottom"
                              data-testid="print-element-layer-bottom"
                              @click="moveSelectedElementLayer('back')"
                            >{{ $tv("Enviar al fondo") }}</button>
                            <button
                              type="button"
                              class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                              :disabled="selectedElementLocked || selectedElementLayerInfo.isTop"
                              data-testid="print-element-layer-up"
                              @click="moveSelectedElementLayer('forward')"
                            >{{ $tv("Subir una capa") }}</button>
                            <button
                              type="button"
                              class="rounded-lg border border-line bg-surface-raised px-1.5 py-1 text-[10px] font-bold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
                              :disabled="selectedElementLocked || selectedElementLayerInfo.isBottom"
                              data-testid="print-element-layer-down"
                              @click="moveSelectedElementLayer('backward')"
                            >{{ $tv("Bajar una capa") }}</button>
                          </div>
                        </div>
                        <label v-if="!selectedElementParent" class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                          <span>{{ $tv("Mostrar en") }}</span>
                          <select
                            class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary outline-none focus:border-accent"
                            :value="selectedElement.page_scope || 'first'"
                            data-testid="print-element-page-scope"
                            @change="updateElement(selectedElement.id, 'page_scope', $event.target.value)"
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
                            <input type="number" min="5" max="40" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.font_size" data-testid="print-element-font-size" @change="updateElement(selectedElement.id, 'font_size', $event.target.value)" />
                          </label>
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Peso") }}</span>
                            <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.font_weight" data-testid="print-element-font-weight" @change="updateElement(selectedElement.id, 'font_weight', $event.target.value)">
                              <option value="normal">{{ $tv(elementChoiceLabel("normal")) }}</option>
                              <option value="bold">{{ $tv(elementChoiceLabel("bold")) }}</option>
                            </select>
                          </label>
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Alineación") }}</span>
                            <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.align" data-testid="print-element-align" @change="updateElement(selectedElement.id, 'align', $event.target.value)">
                              <option v-for="opt in ELEMENT_ALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                            </select>
                          </label>
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Alineación vertical") }}</span>
                            <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.valign" data-testid="print-element-valign" @change="updateElement(selectedElement.id, 'valign', $event.target.value)">
                              <option v-for="opt in ELEMENT_VALIGN_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                            </select>
                          </label>
                        </div>
                        <div class="flex flex-wrap items-center gap-3 text-[11px] font-bold text-muted">
                          <label class="flex items-center gap-1.5"><input type="checkbox" :checked="selectedElement.font_weight === 'bold'" data-testid="print-element-bold" @change="updateElement(selectedElement.id, 'font_weight', $event.target.checked ? 'bold' : 'normal')" /><span>{{ $tv("Negrita") }}</span></label>
                          <label class="flex items-center gap-1.5"><input type="checkbox" :checked="selectedElement.underline" data-testid="print-element-underline" @change="updateElement(selectedElement.id, 'underline', $event.target.checked)" /><span>{{ $tv("Subrayado") }}</span></label>
                          <label class="flex items-center gap-1.5"><input type="checkbox" :checked="selectedElement.uppercase" data-testid="print-element-uppercase" @change="updateElement(selectedElement.id, 'uppercase', $event.target.checked)" /><span>{{ $tv("Mayúsculas") }}</span></label>
                        </div>
                        <div class="flex items-center gap-2">
                          <span class="text-[11px] font-bold text-muted">{{ $tv("Color del texto") }}</span>
                          <input type="color" class="h-8 w-10 cursor-pointer rounded border border-line bg-surface" :value="selectedElement.color || '#0f172a'" data-testid="print-element-color" @change="updateElement(selectedElement.id, 'color', $event.target.value)" />
                        </div>
                      </div>

                      <div v-if="selectedElement.type === 'line'" class="space-y-2.5 border-t border-line pt-3">
                        <p class="text-[11px] font-bold text-muted">{{ $tv("Línea") }}</p>
                        <div class="grid grid-cols-2 gap-2">
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Estilo") }}</span>
                            <select class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.line_style" data-testid="print-element-line-style" @change="updateElement(selectedElement.id, 'line_style', $event.target.value)">
                              <option v-for="opt in ELEMENT_LINE_STYLE_OPTIONS" :key="opt" :value="opt">{{ $tv(elementChoiceLabel(opt)) }}</option>
                            </select>
                          </label>
                          <label class="flex flex-col gap-1 text-[10px] font-bold text-muted">
                            <span>{{ $tv("Grosor (mm)") }}</span>
                            <input type="number" min="0.1" max="2" step="0.1" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.border_width_mm" data-testid="print-element-line-width" @change="updateElement(selectedElement.id, 'border_width_mm', $event.target.value)" />
                          </label>
                        </div>
                        <div class="flex items-center gap-2">
                          <span class="text-[11px] font-bold text-muted">{{ $tv("Color de línea") }}</span>
                          <input type="color" class="h-8 w-10 cursor-pointer rounded border border-line bg-surface" :value="selectedElement.color || '#0f172a'" data-testid="print-element-line-color" @change="updateElement(selectedElement.id, 'color', $event.target.value)" />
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
                            @change="updateElement(selectedElement.id, 'shape', $event.target.value)"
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
                            @change="updateElement(selectedElement.id, 'corner_radius_mm', $event.target.value)"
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
                              @change="updateElement(selectedElement.id, 'color', $event.target.value)"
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
                              @change="updateElement(selectedElement.id, 'border_width_mm', $event.target.value)"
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
                            @click="updateElement(selectedElement.id, 'flip_h', !selectedElement.flip_h)"
                          >{{ $tv("Voltear horizontal") }}</button>
                          <button
                            type="button"
                            class="rounded-lg border px-2.5 py-1.5 text-[11px] font-bold transition-colors"
                            :class="selectedElement.flip_v ? 'border-accent bg-accent/15 text-primary' : 'border-line bg-surface text-muted hover:border-accent hover:text-primary'"
                            :aria-pressed="Boolean(selectedElement.flip_v)"
                            data-testid="print-element-flip-v"
                            @click="updateElement(selectedElement.id, 'flip_v', !selectedElement.flip_v)"
                          >{{ $tv("Voltear vertical") }}</button>
                        </div>
                      </div>

                      <div class="space-y-2.5 border-t border-line pt-3">
                        <p class="text-[11px] font-bold text-muted">{{ $tv("Fondo y borde") }}</p>
                        <div class="rounded-lg border border-line bg-surface p-2.5">
                          <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                            <input type="checkbox" :checked="Boolean(selectedElement.background_color)" data-testid="print-element-bg-toggle" @change="updateElement(selectedElement.id, 'background_color', $event.target.checked ? '#f8fafc' : '')" />
                            <span>{{ $tv("Color de fondo") }}</span>
                          </label>
                          <input type="color" class="mt-2 h-8 w-full cursor-pointer rounded border border-line bg-surface disabled:opacity-40" :value="selectedElement.background_color || '#ffffff'" :disabled="!selectedElement.background_color" data-testid="print-element-bg-color" @change="updateElement(selectedElement.id, 'background_color', $event.target.value)" />
                        </div>
                        <div v-if="selectedElement.type !== 'line'" class="rounded-lg border border-line bg-surface p-2.5">
                          <label class="flex items-center gap-2 text-[11px] font-bold text-muted">
                            <input type="checkbox" :checked="selectedElement.border" data-testid="print-element-border" @change="updateElement(selectedElement.id, 'border', $event.target.checked)" />
                            <span>{{ $tv("Borde") }}</span>
                          </label>
                          <div class="mt-2 flex items-center gap-1.5">
                            <input type="number" min="0.1" max="2" step="0.1" class="h-8 w-20 rounded-lg border border-line bg-surface px-2 text-xs text-primary disabled:opacity-40" :value="selectedElement.border_width_mm" :disabled="!selectedElement.border" data-testid="print-element-border-width" @change="updateElement(selectedElement.id, 'border_width_mm', $event.target.value)" />
                            <span class="text-[10px] font-normal text-muted">{{ $tv("Grosor (mm)") }}</span>
                            <input type="color" class="h-8 w-9 cursor-pointer rounded border border-line bg-surface disabled:opacity-40" :value="selectedElement.border_color || '#cbd5e1'" :disabled="!selectedElement.border" data-testid="print-element-border-color" @change="updateElement(selectedElement.id, 'border_color', $event.target.value)" />
                          </div>
                        </div>
                        <label v-if="['text', 'field', 'group', 'shape'].includes(selectedElement.type)" class="flex flex-col gap-1 text-[11px] font-bold text-muted">
                          <span>{{ $tv("Relleno interior (mm)") }}</span>
                          <input type="number" min="0" max="8" step="0.5" class="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-primary" :value="selectedElement.padding_mm" data-testid="print-element-padding" @change="updateElement(selectedElement.id, 'padding_mm', $event.target.value)" />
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
                        @click="selectLayoutBlock(block.type)"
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
        <div
          v-if="shortcutsOpen"
          class="absolute inset-0 z-[80] flex items-center justify-center bg-black/45 p-4"
          data-testid="print-shortcuts-overlay"
          @click.self="shortcutsOpen = false"
        >
          <div
            class="max-h-[85vh] w-full max-w-[700px] overflow-y-auto rounded-2xl border border-line bg-surface p-4 shadow-2xl"
            role="dialog"
            aria-modal="true"
            :aria-label="$tv('Atajos de teclado')"
            data-testid="print-shortcuts-panel"
          >
            <div class="flex items-start justify-between gap-3">
              <div>
                <p class="flex items-center gap-1.5 text-sm font-bold text-primary"><Keyboard class="h-4 w-4 text-accent" />{{ $tv("Atajos de teclado") }}</p>
                <p class="mt-1 text-[11px] leading-relaxed text-muted">{{ $tv("Funcionan con el editor abierto; no se activan mientras escribe en un campo.") }}</p>
              </div>
              <button
                type="button"
                class="shrink-0 rounded-lg border border-line bg-surface-raised px-2.5 py-1 text-xs font-bold text-muted hover:border-accent hover:text-primary"
                data-testid="print-shortcuts-close"
                @click="shortcutsOpen = false"
              >{{ $tv("Cerrar") }}</button>
            </div>
            <div class="mt-3 grid gap-3 sm:grid-cols-2">
              <section class="space-y-1 rounded-xl border border-line bg-surface-raised p-2.5">
                <p class="px-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Selección y lienzo") }}</p>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Seleccionar varios elementos") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Shift / Ctrl / Cmd + clic") }}</span>
                </div>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Seleccionar con recuadro en el lienzo") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Shift + arrastrar en el lienzo") }}</span>
                </div>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Desactivar imán temporalmente al arrastrar") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Alt + arrastrar") }}</span>
                </div>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Mover un elemento o ajustar su tamaño") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Arrastrar") }}</span>
                </div>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Restablecer posición del bloque") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Doble clic en el borde") }}</span>
                </div>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Desplazar el lienzo") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Espacio o botón central + arrastrar") }}</span>
                </div>
                <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                  <span class="text-[11px] text-muted">{{ $tv("Zoom de la vista previa") }}</span>
                  <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">{{ $tv("Ctrl / Cmd + rueda") }}</span>
                </div>
              </section>
              <div class="space-y-3">
                <section class="space-y-1 rounded-xl border border-line bg-surface-raised p-2.5">
                  <p class="px-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Mover y editar") }}</p>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Mover 0.5 mm") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">↑ ↓ ← →</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Mover 2.5 mm") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Shift + ↑ ↓ ← →</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Duplicar selección") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + D</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Eliminar selección") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Delete / Backspace</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Cancelar selección") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Esc</span>
                  </div>
                </section>
                <section class="space-y-1 rounded-xl border border-line bg-surface-raised p-2.5">
                  <p class="px-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Historial y vista previa") }}</p>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Deshacer") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + Z</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Rehacer") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + Shift + Z / Y</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Zoom de la vista previa") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + + / -</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Restablecer zoom") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">Ctrl / Cmd + 0</span>
                  </div>
                  <div class="flex items-center justify-between gap-3 rounded-lg bg-surface px-2 py-1.5">
                    <span class="text-[11px] text-muted">{{ $tv("Abrir o cerrar esta ayuda") }}</span>
                    <span class="shrink-0 rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-primary">?</span>
                  </div>
                </section>
              </div>
            </div>
            <p class="mt-3 px-1 text-[10px] leading-relaxed text-muted">{{ $tv("Con varias páginas, use el selector de página de la barra inferior para editar cada una.") }}</p>
          </div>
        </div>
        <div
          v-if="preflightOpen"
          class="absolute right-3 top-12 z-[70] flex max-h-[calc(100%-4.5rem)] w-[min(380px,calc(100%-1.5rem))] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
          data-testid="print-preflight-panel"
          role="dialog"
          aria-modal="false"
          :aria-label="$tv('Revisión previa')"
        >
          <div class="flex items-start justify-between gap-3 border-b border-line p-3">
            <div class="min-w-0">
              <p class="flex items-center gap-1.5 text-sm font-bold text-primary"><ClipboardList class="h-4 w-4 shrink-0 text-accent" />{{ $tv("Revisión previa") }}</p>
              <p class="mt-1 text-[11px] leading-relaxed text-muted">{{ $tv("Comprueba el borrador antes de guardar o publicar.") }}</p>
            </div>
            <button
              type="button"
              class="shrink-0 rounded-lg border border-line bg-surface-raised px-2 py-1 text-xs font-bold text-muted hover:border-accent hover:text-primary"
              data-testid="print-preflight-close"
              @click="preflightOpen = false"
            >{{ $tv("Cerrar") }}</button>
          </div>
          <div class="min-h-0 flex-1 overflow-y-auto p-3">
            <div v-if="!preflightIssues.length" class="flex items-start gap-2 rounded-xl border border-success/30 bg-success/10 p-3 text-xs leading-relaxed text-success" data-testid="print-preflight-empty">
              <Check class="mt-0.5 h-4 w-4 shrink-0" />
              <span>{{ $tv("No se encontraron problemas en el borrador.") }}</span>
            </div>
            <template v-else>
              <div class="mb-2 flex flex-wrap items-center gap-2 text-[11px] font-bold">
                <span v-if="preflightErrorCount" class="rounded-full bg-danger/10 px-2 py-0.5 text-danger">{{ $tv("Errores") }}: {{ preflightErrorCount }}</span>
                <span v-if="preflightWarningCount" class="rounded-full bg-warning/10 px-2 py-0.5 text-warning">{{ $tv("Avisos") }}: {{ preflightWarningCount }}</span>
              </div>
              <div class="space-y-1.5">
                <button
                  v-for="(issue, idx) in preflightIssues"
                  :key="issue.id"
                  type="button"
                  class="flex w-full items-start gap-2 rounded-xl border px-2.5 py-2 text-left transition-colors"
                  :class="issue.severity === 'error' ? 'border-danger/25 bg-danger/5 hover:border-danger/55' : 'border-warning/20 bg-warning/5 hover:border-warning/50'"
                  :data-testid="`print-preflight-issue-${idx}`"
                  @click="focusPreflightIssue(issue)"
                >
                  <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0" :class="issue.severity === 'error' ? 'text-danger' : 'text-warning'" />
                  <span class="min-w-0 flex-1">
                    <span class="block text-[11px] font-bold leading-snug text-primary">{{ $tv(issue.messageKey) }}</span>
                    <span v-if="issue.detail || issue.meta" class="mt-0.5 block truncate text-[10px] text-muted">
                      <template v-if="issue.detail">{{ issue.detail }}</template>
                      <template v-if="issue.detail && issue.meta"> · </template>
                      <template v-if="issue.meta">{{ issue.meta }}</template>
                    </span>
                  </span>
                  <ChevronRight class="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted" />
                </button>
              </div>
              <p class="mt-2.5 px-1 text-[10px] leading-relaxed text-muted">{{ $tv("Haga clic en un problema para localizar y seleccionar el elemento.") }}</p>
            </template>
          </div>
        </div>
      </div>
    </BaseModal>

    <BaseModal
      :visible="Boolean(importReview)"
      :title="$tv('Revisar importación')"
      size="md"
      :z-index="230"
      @update:visible="(v) => { if (!v) cancelImportReview(); }"
    >
      <div v-if="importReview" class="space-y-4" data-testid="print-import-review">
        <div class="min-w-0">
          <p class="truncate text-sm font-bold text-primary" data-testid="print-import-review-title">{{ importReview.title }}</p>
          <p v-if="importReview.fileName" class="mt-0.5 truncate text-[11px] text-muted">{{ importReview.fileName }}</p>
          <p class="mt-1.5 text-xs leading-relaxed text-muted">{{ $tv(importReview.subtitleKey) }}</p>
        </div>
        <div class="grid gap-2 sm:grid-cols-2">
          <div v-for="stat in importReview.stats" :key="stat.key" class="rounded-xl border border-line bg-surface-raised px-3 py-2" data-testid="print-import-review-stat">
            <p class="text-[10px] font-bold text-muted">{{ $tv(stat.key) }}</p>
            <p class="mt-0.5 text-lg font-black text-primary">{{ stat.value }}</p>
          </div>
        </div>
        <div v-if="importReview.fixes?.length" class="rounded-xl border border-warning/25 bg-warning/5 p-3" data-testid="print-import-review-fixes">
          <p class="flex items-center gap-1.5 text-[11px] font-bold text-warning"><AlertTriangle class="h-3.5 w-3.5 shrink-0" />{{ $tv("Correcciones automáticas") }}</p>
          <ul class="mt-1.5 space-y-1">
            <li v-for="(fix, idx) in importReview.fixes" :key="`${fix.key}-${idx}`" class="flex items-start justify-between gap-3 text-[11px] leading-relaxed text-muted">
              <span>{{ $tv(fix.key) }}</span>
              <span v-if="fix.count" class="shrink-0 rounded-full bg-warning/15 px-1.5 py-0.5 text-[10px] font-bold text-warning">{{ fix.count }}</span>
            </li>
          </ul>
        </div>
        <div v-if="importReview.warnings?.length" class="rounded-xl border border-line bg-surface-raised p-3" data-testid="print-import-review-warnings">
          <p class="text-[11px] font-bold text-muted">{{ $tv("Avisos") }}</p>
          <ul class="mt-1.5 space-y-1">
            <li v-for="(warning, idx) in importReview.warnings" :key="`${warning.key}-${idx}`" class="flex items-start justify-between gap-3 text-[11px] leading-relaxed text-muted">
              <span>{{ $tv(warning.key) }}</span>
              <span v-if="warning.count" class="shrink-0 rounded-full bg-surface px-1.5 py-0.5 text-[10px] font-bold text-muted">{{ warning.count }}</span>
            </li>
          </ul>
        </div>
        <div v-if="importReview.items?.length" class="rounded-xl border border-line bg-surface-raised p-3" data-testid="print-import-review-items">
          <p class="text-[11px] font-bold text-muted">{{ $tv("Detalle por formato") }}</p>
          <ul class="mt-1.5 max-h-52 space-y-1 overflow-auto">
            <li
              v-for="(item, idx) in importReview.items"
              :key="`${item.doc_type}-${item.paper}-${item.renderer}-${item.status}-${idx}`"
              class="flex items-center justify-between gap-2 text-[11px] leading-relaxed"
              data-testid="print-import-review-item"
            >
              <span class="min-w-0 truncate text-primary" :title="packageItemLabel(item)">{{ packageItemLabel(item) }}</span>
              <span class="shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-bold" :class="packageActionClass(item.action)">{{ packageActionLabel(item.action) }}</span>
            </li>
          </ul>
        </div>
        <div class="flex justify-end gap-2 pt-1">
          <AppButton variant="secondary" size="sm" :disabled="importReviewBusy" data-testid="print-import-review-cancel" @click="cancelImportReview">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="sm" :loading="importReviewBusy" :disabled="importReviewBusy" data-testid="print-import-review-confirm" @click="confirmImportReview">{{ importReview.kind === "template" ? $tv("Aplicar al borrador") : $tv("Importar") }}</AppButton>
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
import { AlertTriangle, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, BookOpenText, CalendarClock, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronsDownUp, ChevronsUpDown, ClipboardList, Clock, Copy, Download, FileBarChart, FileText, GripVertical, Hand, Keyboard, Lock, LockOpen, Maximize2, Minimize2, MoreHorizontal, Move, Printer, ReceiptText, Redo2, RotateCcw, ShoppingCart, Tag, Trash2, Undo2, Upload, Wallet } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import { printTemplatesApi } from "../api/printTemplates";
import { localize, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { refreshPrintTemplate } from "../composables/usePrintTemplate";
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
import { allocateColumnWidths, dragColumnWidths } from "../utils/print/columnResize";
import { createEditHistory } from "../utils/print/editHistory";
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
const packageImportInput = ref(null);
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
  const scroller = previewScroller(doc);
  previewScrollMemory.context = currentPreviewContext();
  previewScrollMemory.left = 0;
  previewScrollMemory.top = 0;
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
  if (!editorOpen.value || shortcutsOpen.value || importReview.value || isEditableTarget(e.target) || !isSpaceKey(e)) return;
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

const previewScrollMemory = { context: "", left: 0, top: 0 };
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
function loadElementSnippets() {
  try {
    const raw = window.localStorage.getItem(ELEMENT_SNIPPET_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) {
      elementSnippets.value = [];
      return;
    }
    elementSnippets.value = parsed
      .filter((item) => item && typeof item.name === "string" && Array.isArray(item.elements) && item.elements.length)
      .slice(0, ELEMENT_SNIPPET_LIMIT);
  } catch {
    elementSnippets.value = [];
  }
}
function persistElementSnippets() {
  try {
    window.localStorage.setItem(ELEMENT_SNIPPET_STORAGE_KEY, JSON.stringify(elementSnippets.value.slice(0, ELEMENT_SNIPPET_LIMIT)));
  } catch {
    // 本地存储不可用时片段仅在当前会话保留。
  }
}
function saveSelectionAsSnippet() {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  const name = String(snippetName.value || "").trim().slice(0, 30);
  if (!name) {
    showToast(localize("Escriba un nombre para el fragmento"), "error");
    return;
  }
  const selectedIds = new Set(selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : []);
  const selected = elementList.value.filter((el) => el && selectedIds.has(el.id));
  if (!selected.length) {
    showToast(localize("Seleccione al menos un elemento"), "error");
    return;
  }
  const include = new Set();
  const collectWithDescendants = (el) => {
    if (!el || include.has(el.id)) return;
    include.add(el.id);
    if (el.type === "group") {
      for (const child of elementList.value) {
        if (child && child.parent_id === el.id) collectWithDescendants(child);
      }
    }
  };
  for (const el of selected) {
    // 父元素已选中时由父级闭包一并保存，避免重复。
    if (el.parent_id && selectedIds.has(el.parent_id)) continue;
    collectWithDescendants(el);
  }
  const includedIds = include;
  const snapshot = elementList.value
    .filter((el) => el && includedIds.has(el.id))
    .map((el) => {
      const copy = JSON.parse(JSON.stringify(el));
      // 仅选中的子元素若未包含父容器，保存为独立元素插回页面，避免父引用丢失。
      if (copy.parent_id && !includedIds.has(copy.parent_id)) copy.parent_id = "";
      return copy;
    });
  if (!snapshot.length) return;
  const snippet = {
    id: `sn_${Date.now().toString(36)}_${Math.floor(Math.random() * 1000)}`,
    name,
    elements: snapshot,
  };
  elementSnippets.value = [snippet, ...elementSnippets.value].slice(0, ELEMENT_SNIPPET_LIMIT);
  persistElementSnippets();
  snippetName.value = "";
  showToast(localize("Fragmento guardado"));
}
function deleteSnippet(id) {
  elementSnippets.value = elementSnippets.value.filter((item) => item && item.id !== id);
  persistElementSnippets();
}
const SNIPPET_EXPORT_FORMAT = "nova-print-element-snippets";
function exportElementSnippets() {
  if (!elementSnippets.value.length) return;
  const payload = {
    format: SNIPPET_EXPORT_FORMAT,
    version: 1,
    exported_at: new Date().toISOString(),
    snippets: elementSnippets.value,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "print-layout-snippets.json";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function pickSnippetImportFile() {
  snippetImportInput.value?.click();
}
const IMPORT_ELEMENT_ID_RE = /^[a-zA-Z][a-zA-Z0-9_-]{0,39}$/;
function importElementContext() {
  const defaults = { ...ELEMENT_FALLBACK_DEFAULTS, ...(elementMeta.value?.defaults || {}) };
  return {
    defaults,
    typeKeys: new Set(elementTypeDefs.value.map((item) => item.key)),
    fieldKeys: new Set(elementFieldDefs.value.map((item) => item.key)),
    allowedKeys: new Set(["id", "type", "field", ...Object.keys(defaults)]),
  };
}
function makeImportElementId(type, used) {
  const stem = `el_${String(type || "el").replace(/[^a-zA-Z0-9_]/g, "")}_imp`.slice(0, 32);
  let seq = 1;
  let candidate = "";
  do {
    candidate = `${stem}_${seq}`.slice(0, 40);
    seq += 1;
  } while (used.has(candidate));
  return candidate;
}
function addImportFix(map, key, count = 1) {
  if (!count) return;
  map[key] = (map[key] || 0) + count;
}
function importFixesToArray(map) {
  return Object.entries(map || {}).map(([key, count]) => ({ key, count }));
}
function coerceImportBoolean(value, fallback) {
  if (typeof value === "boolean") return value;
  if (value === "true" || value === 1) return true;
  if (value === "false" || value === 0) return false;
  return fallback;
}
function normalizeImportElements(raw) {
  const fixes = {};
  if (!Array.isArray(raw)) {
    return { elements: [], fixes, invalidList: raw !== undefined && raw !== null };
  }
  const { defaults, typeKeys, fieldKeys, allowedKeys } = importElementContext();
  const cleaned = [];
  const used = new Set();
  for (const entry of raw) {
    if (!entry || typeof entry !== "object" || Array.isArray(entry) || !typeKeys.has(String(entry.type || ""))) {
      addImportFix(fixes, "Se omitieron elementos inválidos");
      continue;
    }
    const copy = JSON.parse(JSON.stringify(entry));
    let unknownFields = 0;
    for (const key of Object.keys(copy)) {
      if (!allowedKeys.has(key)) {
        delete copy[key];
        unknownFields += 1;
      }
    }
    addImportFix(fixes, "Se omitieron campos desconocidos", unknownFields);
    const type = String(copy.type);
    copy.type = type;
    let id = typeof copy.id === "string" ? copy.id.trim() : "";
    if (!IMPORT_ELEMENT_ID_RE.test(id)) {
      id = makeImportElementId(type, used);
      addImportFix(fixes, "Se corrigieron ID inválidos");
    } else if (used.has(id)) {
      id = makeImportElementId(type, used);
      addImportFix(fixes, "Se renombraron ID duplicados");
    }
    copy.id = id;
    used.add(id);
    if (type === "field") {
      const field = typeof copy.field === "string" ? copy.field.trim() : "";
      if (!fieldKeys.has(field)) {
        const fallbackField = elementFieldDefs.value[0]?.key;
        if (!fallbackField) {
          addImportFix(fixes, "Se omitieron elementos inválidos");
          used.delete(id);
          continue;
        }
        copy.field = fallbackField;
        addImportFix(fixes, "Se corrigieron campos de datos desconocidos");
      } else {
        copy.field = field;
      }
    } else {
      copy.field = "";
    }
    for (const [key, fallback] of Object.entries(defaults)) {
      if (copy[key] === undefined || copy[key] === null) copy[key] = JSON.parse(JSON.stringify(fallback));
    }
    let rangeFix = false;
    for (const key of ["x_mm", "y_mm", "w_mm", "h_mm"]) {
      const num = Number(copy[key]);
      const fallback = Number(defaults[key]);
      if (!Number.isFinite(num) || num < 0) {
        copy[key] = Number.isFinite(fallback) && fallback >= 0 ? Math.round(fallback * 10) / 10 : 0;
        rangeFix = true;
      } else {
        copy[key] = Math.round(num * 10) / 10;
      }
    }
    const fontSize = Number(copy.font_size);
    if (!Number.isFinite(fontSize) || fontSize < 5 || fontSize > 40) {
      const fallback = Number(defaults.font_size);
      copy.font_size = Number.isFinite(fallback) ? Math.min(40, Math.max(5, fallback)) : 10;
      rangeFix = true;
    } else {
      copy.font_size = Math.round(fontSize * 10) / 10;
    }
    const padding = Number(copy.padding_mm);
    if (!Number.isFinite(padding) || padding < 0 || padding > 8) {
      const fallback = Number(defaults.padding_mm);
      copy.padding_mm = Number.isFinite(fallback) ? Math.min(8, Math.max(0, fallback)) : 0;
      rangeFix = true;
    }
    for (const key of ["enabled", "locked", "flip_h", "flip_v", "underline", "uppercase", "border"]) {
      const expected = Boolean(defaults[key]);
      const next = coerceImportBoolean(copy[key], expected);
      if (next !== copy[key]) rangeFix = true;
      copy[key] = next;
    }
    copy.parent_id = typeof copy.parent_id === "string" ? copy.parent_id.trim() : "";
    addImportFix(fixes, "Se corrigieron valores fuera de rango", rangeFix ? 1 : 0);
    cleaned.push(copy);
  }
  const byId = new Map(cleaned.map((el) => [el.id, el]));
  let parentFixes = 0;
  for (const el of cleaned) {
    if (el.type === "group" && el.parent_id) {
      el.parent_id = "";
      parentFixes += 1;
    }
  }
  for (const el of cleaned) {
    const pid = String(el.parent_id || "").trim();
    if (!pid) {
      el.parent_id = "";
      continue;
    }
    const parent = byId.get(pid);
    if (!parent || parent.id === el.id || parent.type !== "group" || parent.parent_id) {
      el.parent_id = "";
      parentFixes += 1;
    } else {
      el.parent_id = pid;
    }
  }
  addImportFix(fixes, "Se limpiaron referencias de contenedor inválidas", parentFixes);
  return { elements: cleaned, fixes, invalidList: false };
}
function normalizeImportedSnippets(raw) {
  const list = Array.isArray(raw) ? raw : Array.isArray(raw?.snippets) ? raw.snippets : null;
  if (!list) return { errorKey: "Archivo de fragmentos inválido", fixes: [] };
  const fixes = {};
  const now = Date.now().toString(36);
  const items = [];
  list.forEach((item, index) => {
    if (!item || typeof item !== "object" || Array.isArray(item) || typeof item.name !== "string") {
      addImportFix(fixes, "Se omitieron fragmentos inválidos");
      return;
    }
    const name = item.name.trim().slice(0, 30);
    if (!name || !Array.isArray(item.elements)) {
      addImportFix(fixes, "Se omitieron fragmentos inválidos");
      return;
    }
    const normalized = normalizeImportElements(item.elements);
    for (const [key, count] of Object.entries(normalized.fixes)) addImportFix(fixes, key, count);
    if (!normalized.elements.length) {
      addImportFix(fixes, "Se omitieron fragmentos inválidos");
      return;
    }
    items.push({
      id: `sn_imp_${now}_${index}_${Math.random().toString(36).slice(2, 6)}`,
      name,
      elements: normalized.elements,
    });
  });
  if (!items.length) return { errorKey: "Archivo de fragmentos inválido", fixes: importFixesToArray(fixes) };
  return { items, fixes: importFixesToArray(fixes) };
}
async function onSnippetImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed) && parsed.format && parsed.format !== SNIPPET_EXPORT_FORMAT) {
      showToast(localize("Archivo de fragmentos inválido"), "error");
      return;
    }
    const inspected = normalizeImportedSnippets(parsed);
    if (inspected.errorKey) {
      showToast(localize(inspected.errorKey), "error");
      return;
    }
    const existingSignatures = new Set(
      elementSnippets.value.map((item) => `${item.name}::${JSON.stringify(item.elements || [])}`),
    );
    let duplicateCount = 0;
    const fresh = [];
    for (const item of inspected.items) {
      const signature = `${item.name}::${JSON.stringify(item.elements)}`;
      if (existingSignatures.has(signature)) {
        duplicateCount += 1;
        continue;
      }
      existingSignatures.add(signature);
      fresh.push(item);
    }
    const capacity = Math.max(0, ELEMENT_SNIPPET_LIMIT - elementSnippets.value.length);
    const accepted = fresh.slice(0, capacity);
    const overflowCount = fresh.length - accepted.length;
    if (!accepted.length) {
      if (duplicateCount === inspected.items.length && !overflowCount) {
        showToast(localize("No hay fragmentos nuevos para importar"));
        return;
      }
      if (overflowCount > 0) {
        showToast(localize("La biblioteca de fragmentos está completa"), "error");
        return;
      }
      showToast(localize("Archivo de fragmentos inválido"), "error");
      return;
    }
    const fixes = [...inspected.fixes];
    if (duplicateCount) fixes.push({ key: "Se omitieron fragmentos duplicados", count: duplicateCount });
    if (overflowCount) fixes.push({ key: "Fragmentos omitidos por límite", count: overflowCount });
    importReview.value = {
      kind: "snippets",
      fileName: file.name || "",
      title: localize("Importar fragmentos"),
      subtitleKey: "Revise el resumen antes de agregar los fragmentos a su biblioteca local.",
      stats: [
        { key: "Fragmentos nuevos", value: accepted.length },
        { key: "Fragmentos omitidos", value: inspected.items.length - accepted.length },
      ],
      fixes,
      warnings: [],
      pendingSnippets: accepted,
    };
  } catch {
    showToast(localize("Archivo de fragmentos inválido"), "error");
  } finally {
    if (event?.target) event.target.value = "";
  }
}
function insertSnippet(snippetId) {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  if (!elementsAvailable.value) return;
  const snippet = elementSnippets.value.find((item) => item && item.id === snippetId);
  if (!snippet || !Array.isArray(snippet.elements) || !snippet.elements.length) return;
  if (elementList.value.length + snippet.elements.length > elementLimit.value) {
    showToast(`${localize("Máximo de elementos")}: ${elementLimit.value}`, "error");
    return;
  }
  const idMap = new Map();
  for (const saved of snippet.elements) {
    if (!saved || !saved.id || !saved.type) continue;
    idMap.set(saved.id, nextElementId(saved.type));
  }
  const created = [];
  const content = a4ContentSize.value;
  for (const saved of snippet.elements) {
    if (!saved || !idMap.has(saved.id)) continue;
    const copy = JSON.parse(JSON.stringify(saved));
    copy.id = idMap.get(saved.id);
    const savedParent = saved.parent_id && idMap.has(saved.parent_id) ? idMap.get(saved.parent_id) : "";
    copy.parent_id = savedParent;
    copy.locked = false;
    if (!savedParent && previewPageCount.value > 1 && previewEditPage.value > 1) {
      copy.page_scope = previewEditPage.value >= previewPageCount.value ? "last" : "all";
    }
    if (!savedParent) {
      const w = Math.max(1, Number(copy.w_mm) || 1);
      const h = Math.max(0.5, Number(copy.h_mm) || 0.5);
      copy.x_mm = Math.max(0, Math.min(Math.max(0, content.w - w), (Number(copy.x_mm) || 0) + 6));
      copy.y_mm = Math.max(0, Math.min(Math.max(0, content.h - h), (Number(copy.y_mm) || 0) + 6));
    }
    created.push(copy);
  }
  if (!created.length) return;
  draft.value.elements.push(...created);
  const roots = created.filter((el) => !el.parent_id);
  selectedLayoutBlock.value = "";
  setElementSelection(roots.map((el) => el.id), roots[0]?.id || created[0].id);
  activateElementLayout();
  invalidatePreview();
  showToast(localize("Fragmento insertado"));
}
function alignSelectedElements(mode) {
  const items = selectedElements.value.filter((el) => el && !isElementLocked(el));
  if (items.length < 2) return;
  const groups = new Map();
  for (const el of items) {
    const key = el.parent_id || "";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(el);
  }
  let changed = false;
  for (const [parentId, group] of groups) {
    if (group.length < 2) continue;
    const bounds = parentId ? elementBoundsFor(group[0]) : { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
    const boxes = group.map((el) => ({
      el,
      x: Number(el.x_mm) || 0,
      y: Number(el.y_mm) || 0,
      w: Math.max(1, Number(el.w_mm) || 1),
      h: Math.max(0.5, Number(el.h_mm) || 0.5),
    }));
    const minX = Math.min(...boxes.map((b) => b.x));
    const maxX = Math.max(...boxes.map((b) => b.x + b.w));
    const minY = Math.min(...boxes.map((b) => b.y));
    const maxY = Math.max(...boxes.map((b) => b.y + b.h));
    const centerX = (minX + maxX) / 2;
    const centerY = (minY + maxY) / 2;
    for (const b of boxes) {
      let nx = b.x;
      let ny = b.y;
      if (mode === "left") nx = minX;
      else if (mode === "hcenter") nx = centerX - b.w / 2;
      else if (mode === "right") nx = maxX - b.w;
      else if (mode === "top") ny = minY;
      else if (mode === "vcenter") ny = centerY - b.h / 2;
      else if (mode === "bottom") ny = maxY - b.h;
      nx = roundLayoutHalf(Math.max(0, Math.min(Math.max(0, bounds.w - b.w), nx)));
      ny = roundLayoutHalf(Math.max(0, Math.min(Math.max(0, bounds.h - b.h), ny)));
      if (nx !== b.x || ny !== b.y) {
        b.el.x_mm = nx;
        b.el.y_mm = ny;
        changed = true;
      }
    }
  }
  if (changed) invalidatePreview();
}
function distributeSelectedElements(axis) {
  const items = selectedElements.value.filter((el) => el && !isElementLocked(el));
  if (items.length < 3) return;
  const groups = new Map();
  for (const el of items) {
    const key = el.parent_id || "";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(el);
  }
  let changed = false;
  for (const [parentId, group] of groups) {
    if (group.length < 3) continue;
    const bounds = parentId ? elementBoundsFor(group[0]) : { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
    const horizontal = axis === "h";
    const boxes = group
      .map((el) => ({
        el,
        x: Number(el.x_mm) || 0,
        y: Number(el.y_mm) || 0,
        w: Math.max(1, Number(el.w_mm) || 1),
        h: Math.max(0.5, Number(el.h_mm) || 0.5),
      }))
      .sort((a, b) => (horizontal ? a.x - b.x : a.y - b.y));
    const first = boxes[0];
    const last = boxes[boxes.length - 1];
    const start = horizontal ? first.x : first.y;
    const end = horizontal ? last.x + last.w : last.y + last.h;
    const totalSize = boxes.reduce((sum, b) => sum + (horizontal ? b.w : b.h), 0);
    const gap = (end - start - totalSize) / (boxes.length - 1);
    let cursor = start;
    for (const b of boxes) {
      const nextPos = roundLayoutHalf(cursor);
      if (horizontal) {
        b.el.x_mm = Math.max(0, Math.min(Math.max(0, bounds.w - b.w), nextPos));
        cursor += b.w + gap;
      } else {
        b.el.y_mm = Math.max(0, Math.min(Math.max(0, bounds.h - b.h), nextPos));
        cursor += b.h + gap;
      }
      changed = true;
    }
  }
  if (changed) invalidatePreview();
}
function setSelectedElementsLocked(locked) {
  let changed = false;
  for (const el of selectedElements.value) {
    if (!el) continue;
    if (el.locked !== Boolean(locked)) {
      el.locked = Boolean(locked);
      changed = true;
    }
  }
  if (changed) invalidatePreview();
}
function removeSelectedElements() {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  const selected = selectedElements.value.filter((el) => el && !isElementLocked(el));
  if (!selected.length) {
    showToast(localize("El elemento está bloqueado. Desbloquéelo antes de eliminarlo."), "error");
    return;
  }
  const removeIds = new Set();
  const collect = (el) => {
    if (!el || removeIds.has(el.id)) return;
    removeIds.add(el.id);
    if (el.type === "group") {
      for (const child of elementList.value) {
        if (child && child.parent_id === el.id) collect(child);
      }
    }
  };
  for (const el of selected) collect(el);
  draft.value.elements = elementList.value.filter((el) => el && !removeIds.has(el.id));
  selectedLayoutBlock.value = "";
  clearElementSelection();
  invalidatePreview();
}
function elementCanFreeMove(el) {
  if (!el || isElementLocked(el)) return false;
  if (!el.parent_id) return true;
  const parent = elementList.value.find((item) => item && item.id === el.parent_id);
  return Boolean(parent && (parent.group_layout || "free") === "free");
}
function moveSelectedElementLayer(mode) {
  if (!draft.value || !Array.isArray(draft.value.elements) || !selectedElement.value) return;
  const el = selectedElement.value;
  if (isElementLocked(el)) return;
  const parentId = el.parent_id || "";
  const siblings = elementList.value.filter((item) => item && (item.parent_id || "") === parentId);
  const pos = siblings.findIndex((item) => item.id === el.id);
  if (pos < 0) return;
  let target = pos;
  if (mode === "front") target = siblings.length - 1;
  else if (mode === "back") target = 0;
  else if (mode === "forward") target = Math.min(siblings.length - 1, pos + 1);
  else if (mode === "backward") target = Math.max(0, pos - 1);
  if (target === pos) return;
  const arr = draft.value.elements;
  const idxA = arr.indexOf(el);
  const idxB = arr.indexOf(siblings[target]);
  if (idxA < 0 || idxB < 0) return;
  [arr[idxA], arr[idxB]] = [arr[idxB], arr[idxA]];
  invalidatePreview();
}
function centerSelectedElement(axis) {
  const el = selectedElement.value;
  if (!el || isElementLocked(el) || !selectedElementIsRootOrFree.value) return;
  const bounds = elementBoundsFor(el);
  if (axis === "h") {
    const w = Math.max(1, Math.min(bounds.w, Number(el.w_mm) || 1));
    const next = Math.round((Math.max(0, bounds.w - w) / 2) * 10) / 10;
    if (next === (Number(el.x_mm) || 0)) return;
    el.x_mm = next;
  } else {
    const h = Math.max(0.5, Math.min(bounds.h, Number(el.h_mm) || 0.5));
    const next = Math.round((Math.max(0, bounds.h - h) / 2) * 10) / 10;
    if (next === (Number(el.y_mm) || 0)) return;
    el.y_mm = next;
  }
  invalidatePreview();
}
function resetSelectedElementPosition() {
  const el = selectedElement.value;
  if (!el || isElementLocked(el) || !selectedElementIsRootOrFree.value) return;
  if ((Number(el.x_mm) || 0) === 0 && (Number(el.y_mm) || 0) === 0) return;
  el.x_mm = 0;
  el.y_mm = 0;
  invalidatePreview();
}
function duplicateSelectedElements() {
  if (!draft.value || !Array.isArray(draft.value.elements)) return false;
  const selected = selectedElements.value;
  if (!selected.length) return false;
  const selectedIds = new Set(selected.map((el) => el.id));
  const roots = selected.filter((el) => !el.parent_id || !selectedIds.has(el.parent_id));
  const inserts = [];
  const copyRoots = [];
  const cloneOne = (source, parentId, offset) => {
    const copy = JSON.parse(JSON.stringify(source));
    copy.id = nextElementId(source.type);
    copy.parent_id = parentId || "";
    copy.locked = false;
    if (offset) {
      const bounds = elementBoundsFor(source);
      const w = Math.max(1, Number(copy.w_mm) || 1);
      const h = Math.max(0.5, Number(copy.h_mm) || 0.5);
      copy.x_mm = Math.round(Math.max(0, Math.min(Math.max(0, bounds.w - w), (Number(copy.x_mm) || 0) + 4)) * 10) / 10;
      copy.y_mm = Math.round(Math.max(0, Math.min(Math.max(0, bounds.h - h), (Number(copy.y_mm) || 0) + 4)) * 10) / 10;
    }
    return copy;
  };
  const cloneTree = (source, parentId, offset) => {
    const copy = cloneOne(source, parentId, offset);
    inserts.push(copy);
    if (source.type === "group") {
      for (const child of elementList.value.filter((el) => el && el.parent_id === source.id)) {
        cloneTree(child, copy.id, false);
      }
    }
    return copy;
  };
  for (const source of roots) {
    if (!source) continue;
    const copy = cloneTree(source, source.parent_id || "", true);
    copyRoots.push(copy);
  }
  if (!inserts.length) return false;
  if (elementList.value.length + inserts.length > elementLimit.value) {
    showToast(`${localize("Máximo de elementos")}: ${elementLimit.value}`, "error");
    return false;
  }
  const lastIndex = elementList.value.reduce((max, el, index) => (el && roots.some((root) => root.id === el.id) ? index : max), 0);
  elementList.value.splice(lastIndex + 1, 0, ...inserts);
  flushElementNudgeTimer();
  selectedLayoutBlock.value = "";
  setElementSelection(copyRoots.map((el) => el.id), copyRoots[copyRoots.length - 1]?.id || copyRoots[0]?.id || "");
  invalidatePreview();
  return true;
}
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
  const landscape = orientationSupported.value && draft.value?.orientation === "landscape";
  const pageW = landscape ? 297 : 210;
  const pageH = landscape ? 210 : 297;
  return {
    w: Math.max(20, pageW - 2 * margin),
    h: Math.max(20, pageH - margin - 34),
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
  invalidatePreview();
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
  invalidatePreview();
}

function resetLayoutStyle() {
  const type = selectedLayoutBlock.value;
  const box = type ? layoutBox(type) : null;
  if (!box) return;
  for (const key of LAYOUT_STYLE_KEYS) delete box[key];
  invalidatePreview();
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
    invalidatePreview();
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
      invalidatePreview();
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
    invalidatePreview();
    return;
  }
  removeLayoutBox(type);
  invalidatePreview();
}

function toggleLayout() {
  if (!layoutMode.value) {
    previewEditPage.value = 1;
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
    clearElementSelection();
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
  invalidatePreview();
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

function mergeKnownImportObject(source, defaults, fixesMap) {
  const result = JSON.parse(JSON.stringify(defaults || {}));
  if (!source || typeof source !== "object" || Array.isArray(source)) return result;
  let unknown = 0;
  for (const [key, value] of Object.entries(source)) {
    if (!(key in result)) {
      unknown += 1;
      continue;
    }
    const fallback = result[key];
    if (typeof fallback === "boolean") {
      const next = coerceImportBoolean(value, fallback);
      if (next !== value) addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
      result[key] = next;
    } else if (typeof fallback === "number") {
      const num = Number(value);
      if (Number.isFinite(num)) result[key] = num;
      else {
        addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
        result[key] = fallback;
      }
    } else if (typeof fallback === "string") {
      result[key] = String(value ?? "");
    } else {
      result[key] = JSON.parse(JSON.stringify(value));
    }
  }
  addImportFix(fixesMap, "Se omitieron campos desconocidos", unknown);
  return result;
}

function normalizeImportedBody(raw) {
  const source = raw && typeof raw === "object" && raw.body && typeof raw.body === "object" ? raw.body : raw;
  if (!source || typeof source !== "object" || Array.isArray(source) || !Array.isArray(source.blocks)) {
    return { errorKey: "Archivo JSON inválido: falta la lista de bloques (blocks)." };
  }
  const fixesMap = {};
  const blockDefsMap = blockDefs.value || {};
  const allowedBlockSet = new Set(Object.keys(blockDefsMap));
  const seenBlocks = new Set();
  const blocks = [];
  let droppedBlocks = 0;
  let duplicateBlocks = 0;
  for (const block of source.blocks) {
    const type = block && typeof block === "object" && typeof block.type === "string" ? block.type : "";
    if (!type || (allowedBlockSet.size && !allowedBlockSet.has(type))) {
      droppedBlocks += 1;
      continue;
    }
    if (seenBlocks.has(type)) {
      duplicateBlocks += 1;
      continue;
    }
    seenBlocks.add(type);
    let enabled = true;
    if (block.enabled !== undefined) {
      enabled = coerceImportBoolean(block.enabled, true);
      if (enabled !== block.enabled) addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
    }
    blocks.push({
      type,
      enabled,
      options: block.options && typeof block.options === "object" && !Array.isArray(block.options)
        ? JSON.parse(JSON.stringify(block.options))
        : {},
    });
  }
  addImportFix(fixesMap, "Se omitieron bloques inválidos", droppedBlocks);
  addImportFix(fixesMap, "Se omitieron bloques duplicados", duplicateBlocks);
  if (!blocks.length) {
    return { errorKey: "Archivo JSON inválido: falta la lista de bloques (blocks).", fixes: importFixesToArray(fixesMap) };
  }
  const body = { schema: source.schema ?? 1, blocks };
  if (source.paper_size && typeof source.paper_size === "object") {
    const width = Number(source.paper_size.width_mm);
    const height = Number(source.paper_size.height_mm);
    if (Number.isFinite(width) && width > 0 && Number.isFinite(height) && height > 0) {
      body.paper_size = { width_mm: Math.round(width * 10) / 10, height_mm: Math.round(height * 10) / 10 };
    } else {
      addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
    }
  }
  const settingsDefaults = meta.value?.template_settings?.defaults || { copies: 1, hide_empty_blocks: false };
  body.settings = mergeKnownImportObject(source.settings, settingsDefaults, fixesMap);
  if (family.value === "label") {
    const layoutDefaults = meta.value?.label_layout?.defaults || {};
    body.layout = mergeKnownImportObject(source.layout, layoutDefaults, fixesMap);
  }
  if (orientationSupported.value) {
    const rawOrientation = source.orientation;
    const validOrientation = rawOrientation === "portrait" || rawOrientation === "landscape";
    body.orientation = validOrientation ? rawOrientation : orientationDefault.value;
    if (rawOrientation !== undefined && !validOrientation) {
      addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
    }
  } else if (source.orientation !== undefined) {
    addImportFix(fixesMap, "Se omitieron campos desconocidos", 1);
  }
  if (source.positions && typeof source.positions === "object" && !Array.isArray(source.positions)) {
    body.positions = JSON.parse(JSON.stringify(source.positions));
  }
  if (source.elements !== undefined) {
    if (!elementsAvailable.value) {
      const droppedCount = Array.isArray(source.elements) ? Math.max(1, source.elements.length) : 1;
      addImportFix(fixesMap, "Se omitieron elementos no admitidos para este documento", droppedCount);
    } else {
      const normalizedElements = normalizeImportElements(source.elements);
      for (const [key, count] of Object.entries(normalizedElements.fixes)) addImportFix(fixesMap, key, count);
      if (normalizedElements.invalidList) addImportFix(fixesMap, "Se omitieron elementos inválidos");
      if (normalizedElements.elements.length > elementLimit.value) {
        return {
          errorKey: "El archivo supera el límite de elementos",
          errorDetail: `${normalizedElements.elements.length}/${elementLimit.value}`,
          fixes: importFixesToArray(fixesMap),
        };
      }
      if (normalizedElements.elements.length) body.elements = normalizedElements.elements;
    }
  }
  ensureBodyColumns(body, current.value?.doc_type);
  return { body, fixes: importFixesToArray(fixesMap) };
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
const PACKAGE_ACTION_KEYS = {
  create: "Nuevo",
  update: "Se actualizará",
  skip: "Sin cambios",
};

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

function packageActionClass(action) {
  if (action === "create") return "bg-success/15 text-success";
  if (action === "update") return "bg-warning/15 text-warning";
  return "bg-surface text-muted";
}

function pickPackageImportFile() {
  if (exportingPackage.value || previewingPackage.value) return;
  packageImportInput.value?.click();
}

function downloadJsonPayload(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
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
      await loadList();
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
  if ((base.orientation || "") !== (next.orientation || "")) {
    rows.push({
      label: "orientation",
      from: String(base.orientation || "portrait"),
      to: String(next.orientation || "portrait"),
    });
  }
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
  // 与后端 full_bottom 规则一致：明细块底部不能超过画布内容区，超出部分不参与第一页容量。
  const firstCapacity = Math.min(boxRect.height, canvasRect.bottom - boxRect.top);
  const headRow = table.querySelector("thead tr");
  const headerHeight = headRow ? headRow.getBoundingClientRect().height : 0;
  const rowHeights = rows.map((row) => row.getBoundingClientRect().height);
  // 留 2px 边框/子像素余量，避免拆分后第一页表格刚好压线被判为超框。
  const rowsPerPage = Number(items.getAttribute("data-rows-per-page")) || 0;
  const plan = paginateItemRows(
    rowHeights,
    headerHeight,
    Math.max(1, firstCapacity - 2),
    Math.max(1, canvasRect.height - 2),
    rowsPerPage,
  );
  if (!plan.laterCounts.length) return false;
  const totalPages = 1 + plan.laterCounts.length;
  const baseCustomLayer = canvas.querySelector(".custom-el-layer");
  const rootScopeById = new Map();
  for (const el of draft.value?.elements || []) {
    if (!el || !el.id || el.parent_id || el.enabled === false) continue;
    rootScopeById.set(el.id, ["first", "all", "last"].includes(el.page_scope) ? el.page_scope : "first");
  }
  const customLayerForPage = (pageIndex) => {
    if (!baseCustomLayer) return null;
    const layer = baseCustomLayer.cloneNode(true);
    for (const node of Array.from(layer.children)) {
      if (!node.classList?.contains("custom-el")) continue;
      const scope =
        node.getAttribute("data-element-scope") ||
        rootScopeById.get(node.getAttribute("data-element-id") || "") ||
        "first";
      const visible =
        scope === "all" ||
        (scope === "first" && pageIndex === 0) ||
        (scope === "last" && pageIndex === totalPages - 1);
      if (!visible) node.remove();
    }
    return layer;
  };
  if (baseCustomLayer) baseCustomLayer.replaceWith(customLayerForPage(0));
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
    const laterCustomLayer = customLayerForPage(pageIdx + 1);
    if (laterCustomLayer && laterCustomLayer.children.length) laterCanvas.appendChild(laterCustomLayer);
    if (firstStage && firstPaperPage) {
      // 订单类 A5/Letter 预览：沿用逻辑 A4 画布的缩放舞台与页面容器。
      const stage = firstStage.cloneNode(false);
      const paperPage = firstPaperPage.cloneNode(false);
      const pageFrame = firstPaperPage.querySelector(".page-frame");
      if (pageFrame) paperPage.appendChild(pageFrame.cloneNode(true));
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
  const labels = Array.from(viewport.querySelectorAll("[data-page-label]"));
  labels.forEach((label, idx) => {
    label.textContent = `Página ${idx + 1} / ${totalPages}`;
  });
  return true;
}

function fitPositionedBlocks(doc) {
  const canvas = doc.querySelector(".pdf-canvas.positioned");
  const win = doc.defaultView;
  if (!canvas || !win) return;
  const px = (value) => Number.parseFloat(value) || 0;
  for (const el of canvas.querySelectorAll(".pdf-block")) {
    if (el.getAttribute("data-block-type") === "items") continue;
    const fit = Array.from(el.children).find((child) => child.classList?.contains("pdf-fit"));
    if (!fit) continue;
    fit.style.transform = "none";
    const cs = win.getComputedStyle(el);
    const padX = px(cs.paddingLeft) + px(cs.paddingRight);
    const padY = px(cs.paddingTop) + px(cs.paddingBottom);
    const availW = Math.max(1, el.clientWidth - padX);
    const availH = Math.max(1, el.clientHeight - padY);
    const naturalW = Math.max(1, el.scrollWidth - padX);
    const naturalH = Math.max(1, el.scrollHeight - padY);
    const scale = Math.min(1, availW / naturalW, availH / naturalH);
    if (scale < 0.995) {
      fit.style.transform = `scale(${scale.toFixed(4)})`;
      el.dataset.fitScale = scale.toFixed(4);
    } else {
      delete el.dataset.fitScale;
    }
  }
}

function refreshPreviewOverflow(doc) {
  let count = 0;
  const overflowBlockTypes = [];
  const warningText = localize("Excede el bloque");
  for (const el of doc.querySelectorAll(".pdf-canvas.positioned .pdf-block")) {
    const scaled = Number(el.dataset.fitScale || 1) < 0.995;
    const overflow = scaled || el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
    el.classList.toggle("is-overflowing", overflow);
    let badge = Array.from(el.children).find((child) => child.classList?.contains("block-warning"));
    if (overflow) {
      count += 1;
      const blockType = el.getAttribute("data-block-type") || "";
      if (blockType && !overflowBlockTypes.includes(blockType)) overflowBlockTypes.push(blockType);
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
function onPreviewLoad() {
  if (previewCleanup) {
    previewCleanup();
    previewCleanup = null;
  }
  const doc = previewFrame.value?.contentDocument;
  if (!doc) return;
  previewOverflow.value = 0;
  previewOverflowBlockTypes.value = [];
  syncPanCursor();
  const blocks = Array.from(doc.querySelectorAll("[data-block-type]"));
  if (!blocks.length) {
    bindPreviewScroll(doc);
    return;
  }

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
    body.is-layout-editing .custom-el-layer { z-index: 20; }
    body.is-layout-editing .col-resize-handle { display: none; }
    body.is-layout-editing [data-block-type] { cursor: move !important; }
    body.is-layout-editing [data-block-type]:hover { outline-color: transparent; }
    .layout-frame {
      position: absolute; pointer-events: none; box-sizing: border-box;
      border: 1px dashed rgba(79,140,255,.55); border-radius: 2px; z-index: 5;
    }
    .layout-frame.is-active, .layout-frame.is-selected { border-color: #4f8cff; background: rgba(79,140,255,.05); }
    .layout-frame-element {
      border: 1.5px solid rgba(5,150,105,.85); border-radius: 3px; z-index: 6;
      background: rgba(16,185,129,.035); box-shadow: 0 0 0 1px rgba(16,185,129,.10);
    }
    .layout-frame-element::before {
      content: attr(data-layout-label);
      position: absolute; left: -1.5px; bottom: 100%; max-width: 190px; overflow: hidden;
      text-overflow: ellipsis; white-space: nowrap; pointer-events: none;
      padding: 1px 5px 2px; border-radius: 3px 3px 0 0;
      background: rgba(5,150,105,.88); color: #fff; font-size: 9px; font-weight: 700; line-height: 1.25;
    }
    .layout-frame-element.is-active, .layout-frame-element.is-selected {
      border-color: #047857; background: rgba(16,185,129,.08);
      box-shadow: 0 0 0 1px rgba(4,120,87,.28), 0 2px 10px rgba(5,150,105,.16);
    }
    .layout-frame-element.is-active::before, .layout-frame-element.is-selected::before { background: #047857; }
    .layout-frame-element.is-locked { border-style: dashed; }
    .layout-frame-element.is-locked::before { background: rgba(100,116,139,.9); }
    .layout-frame-element.is-locked .layout-resize-handle { display: none; }
    body.is-layout-editing .custom-el[data-element-locked="1"] { cursor: default !important; }
    .layout-frame-element .layout-resize-handle.corner { border-color: #059669; }
    .layout-frame-element .layout-resize-handle.corner:hover, .layout-frame-element.is-active .layout-resize-handle.corner { background: #059669; }
    .layout-frame-element .layout-resize-handle.edge::after { background: #059669; }
    .layout-frame.is-overlapping { border-color: #dc2626; background: rgba(220,38,38,.06); }
    body:not(.is-layout-editing) .custom-el-layer .custom-el { pointer-events: none !important; }
    .layout-guide { position: absolute; pointer-events: none; z-index: 40; background: #e11d48; opacity: .9; display: none; }
    .layout-guide.v { top: 0; width: 1px; height: 100%; }
    .layout-guide.h { left: 0; height: 1px; width: 100%; }
    .layout-resize-handle {
      position: absolute; pointer-events: auto; touch-action: none; box-sizing: border-box; z-index: 9;
    }
    .layout-resize-handle.corner {
      width: 10px; height: 10px; border-radius: 2px; background: #fff;
      border: 1.5px solid #4f8cff; box-shadow: 0 1px 4px rgba(15,23,42,.28);
    }
    .layout-resize-handle.corner:hover, .layout-frame.is-active .layout-resize-handle.corner { background: #4f8cff; }
    .layout-resize-handle.corner.nw { left: -5px; top: -5px; cursor: nwse-resize; }
    .layout-resize-handle.corner.ne { right: -5px; top: -5px; cursor: nesw-resize; }
    .layout-resize-handle.corner.se { right: -5px; bottom: -5px; cursor: nwse-resize; }
    .layout-resize-handle.corner.sw { left: -5px; bottom: -5px; cursor: nesw-resize; }
    .layout-resize-handle.edge::after {
      content: ""; position: absolute; border-radius: 2px; background: #4f8cff; opacity: .55;
    }
    .layout-resize-handle.edge:hover::after, .layout-frame.is-active .layout-resize-handle.edge::after { opacity: 1; }
    .layout-resize-handle.edge.n { left: 12px; right: 12px; top: -4px; height: 8px; cursor: ns-resize; }
    .layout-resize-handle.edge.n::after { left: 35%; right: 35%; top: 3px; height: 2px; }
    .layout-resize-handle.edge.s { left: 12px; right: 12px; bottom: -4px; height: 8px; cursor: ns-resize; }
    .layout-resize-handle.edge.s::after { left: 35%; right: 35%; bottom: 3px; height: 2px; }
    .layout-resize-handle.edge.w { top: 12px; bottom: 12px; left: -4px; width: 8px; cursor: ew-resize; }
    .layout-resize-handle.edge.w::after { top: 35%; bottom: 35%; left: 3px; width: 2px; }
    .layout-resize-handle.edge.e { top: 12px; bottom: 12px; right: -4px; width: 8px; cursor: ew-resize; }
    .layout-resize-handle.edge.e::after { top: 35%; bottom: 35%; right: 3px; width: 2px; }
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
  // 切换编辑页码时会在同一 iframe 文档上重跑本函数，分页结构只构建一次，避免重复克隆续页。
  if (!doc.documentElement.dataset.novaPaginated) {
    paginateA4Preview(doc);
    doc.documentElement.dataset.novaPaginated = "1";
  }
  previewPageCount.value = Math.max(1, doc.querySelectorAll(".page-wrap[data-page-wrap]").length);
  previewEditPage.value = clampPreviewEditPage(previewEditPage.value);
  fitPositionedBlocks(doc);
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
  doc.addEventListener("keydown", onElementKeydown);
  doc.addEventListener("keydown", onPanKeyDown);
  doc.addEventListener("keydown", onShortcutsKeydown);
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
            invalidatePreview();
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
            invalidatePreview();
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
          invalidatePreview();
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
            invalidatePreview();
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
            invalidatePreview();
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

  // ── A4 / 标签自由排版：纸面 2D 拖动 + 八向缩放 + 吸附/重叠提示 + 双击还原 ──
  let activeLayoutCleanup = null;
  if (isLayoutActive.value) {
    const win = doc.defaultView || doc;
    const isLabel = isLabelLayoutTarget.value;
    const allowedBlocks = isLabel ? LABEL_LAYOUT_BLOCKS : A4_LAYOUT_BLOCKS;
    const firstCanvasEl = isLabel ? null : doc.querySelector(".pdf-canvas");
    let canvasEl = firstCanvasEl;
    let activeEditPage = 1;
    if (!isLabel && previewEditPage.value > 1) {
      const pageCanvas = doc.querySelector(`.page-wrap[data-page-wrap="${previewEditPage.value}"] .pdf-canvas.positioned`);
      if (pageCanvas) {
        canvasEl = pageCanvas;
        activeEditPage = previewEditPage.value;
      } else {
        previewEditPage.value = 1;
      }
    }
    const onFirstEditPage = isLabel || activeEditPage === 1;
    const targetEls = onFirstEditPage ? blocks.filter((el) => allowedBlocks.includes(el.getAttribute("data-block-type") || "")) : [];
    const labelEl = isLabel ? doc.querySelector(".label") : null;
    const ready = isLabel
      ? Boolean(labelEl?.classList.contains("positioned"))
      : Boolean(canvasEl?.classList.contains("positioned"));
    const hasRootElements = !isLabel && Boolean(draft.value?.elements?.some((el) => el && typeof el === "object" && el.enabled !== false && !el.parent_id));
    if ((targetEls.length || hasRootElements) && ready) {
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
      const elementDomByKey = new Map();
      const elementScopeByKey = new Map();
      const layoutFrames = [];
      let marqueeEl = null;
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
        fitPositionedBlocks(doc);
        refreshPreviewOverflow(doc);
      };

      const overlapSetFor = () => {
        const overlapping = new Set();
        if (isLabel) return overlapping;
        const entries = Array.from(boxByType.entries()).filter(([key]) => !String(key).startsWith("el:"));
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
      const snapTargetsFor = (excludeType, scopeId = "__page__") => {
        const exclude = new Set(Array.isArray(excludeType) ? excludeType : [excludeType]);
        let boundsW = a4ContentWidthMm;
        let boundsH = a4ContentHeightMm;
        if (scopeId && scopeId !== "__page__") {
          const parentEl = elementList.value.find((item) => item && item.id === scopeId);
          const b = elementBoundsFor(parentEl);
          boundsW = b.w;
          boundsH = b.h;
        }
        const xs = [0, boundsW / 2, boundsW];
        const ys = [0, boundsH / 2, boundsH];
        for (const [t, b] of boxByType) {
          if (exclude.has(t)) continue;
          if ((elementScopeByKey.get(t) || "__page__") !== scopeId) continue;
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
        const resizeDirs = [
          ["nw", "corner nw"], ["ne", "corner ne"], ["se", "corner se"], ["sw", "corner sw"],
          ["n", "edge n"], ["s", "edge s"], ["e", "edge e"], ["w", "edge w"],
        ];
        for (const [dir, cls] of resizeDirs) {
          const handle = doc.createElement("span");
          handle.className = `layout-resize-handle ${cls}`;
          handle.dataset.layoutResize = type;
          handle.dataset.layoutDir = dir;
          handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
          frame.appendChild(handle);
        }
        (isLabel ? labelEl : canvasEl).appendChild(frame);
        frameByType.set(type, frame);
        layoutFrames.push(frame);
        if (!isLabel) applyBlockDom(type, box);
      }

      if (!isLabel && canvasEl) {
        const allElementDom = Array.from(canvasEl.querySelectorAll(".custom-el[data-element-id]"));
        const findRootDom = (id) =>
          allElementDom.find((node) => node.getAttribute("data-element-id") === id && !node.dataset.elementParent) || null;
        const findChildDom = (parentDom, id) =>
          Array.from(parentDom.querySelectorAll(".custom-el[data-element-id]")).find(
            (node) => node.getAttribute("data-element-id") === id && node.dataset.elementParent,
          ) || null;
        const selectedIds = new Set(
          selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : [],
        );
        const resizeDirs = [
          ["nw", "corner nw"], ["ne", "corner ne"], ["se", "corner se"], ["sw", "corner sw"],
          ["n", "edge n"], ["s", "edge s"], ["e", "edge e"], ["w", "edge w"],
        ];
        const createElementFrame = (el, key, box, parentDom, locked) => {
          const frame = doc.createElement("div");
          frame.className = `layout-frame layout-frame-element${locked ? " is-locked" : ""}`;
          frame.setAttribute("data-layout-frame", key);
          frame.setAttribute("data-layout-element-frame", el.id);
          frame.setAttribute("data-layout-label", locked ? `${elementLabel(el)} · ${localize("Bloqueado")}` : elementLabel(el));
          frame.setAttribute("style", frameStyleFor(box));
          if (selectedIds.has(el.id)) frame.classList.add("is-selected");
          if (!locked) {
            for (const [dir, cls] of resizeDirs) {
              const handle = doc.createElement("span");
              handle.className = `layout-resize-handle ${cls}`;
              handle.dataset.layoutResize = key;
              handle.dataset.layoutDir = dir;
              handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
              frame.appendChild(handle);
            }
          }
          parentDom.appendChild(frame);
          frameByType.set(key, frame);
          layoutFrames.push(frame);
        };
        const customLayerEl = canvasEl.querySelector(".custom-el-layer");
        const rootElements = (draft.value?.elements || []).filter(
          (el) => el && typeof el === "object" && el.enabled !== false && !el.parent_id && el.id,
        );
        for (const el of rootElements) {
          const dom = findRootDom(el.id);
          if (!dom) continue;
          const key = `el:${el.id}`;
          const box = {
            x: Math.max(0, Number(el.x_mm) || 0),
            y: Math.max(0, Number(el.y_mm) || 0),
            w: Math.max(1, Number(el.w_mm) || 1),
            h: Math.max(0.5, Number(el.h_mm) || 0.5),
          };
          box.w = Math.max(1, Math.min(box.w, a4ContentWidthMm));
          box.h = Math.max(0.5, Math.min(box.h, a4ContentHeightMm));
          box.x = Math.max(0, Math.min(box.x, Math.max(0, a4ContentWidthMm - box.w)));
          box.y = Math.max(0, Math.min(box.y, Math.max(0, a4ContentHeightMm - box.h)));
          elementDomByKey.set(key, dom);
          boxByType.set(key, box);
          elementScopeByKey.set(key, "__page__");
          // 根元素帧挂在自由元素层内，确保与子元素一起高于区块边框与缩放手柄。
          createElementFrame(el, key, box, customLayerEl || canvasEl, isElementLocked(el));
          // 自由容器的子元素：frame 挂到 .custom-el-body 内，坐标使用容器内部 mm 空间。
          if (el.type === "group" && (el.group_layout || "free") === "free") {
            const bounds = elementBoundsFor(el);
            const childElements = (draft.value?.elements || []).filter(
              (item) => item && item.parent_id === el.id && item.enabled !== false && item.id,
            );
            for (const child of childElements) {
              const childDom = findChildDom(dom, child.id);
              if (!childDom || !childDom.parentElement) continue;
              const childKey = `el:${child.id}`;
              const cbox = {
                x: Math.max(0, Number(child.x_mm) || 0),
                y: Math.max(0, Number(child.y_mm) || 0),
                w: Math.max(1, Number(child.w_mm) || 1),
                h: Math.max(0.5, Number(child.h_mm) || 0.5),
              };
              cbox.w = Math.max(1, Math.min(cbox.w, bounds.w));
              cbox.h = Math.max(0.5, Math.min(cbox.h, bounds.h));
              cbox.x = Math.max(0, Math.min(cbox.x, Math.max(0, bounds.w - cbox.w)));
              cbox.y = Math.max(0, Math.min(cbox.y, Math.max(0, bounds.h - cbox.h)));
              elementDomByKey.set(childKey, childDom);
              boxByType.set(childKey, cbox);
              elementScopeByKey.set(childKey, el.id);
              createElementFrame(child, childKey, cbox, childDom.parentElement, isElementLocked(child));
            }
          }
        }
        guideV = doc.createElement("div");
        guideV.className = "layout-guide v";
        guideV.setAttribute("data-layout-guide", "v");
        guideH = doc.createElement("div");
        guideH.className = "layout-guide h";
        guideH.setAttribute("data-layout-guide", "h");
        canvasEl.appendChild(guideV);
        canvasEl.appendChild(guideH);
        marqueeEl = doc.createElement("div");
        marqueeEl.className = "layout-marquee";
        marqueeEl.style.cssText =
          "position:absolute;display:none;border:1px dashed #2563eb;background:rgba(37,99,235,0.08);z-index:41;pointer-events:none;box-sizing:border-box;";
        canvasEl.appendChild(marqueeEl);
        layoutFrames.push(guideV, guideH, marqueeEl);
        updateOverlap();
      }

      syncLayoutSelection = (ids) => {
        const active = new Set((ids || []).map((id) => `el:${id}`));
        for (const [k, f] of frameByType) {
          if (k.startsWith("el:")) f.classList.toggle("is-selected", active.has(k));
          else if (active.size) f.classList.remove("is-selected");
        }
      };
      applyElementNudgeDom = (moves) => {
        for (const move of moves) {
          const key = `el:${move.el.id}`;
          const box = { x: move.x, y: move.y, w: move.w, h: move.h };
          const dom = elementDomByKey.get(key);
          if (dom) {
            dom.style.left = `${box.x}mm`;
            dom.style.top = `${box.y}mm`;
          }
          const frame = frameByType.get(key);
          if (frame) frame.setAttribute("style", frameStyleFor(box));
          if (boxByType.has(key)) boxByType.set(key, { ...box });
        }
        updateOverlap();
      };

      const startMarquee = (startEvent) => {
        if (!marqueeEl || !canvasEl) return;
        const rect = canvasEl.getBoundingClientRect();
        const additive = Boolean(startEvent.shiftKey || startEvent.metaKey || startEvent.ctrlKey);
        const baseIds = additive ? [...selectedElementIds.value] : [];
        const clampX = (px) => Math.max(0, Math.min(a4ContentWidthMm, (px - rect.left) * mmPerPx));
        const clampY = (px) => Math.max(0, Math.min(a4ContentHeightMm, (px - rect.top) * mmPerPx));
        const startX = clampX(startEvent.clientX);
        const startY = clampY(startEvent.clientY);
        let active = false;
        const boxEl = marqueeEl;
        const move = (ev) => {
          const cx = clampX(ev.clientX);
          const cy = clampY(ev.clientY);
          if (!active && Math.hypot(ev.clientX - startEvent.clientX, ev.clientY - startEvent.clientY) < 3) return;
          active = true;
          doc.body.classList.add("is-layout-dragging");
          hideGuides();
          boxEl.style.display = "block";
          boxEl.style.left = `${Math.min(startX, cx)}mm`;
          boxEl.style.top = `${Math.min(startY, cy)}mm`;
          boxEl.style.width = `${Math.abs(cx - startX)}mm`;
          boxEl.style.height = `${Math.abs(cy - startY)}mm`;
        };
        const finish = (ev) => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          boxEl.style.display = "none";
          doc.body.classList.remove("is-layout-dragging");
          if (!active) {
            if (!additive) {
              selectedLayoutBlock.value = "";
              clearElementSelection();
            }
            return;
          }
          active = false;
          if (!ev || typeof ev.clientX !== "number" || typeof ev.clientY !== "number") return;
          const endX = clampX(ev.clientX);
          const endY = clampY(ev.clientY);
          const mx1 = Math.min(startX, endX);
          const my1 = Math.min(startY, endY);
          const mx2 = Math.max(startX, endX);
          const my2 = Math.max(startY, endY);
          if (mx2 - mx1 < 1 && my2 - my1 < 1) return;
          const hits = [];
          for (const [key, b] of boxByType) {
            if (!key.startsWith("el:")) continue;
            if ((elementScopeByKey.get(key) || "__page__") !== "__page__") continue;
            if (!frameByType.has(key)) continue;
            const elId = key.slice(3);
            const el = elementList.value.find((item) => item && item.id === elId);
            if (!el || el.parent_id) continue;
            if (b.x < mx2 && b.x + b.w > mx1 && b.y < my2 && b.y + b.h > my1) hits.push(elId);
          }
          const merged = [...baseIds];
          for (const id of hits) if (!merged.includes(id)) merged.push(id);
          if (merged.length) {
            selectedLayoutBlock.value = "";
            setElementSelection(merged, hits[hits.length - 1] || merged[merged.length - 1]);
            activateElementLayout();
          } else if (!additive) {
            selectedLayoutBlock.value = "";
            clearElementSelection();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      const onLayoutPointerDown = (e) => {
        if (e.button !== 0) return;
        const handle = e.target?.closest?.(".layout-resize-handle");
        const blockEl = e.target?.closest?.("[data-block-type]");
        const clickedCustom = e.target?.closest?.(".custom-el[data-element-id]");
        // 区块通常铺满页面，按住 Shift 拖动可直接框选元素，避免与区块拖动冲突。
        if (!isLabel && e.shiftKey && !handle && !clickedCustom && canvasEl) {
          e.preventDefault();
          e.stopPropagation();
          startMarquee(e);
          return;
        }
        let type = handle?.dataset?.layoutResize || blockEl?.getAttribute?.("data-block-type") || "";
        if (!type && clickedCustom && !isLabel) {
          const clickedId = clickedCustom.getAttribute("data-element-id") || "";
          if (clickedId && frameByType.has(`el:${clickedId}`)) {
            type = `el:${clickedId}`;
          } else if (clickedId) {
            e.preventDefault();
            e.stopPropagation();
            selectElement(clickedId, e);
            return;
          }
        }
        if (!type) {
          if (!isLabel && canvasEl && e.target && !e.target.closest?.(".custom-el[data-element-id]")) {
            e.preventDefault();
            e.stopPropagation();
            startMarquee(e);
          }
          return;
        }
        const isElementTarget = type.startsWith("el:");
        if (isElementTarget) {
          if (!frameByType.has(type)) return;
        } else if (!elByType.has(type)) return;
        e.preventDefault();
        e.stopPropagation();
        const additive = Boolean(e.shiftKey || e.metaKey || e.ctrlKey);
        if (isElementTarget) {
          const clickedId = type.slice(3);
          selectedLayoutBlock.value = "";
          if (additive) {
            toggleElementSelection(clickedId);
            return;
          }
          if (!selectedElementIds.value.includes(clickedId)) {
            setElementSelection([clickedId], clickedId);
          } else {
            selectedElementId.value = clickedId;
            syncLayoutSelection?.(selectedElementIds.value);
          }
          for (const [k, f] of frameByType) if (!k.startsWith("el:")) f.classList.remove("is-selected");
        } else if (!isLabel) {
          selectedLayoutBlock.value = type;
          clearElementSelection();
          for (const [k, f] of frameByType) if (!k.startsWith("el:")) f.classList.toggle("is-selected", k === type);
        }
        let dragKeys = [];
        if (isElementTarget) {
          const clickedEl = elementList.value.find((el) => el && el.id === type.slice(3));
          if (isElementLocked(clickedEl)) {
            hideLayoutTip();
            hideGuides();
            return;
          }
          const resizeMode = Boolean(handle?.dataset?.layoutDir);
          if (resizeMode) {
            dragKeys = [type];
          } else {
            const selectedIdsNow = selectedElementIds.value.includes(type.slice(3))
              ? selectedElementIds.value
              : [type.slice(3)];
            dragKeys = selectedIdsNow
              .map((id) => `el:${id}`)
              .filter((key) => frameByType.has(key) && boxByType.has(key) && elementDomByKey.has(key))
              .filter((key) => {
                const el = elementList.value.find((item) => item && item.id === key.slice(3));
                return el && !isElementLocked(el);
              })
              .filter((key) => {
                const el = elementList.value.find((item) => item && item.id === key.slice(3));
                return !(el && el.parent_id && selectedIdsNow.includes(el.parent_id));
              });
            if (!dragKeys.includes(type)) return;
          }
        }
        const now = Date.now();
        if (
          !isElementTarget &&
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
        const resizeDir = handle?.dataset?.layoutDir || "";
        const isResize = Boolean(resizeDir);
        const dirN = resizeDir.includes("n");
        const dirS = resizeDir.includes("s");
        const dirE = resizeDir.includes("e");
        const dirW = resizeDir.includes("w");
        const dragStarts = new Map();
        if (isElementTarget && !isResize) {
          for (const key of dragKeys) {
            const b = boxByType.get(key);
            const el = elementList.value.find((item) => item && item.id === key.slice(3));
            if (!b || !el) continue;
            dragStarts.set(key, { box: { ...b }, bounds: elementBoundsFor(el) });
          }
        }
        const primaryBounds = isElementTarget
          ? dragStarts.get(type)?.bounds || elementBoundsFor(elementList.value.find((item) => item && item.id === type.slice(3)))
          : { w: a4ContentWidthMm, h: a4ContentHeightMm };
        const primaryScope = isElementTarget ? elementScopeByKey.get(type) || "__page__" : "__page__";
        const min = minSizeFor(type);
        const limitText = localize(primaryScope === "__page__" ? "Límite de página" : "Límite del contenedor");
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
            invalidatePreview();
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
          if (isElementTarget) {
            let wasClamped = false;
            const minEl = { w: 1, h: 0.5 };
            const boundsW = primaryBounds.w;
            const boundsH = primaryBounds.h;
            const targets = ev.altKey ? { xs: [], ys: [] } : snapTargetsFor(isResize ? [type] : dragKeys, primaryScope);
            let snappedX = null;
            let snappedY = null;
            const snapEdge = (value, anchor, axis, minValue, maxValue) => {
              const hit = snapAxis([anchor], targets[axis]);
              if (!hit) return value;
              const next = roundLayoutHalf(value + hit.delta);
              if (next < minValue - 0.001 || next > maxValue + 0.001) return value;
              if (axis === "xs") snappedX = hit.target;
              else snappedY = hit.target;
              return next;
            };
            const applyBox = (key, targetBox) => {
              const elId = key.slice(3);
              const elObj = elementList.value.find((el) => el && el.id === elId);
              if (elObj) {
                elObj.x_mm = targetBox.x;
                elObj.y_mm = targetBox.y;
                elObj.w_mm = targetBox.w;
                elObj.h_mm = targetBox.h;
              }
              const dom = elementDomByKey.get(key);
              if (dom) {
                dom.style.left = `${targetBox.x}mm`;
                dom.style.top = `${targetBox.y}mm`;
                dom.style.width = `${targetBox.w}mm`;
                dom.style.height = `${targetBox.h}mm`;
              }
              const targetFrame = frameByType.get(key) || frame;
              targetFrame.setAttribute("style", frameStyleFor(targetBox));
              boxByType.set(key, { ...targetBox });
            };
            if (isResize) {
              const rightEdge = startBox.x + startBox.w;
              const bottomEdge = startBox.y + startBox.h;
              box.x = startBox.x;
              box.y = startBox.y;
              box.w = startBox.w;
              box.h = startBox.h;
              if (dirW) {
                const rawX = startBox.x + dxMm;
                if (rawX < 0) wasClamped = true;
                let nextX = Math.max(0, Math.min(rightEdge - minEl.w, roundLayoutHalf(rawX)));
                nextX = snapEdge(nextX, nextX, "xs", 0, rightEdge - minEl.w);
                box.x = nextX;
                box.w = rightEdge - nextX;
              } else if (dirE) {
                const maxW = Math.max(minEl.w, boundsW - startBox.x);
                const rawW = startBox.w + dxMm;
                if (rawW < minEl.w || rawW > maxW) wasClamped = true;
                let nextW = Math.max(minEl.w, Math.min(maxW, roundLayoutHalf(rawW)));
                nextW = snapEdge(nextW, startBox.x + nextW, "xs", minEl.w, maxW);
                box.w = nextW;
              }
              if (dirN) {
                const rawY = startBox.y + dyMm;
                if (rawY < 0) wasClamped = true;
                let nextY = Math.max(0, Math.min(bottomEdge - minEl.h, roundLayoutHalf(rawY)));
                nextY = snapEdge(nextY, nextY, "ys", 0, bottomEdge - minEl.h);
                box.y = nextY;
                box.h = bottomEdge - nextY;
              } else if (dirS) {
                const maxH = Math.max(minEl.h, boundsH - startBox.y);
                const rawH = startBox.h + dyMm;
                if (rawH < minEl.h || rawH > maxH) wasClamped = true;
                let nextH = Math.max(minEl.h, Math.min(maxH, roundLayoutHalf(rawH)));
                nextH = snapEdge(nextH, startBox.y + nextH, "ys", minEl.h, maxH);
                box.h = nextH;
              }
              applyBox(type, box);
            } else {
              const maxX = Math.max(0, boundsW - startBox.w);
              const maxY = Math.max(0, boundsH - startBox.h);
              const rawX = startBox.x + dxMm;
              const rawY = startBox.y + dyMm;
              if (rawX < 0 || rawX > maxX) wasClamped = true;
              if (rawY < 0 || rawY > maxY) wasClamped = true;
              let nextX = Math.max(0, Math.min(maxX, roundLayoutHalf(rawX)));
              let nextY = Math.max(0, Math.min(maxY, roundLayoutHalf(rawY)));
              const hitX = snapAxis([nextX, nextX + startBox.w / 2, nextX + startBox.w], targets.xs);
              if (hitX) {
                const candidate = roundLayoutHalf(nextX + hitX.delta);
                if (candidate >= 0 && candidate <= maxX) {
                  nextX = candidate;
                  snappedX = hitX.target;
                }
              }
              const hitY = snapAxis([nextY, nextY + startBox.h / 2, nextY + startBox.h], targets.ys);
              if (hitY) {
                const candidate = roundLayoutHalf(nextY + hitY.delta);
                if (candidate >= 0 && candidate <= maxY) {
                  nextY = candidate;
                  snappedY = hitY.target;
                }
              }
              box.x = nextX;
              box.y = nextY;
              box.w = startBox.w;
              box.h = startBox.h;
              const deltaX = box.x - startBox.x;
              const deltaY = box.y - startBox.y;
              if (dragStarts.size > 1) {
                for (const [key, start] of dragStarts) {
                  if (key === type) {
                    applyBox(type, box);
                    continue;
                  }
                  const maxTX = Math.max(0, start.bounds.w - start.box.w);
                  const maxTY = Math.max(0, start.bounds.h - start.box.h);
                  const moved = {
                    w: start.box.w,
                    h: start.box.h,
                    x: Math.max(0, Math.min(maxTX, roundLayoutHalf(start.box.x + deltaX))),
                    y: Math.max(0, Math.min(maxTY, roundLayoutHalf(start.box.y + deltaY))),
                  };
                  applyBox(key, moved);
                }
              } else {
                applyBox(type, box);
              }
            }
            if (primaryScope === "__page__") showGuides(snappedX, snappedY);
            else hideGuides();
            const suffix = wasClamped ? ` · ${limitText}` : "";
            if (isResize) showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm${suffix}`);
            else {
              const countText = dragStarts.size > 1 ? ` · ${dragStarts.size}` : "";
              showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm${countText}${suffix}`);
            }
            return;
          }
          if (isLabel) {
            if (isResize) {
              let nextX = startBox.x;
              let nextY = startBox.y;
              let nextW = startBox.w;
              let nextH = startBox.h;
              if (dirE) nextW = Math.max(min.w, Math.min(paperW - startBox.x, roundLayoutHalf(startBox.w + dxMm)));
              if (dirS) nextH = Math.max(min.h, Math.min(paperH - startBox.y, roundLayoutHalf(startBox.h + dyMm)));
              if (dirW) {
                const right = startBox.x + startBox.w;
                nextX = Math.max(0, Math.min(right - min.w, roundLayoutHalf(startBox.x + dxMm)));
                nextW = right - nextX;
              }
              if (dirN) {
                const bottom = startBox.y + startBox.h;
                nextY = Math.max(0, Math.min(bottom - min.h, roundLayoutHalf(startBox.y + dyMm)));
                nextH = bottom - nextY;
              }
              box.x = roundLayoutHalf(nextX);
              box.y = roundLayoutHalf(nextY);
              box.w = roundLayoutHalf(nextW);
              box.h = roundLayoutHalf(nextH);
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
          const targets = ev.altKey ? { xs: [], ys: [] } : snapTargetsFor(type);
          let snappedX = null;
          let snappedY = null;
          let clamped = false;
          if (isResize) {
            const rightEdge = startBox.x + startBox.w;
            const bottomEdge = startBox.y + startBox.h;
            box.x = startBox.x;
            box.y = startBox.y;
            box.w = startBox.w;
            box.h = startBox.h;
            if (dirW) {
              const rawX = startBox.x + dxMm;
              if (rawX < 0) clamped = true;
              let nextX = Math.max(0, Math.min(rightEdge - min.w, roundLayoutHalf(rawX)));
              const sx = snapAxis([nextX], targets.xs);
              if (sx) {
                nextX = Math.max(0, Math.min(rightEdge - min.w, roundLayoutHalf(nextX + sx.delta)));
                snappedX = sx.target;
              }
              box.x = nextX;
              box.w = rightEdge - nextX;
            } else if (dirE) {
              const maxW = Math.max(min.w, a4ContentWidthMm - startBox.x);
              const rawW = startBox.w + dxMm;
              if (rawW < min.w || rawW > maxW) clamped = true;
              let nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(rawW)));
              const sx = snapAxis([startBox.x + nextW], targets.xs);
              if (sx) {
                nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(nextW + sx.delta)));
                snappedX = sx.target;
              }
              box.w = nextW;
            }
            if (dirN) {
              const rawY = startBox.y + dyMm;
              if (rawY < 0) clamped = true;
              let nextY = Math.max(0, Math.min(bottomEdge - min.h, roundLayoutHalf(rawY)));
              const sy = snapAxis([nextY], targets.ys);
              if (sy) {
                nextY = Math.max(0, Math.min(bottomEdge - min.h, roundLayoutHalf(nextY + sy.delta)));
                snappedY = sy.target;
              }
              box.y = nextY;
              box.h = bottomEdge - nextY;
            } else if (dirS) {
              const maxH = Math.max(min.h, a4ContentHeightMm - startBox.y);
              const rawH = startBox.h + dyMm;
              if (rawH < min.h || rawH > maxH) clamped = true;
              let nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(rawH)));
              const sy = snapAxis([startBox.y + nextH], targets.ys);
              if (sy) {
                nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(nextH + sy.delta)));
                snappedY = sy.target;
              }
              box.h = nextH;
            }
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
            invalidatePreview();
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
          marqueeEl?.remove();
          marqueeEl = null;
          doc.body.classList.remove("is-layout-editing", "is-layout-dragging");
          doc.removeEventListener("pointerdown", onLayoutPointerDown);
          for (const item of layoutFrames) item.remove();
          layoutFrames.length = 0;
          frameByType.clear();
          boxByType.clear();
          elementDomByKey.clear();
          elementScopeByKey.clear();
          layoutOverlap.value = 0;
          if (syncLayoutSelection) syncLayoutSelection = null;
          if (applyElementNudgeDom) applyElementNudgeDom = null;
        } catch {
          /* iframe 已销毁 */
        }
      };
    }
  }

  bindPreviewScroll(doc);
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
      doc.removeEventListener("keydown", onElementKeydown);
      doc.removeEventListener("keydown", onPanKeyDown);
      doc.removeEventListener("keydown", onShortcutsKeydown);
      doc.removeEventListener("keyup", onPanKeyUp);
      doc.removeEventListener("wheel", onWheel);
      previewScrollCleanup?.();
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
  if (elementNudgeTimer) clearTimeout(elementNudgeTimer);
  if (flashTimer) clearTimeout(flashTimer);
  stopHistoryTimer();
  if (zoomResizeRaf) cancelAnimationFrame(zoomResizeRaf);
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