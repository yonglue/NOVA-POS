<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="px-4 pb-4 pt-3"
    @close="requestClose"
  >
    <div class="space-y-3">
      <!-- ========== 选择阶段 ========== -->
      <template v-if="view === 'select'">
        <MobileSegment
          :model-value="pickerMode"
          :options="pickerOptions"
          @update:model-value="setPickerMode"
        />

        <!-- 按商品 -->
        <template v-if="pickerMode === 'product'">
          <section class="space-y-2.5 rounded-2xl border border-line bg-surface p-3 shadow-sm">
            <MobileSectionTitle :title="labels.addProduct" />
            <MobileSearchInput
              v-model="searchQuery"
              :placeholder="labels.searchPlaceholder"
              :clear-label="$tv('Limpiar')"
              data-testid="mobile-label-search"
              @input="handleSearchInput"
              @clear="clearSearch"
            />
            <div v-if="searchLoading" class="flex items-center justify-center gap-2 py-4 text-muted">
              <Loader2 :size="16" class="animate-spin" />
              <span class="text-xs font-semibold">{{ labels.loading }}</span>
            </div>
            <div v-else-if="searchError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-center">
              <p class="text-xs font-semibold text-danger">{{ searchError }}</p>
              <MobileButton variant="secondary" size="sm" class="mt-2" @click="loadSearchResults(searchQuery)">
                <RotateCcw :size="14" />
                {{ labels.retry }}
              </MobileButton>
            </div>
            <p v-else-if="searchLoaded && searchResults.length === 0" class="py-3 text-center text-xs text-muted">
              {{ labels.searchEmpty }}
            </p>
            <div v-else-if="searchResults.length > 0" class="divide-y divide-line/60">
              <button
                v-for="part in searchResults"
                :key="part.id"
                type="button"
                class="flex min-h-[52px] w-full items-center justify-between gap-2 py-2 text-left active:scale-[0.99]"
                :data-testid="`mobile-label-search-result-${part.id}`"
                @click="toggleSelected(part)"
              >
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-xs font-bold text-primary">{{ part.name }}</span>
                  <span class="mt-0.5 block truncate font-mono text-[10px] text-muted">{{ part.code }} · {{ part.brand || labels.general }}</span>
                </span>
                <span class="shrink-0 font-mono text-xs font-black tabular-nums text-accent">{{ formatMoney(part.price) }}</span>
                <MobileBadge v-if="isSelected(part.id)" tone="success">{{ labels.selected }}</MobileBadge>
                <Plus v-else :size="15" class="shrink-0 text-muted" />
              </button>
            </div>
          </section>

          <div class="flex items-center justify-between gap-2 px-0.5">
            <MobileSectionTitle :title="labels.selectedProducts" />
            <span class="font-mono text-[11px] font-bold text-muted">{{ selectedParts.length }}</span>
          </div>

          <MobileEmpty v-if="selectedParts.length === 0" :text="labels.noSelected" />

          <div v-else class="space-y-2">
            <article
              v-for="part in selectedParts"
              :key="part.id"
              class="flex items-center justify-between gap-2 rounded-xl border border-line bg-surface p-3 shadow-sm"
              data-testid="mobile-label-selected-row"
            >
              <div class="min-w-0 flex-1">
                <p class="truncate text-xs font-bold text-primary">{{ part.name }}</p>
                <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ part.code }} · {{ part.brand || labels.general }}</p>
              </div>
              <span class="shrink-0 font-mono text-xs font-black tabular-nums text-accent">{{ formatMoney(part.price) }}</span>
              <MobileIconButton
                :aria-label="$tv('Quitar')"
                data-testid="mobile-label-remove"
                @click="removeSelected(part.id)"
              >
                <X :size="18" />
              </MobileIconButton>
            </article>
          </div>
        </template>

        <!-- 按名单 -->
        <template v-else>
          <p class="rounded-xl border border-line bg-surface px-3 py-2.5 text-[11px] leading-relaxed text-secondary shadow-sm">
            {{ labels.listNote }}
          </p>
          <p
            v-if="!isMobileOnline"
            class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
          >
            <WifiOff :size="15" class="mt-0.5 shrink-0" />
            <span>{{ labels.offlineListNote }}</span>
          </p>

          <div class="flex flex-wrap items-center gap-2">
            <input
              ref="fileInput"
              type="file"
              accept=".xlsx,.xlsm,.csv,.txt"
              class="hidden"
              data-testid="mobile-label-file-input"
              @change="handleFileChange"
            />
            <MobileButton
              variant="secondary"
              size="sm"
              :disabled="importing || !isMobileOnline"
              data-testid="mobile-label-upload"
              @click="fileInput?.click()"
            >
              <Loader2 v-if="importing" :size="14" class="animate-spin" />
              <Upload v-else :size="14" />
              {{ importing ? labels.reading : labels.upload }}
            </MobileButton>
            <span v-if="importedName" class="max-w-[12rem] truncate text-[11px] font-semibold text-muted">{{ importedName }}</span>
          </div>

          <p v-if="importError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold leading-relaxed text-danger">
            {{ importError }}
          </p>

          <textarea
            v-model="raw"
            rows="7"
            spellcheck="false"
            data-testid="mobile-label-list-input"
            class="min-h-[150px] w-full resize-none rounded-xl border border-line bg-surface px-3 py-2 font-mono text-xs leading-relaxed text-primary outline-none transition-colors placeholder:text-muted/60 focus:border-accent"
            :placeholder="$tv('ABC-123, 5 | DEF-456, 2, GENERAL')"
          ></textarea>
          <p class="text-[10px] leading-relaxed text-muted">{{ labels.listHint }}</p>

          <div v-if="catalogLoading" class="flex items-center justify-center gap-2 rounded-xl border border-line bg-surface-muted py-3 text-muted">
            <Loader2 :size="15" class="animate-spin" />
            <span class="text-xs font-semibold">{{ labels.catalogLoading }}</span>
          </div>
          <div v-else-if="catalogError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center">
            <p class="text-xs font-semibold text-danger">{{ catalogError }}</p>
            <MobileButton variant="secondary" size="sm" class="mt-2" @click="loadCatalog(true)">
              <RotateCcw :size="14" />
              {{ labels.retry }}
            </MobileButton>
          </div>

          <template v-else-if="raw.trim()">
            <div class="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-line bg-surface px-3 py-2.5 text-[11px] shadow-sm">
              <span class="font-bold text-primary">
                {{ labels.labelsToPrint }}: {{ listLabels.length }}
              </span>
              <span v-if="parsedList.missing.length" class="font-bold text-danger">
                {{ labels.notFound }}: {{ parsedList.missing.length }}
              </span>
              <span v-if="parsedList.ambiguous.length" class="font-bold text-warning">
                {{ labels.ambiguous }}: {{ parsedList.ambiguous.length }}
              </span>
              <span v-if="parsedList.invalid.length" class="font-bold text-danger">
                {{ labels.invalidRows }}: {{ parsedList.invalid.length }}
              </span>
            </div>

            <div v-if="parsedList.ambiguous.length" class="rounded-xl border border-warning/25 bg-warning/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-warning">
              <div class="mb-1 font-sans font-bold">{{ labels.ambiguousNote }}</div>
              <div v-for="item in parsedList.ambiguous" :key="item.line">{{ item.line }} — {{ item.count }} {{ labels.productsWord }}</div>
            </div>
            <div v-if="parsedList.missing.length" class="max-h-24 overflow-auto rounded-xl border border-danger/25 bg-danger/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-danger">
              <div v-for="line in parsedList.missing" :key="line">{{ line }}</div>
            </div>
            <div v-if="parsedList.invalid.length" class="max-h-24 overflow-auto rounded-xl border border-danger/25 bg-danger/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-danger">
              <div v-for="line in parsedList.invalid" :key="line">{{ line }}</div>
            </div>
          </template>

          <div v-if="importErrors.length" class="max-h-24 overflow-auto rounded-xl border border-danger/25 bg-danger/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-danger">
            <div v-for="line in importErrors" :key="line">{{ line }}</div>
          </div>
        </template>
      </template>

      <!-- ========== 配置与预览阶段 ========== -->
      <template v-else>
        <div class="flex items-center justify-between gap-2">
          <button
            type="button"
            class="inline-flex items-center gap-1 py-1 text-xs font-bold text-accent active:opacity-70"
            data-testid="mobile-label-back"
            @click="goBackToSelect"
          >
            <ChevronLeft :size="16" />
            {{ labels.changeProducts }}
          </button>
          <MobileBadge tone="accent">{{ totalLabels }} {{ labels.labelsWord }}</MobileBadge>
        </div>

        <div class="rounded-xl border border-line bg-surface px-3 py-2.5 shadow-sm">
          <p class="truncate text-xs font-bold text-primary">{{ summaryTitle }}</p>
          <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ summaryDetail }}</p>
        </div>

        <section class="rounded-2xl border border-line bg-surface-raised p-3">
          <template v-if="mode === 'thermal'">
            <div class="flex flex-col items-center gap-2 py-1">
              <div
                class="flex flex-col justify-between overflow-hidden rounded-md bg-white/95 shadow-md"
                data-testid="mobile-label-preview"
                :style="{
                  width: `${preset.w}mm`,
                  height: `${preset.h}mm`,
                  padding: `${preset.padding}mm`,
                  color: '#111',
                }"
              >
                <div
                  v-if="showName"
                  class="overflow-hidden text-center font-extrabold leading-tight"
                  :style="thermalNameStyle"
                >{{ firstPart?.name || "—" }}</div>
                <div v-if="showBarcode && firstPart?.code" class="flex min-h-0 flex-1 items-center justify-center overflow-hidden">
                  <BarcodeSvg :value="firstPart.code" :height="preset.previewBarcodeH" :width="preset.previewBarcodeW" :font-size="7" fallback-format="CODE128" />
                </div>
                <div class="flex flex-col gap-0.5 leading-none">
                  <span
                    v-if="showProductCode"
                    class="truncate font-mono"
                    :style="{ fontSize: `${preset.codeSize}pt`, color: '#333' }"
                  >{{ firstPart?.code || "" }}</span>
                  <div class="text-right">
                    <span
                      v-if="showPriceType"
                      class="block font-black tracking-wide"
                      :style="{ fontSize: `${preset.typeSize}pt`, color: '#444' }"
                    >{{ typeLabel }}</span>
                    <span class="block font-black" :style="{ fontSize: `${preset.priceSize}pt` }">{{ firstPrice.primary }}</span>
                    <span
                      v-if="firstPrice.secondary"
                      class="mt-0.5 block font-bold"
                      :style="{ fontSize: `${Math.max(6, preset.codeSize)}pt` }"
                    >{{ firstPrice.secondary }}</span>
                  </div>
                </div>
              </div>
              <p class="text-[10px] font-medium text-muted">
                {{ labels.previewFirstLabel }} · {{ preset.w }} × {{ preset.h }} mm
              </p>
            </div>
          </template>

          <template v-else>
            <div class="mx-auto w-full max-w-[340px]">
              <div
                class="rounded-lg bg-white/95 p-[3.8%] shadow-lg"
                style="aspect-ratio: 210 / 297"
                data-testid="mobile-label-a4-preview"
              >
                <div
                  class="grid h-full w-full"
                  :style="{
                    gridTemplateColumns: `repeat(${preset.a4Cols}, minmax(0, 1fr))`,
                    gridTemplateRows: `repeat(${preset.a4Rows}, minmax(0, 1fr))`,
                    columnGap: `${preset.gapX}mm`,
                    rowGap: `${preset.gapY}mm`,
                  }"
                >
                  <div
                    v-for="(part, index) in a4Slots.slots"
                    :key="index"
                    class="flex min-h-0 flex-col justify-between overflow-hidden border border-dashed border-line/80 p-0.5"
                    style="color: #111"
                    :data-testid="`mobile-label-a4-slot-${index}`"
                  >
                    <template v-if="part">
                      <span
                        v-if="showName"
                        class="line-clamp-2 text-center text-[5px] font-extrabold leading-[1.05]"
                      >{{ part.name }}</span>
                      <div
                        v-if="showBarcode && part.code"
                        class="flex min-h-0 flex-1 items-center justify-center overflow-hidden"
                      >
                        <BarcodeSvg
                          :value="part.code"
                          :height="Math.round(preset.previewBarcodeH * 0.55)"
                          :width="preset.previewBarcodeW * 0.8"
                          :font-size="4"
                          fallback-format="CODE128"
                        />
                      </div>
                      <div class="flex flex-col leading-none">
                        <span v-if="showProductCode" class="truncate font-mono text-[5px]">{{ part.code }}</span>
                        <div class="text-right">
                          <span v-if="showPriceType" class="block text-[5px] font-black">{{ typeLabel }}</span>
                          <span class="block font-black" :style="{ fontSize: `${Math.max(7, preset.priceSize - 3.2)}pt` }">{{ a4Price(part).primary }}</span>
                          <span
                            v-if="a4Price(part).secondary"
                            class="block text-[5px] font-bold"
                          >{{ a4Price(part).secondary }}</span>
                        </div>
                      </div>
                    </template>
                    <span v-else class="m-auto text-[8px] font-bold" style="color: #999">{{ index + 1 }}</span>
                  </div>
                </div>
              </div>
              <p class="mt-2 text-center text-[10px] font-medium text-muted">
                {{ labels.previewFirstSheet }} · A4 {{ preset.a4Cols }} × {{ preset.a4Rows }} · {{ preset.w }} × {{ preset.h }} mm
              </p>
            </div>
          </template>
        </section>

        <section class="space-y-4 rounded-2xl border border-line bg-surface p-3 shadow-sm">
          <div>
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.formatTitle }}</p>
            <div class="grid grid-cols-2 gap-2">
              <button
                type="button"
                class="rounded-xl border px-3 py-2.5 text-left transition-colors"
                :class="mode === 'thermal' ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary'"
                data-testid="mobile-label-mode-thermal"
                @click="mode = 'thermal'"
              >
                <Rows3 :size="17" />
                <span class="mt-1 block text-xs font-black">80 mm</span>
                <span class="block text-[10px] font-medium opacity-75">{{ labels.individualLabel }}</span>
              </button>
              <button
                type="button"
                class="rounded-xl border px-3 py-2.5 text-left transition-colors"
                :class="mode === 'a4' ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary'"
                data-testid="mobile-label-mode-a4"
                @click="mode = 'a4'"
              >
                <FileText :size="17" />
                <span class="mt-1 block text-xs font-black">A4</span>
                <span class="block text-[10px] font-medium opacity-75">{{ labels.sheetLabel }} {{ preset.a4Cols }} × {{ preset.a4Rows }}</span>
              </button>
            </div>
          </div>

          <div>
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.sizeTitle }}</p>
            <div class="grid grid-cols-3 gap-1.5">
              <button
                v-for="item in labelPresets"
                :key="item.id"
                type="button"
                class="rounded-lg border px-2 py-2 text-center transition-colors"
                :class="labelPreset === item.id ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary'"
                :data-testid="`mobile-label-preset-${item.id}`"
                @click="labelPreset = item.id"
              >
                <span class="block text-[11px] font-black">{{ item.label }}</span>
                <span class="block text-[9px] font-medium opacity-70">mm</span>
              </button>
            </div>
          </div>

          <div>
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.priceTypeTitle }}</p>
            <MobileSegment
              v-model="priceType"
              :options="priceTypeOptions"
            />
          </div>

          <div>
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.currencyTitle }}</p>
            <MobileSegment
              v-model="currency"
              :options="currencyOptions"
            />
            <p class="mt-1.5 text-[10px] font-medium text-muted">
              BCV: <span class="font-mono font-bold text-primary">{{ rateLabel }}</span> Bs/USD
            </p>
          </div>

          <div>
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.copiesTitle }}</p>
            <div class="flex h-11 items-center overflow-hidden rounded-xl border border-line bg-surface">
              <button
                type="button"
                class="flex h-full w-11 items-center justify-center text-muted active:bg-surface-muted active:text-primary"
                :aria-label="$tv('Quitar')"
                data-testid="mobile-label-copies-minus"
                @click="copies = Math.max(1, Number(copies) - 1)"
              >
                <Minus :size="16" />
              </button>
              <input
                v-model.number="copies"
                type="number"
                min="1"
                max="99"
                inputmode="numeric"
                class="h-full min-w-0 flex-1 border-0 bg-transparent text-center font-mono text-base font-black text-primary outline-none"
                data-testid="mobile-label-copies-input"
              />
              <button
                type="button"
                class="flex h-full w-11 items-center justify-center text-muted active:bg-surface-muted active:text-primary"
                :aria-label="$tv('Agregar')"
                data-testid="mobile-label-copies-plus"
                @click="copies = Math.min(99, Number(copies) + 1)"
              >
                <Plus :size="16" />
              </button>
            </div>
          </div>

          <div v-if="mode === 'a4'">
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.startCellTitle }}</p>
            <input
              v-model.number="startCell"
              type="number"
              min="1"
              :max="a4PerSheet"
              inputmode="numeric"
              class="h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
              data-testid="mobile-label-start-cell"
            />
            <p class="mt-1 text-[10px] font-medium text-muted">{{ labels.startCellHint }}</p>
          </div>

          <div>
            <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ labels.contentTitle }}</p>
            <div class="grid grid-cols-2 gap-2 text-[11px] font-bold text-secondary">
              <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
                <input v-model="showName" type="checkbox" class="accent-accent" data-testid="mobile-label-show-name" />
                {{ labels.showName }}
              </label>
              <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
                <input v-model="showBarcode" type="checkbox" class="accent-accent" data-testid="mobile-label-show-barcode" />
                {{ labels.showBarcode }}
              </label>
              <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
                <input v-model="showProductCode" type="checkbox" class="accent-accent" data-testid="mobile-label-show-code" />
                {{ labels.showProductCode }}
              </label>
              <label class="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-2.5 py-2.5">
                <input v-model="showPriceType" type="checkbox" class="accent-accent" data-testid="mobile-label-show-type" />
                {{ labels.showPriceType }}
              </label>
            </div>
          </div>

          <div class="rounded-xl border border-line bg-surface-raised px-3 py-2 text-[10px] font-medium leading-relaxed text-muted">
            <p>{{ summaryCounts }}</p>
            <p class="mt-0.5">{{ mode === "thermal" ? labels.thermalHint : labels.a4Hint }}</p>
            <p class="mt-0.5">{{ labels.printHint }}</p>
          </div>
        </section>
      </template>
    </div>

    <template #footer>
      <div v-if="view === 'select'" class="space-y-2">
        <p
          class="text-[11px] font-bold"
          :class="canContinue ? 'text-success' : 'text-muted'"
          data-testid="mobile-label-select-hint"
        >
          {{ selectFooterHint }}
        </p>
        <div class="grid grid-cols-2 gap-2">
          <MobileButton variant="secondary" block data-testid="mobile-label-cancel" @click="requestClose">
            {{ labels.cancel }}
          </MobileButton>
          <MobileButton block :disabled="!canContinue" data-testid="mobile-label-continue" @click="continueToOptions">
            <Printer :size="16" />
            {{ continueLabel }}
          </MobileButton>
        </div>
      </div>
      <div v-else class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block data-testid="mobile-label-back-footer" @click="goBackToSelect">
          {{ labels.back }}
        </MobileButton>
        <MobileButton block :disabled="!flatLabels.length" data-testid="mobile-label-print" @click="handlePrint">
          <Printer :size="16" />
          {{ printButtonText }}
        </MobileButton>
      </div>
    </template>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onDeactivated, ref, watch } from "vue";
