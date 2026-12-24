<template>
  <MobileDetailSheet
    :open="open"
    :title="sheetTitle"
    body-class="space-y-3 p-4"
    @close="requestClose"
  >
    <div
      v-if="!isMobileOnline"
      class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      data-testid="inventory-ops-offline-note"
    >
      <WifiOff :size="15" class="mt-0.5 shrink-0" />
      <span>{{ labels.offlineNote }}</span>
    </div>

    <div v-if="!canAdjust" class="rounded-xl border border-line bg-surface-muted px-3 py-2.5 text-[11px] leading-relaxed text-secondary">
      {{ labels.readOnlyNote }}
    </div>

    <MobileSegment
      v-if="modeOptions.length > 1"
      stacked
      :model-value="opsMode"
      :options="modeOptions"
      @update:model-value="setOpsMode"
    />

    <div class="space-y-2">
      <MobileButton block :disabled="searching" @click="openScanner">
        <Camera :size="18" />
        {{ labels.scan }}
      </MobileButton>
      <div @keydown.enter.prevent="runSearch(searchQuery, true)">
        <MobileSearchInput
          v-model="searchQuery"
          :placeholder="labels.searchPlaceholder"
          :clear-label="$tv('Limpiar')"
          @input="onSearchInput"
          @clear="clearSearch"
        />
      </div>
      <p v-if="searching" class="flex items-center gap-1.5 text-[11px] font-semibold text-muted">
        <Loader2 :size="13" class="animate-spin" />
        {{ labels.searching }}
      </p>
      <p v-else-if="searchNotice" class="text-[11px] font-semibold text-warning-dark">{{ searchNotice }}</p>
    </div>

    <!-- 搜索结果 -->
    <div v-if="searchResults.length > 0" class="space-y-2">
      <div class="flex items-center justify-between gap-2">
        <MobileSectionTitle :title="labels.results" />
        <span class="text-[10px] font-bold text-muted">{{ searchResults.length }}</span>
      </div>
      <button
        v-for="part in searchResults"
        :key="part.id"
        type="button"
        class="flex w-full items-center gap-3 rounded-xl border border-line bg-surface p-3 text-left shadow-sm transition-all active:scale-[0.99]"
        data-testid="inventory-search-result"
        @click="pickPart(part)"
      >
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-1.5">
            <MobileBadge tone="accent">{{ part.brand || labels.general }}</MobileBadge>
            <span class="truncate font-mono text-[11px] text-muted">{{ part.code }}</span>
          </div>
          <p class="mt-1 line-clamp-2 text-sm font-bold leading-tight text-primary">{{ part.name }}</p>
          <p class="mt-1 text-[11px] font-semibold text-muted">
            {{ labels.stock }}: <span class="font-mono font-black text-primary">{{ formatStockBreakdown(part) }}</span>
          </p>
        </div>
        <ChevronRight :size="17" class="shrink-0 text-muted" />
      </button>
    </div>

    <!-- 查询结果 -->
    <div
      v-if="opsMode === 'lookup' && lookupResult"
      class="space-y-3 rounded-xl border border-line bg-surface p-3 shadow-sm"
      data-testid="inventory-lookup-result"
    >
      <div class="flex items-start justify-between gap-3">
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-1.5">
            <MobileBadge tone="accent">{{ lookupResult.brand || labels.general }}</MobileBadge>
            <span class="truncate font-mono text-[11px] text-muted">{{ lookupResult.code }}</span>
          </div>
          <h3 class="mt-1.5 text-base font-black leading-tight text-primary">{{ lookupResult.name }}</h3>
        </div>
        <div class="shrink-0 rounded-xl border border-line/60 bg-surface-raised px-2.5 py-1.5 text-right">
          <p class="text-[10px] font-bold uppercase leading-none text-muted">{{ labels.stock }}</p>
          <p class="mt-1 font-mono text-sm font-black leading-tight tabular-nums text-primary">{{ formatStockBreakdown(lookupResult) }}</p>
        </div>
      </div>
      <div v-if="lookupResult.bin_location" class="text-[11px] font-semibold text-muted">
        {{ labels.location }}: <span class="text-primary">{{ lookupResult.bin_location }}</span>
      </div>
      <div v-if="canAdjust" class="grid grid-cols-3 gap-2 border-t border-line/60 pt-3">
        <MobileButton variant="secondary" size="sm" block @click="switchModeWithPart('in', lookupResult)">
          <ArrowDownToLine :size="14" />
          {{ labels.modeIn }}
        </MobileButton>
        <MobileButton variant="secondary" size="sm" block @click="switchModeWithPart('out', lookupResult)">
          <ArrowUpFromLine :size="14" />
          {{ labels.modeOut }}
        </MobileButton>
        <MobileButton variant="secondary" size="sm" block @click="switchModeWithPart('count', lookupResult)">
          <ClipboardList :size="14" />
          {{ labels.modeCount }}
        </MobileButton>
      </div>
    </div>

    <MobileEmpty
      v-else-if="opsMode === 'lookup' && !searching && !searchNotice"
      :text="labels.lookupEmpty"
    />

    <!-- 入库 / 出库清单 -->
    <template v-if="opsMode === 'in' || opsMode === 'out'">
      <div class="flex items-center justify-between gap-2">
        <MobileSectionTitle :title="opsMode === 'in' ? labels.inListTitle : labels.outListTitle" />
        <MobileButton v-if="currentLines.length > 0" variant="ghost" size="sm" @click="clearCurrentLines">
          {{ labels.clear }}
        </MobileButton>
      </div>
      <div
        v-if="currentLines.length === 0"
        class="rounded-xl border border-dashed border-line bg-surface-muted px-4 py-8 text-center text-xs font-medium text-muted"
      >
        {{ opsMode === 'in' ? labels.inEmpty : labels.outEmpty }}
      </div>
      <div v-else class="space-y-2.5">
        <div
          v-for="line in currentLines"
          :key="line.part.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="inventory-op-line"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0 flex-1">
              <p class="truncate font-mono text-[10px] text-muted">{{ line.part.code }}</p>
              <p class="mt-0.5 line-clamp-2 text-sm font-bold leading-tight text-primary">{{ line.part.name }}</p>
            </div>
            <button
              type="button"
              class="-mr-1 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-muted transition-colors active:bg-surface-muted active:text-danger"
              :aria-label="$tv('Quitar producto')"
              @click="removeLine(currentLines, line.part.id)"
            >
              <Trash2 :size="17" />
            </button>
          </div>
          <div class="mt-2 flex items-end justify-between gap-3">
            <div class="min-w-0 text-[11px] text-muted">
              <p>
                {{ labels.stock }}:
                <span class="font-mono font-black text-primary">{{ formatStockBreakdown(line.part) }}</span>
              </p>
              <p class="mt-0.5 font-semibold" :class="stockAfter(line) < 0 ? 'text-danger' : 'text-success'">
                {{ labels.after }}: <span class="font-mono font-black">{{ formatQty(stockAfter(line)) }} {{ unitLabel(line.part, stockAfter(line)) }}</span>
              </p>
            </div>
            <div class="flex shrink-0 items-center gap-1.5">
              <button
                type="button"
                class="flex h-10 w-10 items-center justify-center rounded-xl border border-line bg-surface-raised text-primary transition-all active:scale-95 disabled:opacity-40"
                :disabled="line.quantity <= 1"
                :aria-label="$tv('Disminuir')"
                @click="stepLine(line, -1)"
              >
                <Minus :size="16" />
              </button>
              <input
                :value="formatQty(line.quantity)"
                :inputmode="allowsDecimalQty(line.part) ? 'decimal' : 'numeric'"
                class="h-10 w-16 rounded-xl border border-line bg-surface px-2 text-center font-mono text-sm font-black tabular-nums text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                :aria-label="$tv('Cantidad')"
                @focus="$event.target.select()"
                @change="setLineQuantity(line, $event.target.value)"
              />
              <button
                type="button"
                class="flex h-10 w-10 items-center justify-center rounded-xl border border-line bg-surface-raised text-primary transition-all active:scale-95"
                :aria-label="$tv('Aumentar')"
                @click="stepLine(line, 1)"
              >
                <Plus :size="16" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- 盘点 -->
    <template v-if="opsMode === 'count'">
      <div class="flex items-center justify-between gap-2">
        <MobileSectionTitle :title="labels.countTitle" />
        <MobileButton v-if="countEntries.length > 0" variant="ghost" size="sm" @click="confirmClearOpen = true">
          {{ labels.clear }}
        </MobileButton>
      </div>
      <div
        v-if="countEntries.length === 0"
        class="rounded-xl border border-dashed border-line bg-surface-muted px-4 py-8 text-center text-xs font-medium text-muted"
      >
        {{ labels.countEmpty }}
      </div>
      <div v-else class="space-y-2.5">
        <div
          v-for="entry in countEntries"
          :key="entry.part.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="inventory-count-line"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0 flex-1">
              <p class="truncate font-mono text-[10px] text-muted">{{ entry.part.code }}</p>
              <p class="mt-0.5 line-clamp-2 text-sm font-bold leading-tight text-primary">{{ entry.part.name }}</p>
            </div>
            <button
              type="button"
              class="-mr-1 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-muted transition-colors active:bg-surface-muted active:text-danger"
              :aria-label="$tv('Quitar producto')"
              @click="removeCountEntry(entry.part.id)"
            >
              <Trash2 :size="17" />
            </button>
          </div>
          <div class="mt-2 flex items-end justify-between gap-3">
            <div class="min-w-0 text-[11px] text-muted">
              <p>
                {{ labels.system }}:
                <span class="font-mono font-black text-primary">{{ formatQty(entry.expected_stock) }} {{ unitLabel(entry.part, entry.expected_stock) }}</span>
              </p>
              <p class="mt-0.5 font-semibold" :class="auditLineDiff(entry) === 0 ? 'text-success' : 'text-warning-dark'">
                {{ diffLabel(entry) }}
              </p>
            </div>
            <div class="flex shrink-0 items-center gap-1.5">
              <label class="sr-only" :for="`count-actual-${entry.part.id}`">{{ labels.counted }}</label>
              <input
                :id="`count-actual-${entry.part.id}`"
                :value="formatQty(entry.actual_stock)"
                :inputmode="allowsDecimalQty(entry.part) ? 'decimal' : 'numeric'"
                class="h-10 w-16 rounded-xl border border-line bg-surface px-2 text-center font-mono text-sm font-black tabular-nums text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                @focus="$event.target.select()"
                @change="setCountActual(entry, $event.target.value)"
              />
              <span class="shrink-0 whitespace-nowrap text-[10px] font-semibold text-muted">{{ unitLabel(entry.part, entry.actual_stock) }}</span>
            </div>
          </div>
        </div>
      </div>
    </template>

    <template v-if="canAdjust && opsMode !== 'lookup'" #footer>
      <div class="flex items-center justify-between gap-3">
        <div class="min-w-0">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.summary }}</p>
          <p class="truncate text-xs font-bold text-primary">{{ footerSummary }}</p>
        </div>
        <MobileButton class="shrink-0" :disabled="activeItemCount === 0" @click="openReview">
          {{ labels.review }}
        </MobileButton>
      </div>
    </template>
  </MobileDetailSheet>

  <MobileBarcodeScanner
    v-if="scannerOpen"
    :open="scannerOpen"
    :continuous="isScanContinuous"
    :feedback="scannerFeedback"
    @close="closeScanner"
    @detected="handleScanDetected"
  />

  <!-- 提交确认 -->
  <MobileBottomSheet
    :open="reviewOpen"
    :title="reviewTitle"
    :close-disabled="submitting"
    @close="closeReview"
  >
    <div class="space-y-3" data-testid="inventory-review-panel">
      <div class="rounded-xl border border-line bg-surface-raised p-3">
        <div class="flex items-center justify-between gap-2">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.summary }}</p>
          <p class="text-xs font-black text-primary">{{ footerSummary }}</p>
        </div>
        <div class="mt-2 max-h-56 space-y-2 overflow-y-auto">
          <div
            v-for="line in reviewLines"
            :key="line.key"
            class="flex items-start justify-between gap-2 rounded-lg bg-surface px-2.5 py-2 text-xs"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate font-bold text-primary">{{ line.name }}</p>
              <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ line.code }}</p>
              <p v-if="line.extra" class="mt-0.5 text-[10px] font-semibold" :class="line.extraClass">{{ line.extra }}</p>
            </div>
            <span class="shrink-0 font-mono text-xs font-black tabular-nums" :class="line.valueClass">{{ line.value }}</span>
          </div>
        </div>
      </div>

      <template v-if="opsMode === 'out'">
        <div>
          <label for="inventory-out-reason" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ labels.reasonOut }}
          </label>
          <input
            id="inventory-out-reason"
            v-model="reviewReason"
            type="text"
            maxlength="120"
            :placeholder="$tv('Ej: Consumo interno')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
            data-testid="inventory-out-reason"
          />
        </div>
        <div>
          <label for="inventory-out-reference" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ labels.reference }}
          </label>
          <input
            id="inventory-out-reference"
            v-model="reviewReference"
            type="text"
            maxlength="80"
            :placeholder="$tv('Opcional')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </div>
        <p class="text-[10px] leading-relaxed text-muted">{{ labels.outHint }}</p>
      </template>

      <template v-if="opsMode === 'count'">
        <div>
          <label for="inventory-count-reason" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ hasAuditDiff ? labels.reasonRequired : labels.reasonOptional }}
          </label>
          <input
            id="inventory-count-reason"
            v-model="reviewReason"
            type="text"
            maxlength="120"
            :placeholder="$tv('Ej: Mercancía dañada, error de conteo')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
            data-testid="inventory-count-reason"
          />
        </div>
        <div>
          <label for="inventory-count-note" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ labels.note }}
          </label>
          <input
            id="inventory-count-note"
            v-model="reviewNote"
            type="text"
            maxlength="160"
            :placeholder="$tv('Opcional')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </div>
      </template>

      <p v-if="opsMode === 'in'" class="text-[10px] leading-relaxed text-muted">{{ labels.inHint }}</p>

      <p v-if="reviewError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-danger" data-testid="inventory-review-error">
        {{ reviewError }}
      </p>
      <p v-if="!isMobileOnline" class="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark">
        {{ labels.offlineSubmitNote }}
      </p>
    </div>

    <template #footer>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block :disabled="submitting" @click="closeReview">
          {{ labels.cancel }}
        </MobileButton>
        <MobileButton block :disabled="submitting || !isMobileOnline" @click="submitReview">
          <Loader2 v-if="submitting" :size="16" class="animate-spin" />
          {{ submitting ? labels.saving : labels.confirm }}
        </MobileButton>
      </div>
    </template>
  </MobileBottomSheet>

  <MobileConfirmDialog
    :visible="confirmClearOpen"
    :title="labels.clearCountTitle"
    :message="labels.clearCountMessage"
    :confirm-text="labels.clear"
    :cancel-text="labels.cancel"
    danger
    @cancel="confirmClearOpen = false"
    @confirm="clearCount"
  />
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from "vue";
import {
  ArrowDownToLine,
  ArrowUpFromLine,
  Camera,
  ChevronRight,
  ClipboardList,
  Loader2,
  Minus,
  Plus,
  Trash2,
  WifiOff,
} from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatStockBreakdown, formatStockUnit } from "../utils/packaging";
import { allowsDecimalQty, formatQty } from "../utils/quantity";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { useAuth } from "../composables/useAuth";
import { getAllParts, putParts } from "../offline/db";
import { fetchMobileCached, isMobileOnline, markMobileNetworkDown, markMobileNetworkUp } from "./offline";
import {
  auditEntriesHaveDiff,
  auditLineDiff,
  buildAuditPayload,
  buildStockInPayload,
  buildStockOutPayload,
  cleanScannedCode,
  fallbackCachedPartSearch,
  normalizeOpsQuantity,
  prioritizeScannedParts,
  resolveScannedPart,
} from "./inventoryOps";
import { searchByBarcode } from "./scanLookup";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";

