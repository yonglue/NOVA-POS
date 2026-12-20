<template>
  <MobileDetailSheet
    :open="open"
    :title="sheetTitle"
    body-class="px-4 pb-4 pt-3"
    @close="requestClose"
  >
    <div class="space-y-3">
      <p
        v-if="!isMobileOnline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span>{{ isCreate ? labels.offlineCreateNote : labels.offlineNote }}</span>
      </p>

      <!-- Datos del producto -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="labels.basicSection" />
        <div>
          <label for="mobile-edit-oem" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.oem }} *</label>
          <input
            id="mobile-edit-oem"
            v-model="form.oem"
            type="text"
            autocomplete="off"
            autocapitalize="characters"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
            :class="fieldErrors.oem ? 'border-danger' : 'border-line'"
            data-testid="edit-product-oem"
          />
          <p v-if="fieldErrors.oem" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.oem }}</p>
        </div>
        <div>
          <label for="mobile-edit-name" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.name }} *</label>
          <input
            id="mobile-edit-name"
            v-model="form.name"
            type="text"
            autocomplete="off"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
            :class="fieldErrors.name ? 'border-danger' : 'border-line'"
            data-testid="edit-product-name"
          />
          <p v-if="fieldErrors.name" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.name }}</p>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label for="mobile-edit-brand" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.brand }}</label>
            <input
              id="mobile-edit-brand"
              v-model="form.brand"
              type="text"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold uppercase text-primary outline-none focus:border-accent"
            />
          </div>
          <div>
            <label for="mobile-edit-category" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.category }}</label>
            <select
              id="mobile-edit-category"
              v-model="form.category"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none"
            >
              <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ cat }}</option>
            </select>
          </div>
        </div>
        <div>
          <label for="mobile-edit-cross" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.crossReferences }}</label>
          <input
            id="mobile-edit-cross"
            v-model="form.cross_references"
            type="text"
            autocomplete="off"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent"
            :placeholder="labels.crossReferencesPlaceholder"
          />
          <p class="mt-1 text-[10px] leading-relaxed text-muted">{{ labels.crossReferencesHint }}</p>
        </div>
      </section>

      <!-- Precios -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="labels.pricesSection" />
        <div v-if="canViewCost">
          <label for="mobile-edit-cost" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.cost }}</label>
          <input
            id="mobile-edit-cost"
            v-model="form.cost_price"
            type="text"
            inputmode="decimal"
            autocomplete="off"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
            :class="fieldErrors.cost_price ? 'border-danger' : 'border-line'"
            data-testid="edit-product-cost"
          />
          <p v-if="fieldErrors.cost_price" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.cost_price }}</p>
        </div>
        <div>
          <label for="mobile-edit-price" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.price }} *</label>
          <input
            id="mobile-edit-price"
            v-model="form.price"
            type="text"
            inputmode="decimal"
            autocomplete="off"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-base font-black tabular-nums text-primary outline-none focus:border-accent"
            :class="fieldErrors.price ? 'border-danger' : 'border-line'"
            data-testid="edit-product-price"
          />
          <p v-if="fieldErrors.price" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.price }}</p>
        </div>
        <p v-if="belowCost" class="flex items-center gap-1.5 rounded-lg bg-danger/10 px-2.5 py-2 text-[11px] font-bold text-danger" data-testid="edit-product-below-cost">
          <AlertTriangle :size="14" class="shrink-0" />
          {{ labels.belowCost }}
        </p>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label for="mobile-edit-mayor" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.mayor }}</label>
            <input
              id="mobile-edit-mayor"
              v-model="form.mayorista_price"
              type="text"
              inputmode="decimal"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              :class="fieldErrors.mayorista_price ? 'border-danger' : 'border-line'"
            />
          </div>
          <div>
            <label for="mobile-edit-taller" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.taller }}</label>
            <input
              id="mobile-edit-taller"
              v-model="form.taller_price"
              type="text"
              inputmode="decimal"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              :class="fieldErrors.taller_price ? 'border-danger' : 'border-line'"
            />
          </div>
          <div>
            <label for="mobile-edit-mayor3" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.mayor3 }}</label>
            <input
              id="mobile-edit-mayor3"
              v-model="form.mayor3_price"
              type="text"
              inputmode="decimal"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              :class="fieldErrors.mayor3_price ? 'border-danger' : 'border-line'"
            />
          </div>
          <div v-if="canViewCost" class="flex flex-col justify-end rounded-xl border border-line bg-surface-raised px-3 py-2">
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.margin }}</span>
            <span class="mt-0.5 font-mono text-sm font-black tabular-nums" :class="marginPct != null && marginPct < 0 ? 'text-danger' : 'text-success'">
              {{ marginPct == null ? "—" : `${marginPct.toFixed(1)}%` }}
            </span>
          </div>
        </div>
        <p v-if="fieldErrors.mayorista_price || fieldErrors.taller_price || fieldErrors.mayor3_price" class="text-[11px] font-semibold text-danger">
          {{ fieldErrors.mayorista_price || fieldErrors.taller_price || fieldErrors.mayor3_price }}
        </p>
      </section>

      <!-- Inventario -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="labels.stockSection" />
        <div v-if="isCreate">
          <label for="mobile-edit-stock" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.initialStock }}</label>
          <input
            id="mobile-edit-stock"
            v-model="form.stock"
            type="text"
            :inputmode="baseAllowsDecimal ? 'decimal' : 'numeric'"
            autocomplete="off"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-base font-black tabular-nums text-primary outline-none focus:border-accent"
            :class="fieldErrors.stock ? 'border-danger' : 'border-line'"
            data-testid="edit-product-stock"
          />
          <p v-if="fieldErrors.stock" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.stock }}</p>
          <p class="mt-1 text-[10px] leading-relaxed text-muted">{{ labels.initialStockHint }}</p>
        </div>
        <div v-else class="flex items-center justify-between gap-3 rounded-xl border border-line/60 bg-surface-raised px-3 py-2.5">
          <div class="min-w-0">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.stock }}</p>
            <p class="mt-1 text-[10px] leading-relaxed text-muted">{{ labels.stockHint }}</p>
          </div>
          <p class="shrink-0 font-mono text-base font-black tabular-nums text-primary">{{ formatQty(stockQty) }}</p>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label for="mobile-edit-min-stock" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.minStock }}</label>
            <input
              id="mobile-edit-min-stock"
              v-model="form.min_stock"
              type="text"
              :inputmode="baseAllowsDecimal ? 'decimal' : 'numeric'"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              :class="fieldErrors.min_stock ? 'border-danger' : 'border-line'"
            />
            <p v-if="fieldErrors.min_stock" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.min_stock }}</p>
          </div>
          <div>
            <label for="mobile-edit-location" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.binLocation }}</label>
            <input
              id="mobile-edit-location"
              v-model="form.bin_location"
              type="text"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
            />
          </div>
        </div>
        <div>
          <label for="mobile-edit-tax" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.taxRate }}</label>
          <select
            id="mobile-edit-tax"
            v-model="form.tax_rate"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none"
          >
            <option v-for="opt in taxOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
          </select>
        </div>
      </section>

      <!-- Unidad y empaque -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="labels.unitSection" />
        <template v-if="hasFmcgPackaging">
          <div class="rounded-xl border border-line/60 bg-surface-raised px-3 py-2.5 text-[11px] leading-relaxed text-secondary">
            <p class="font-bold text-primary">{{ labels.fmcgSummary }}</p>
            <p class="mt-1">
              {{ labels.baseUnit }}: <span class="font-semibold text-primary">{{ fmcgBaseLabel }}</span>
              · {{ labels.packaging }}: <span class="font-semibold text-primary">{{ fmcgPackLabel }}</span>
              · {{ labels.unitsPerPack }}: <span class="font-mono font-bold text-primary">{{ fmcgPackQty }}</span>
            </p>
            <p class="mt-1 text-[10px] text-muted">{{ labels.fmcgLockedHint }}</p>
          </div>
        </template>
        <template v-else>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="mobile-edit-base-unit" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.baseUnit }}</label>
              <select
                id="mobile-edit-base-unit"
                v-model="form.base_unit"
                class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none"
                @change="onBaseUnitChange"
              >
                <option v-for="unit in baseUnitOptions" :key="unit" :value="unit">{{ unit }}</option>
              </select>
            </div>
            <div>
              <label for="mobile-edit-pack-unit" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packaging }}</label>
              <select
                id="mobile-edit-pack-unit"
                :value="form.packaging_qty && Number(form.packaging_qty) > 1 ? form.packaging_unit : ''"
                class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none"
                @change="onPackagingChange($event.target.value)"
              >
                <option value="">{{ labels.noPackaging }}</option>
                <option v-for="unit in packagingUnitOptions" :key="unit" :value="unit">{{ unit }}</option>
              </select>
            </div>
          </div>
          <div v-if="hasPackagingSelected">
            <label for="mobile-edit-pack-qty" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.unitsPerPack }}</label>
            <input
              id="mobile-edit-pack-qty"
              v-model="form.packaging_qty"
              type="text"
              inputmode="numeric"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              :class="fieldErrors.packaging_qty ? 'border-danger' : 'border-line'"
            />
            <p v-if="fieldErrors.packaging_qty" class="mt-1 text-[11px] font-semibold text-danger">{{ fieldErrors.packaging_qty }}</p>
          </div>
        </template>
      </section>

      <!-- Imágenes -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <div class="flex items-center justify-between gap-2">
          <MobileSectionTitle :title="labels.images" />
          <span class="text-[10px] font-semibold text-muted">{{ displayImages.length }}/{{ MAX_IMAGES }}</span>
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div
            v-for="image in displayImages"
            :key="image.key"
            class="group relative aspect-square overflow-hidden rounded-xl border border-line bg-surface-muted"
          >
            <img :src="image.src" alt="" class="h-full w-full object-cover" />
            <span
              v-if="image.kind === 'new'"
              class="absolute left-1 top-1 rounded-md bg-accent px-1.5 py-0.5 text-[9px] font-black uppercase text-white"
            >{{ labels.newImage }}</span>
            <button
              type="button"
              :aria-label="image.kind === 'new' ? labels.removeNewImage : labels.removeImage"
              class="absolute right-1 top-1 flex h-7 w-7 items-center justify-center rounded-full bg-danger text-white shadow-md active:scale-90"
              @click="removeImage(image)"
            >
              <Trash2 :size="13" />
            </button>
          </div>
          <button
            v-if="displayImages.length < MAX_IMAGES"
            type="button"
            class="flex aspect-square flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-line bg-surface-raised text-muted transition-colors active:bg-surface-muted"
            data-testid="edit-product-add-image"
            @click="fileInput?.click()"
          >
            <Camera :size="22" />
            <span class="text-[10px] font-bold">{{ labels.addImage }}</span>
          </button>
        </div>
        <p class="text-[10px] text-muted">{{ maxImagesLabel }}</p>
        <input ref="fileInput" type="file" accept="image/*" multiple class="hidden" @change="onFilesSelected" />
      </section>

      <p v-if="errorMessage" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-bold leading-relaxed text-danger">
        {{ errorMessage }}
      </p>
    </div>

    <template #footer>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block :disabled="submitting" @click="requestClose">
          {{ labels.cancel }}
        </MobileButton>
        <MobileButton block :disabled="submitting || !isMobileOnline" data-testid="edit-product-save" @click="attemptSave">
          <Loader2 v-if="submitting" :size="16" class="animate-spin" />
          <Check v-else :size="16" />
          {{ submitting ? labels.saving : labels.save }}
        </MobileButton>
      </div>
    </template>

    <MobileConfirmDialog
      :visible="confirmBelowCost"
      :title="labels.belowCostTitle"
      :message="labels.belowCostConfirm"
      :cancel-text="labels.cancel"
      :confirm-text="labels.saveAnyway"
      @cancel="confirmBelowCost = false"
      @confirm="confirmSave"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onDeactivated, onUnmounted, reactive, ref, watch } from "vue";