import { useQuery } from "@tanstack/vue-query";
import {
  ChevronLeft,
  FileText,
  Loader2,
  Minus,
  Plus,
  Printer,
  RotateCcw,
  Rows3,
  Upload,
  WifiOff,
  X,
} from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import BarcodeSvg from "../components/ui/BarcodeSvg.vue";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney, formatNumber } from "../utils/money";
import { getAllParts } from "../offline/db";
import { fetchMobileCached, isMobileOnline } from "./offline";
import {
  CURRENCIES,
  LABEL_PRESETS,
  PRICE_TYPES,
  buildFirstA4Slots,
  buildLabelPrintDocument,
  calculateTotalPages,
  displayPrice,
  flattenLabels,
  getLabelPreset,
  labelPresetForTemplate,
  printHtmlDocument,
  resolveLabelList,
  typeLabelFor,
} from "./labelPrint";
import { refreshPrintTemplate } from "../composables/usePrintTemplate";

const props = defineProps({
  open: { type: Boolean, default: false },
  initialPart: { type: Object, default: null },
});
const emit = defineEmits(["close"]);

const { showToast } = useNotifications();

const labels = localizeReactive({
  title: "Etiquetas de precio",
  productTab: "Por producto",
  listTab: "Por lista",
  addProduct: "Agregar producto",
  searchPlaceholder: "Buscar producto por código o nombre",
  searchEmpty: "No se encontraron productos.",
  selectedProducts: "Seleccionados",
  noSelected: "Aún no hay productos seleccionados",
  selected: "Seleccionado",
  general: "GENERAL",
  loading: "Cargando...",
  retry: "Reintentar",
  listNote: "Sube un Excel/CSV o pega una lista con códigos y cantidad, una línea por producto. La marca es opcional cuando el código se repite.",
  offlineListNote: "Sin conexión: puedes pegar la lista y usar los productos guardados; la carga de archivos requiere conexión.",
  upload: "Subir Excel / CSV",
  reading: "Leyendo…",
  listHint: "Pega una lista con código y cantidad, una línea por producto. Ejemplo: ABC-123, 5",
  labelsToPrint: "Etiquetas a imprimir",
  notFound: "No encontrados",
  ambiguous: "Código repetido",
  invalidRows: "Filas inválidas",
  ambiguousNote: "Este código existe en varios productos. Agregue la marca para elegir uno.",
  productsWord: "productos",
  catalogLoading: "Cargando...",
  catalogError: "No se pudo cargar el catálogo de productos.",
  changeProducts: "Cambiar productos",
  labelsWord: "etiquetas",
  previewFirstLabel: "Vista previa de la primera etiqueta",
  previewFirstSheet: "Vista previa de la primera hoja",
  formatTitle: "Formato de impresión",
  individualLabel: "Etiqueta individual",
  sheetLabel: "Hoja",
  sizeTitle: "Tamaño de etiqueta",
  priceTypeTitle: "Tipo de precio",
  currencyTitle: "Moneda",
  copiesTitle: "Copias por producto",
  startCellTitle: "Empezar en la celda",
  startCellHint: "Las celdas anteriores se dejan en blanco.",
  contentTitle: "Contenido",
  showName: "Nombre",
  showBarcode: "Código en barras",
  showProductCode: "Código",
  showPriceType: "Tipo",
  thermalHint: "En el diálogo elija la impresora de 80 mm.",
  a4Hint: "Imprima en A4 al 100 %, sin ajustar a la página.",
  printHint: "Al imprimir se abrirá el diálogo de impresión del navegador.",
  cancel: "Cancelar",
  back: "Volver",
});