const MobileBarcodeScanner = defineMobileAsyncSheet(() => import("./MobileBarcodeScanner.vue"));

const props = defineProps({
  open: { type: Boolean, default: false },
  mode: { type: String, default: "lookup" },
  initialPart: { type: Object, default: null },
});
const emit = defineEmits(["close", "completed"]);

const labels = localizeReactive({
  sheetLookup: "Consultar stock",
  sheetIn: "Entrada de inventario",
  sheetOut: "Salida de inventario",
  sheetCount: "Conteo de inventario",
  offlineNote: "Sin conexión: puedes consultar productos guardados y preparar el conteo. Para enviar movimientos necesitas señal.",
  offlineSubmitNote: "Sin conexión: conéctate para enviar el movimiento.",
  readOnlyNote: "Tu cuenta solo puede consultar el stock.",
  modeLookup: "Consultar",
  modeIn: "Entrada",
  modeOut: "Salida",
  modeCount: "Conteo",
  scan: "Escanear código",
  searchPlaceholder: "Buscar código, nombre o referencia...",
  searching: "Buscando...",
  results: "Resultados",
  stock: "Stock",
  general: "GENERAL",
  location: "Ubicación",
  lookupEmpty: "Escanea o busca un producto para consultar su stock.",
  inListTitle: "Productos a ingresar",
  outListTitle: "Productos a retirar",
  inEmpty: "Escanea o busca productos para agregar a la entrada.",
  outEmpty: "Escanea o busca productos para agregar a la salida.",
  countTitle: "Productos contados",
  countEmpty: "Escanea o busca productos para iniciar el conteo.",
  clear: "Limpiar",
  after: "Después",
  system: "Sistema",
  counted: "Contado",
  summary: "Resumen",
  review: "Revisar",
  reviewIn: "Confirmar entrada",
  reviewOut: "Confirmar salida",
  reviewCount: "Revisar conteo",
  reasonOut: "Motivo de salida",
  reasonRequired: "Motivo (obligatorio si hay diferencia)",
  reasonOptional: "Motivo (opcional)",
  reference: "Referencia",
  note: "Nota",
  outHint: "La salida descuenta stock usando el costo actual del producto.",
  inHint: "La entrada usa el costo registrado del producto y queda en el kardex.",
  offlineSubmitNoteShort: "Sin conexión",
  cancel: "Cancelar",
  confirm: "Confirmar",
  saving: "Guardando...",
  clearCountTitle: "¿Limpiar conteo?",
  clearCountMessage: "Se borrarán los productos y cantidades del conteo actual.",
  noResult: "No se encontró el producto {code}.",
  offlineNoResult: "Sin conexión y el producto no está en caché.",
  resultFound: "Encontrado: {name}",
  resultAdded: "Agregado: {name}",
  resultAddedCount: "Contado: {name}",
  multiResult: "Varias coincidencias para {code}. Elige el producto correcto.",
  searchFailed: "No se pudo buscar el producto.",
  stockInsufficient: "Stock insuficiente para {name}.",
  reasonRequiredError: "Indica el motivo de la diferencia.",
  outReasonRequiredError: "Indica el motivo de la salida.",
  noItemsError: "Agrega al menos un producto.",
  stockInSuccess: "Entrada registrada: {n} producto(s).",
  stockOutSuccess: "Salida registrada: {n} producto(s).",
  auditSuccess: "Conteo completado: {changed} ajustado(s), {unchanged} sin diferencia.",
  submitNetworkError: "Sin conexión o sin respuesta. Revisa la señal e inténtalo de nuevo; puedes reintentar sin duplicar el movimiento.",
  countDiffZero: "Sin diferencia",
  countDiff: "Diferencia {n}",
  countDiffUnit: "Diferencia {n} {unit}",
});

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const { currentUserObj } = useAuth();