import { AlertTriangle, Camera, Check, Loader2, Trash2, WifiOff } from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch, apiUrl, readApiError } from "../utils/api";
import { formatPlainNumber, parseMoneyInput, toMoney } from "../utils/money";
import { formatQty, normalizeQty } from "../utils/quantity";
import { compressImage, parseImages } from "../utils/image";
import {
  getEffectiveBaseUnit,
  getEffectivePackQty,
  getEffectivePackUnit,
  getFmcgPackUnit,
} from "../utils/packaging";
import { isMobileOnline } from "./offline";

const props = defineProps({
  open: { type: Boolean, default: false },
  part: { type: Object, default: null },
});
const emit = defineEmits(["close", "saved", "created"]);

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canViewCost = computed(() => hasPermission("data:cost_view"));
const isCreate = computed(() => !props.part);

const labels = localizeReactive({
  newProduct: "Nuevo producto",
  editProduct: "Editar Producto",
  basicSection: "Datos del producto",
  pricesSection: "Precios",
  stockSection: "Inventario",
  unitSection: "Unidad y empaque",
  oem: "Código",
  name: "Nombre",
  brand: "Marca",
  category: "Categoría",
  crossReferences: "Referencias cruzadas",
  crossReferencesPlaceholder: "Ej: 12345, 67890 (separadas por coma)",
  crossReferencesHint: "Códigos equivalentes: número alterno, código de proveedor, código anterior.",
  cost: "Costo",
  price: "Precio Venta",
  mayor: "Precio Mayor 1",
  taller: "Precio Mayor 2",
  mayor3: "Precio Mayor 3",
  margin: "Margen s/ costo",
  belowCost: "Precio por debajo del costo",
  stock: "Stock",
  initialStock: "Stock inicial",
  initialStockHint: "Carga inicial: se registra como entrada (IN).",
  stockHint: "Los ajustes se registran en Movimiento de inventario.",
  minStock: "Punto reposición",
  binLocation: "Ubicación",
  taxRate: "IVA",
  baseUnit: "Unidad base",
  packaging: "Empaque",
  noPackaging: "Sin empaque",
  unitsPerPack: "Unidades por empaque",
  fmcgSummary: "Empaque configurado por unidades del producto",
  fmcgLockedHint: "Este producto usa unidades FMCG; el empaque se administra en la configuración de unidades.",
  images: "Imágenes",
  newImage: "Nueva",
  addImage: "Añadir",
  removeImage: "Eliminar imagen",
  removeNewImage: "Quitar imagen",
  maxImages: "Máx. {n} · se optimizan a 1600px",
  cancel: "Cancelar",
  save: "Guardar",
  saving: "Guardando...",
  offlineNote: "Sin conexión: la edición de productos requiere conexión.",
  offlineCreateNote: "Sin conexión: crear productos requiere conexión.",
  required: "Obligatorio",
  priceInvalid: "El precio regular debe ser mayor que 0",
  amountInvalid: "Monto inválido",
  minStockInvalid: "Cantidad inválida",
  packQtyInvalid: "Debe ser un entero mayor que 0",
  belowCostTitle: "Precio bajo el costo",
  belowCostConfirm: "El precio de venta es menor que el costo. ¿Desea guardar de todos modos?",
  saveAnyway: "Guardar igual",
});