const pickerMode = ref("product");
const view = ref("select");
const sourceKind = ref("product");

const selectedParts = ref([]);
const searchQuery = ref("");
const debouncedSearchQuery = ref("");
let searchTimeout = null;
let openSession = 0;

const fileInput = ref(null);
const importing = ref(false);
const importedName = ref("");
const importError = ref("");
const importErrors = ref([]);
const raw = ref("");
const catalogParts = ref([]);
const catalogLoading = ref(false);
const catalogLoaded = ref(false);
const catalogError = ref("");
let catalogPromise = null;

const mode = ref("thermal");
const priceType = ref("retail");
const currency = ref("USD");
const bcvRate = ref(0);
const copies = ref(1);
const startCell = ref(1);
const labelPreset = ref("standard");
const showName = ref(true);
const showBarcode = ref(true);
const showProductCode = ref(true);
const showPriceType = ref(true);

const labelPresets = LABEL_PRESETS;
// 生效标签模板（仅自定义模板时非空）：覆盖尺寸并决定打印区块。
const labelTemplate = ref(null);
const preset = computed(() => labelPresetForTemplate(getLabelPreset(labelPreset.value), labelTemplate.value));
const a4PerSheet = computed(() => preset.value.a4Cols * preset.value.a4Rows);
const rateLabel = computed(() => (bcvRate.value ? formatNumber(bcvRate.value, 2) : "—"));