const canAdjust = computed(() => hasPermission("parts:stock_adjust"));
const opsMode = ref("lookup");
const scannerOpen = ref(false);
const scannerFeedback = ref("");
const lookupResult = ref(null);
const searchQuery = ref("");
const searchResults = ref([]);
const searchNotice = ref("");
const searching = ref(false);
const inLines = ref([]);
const outLines = ref([]);
const countEntries = ref([]);
const countDraftLoaded = ref(false);
const confirmClearOpen = ref(false);

const reviewOpen = ref(false);
const submitting = ref(false);
const reviewError = ref("");
const reviewReason = ref("");
const reviewReference = ref("");
const reviewNote = ref("");
let submitRequestId = "";

let searchTimer = null;
let searchToken = 0;
let applyingInitial = false;
let scanProcessing = false;
let queuedScanCode = "";

const isScanContinuous = computed(() => canAdjust.value && opsMode.value !== "lookup");

const sheetTitle = computed(() => {
  if (opsMode.value === "in") return labels.sheetIn;
  if (opsMode.value === "out") return labels.sheetOut;
  if (opsMode.value === "count") return labels.sheetCount;
  return labels.sheetLookup;
});

const modeOptions = computed(() => {
  const options = [
    { key: "lookup", label: labels.modeLookup, tone: "primary" },
  ];
  if (!canAdjust.value) return options;
  if (inLines.value.length > 0 || opsMode.value === "in") {
    options.push({ key: "in", label: labels.modeIn, tone: "success", count: inLines.value.length || undefined });
  } else {
    options.push({ key: "in", label: labels.modeIn, tone: "success" });
  }
  if (outLines.value.length > 0 || opsMode.value === "out") {
    options.push({ key: "out", label: labels.modeOut, tone: "warning", count: outLines.value.length || undefined });
  } else {
    options.push({ key: "out", label: labels.modeOut, tone: "warning" });
  }
  if (countEntries.value.length > 0 || opsMode.value === "count") {
    options.push({ key: "count", label: labels.modeCount, tone: "danger", count: countEntries.value.length || undefined });
  } else {
    options.push({ key: "count", label: labels.modeCount, tone: "danger" });
  }
  return options;
});