const sheetTitle = computed(() => (isCreate.value ? labels.newProduct : labels.editProduct));

const MAX_IMAGES = 5;
const categoryOptionsFromApi = ref([]);
const unitsFromApi = ref([]);
let optionsLoaded = false;

const submitting = ref(false);
const errorMessage = ref("");
const confirmBelowCost = ref(false);
const fileInput = ref(null);
const keptImages = ref([]);
const newImages = ref([]);

const form = reactive({
  oem: "",
  name: "",
  brand: "GENERAL",
  category: "General",
  cross_references: "",
  cost_price: "",
  price: "",
  mayorista_price: "",
  taller_price: "",
  mayor3_price: "",
  stock: "0",
  min_stock: "0",
  bin_location: "",
  tax_rate: "0.16",
  base_unit: "Unidad",
  packaging_unit: "",
  packaging_qty: "12",
});

const fieldErrors = reactive({
  oem: "",
  name: "",
  price: "",
  cost_price: "",
  mayorista_price: "",
  taller_price: "",
  mayor3_price: "",
  stock: "",
  min_stock: "",
  packaging_qty: "",
});

const maxImagesLabel = computed(() => localizeTemplate("Máx. {n} · se optimizan a 1600px", { n: MAX_IMAGES }));
const parseLocalQty = (raw) => {
  const text = String(raw ?? "").trim();
  if (!text) return 0;
  return Number(text.replace(",", "."));
};
const stockQty = computed(() => {
  if (isCreate.value) {
    const n = parseLocalQty(form.stock);
    return Number.isFinite(n) && n > 0 ? n : 0;
  }
  return Math.max(0, Number(props.part?.stock) || 0);
});
const hasFmcgPackaging = computed(() => Boolean(getFmcgPackUnit(props.part)));
const fmcgBaseLabel = computed(() => getEffectiveBaseUnit(props.part));
const fmcgPackLabel = computed(() => getEffectivePackUnit(props.part));
const fmcgPackQty = computed(() => getEffectivePackQty(props.part));