const pickerOptions = computed(() => [
  { key: "product", label: labels.productTab },
  { key: "list", label: labels.listTab },
]);
const priceTypeOptions = PRICE_TYPES.map((item) => ({ key: item.value, label: item.label }));
const currencyOptions = CURRENCIES.map((item) => ({ key: item.value, label: item.label }));

const parsedList = computed(() => resolveLabelList(raw.value, catalogParts.value));
const listLabels = computed(() => parsedList.value.rows);
const activeParts = computed(() =>
  sourceKind.value === "list" ? listLabels.value : selectedParts.value,
);
const flatLabels = computed(() => flattenLabels(activeParts.value, copies.value));
const firstPart = computed(() => flatLabels.value[0] || null);

const typeLabel = computed(() => typeLabelFor(priceType.value));
const previewPriceOptions = computed(() => ({
  mode: mode.value,
  priceType: priceType.value,
  currency: currency.value,
  bcvRate: bcvRate.value,
}));
const firstPrice = computed(() =>
  firstPart.value
    ? displayPrice(firstPart.value, previewPriceOptions.value)
    : { primary: "—", secondary: "" },
);
const a4Price = (part) =>
  displayPrice(part, {
    mode: "a4",
    priceType: priceType.value,
    currency: currency.value,
    bcvRate: bcvRate.value,
  });