const currentLines = computed(() => (opsMode.value === "in" ? inLines.value : outLines.value));
const activeItemCount = computed(() => {
  if (opsMode.value === "lookup") return 0;
  if (opsMode.value === "count") return countEntries.value.length;
  return currentLines.value.length;
});
const footerSummary = computed(() => {
  if (opsMode.value === "count") {
    const diffCount = countEntries.value.filter((entry) => auditLineDiff(entry) !== 0).length;
    return `${countEntries.value.length} · ${diffCount} con diferencia`;
  }
  return `${activeItemCount.value} producto(s)`;
});
const hasAuditDiff = computed(() => auditEntriesHaveDiff(countEntries.value));
const reviewTitle = computed(() => {
  if (opsMode.value === "in") return labels.reviewIn;
  if (opsMode.value === "out") return labels.reviewOut;
  return labels.reviewCount;
});

const reviewLines = computed(() => {
  if (opsMode.value === "count") {
    return countEntries.value.map((entry) => {
      const diff = auditLineDiff(entry);
      return {
        key: entry.part.id,
        name: entry.part.name,
        code: entry.part.code || "",
        value: `${formatQty(entry.expected_stock)} → ${formatQty(entry.actual_stock)}`,
        valueClass: diff === 0 ? "text-success" : "text-warning-dark",
        extra: diff === 0 ? labels.countDiffZero : diffLabel(entry),
        extraClass: diff === 0 ? "text-success" : "text-warning-dark",
      };
    });
  }
  const isIn = opsMode.value === "in";
  return currentLines.value.map((line) => ({
    key: line.part.id,
    name: line.part.name,
    code: line.part.code || "",
    value: `${isIn ? "+" : "-"}${formatQty(line.quantity)} ${unitLabel(line.part, line.quantity)}`,
    valueClass: isIn ? "text-success" : "text-danger",
  }));
});