const categoryOptions = computed(() => {
  const list = [...categoryOptionsFromApi.value];
  const current = String(form.category || "").trim();
  if (current && !list.some((c) => c.toLowerCase() === current.toLowerCase())) list.unshift(current);
  if (!list.some((c) => c.toLowerCase() === "general")) list.unshift("General");
  return list;
});

const unitNames = computed(() => {
  const list = unitsFromApi.value.map((u) => String(u.name || "").trim()).filter(Boolean);
  const current = String(form.base_unit || props.part?.base_unit || "Unidad").trim() || "Unidad";
  if (!list.includes(current)) list.unshift(current);
  return list;
});
const baseUnitOptions = computed(() => unitNames.value);
const packagingUnitOptions = computed(() =>
  unitNames.value.filter((name) => name !== form.base_unit),
);

const selectedUnit = computed(() =>
  unitsFromApi.value.find(
    (u) => String(u.name || "").trim().toLowerCase() === String(form.base_unit || "").trim().toLowerCase(),
  ),
);
const baseAllowsDecimal = computed(() => {
  if (selectedUnit.value) return Boolean(selectedUnit.value.allows_decimal);
  return Boolean(props.part?.base_unit_allows_decimal);
});

const hasPackagingSelected = computed(
  () => Boolean(form.packaging_unit) && Number(form.packaging_qty) > 1,
);