const hasPreviewBarcode = computed(() => showBarcode.value && Boolean(firstPart.value?.code));
const thermalNameStyle = computed(() => {
  if (hasPreviewBarcode.value) {
    return {
      fontSize: `${preset.value.nameSize}pt`,
      height: `${preset.value.nameHeight}mm`,
      display: "-webkit-box",
      WebkitBoxOrient: "vertical",
      WebkitLineClamp: preset.value.nameLines,
    };
  }
  return {
    fontSize: `${preset.value.nameSize}pt`,
    flex: "1 1 auto",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "1mm 0",
  };
});

const totalLabels = computed(() => flatLabels.value.length);
const totalPages = computed(() =>
  calculateTotalPages({
    partsCount: activeParts.value.length,
    copies: copies.value,
    mode: mode.value,
    preset: preset.value,
    startCell: startCell.value,
  }),
);
const a4Slots = computed(() =>
  buildFirstA4Slots({
    parts: activeParts.value,
    copies: copies.value,
    preset: preset.value,
    startCell: startCell.value,
  }),
);

const summaryTitle = computed(() => {
  const first = activeParts.value[0];
  if (!first) return labels.title;
  const remaining = activeParts.value.length - 1;
  return remaining > 0 ? `${first.name || first.code} +${remaining}` : first.name || first.code || labels.title;
});
const summaryCounts = computed(() =>
  `${activeParts.value.length} ${localize("productos")} · ${totalLabels.value} ${localize("etiquetas")} · ${totalPages.value} ${localize("páginas")}`,
);
const summaryDetail = computed(() => {
  const first = activeParts.value[0];
  if (!first) return "";
  return `${first.code || "—"} · ${summaryCounts.value}`;
});