function unitName(part) {
  const units = Array.isArray(part?.units) ? part.units : [];
  const base = units.find((unit) => unit?.is_base);
  return base?.name || base?.code || part?.base_unit || "Unidad";
}

function unitLabel(part, qty = 1) {
  const raw = unitName(part);
  return formatStockUnit(raw, qty) || raw;
}

function formatSignedQty(value) {
  const n = Number(value) || 0;
  return `${n > 0 ? "+" : ""}${formatQty(n)}`;
}

function diffLabel(entry) {
  const diff = auditLineDiff(entry);
  if (diff === 0) return labels.countDiffZero;
  return localizeTemplate("Diferencia {n} {unit}", {
    n: formatSignedQty(diff),
    unit: unitLabel(entry.part, diff),
  });
}

function newRequestId(prefix) {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

// ====== 清单/盘点操作 ======
function touchLine(list, part, delta) {
  const existing = list.find((line) => Number(line.part?.id) === Number(part.id));
  if (existing) {
    existing.part = { ...existing.part, ...part };
    existing.quantity = normalizeOpsQuantity(existing.part, Number(existing.quantity) + delta, { min: 1 });
    return;
  }
  list.push({
    part,
    quantity: normalizeOpsQuantity(part, delta, { min: 1 }),
  });
}

function addPartToLines(direction, part, delta = 1) {
  if (!part || !canAdjust.value) return;
  const target = direction === "out" ? outLines.value : inLines.value;
  touchLine(target, part, delta);
}

function addPartToCount(part, { fromScan = false } = {}) {
  if (!part || !canAdjust.value) return;
  const existing = countEntries.value.find((entry) => Number(entry.part?.id) === Number(part.id));
  if (existing) {
    existing.part = { ...existing.part, ...part };
    if (fromScan) {
      existing.actual_stock = normalizeOpsQuantity(part, Number(existing.actual_stock) + 1, { min: 0 });
    }
    return;
  }
  const expected = Number(part.stock) || 0;
  countEntries.value.push({
    part,
    expected_stock: expected,
    actual_stock: fromScan
      ? normalizeOpsQuantity(part, 1, { min: 0 })
      : normalizeOpsQuantity(part, expected, { min: 0 }),
  });
}

function removeLine(list, partId) {
  const index = list.findIndex((line) => Number(line.part?.id) === Number(partId));
  if (index >= 0) list.splice(index, 1);
}

function removeCountEntry(partId) {
  const index = countEntries.value.findIndex((entry) => Number(entry.part?.id) === Number(partId));
  if (index >= 0) countEntries.value.splice(index, 1);
}

function stepLine(line, delta) {
  line.quantity = normalizeOpsQuantity(line.part, Number(line.quantity) + delta, { min: 1 });
}

function setLineQuantity(line, raw) {
  line.quantity = normalizeOpsQuantity(line.part, raw, { min: 1 });
}

function stockAfter(line) {
  const stock = Number(line.part?.stock) || 0;
  const qty = Number(line.quantity) || 0;
  const result = opsMode.value === "in" ? stock + qty : stock - qty;
  return Math.round(result * 1000) / 1000;
}

function setCountActual(entry, raw) {
  entry.actual_stock = normalizeOpsQuantity(entry.part, raw, { min: 0 });
}

function clearCount() {
  countEntries.value = [];
  confirmClearOpen.value = false;
}

function clearCurrentLines() {
  if (opsMode.value === "in") {
    inLines.value = [];
  } else if (opsMode.value === "out") {
    outLines.value = [];
  }
}

// ====== 盘点草稿（本机按账号保存） ======
const draftStorageKey = () => {
  const username = currentUserObj.value?.username || "anon";
  return `nova_mobile_inventory_count_v1:${username}`;
};

function loadCountDraft() {
  if (countDraftLoaded.value) return;
  countDraftLoaded.value = true;
  try {
    const raw = localStorage.getItem(draftStorageKey());
    if (!raw) return;
    const parsed = JSON.parse(raw);
    const entries = Array.isArray(parsed?.entries) ? parsed.entries : [];
    const valid = entries
      .filter((entry) => entry?.part && Number.isFinite(Number(entry.part.id)))
      .map((entry) => ({
        part: entry.part,
        expected_stock: Number(entry.expected_stock) || 0,
        actual_stock: Number(entry.actual_stock) || 0,
      }));
    if (valid.length > 0 && countEntries.value.length === 0) {
      countEntries.value = valid;
    }
  } catch (error) {
    console.warn("No se pudo restaurar el borrador de conteo", error);
  }
}

function persistCountDraft() {
  if (applyingInitial) return;
  try {
    if (countEntries.value.length === 0) {
      localStorage.removeItem(draftStorageKey());
      return;
    }
    localStorage.setItem(
      draftStorageKey(),
      JSON.stringify({
        entries: countEntries.value.map((entry) => ({
          part: entry.part,
          expected_stock: entry.expected_stock,
          actual_stock: entry.actual_stock,
        })),
        updated_at: new Date().toISOString(),
      }),
    );
  } catch (error) {
    /* 本地存储不可用时忽略，不影响作业 */
  }
}

watch(countEntries, persistCountDraft, { deep: true });

watch([reviewReason, reviewReference, reviewNote], () => {
  if (reviewError.value) reviewError.value = "";
});

// ====== 搜索与扫码 ======
function clearPendingSearchTimer() {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
}

function clearSearchState() {
  clearPendingSearchTimer();
  searchToken += 1;
  searchQuery.value = "";
  searchResults.value = [];
  searchNotice.value = "";
  searching.value = false;
}

function scannerFeedbackFor(part) {
  if (opsMode.value === "in") {
    return `${localizeTemplate("Agregado: {name}", { name: part.name })} · ${inLines.value.length}`;
  }
  if (opsMode.value === "out") {
    return `${localizeTemplate("Agregado: {name}", { name: part.name })} · ${outLines.value.length}`;
  }
  if (opsMode.value === "count") {
    const entry = countEntries.value.find((item) => Number(item?.part?.id) === Number(part?.id));
    const count = Number(entry?.actual_stock ?? 0);
    return `${localizeTemplate("Contado: {name}", { name: part.name })} · ${count}`;
  }
  return localizeTemplate("Encontrado: {name}", { name: part.name });
}

function applyResolvedPart(part, { fromScan = false } = {}) {
  if (!part) return;
  lookupResult.value = part;
  searchResults.value = [];
  searchNotice.value = "";
  searchQuery.value = "";
  if (opsMode.value === "lookup") {
    if (scannerOpen.value) scannerFeedback.value = scannerFeedbackFor(part);
    else showToast(localizeTemplate("Encontrado: {name}", { name: part.name }), "success");
    return;
  }
  if (opsMode.value === "in") {
    addPartToLines("in", part, 1);
    if (scannerOpen.value) scannerFeedback.value = scannerFeedbackFor(part);
    else showToast(localizeTemplate("Agregado: {name}", { name: part.name }), "success");
    return;
  }
  if (opsMode.value === "out") {
    addPartToLines("out", part, 1);
    if (scannerOpen.value) scannerFeedback.value = scannerFeedbackFor(part);
    else showToast(localizeTemplate("Agregado: {name}", { name: part.name }), "success");
    return;
  }
  if (opsMode.value === "count") {
    addPartToCount(part, { fromScan });
    if (scannerOpen.value) scannerFeedback.value = scannerFeedbackFor(part);
    else showToast(localizeTemplate("Contado: {name}", { name: part.name }), "success");
  }
}

function pickPart(part) {
  if (!part) return;
  applyResolvedPart(part, { fromScan: false });
}

async function searchLocalFallback(code) {
  try {
    const cached = await getAllParts();
    return fallbackCachedPartSearch(cached, code);
  } catch (error) {
    return [];
  }
}

async function fetchProductSearch(query, { fromScan = false } = {}) {
  const code = fromScan ? cleanScannedCode(query) : String(query || "").trim();
  if (!code) {
    searchResults.value = [];
    searchNotice.value = "";
    return null;
  }
  const token = ++searchToken;
  searching.value = true;
  searchNotice.value = "";
  try {
    if (fromScan) {
      const result = await searchByBarcode(code, { timeoutMs: 6000 });
      if (token !== searchToken) return null;
      if (result.error) {
        searchResults.value = [];
        searchNotice.value = localize("No se pudo buscar el producto.");
        return null;
      }
      const prioritized = result.items;
      const exact = resolveScannedPart(prioritized, code);
      if (exact) {
        applyResolvedPart(exact, { fromScan: true });
        return exact;
      }
      if (prioritized.length > 1) {
        searchQuery.value = code;
        searchResults.value = prioritized;
        searchNotice.value = localizeTemplate("Varias coincidencias para {code}. Elige el producto correcto.", { code });
        return null;
      }
      if (prioritized.length === 1) {
        applyResolvedPart(prioritized[0], { fromScan: true });
        return prioritized[0];
      }
      searchResults.value = [];
      searchNotice.value = result.offline
        ? localize("Sin conexión y el producto no está en caché.")
        : localizeTemplate("No se encontró el producto {code}.", { code });
      return null;
    }

    let items = [];
    try {
      const res = await fetchMobileCached(`/api/parts/search?q=${encodeURIComponent(code)}`, { timeoutMs: 6000 });
      if (!res.ok) throw new Error("search_failed");
      const data = res.data;
      items = Array.isArray(data) ? data : (data?.items || []);
      if (items.length > 0) putParts(items).catch(() => {});
    } catch (error) {
      // 无网络且没有该搜索快照：再用本地商品缓存按编码匹配。
      items = [];
      const fallback = await searchLocalFallback(code);
      if (token !== searchToken) return null;
      if (fallback.length > 0) {
        items = fallback;
      } else if (!isMobileOnline.value) {
        searchResults.value = [];
        searchNotice.value = localizeTemplate("Sin conexión y el producto no está en caché.", { code });
        return null;
      } else {
        throw error;
      }
    }
    if (token !== searchToken) return null;
    const prioritized = prioritizeScannedParts(items, code);
    searchResults.value = prioritized;
    if (prioritized.length === 0) {
      searchNotice.value = localizeTemplate("No se encontró el producto {code}.", { code });
    }
    return prioritized[0] || null;
  } catch (error) {
    if (token !== searchToken) return null;
    searchResults.value = [];
    searchNotice.value = localize("No se pudo buscar el producto.");
    return null;
  } finally {
    if (token === searchToken) searching.value = false;
  }
}

function runSearch(query, immediate = false) {
  const value = String(query || "").trim();
  clearPendingSearchTimer();
  if (!value) {
    searchResults.value = [];
    searchNotice.value = "";
    return;
  }
  if (immediate) {
    void fetchProductSearch(value, { fromScan: false });
    return;
  }
  searchTimer = setTimeout(() => {
    searchTimer = null;
    void fetchProductSearch(value, { fromScan: false });
  }, 350);
}

function onSearchInput() {
  searchNotice.value = "";
  runSearch(searchQuery.value, false);
}

function clearSearch() {
  clearSearchState();
}

function openScanner() {
  clearPendingSearchTimer();
  scannerFeedback.value = "";
  scannerOpen.value = true;
}

function closeScanner() {
  scannerOpen.value = false;
  scannerFeedback.value = "";
}

async function handleScanDetected(code) {
  clearPendingSearchTimer();
  const clean = cleanScannedCode(code);
  if (!clean) return;
  if (!isScanContinuous.value) {
    closeScanner();
    searchQuery.value = clean;
    void fetchProductSearch(clean, { fromScan: true });
    return;
  }
  queuedScanCode = clean;
  if (scanProcessing) return;
  scanProcessing = true;
  try {
    while (queuedScanCode) {
      const next = queuedScanCode;
      queuedScanCode = "";
      const part = await fetchProductSearch(next, { fromScan: true });
      if (!part) {
        queuedScanCode = "";
        closeScanner();
        break;
      }
    }
  } finally {
    scanProcessing = false;
    if (!scannerOpen.value) queuedScanCode = "";
  }
}

// ====== 模式切换与初始化 ======
function normalizeMode(mode) {
  if (!canAdjust.value) return "lookup";
  return ["in", "out", "count"].includes(mode) ? mode : "lookup";
}

function setOpsMode(mode) {
  if (!canAdjust.value) return;
  opsMode.value = normalizeMode(mode);
  if (opsMode.value === "count") loadCountDraft();
  clearSearchState();
  lookupResult.value = null;
}

function switchModeWithPart(mode, part) {
  if (!canAdjust.value || !part) return;
  opsMode.value = normalizeMode(mode);
  clearSearchState();
  if (opsMode.value === "count") {
    loadCountDraft();
    addPartToCount(part, { fromScan: false });
    showToast(localizeTemplate("Contado: {name}", { name: part.name }), "success");
    return;
  }
  addPartToLines(opsMode.value, part, 1);
  showToast(localizeTemplate("Agregado: {name}", { name: part.name }), "success");
}

function initializeFromProps() {
  applyingInitial = true;
  opsMode.value = normalizeMode(props.mode);
  lookupResult.value = null;
  clearSearchState();
  const part = props.initialPart;
  if (part) {
    lookupResult.value = part;
    if (opsMode.value === "in" || opsMode.value === "out") {
      addPartToLines(opsMode.value, part, 1);
    } else if (opsMode.value === "count") {
      loadCountDraft();
      addPartToCount(part, { fromScan: false });
    }
  } else if (opsMode.value === "count") {
    loadCountDraft();
  }
  applyingInitial = false;
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      reviewOpen.value = false;
      reviewError.value = "";
      submitting.value = false;
      confirmClearOpen.value = false;
      scannerFeedback.value = "";
      initializeFromProps();
      return;
    }
    closeScanner();
    reviewOpen.value = false;
    confirmClearOpen.value = false;
    reviewError.value = "";
    submitting.value = false;
    clearPendingSearchTimer();
  },
  { immediate: true },
);