const taxOptions = computed(() => {
  const base = [
    { value: "0.16", label: localize("16% (Estándar)") },
    { value: "0.08", label: localize("8% (Reducido)") },
    { value: "0", label: localize("0% (Exento)") },
  ];
  const current = String(Number(form.tax_rate ?? 0));
  if (!base.some((o) => String(Number(o.value)) === current)) {
    base.push({ value: form.tax_rate, label: `${(Number(form.tax_rate) * 100).toFixed(0)}%` });
  }
  return base;
});

const displayImages = computed(() => [
  ...keptImages.value.map((path) => ({ kind: "kept", key: `kept:${path}`, path, src: apiUrl(path) })),
  ...newImages.value.map((item) => ({ kind: "new", key: item.id, id: item.id, src: item.url })),
]);

const priceValue = computed(() => parseStrictAmount(form.price));
const costValue = computed(() => parseStrictAmount(form.cost_price));
const marginPct = computed(() => {
  if (!canViewCost.value) return null;
  const cost = costValue.value;
  const price = priceValue.value;
  if (!Number.isFinite(cost) || !Number.isFinite(price) || cost <= 0) return null;
  return ((price - cost) / cost) * 100;
});
const belowCost = computed(() => {
  if (!canViewCost.value) return false;
  const cost = costValue.value;
  const price = priceValue.value;
  return Number.isFinite(cost) && Number.isFinite(price) && cost > 0 && price < cost;
});

function plainAmount(value) {
  const n = Number(value);
  return Number.isFinite(n) ? formatPlainNumber(n, 2) : "0.00";
}

function parseStrictAmount(raw) {
  const text = String(raw ?? "").trim();
  if (!text || text.includes("-")) return NaN;
  return toMoney(parseMoneyInput(text));
}

function resetFieldErrors() {
  Object.keys(fieldErrors).forEach((key) => {
    fieldErrors[key] = "";
  });
  errorMessage.value = "";
}

function cleanupNewImageUrls() {
  newImages.value.forEach((item) => {
    try {
      URL.revokeObjectURL(item.url);
    } catch {
      /* ignore */
    }
  });
  newImages.value = [];
}