const canContinue = computed(() => {
  if (view.value !== "select") return false;
  if (pickerMode.value === "product") return selectedParts.value.length > 0;
  return !catalogLoading.value && !catalogError.value && listLabels.value.length > 0;
});
const continueLabel = computed(() => {
  if (pickerMode.value === "product") {
    return `${localize("Configurar etiquetas")} (${selectedParts.value.length})`;
  }
  return `${localize("Imprimir etiqueta")} (${listLabels.value.length})`;
});
const selectFooterHint = computed(() => {
  if (pickerMode.value === "product") {
    const n = selectedParts.value.length;
    if (!n) return localize("Selecciona al menos un producto para continuar");
    return n === 1
      ? localize("1 producto seleccionado")
      : localizeTemplate("{n} productos seleccionados", { n });
  }
  if (catalogLoading.value) return labels.catalogLoading;
  if (catalogError.value) return labels.catalogError;
  const n = listLabels.value.length;
  if (!n) return localize("Ingresa una lista válida para continuar");
  return n === 1
    ? localize("1 etiqueta a imprimir")
    : localizeTemplate("{n} etiquetas a imprimir", { n });
});
const printButtonText = computed(() => {
  const base = localize("Imprimir");
  return totalPages.value > 1 ? `${base} (${totalPages.value})` : base;
});