function requestClose() {
  if (submitting.value) return;
  closeScanner();
  reviewOpen.value = false;
  emit("close");
}

// ====== 审核与提交 ======
function openReview() {
  if (activeItemCount.value === 0) return;
  reviewError.value = "";
  reviewReason.value = opsMode.value === "out" ? localize("Salida móvil") : "";
  reviewReference.value = "";
  reviewNote.value = "";
  submitRequestId = newRequestId(`mobile-inv-${opsMode.value}`);
  reviewOpen.value = true;
}

function closeReview() {
  if (submitting.value) return;
  reviewOpen.value = false;
  reviewError.value = "";
}

function validateBeforeSubmit() {
  if (opsMode.value === "in") {
    if (inLines.value.length === 0) return localize("Agrega al menos un producto.");
    return "";
  }
  if (opsMode.value === "out") {
    if (outLines.value.length === 0) return localize("Agrega al menos un producto.");
    const insufficient = outLines.value.find((line) => stockAfter(line) < -0.0001);
    if (insufficient) {
      return localizeTemplate("Stock insuficiente para {name}.", { name: insufficient.part.name });
    }
    if (!String(reviewReason.value || "").trim()) {
      return localize("Indica el motivo de la salida.");
    }
    return "";
  }
  if (opsMode.value === "count") {
    if (countEntries.value.length === 0) return localize("Agrega al menos un producto.");
    if (hasAuditDiff.value && !String(reviewReason.value || "").trim()) {
      return localize("Indica el motivo de la diferencia.");
    }
    return "";
  }
  return "";
}