function resetForm(part) {
  resetFieldErrors();
  cleanupNewImageUrls();
  const createMode = !part;
  form.oem = part?.oem || "";
  form.name = part?.name || "";
  form.brand = part?.brand || "GENERAL";
  form.category = part?.category || "General";
  form.cross_references = part?.cross_references || "";
  form.cost_price = canViewCost.value ? plainAmount(part?.cost_price ?? 0) : "";
  form.price = part ? plainAmount(part.price) : "";
  form.mayorista_price = part ? plainAmount(part.mayorista_price) : "0.00";
  form.taller_price = part ? plainAmount(part.taller_price) : "0.00";
  form.mayor3_price = part ? plainAmount(part.mayor3_price) : "0.00";
  form.stock = createMode ? "0" : formatQty(part.stock ?? 0);
  form.min_stock = createMode ? "0" : formatQty(part.min_stock ?? 0);
  form.bin_location = part?.bin_location || "";
  form.tax_rate = String(Number(part?.tax_rate ?? 0.16));
  form.base_unit = createMode
    ? "Unidad"
    : (part.base_unit || getEffectiveBaseUnit(part) || "Unidad");
  if (!createMode) {
    const packQty = Number(part.packaging_qty ?? 1);
    const packUnit = String(part.packaging_unit || "").trim();
    if (packQty > 1 && packUnit && packUnit !== form.base_unit) {
      form.packaging_unit = packUnit;
      form.packaging_qty = String(Math.trunc(packQty));
    } else {
      form.packaging_unit = "";
      form.packaging_qty = "12";
    }
  } else {
    form.packaging_unit = "";
    form.packaging_qty = "12";
  }
  keptImages.value = part ? parseImages(part.image_url) : [];
  confirmBelowCost.value = false;
}

function onBaseUnitChange() {
  if (hasFmcgPackaging.value) return;
  if (form.packaging_unit === form.base_unit) {
    form.packaging_unit = "";
    form.packaging_qty = "1";
  }
}

function onPackagingChange(value) {
  if (hasFmcgPackaging.value) return;
  if (!value) {
    form.packaging_unit = "";
    form.packaging_qty = "1";
    return;
  }
  form.packaging_unit = value;
  if (!(Number(form.packaging_qty) > 1)) form.packaging_qty = "12";
}

async function loadOptions() {
  if (optionsLoaded) return;
  try {
    const [catRes, unitRes] = await Promise.all([
      apiFetch("/api/categories", { silent: true }),
      apiFetch("/api/units", { silent: true }),
    ]);
    if (catRes.ok) {
      const data = await catRes.json().catch(() => []);
      if (Array.isArray(data)) categoryOptionsFromApi.value = data.map((c) => c.name).filter(Boolean);
    }
    if (unitRes.ok) {
      const data = await unitRes.json().catch(() => []);
      if (Array.isArray(data)) unitsFromApi.value = data;
    }
    optionsLoaded = categoryOptionsFromApi.value.length > 0 || unitsFromApi.value.length > 0;
  } catch {
    /* 离线或选项加载失败时保留现有分类/单位 */
  }
}

watch(
  form,
  () => {
    Object.keys(fieldErrors).forEach((key) => {
      if (fieldErrors[key]) fieldErrors[key] = "";
    });
    if (errorMessage.value) errorMessage.value = "";
  },
);

watch(
  () => [props.open, props.part?.id],
  ([open]) => {
    if (open) {
      resetForm(props.part || null);
      loadOptions();
    } else {
      cleanupNewImageUrls();
      confirmBelowCost.value = false;
    }
  },
  { immediate: true },
);