function clearSearchTimer() {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
}

function resetState() {
  clearSearchTimer();
  openSession += 1;
  view.value = "select";
  pickerMode.value = "product";
  sourceKind.value = "product";
  selectedParts.value = [];
  searchQuery.value = "";
  debouncedSearchQuery.value = "";
  if (fileInput.value) fileInput.value.value = "";
  importing.value = false;
  importedName.value = "";
  importError.value = "";
  importErrors.value = [];
  raw.value = "";
  catalogParts.value = [];
  catalogLoading.value = false;
  catalogLoaded.value = false;
  catalogError.value = "";
  catalogPromise = null;
  mode.value = "thermal";
  priceType.value = "retail";
  currency.value = "USD";
  bcvRate.value = 0;
  copies.value = 1;
  startCell.value = 1;
  labelPreset.value = "standard";
  showName.value = true;
  showBarcode.value = true;
  showProductCode.value = true;
  showPriceType.value = true;
}

const searchQueryObj = useQuery({
  queryKey: computed(() => [
    "mobile",
    "label-product-search",
    debouncedSearchQuery.value.trim(),
  ]),
  enabled: computed(() => props.open && view.value === "select" && pickerMode.value === "product"),
  queryFn: async () => {
    const params = new URLSearchParams({ page: "1", page_size: "20" });
    const q = debouncedSearchQuery.value.trim();
    if (q) params.set("q", q);
    const res = await fetchMobileCached(`/api/products/paginated?${params.toString()}`, { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    return (Array.isArray(res.data?.items) ? res.data.items : []).slice(0, 20);
  },
});

const searchResults = computed(() => searchQueryObj.data.value || []);
const searchLoaded = computed(() => searchQueryObj.data.value !== undefined);
const searchLoading = computed(() => searchQueryObj.isFetching.value);
const searchError = computed(() => {
  if (!searchQueryObj.isError.value) return "";
  const err = searchQueryObj.error.value;
  return typeof err?.message === "string" && err.message
    ? err.message
    : localize("No se pudieron cargar los datos.");
});

function loadSearchResults(query) {
  const next = String(query ?? "");
  if (debouncedSearchQuery.value !== next) {
    debouncedSearchQuery.value = next;
    return;
  }
  return searchQueryObj.refetch();
}

function handleSearchInput() {
  clearSearchTimer();
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    debouncedSearchQuery.value = searchQuery.value;
  }, 350);
}

function clearSearch() {
  clearSearchTimer();
  debouncedSearchQuery.value = "";
}

function setPickerMode(nextMode) {
  if (!nextMode || pickerMode.value === nextMode) return;
  pickerMode.value = nextMode;
  if (nextMode === "list") {
    loadCatalog();
  }
}

async function loadCatalog(force = false) {
  if (catalogLoaded.value && !force) return;
  if (catalogPromise) return catalogPromise;
  const session = openSession;
  catalogLoading.value = true;
  catalogError.value = "";
  catalogPromise = (async () => {
    try {
      const res = await fetchMobileCached("/api/products", { timeoutMs: 12000 });
      if (session !== openSession) return;
      if (res.ok && Array.isArray(res.data)) {
        catalogParts.value = res.data;
        catalogLoaded.value = true;
        return;
      }
      throw new Error(res.response ? await readApiError(res.response) : "");
    } catch (error) {
      if (session !== openSession) return;
      const cached = await getAllParts().catch(() => []);
      if (session !== openSession) return;
      if (Array.isArray(cached) && cached.length) {
        catalogParts.value = cached;
        catalogLoaded.value = true;
        catalogError.value = "";
      } else {
        catalogError.value = typeof error?.message === "string" && error.message
          ? error.message
          : localize("No se pudo cargar el catálogo de productos.");
      }
    } finally {
      if (session === openSession) {
        catalogLoading.value = false;
        catalogPromise = null;
      }
    }
  })();
  return catalogPromise;
}