async function submitReview() {
  if (submitting.value) return;
  const validation = validateBeforeSubmit();
  if (validation) {
    reviewError.value = validation;
    return;
  }
  if (!isMobileOnline.value) {
    reviewError.value = localize("Sin conexión: conéctate para enviar el movimiento.");
    return;
  }
  submitting.value = true;
  reviewError.value = "";
  try {
    let url = "";
    let body = null;
    let prefix = "";
    if (opsMode.value === "in") {
      url = "/api/inventory/stock-in";
      body = buildStockInPayload(inLines.value, submitRequestId);
      prefix = "in";
    } else if (opsMode.value === "out") {
      url = "/api/inventory/batch-movements";
      body = buildStockOutPayload(outLines.value, {
        reason: reviewReason.value,
        reference: reviewReference.value,
        requestId: submitRequestId,
      });
      prefix = "out";
    } else {
      url = "/api/inventory/audit";
      body = buildAuditPayload(countEntries.value, {
        reason: reviewReason.value,
        note: reviewNote.value,
        requestId: submitRequestId,
      });
      prefix = "count";
    }
    const res = await apiFetch(url, {
      method: "POST",
      body: JSON.stringify(body),
      silent: true,
      requestId: submitRequestId,
    });
    if (!res.ok) {
      reviewError.value = await readApiError(res);
      return;
    }
    const data = await res.json().catch(() => ({}));
    markMobileNetworkUp();
    submitting.value = false;
    reviewOpen.value = false;
    let successMessage = "";
    if (prefix === "in") {
      const count = Number(data?.processed_count ?? inLines.value.length);
      successMessage = localizeTemplate("Entrada registrada: {n} producto(s).", { n: count });
      inLines.value = [];
    } else if (prefix === "out") {
      successMessage = localizeTemplate("Salida registrada: {n} producto(s).", { n: outLines.value.length });
      outLines.value = [];
    } else {
      const changed = Number(data?.changed_count ?? countEntries.value.filter((entry) => auditLineDiff(entry) !== 0).length);
      const unchanged = Number(data?.unchanged_count ?? Math.max(countEntries.value.length - changed, 0));
      successMessage = localizeTemplate("Conteo completado: {changed} ajustado(s), {unchanged} sin diferencia.", {
        changed,
        unchanged,
      });
      countEntries.value = [];
      persistCountDraft();
    }
    submitRequestId = "";
    showToast(successMessage, "success");
    emit("completed", { mode: prefix, data });
    emit("close");
  } catch (error) {
    console.warn("Inventory operation failed", error);
    markMobileNetworkDown();
    reviewError.value = localize("Sin conexión o sin respuesta. Revisa la señal e inténtalo de nuevo; puedes reintentar sin duplicar el movimiento.");
  } finally {
    submitting.value = false;
  }
}

onUnmounted(() => {
  clearPendingSearchTimer();
});
</script>