async function onFilesSelected(event) {
  const files = Array.from(event.target?.files || []);
  if (event.target) event.target.value = "";
  if (!files.length) return;
  const room = MAX_IMAGES - displayImages.value.length;
  if (room <= 0) {
    showToast(localizeTemplate("Máx. {n} imágenes.", { n: MAX_IMAGES }), "error");
    return;
  }
  const accepted = files.filter((f) => f.type && f.type.startsWith("image/")).slice(0, room);
  if (files.length > room) {
    showToast(localizeTemplate("Máx. {n} imágenes.", { n: MAX_IMAGES }), "error");
  }
  for (const file of accepted) {
    const compressed = await compressImage(file);
    newImages.value.push({
      id: `new-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      file: compressed,
      url: URL.createObjectURL(compressed),
    });
  }
}

function removeImage(image) {
  if (image.kind === "kept") {
    keptImages.value = keptImages.value.filter((path) => path !== image.path);
    return;
  }
  const idx = newImages.value.findIndex((item) => item.id === image.id);
  if (idx !== -1) {
    const [removed] = newImages.value.splice(idx, 1);
    try {
      URL.revokeObjectURL(removed.url);
    } catch {
      /* ignore */
    }
  }
}

function requestClose() {
  if (submitting.value) return;
  emit("close");
}

function validate() {
  resetFieldErrors();
  let ok = true;
  if (!form.oem.trim()) {
    fieldErrors.oem = localize("Obligatorio");
    ok = false;
  }
  if (!form.name.trim()) {
    fieldErrors.name = localize("Obligatorio");
    ok = false;
  }
  const price = parseStrictAmount(form.price);
  if (!Number.isFinite(price) || price <= 0) {
    fieldErrors.price = localize("El precio regular debe ser mayor que 0");
    ok = false;
  }
  if (canViewCost.value) {
    const cost = parseStrictAmount(form.cost_price);
    if (!Number.isFinite(cost) || cost < 0) {
      fieldErrors.cost_price = localize("Monto inválido");
      ok = false;
    }
  }
  for (const key of ["mayorista_price", "taller_price", "mayor3_price"]) {
    const raw = String(form[key] ?? "").trim();
    if (!raw) continue;
    const val = parseStrictAmount(raw);
    if (!Number.isFinite(val) || val < 0) {
      fieldErrors[key] = localize("Monto inválido");
      ok = false;
    }
  }
  if (isCreate.value) {
    const stockRaw = String(form.stock ?? "").trim();
    const stockNum = parseLocalQty(stockRaw);
    if (!Number.isFinite(stockNum) || stockNum < 0) {
      fieldErrors.stock = localize("Cantidad inválida");
      ok = false;
    }
  }
  const minRaw = String(form.min_stock ?? "").trim();
  const minNum = minRaw === "" ? 0 : Number(minRaw.replace(",", "."));
  if (!Number.isFinite(minNum) || minNum < 0) {
    fieldErrors.min_stock = localize("Cantidad inválida");
    ok = false;
  }
  if (!hasFmcgPackaging.value && hasPackagingSelected.value) {
    const packQty = Number(form.packaging_qty);
    if (!Number.isInteger(packQty) || packQty <= 0) {
      fieldErrors.packaging_qty = localize("Debe ser un entero mayor que 0");
      ok = false;
    }
  }
  if (!ok) {
    const firstMessage = Object.values(fieldErrors).find(Boolean);
    if (firstMessage) showToast(firstMessage, "error");
  }
  return ok;
}

function buildPayload() {
  const part = props.part;
  const price = parseStrictAmount(form.price);
  const cost = parseStrictAmount(form.cost_price);
  const amountOrZero = (raw) => {
    const text = String(raw ?? "").trim();
    if (!text) return 0;
    const n = parseStrictAmount(text);
    return Number.isFinite(n) && n >= 0 ? n : 0;
  };
  const minNum = String(form.min_stock ?? "").trim() === ""
    ? 0
    : Number(String(form.min_stock).replace(",", "."));
  const minStock = normalizeQty(minNum, { allowDecimal: baseAllowsDecimal.value, min: 0 });
  const stockValue = isCreate.value
    ? normalizeQty(parseLocalQty(form.stock), { allowDecimal: baseAllowsDecimal.value, min: 0 })
    : stockQty.value;

  let baseUnit;
  let packUnit;
  let packQty;
  if (hasFmcgPackaging.value) {
    baseUnit = String(part.base_unit || getEffectiveBaseUnit(part) || "Unidad").trim();
    packUnit = String(part.packaging_unit || getEffectivePackUnit(part) || baseUnit).trim();
    packQty = Math.max(1, Math.trunc(Number(part.packaging_qty ?? getEffectivePackQty(part)) || 1));
  } else {
    baseUnit = String(form.base_unit || "Unidad").trim() || "Unidad";
    const pQty = Number(form.packaging_qty);
    if (form.packaging_unit && Number.isInteger(pQty) && pQty > 1) {
      packUnit = form.packaging_unit;
      packQty = pQty;
    } else {
      packUnit = baseUnit;
      packQty = 1;
    }
  }

  const payload = {
    oem: form.oem.trim(),
    name: form.name.trim(),
    brand: form.brand.trim() || "GENERAL",
    category: form.category || "General",
    stock: stockValue,
    ...(isCreate.value ? {} : { expected_stock: stockValue }),
    price: String(price),
    mayorista_price: String(amountOrZero(form.mayorista_price)),
    taller_price: String(amountOrZero(form.taller_price)),
    mayor3_price: String(amountOrZero(form.mayor3_price)),
    tax_rate: String(Number(form.tax_rate ?? 0)),
    bin_location: form.bin_location.trim(),
    cross_references: form.cross_references.trim(),
    base_unit: baseUnit,
    packaging_unit: packUnit,
    packaging_qty: packQty,
    min_stock: minStock,
  };
  if (canViewCost.value && Number.isFinite(cost) && cost >= 0) {
    payload.cost_price = String(cost);
  }
  return payload;
}

function attemptSave() {
  if (submitting.value) return;
  if (!validate()) return;
  if (belowCost.value) {
    confirmBelowCost.value = true;
    return;
  }
  submitSave();
}

function confirmSave() {
  confirmBelowCost.value = false;
  submitSave();
}

async function submitSave() {
  if (submitting.value || (!isCreate.value && !props.part)) return;
  submitting.value = true;
  errorMessage.value = "";
  const createMode = isCreate.value;
  try {
    const payload = buildPayload();
    const fd = new FormData();
    fd.append("payload", JSON.stringify(payload));
    if (!createMode) fd.append("keep_paths", JSON.stringify(keptImages.value));
    newImages.value.forEach((item) => fd.append("files", item.file));
    const url = createMode
      ? "/api/products/with-images"
      : `/api/products/${props.part.id}/with-images`;
    const res = await apiFetch(url, {
      method: createMode ? "POST" : "PUT",
      body: fd,
      silent: true,
    });
    if (!res.ok) {
      const message = await readApiError(res);
      errorMessage.value = message;
      showToast(message, "error");
      return;
    }
    const data = await res.json().catch(() => ({}));
    const imageUrl = data.image_url !== undefined
      ? (data.image_url || "")
      : (createMode ? "" : keptImages.value.join(","));
    if (createMode) {
      const created = {
        id: data.id,
        oem: payload.oem,
        internal_code: "",
        name: payload.name,
        brand: payload.brand,
        category: payload.category,
        stock: Number(payload.stock),
        price: Number(payload.price),
        cost_price: payload.cost_price !== undefined ? Number(payload.cost_price) : 0,
        mayorista_price: Number(payload.mayorista_price),
        taller_price: Number(payload.taller_price),
        mayor3_price: Number(payload.mayor3_price),
        tax_rate: Number(payload.tax_rate),
        bin_location: payload.bin_location,
        cross_references: payload.cross_references,
        base_unit: payload.base_unit,
        base_unit_allows_decimal: baseAllowsDecimal.value,
        packaging_unit: payload.packaging_unit,
        packaging_qty: payload.packaging_qty,
        min_stock: payload.min_stock,
        image_url: imageUrl,
      };
      cleanupNewImageUrls();
      showToast(localize("Producto creado"), "success");
      emit("created", created);
      return;
    }
    const merged = {
      ...props.part,
      oem: payload.oem,
      name: payload.name,
      brand: payload.brand,
      category: payload.category,
      price: Number(payload.price),
      cost_price: payload.cost_price !== undefined ? Number(payload.cost_price) : props.part.cost_price,
      mayorista_price: Number(payload.mayorista_price),
      taller_price: Number(payload.taller_price),
      mayor3_price: Number(payload.mayor3_price),
      tax_rate: Number(payload.tax_rate),
      bin_location: payload.bin_location,
      cross_references: payload.cross_references,
      base_unit: payload.base_unit,
      packaging_unit: payload.packaging_unit,
      packaging_qty: payload.packaging_qty,
      min_stock: payload.min_stock,
      stock: stockQty.value,
      image_url: imageUrl,
    };
    cleanupNewImageUrls();
    showToast(localize("Producto actualizado"), "success");
    emit("saved", merged);
  } catch {
    const message = localize("No se pudo guardar el producto.");
    errorMessage.value = message;
    showToast(message, "error");
  } finally {
    submitting.value = false;
    confirmBelowCost.value = false;
  }
}

onDeactivated(() => {
  if (!submitting.value) emit("close");
  cleanupNewImageUrls();
});
onUnmounted(() => cleanupNewImageUrls());
</script>