async function loadBcvRate() {
  const session = openSession;
  try {
    const res = await fetchMobileCached("/api/settings/bcv-rate", { timeoutMs: 6000 });
    if (session === openSession && res.ok && res.data) {
      bcvRate.value = Number(res.data.rate) || 0;
    }
  } catch {
    /* 无汇率时按 0 显示 */
  }
}

function isSelected(partId) {
  return selectedParts.value.some((part) => part.id === partId);
}

function toggleSelected(part) {
  if (!part?.id) return;
  const index = selectedParts.value.findIndex((item) => item.id === part.id);
  if (index >= 0) selectedParts.value.splice(index, 1);
  else selectedParts.value.push({ ...part });
}

function removeSelected(partId) {
  selectedParts.value = selectedParts.value.filter((part) => part.id !== partId);
}

function handleFileChange(event) {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (file) importFile(file);
}

async function importFile(file) {
  if (!isMobileOnline.value) {
    showToast(labels.offlineListNote, "error");
    return;
  }
  if (file.size > 2 * 1024 * 1024) {
    showToast(localize("El archivo supera el límite de 2 MB."), "error");
    return;
  }
  importing.value = true;
  importError.value = "";
  importErrors.value = [];
  importedName.value = file.name;
  try {
    const form = new FormData();
    form.append("file", file);
    const res = await apiFetch("/api/products/labels/parse", {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      throw new Error(await readApiError(res));
    }
    const data = await res.json().catch(() => ({}));
    const rows = Array.isArray(data.rows) ? data.rows : [];
    raw.value = rows
      .map((row) =>
        [row.code, row.quantity, row.brand]
          .filter((value) => value !== null && value !== "")
          .join(", "),
      )
      .join("\n");
    importErrors.value = (Array.isArray(data.errors) ? data.errors : []).map(
      (error) => `${error.line}: ${error.message}`,
    );
    if (!rows.length) importError.value = localize("El archivo no contiene filas válidas.");
  } catch (error) {
    importError.value = error?.message || localize("No se pudo leer el archivo.");
  } finally {
    importing.value = false;
  }
}

function continueToOptions() {
  if (!canContinue.value) return;
  sourceKind.value = pickerMode.value;
  view.value = "options";
}

function goBackToSelect() {
  view.value = "select";
  pickerMode.value = sourceKind.value;
  if (sourceKind.value === "list") {
    loadCatalog();
  }
}

function requestClose() {
  clearSearchTimer();
  emit("close");
}

async function handlePrint() {
  if (!activeParts.value.length) return;
  try {
    const template = await refreshPrintTemplate("label", "label", "html", { maxAgeMs: 30000 });
    labelTemplate.value = template;
    const html = buildLabelPrintDocument({
      parts: activeParts.value,
      preset: getLabelPreset(labelPreset.value),
      mode: mode.value,
      priceType: priceType.value,
      currency: currency.value,
      bcvRate: bcvRate.value,
      copies: copies.value,
      startCell: startCell.value,
      showName: showName.value,
      showBarcode: showBarcode.value,
      showProductCode: showProductCode.value,
      showPriceType: showPriceType.value,
      template,
    });
    printHtmlDocument(html);
  } catch (error) {
    console.error("[mobile-label-sheet] print failed", error);
    showToast(localize("No se pudo abrir la impresión. Permita las ventanas emergentes e inténtelo de nuevo."), "error");
  }
}

watch(copies, (value) => {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 1) copies.value = 1;
  else if (n > 99) copies.value = 99;
  else if (!Number.isInteger(n)) copies.value = Math.trunc(n);
});
watch(startCell, (value) => {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 1) startCell.value = 1;
  else if (n > a4PerSheet.value) startCell.value = a4PerSheet.value;
  else if (!Number.isInteger(n)) startCell.value = Math.trunc(n);
});
watch(labelPreset, () => {
  startCell.value = 1;
});

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    resetState();
    loadBcvRate();
    refreshPrintTemplate("label", "label", "html", { maxAgeMs: 30000 })
      .then((template) => {
        labelTemplate.value = template;
        const start = Number(template?.layout?.start_cell) || 1;
        const perSheet = Math.max(1, preset.value.a4Cols * preset.value.a4Rows);
        startCell.value = Math.max(1, Math.min(perSheet, start));
      })
      .catch(() => {});
    if (props.initialPart) {
      selectedParts.value = [{ ...props.initialPart }];
      sourceKind.value = "product";
      view.value = "options";
    }
  },
  { immediate: true },
);

onDeactivated(() => {
  clearSearchTimer();
  if (props.open) emit("close");
});
</script>