<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Crear productos en lote')"
    size="3xl"
    :z-index="260"
    body-class="p-4 md:p-5"
    panel-class="max-w-[1280px]"
    @update:visible="onVisibleChange"
  >
    <div class="space-y-4" data-testid="bulk-products-modal">
      <!-- 从采购/收银缺失商品带入时的上下文 -->
      <div
        v-if="context"
        class="flex items-start gap-3 rounded-xl border border-accent/25 bg-accent/[0.06] px-3 py-2.5"
      >
        <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
          <PackagePlus :size="17" />
        </div>
        <div class="min-w-0 flex-1">
          <p class="text-xs font-bold text-primary">{{ context.title }}</p>
          <p class="mt-0.5 text-[11px] leading-relaxed text-secondary">{{ context.subtitle }}</p>
        </div>
        <span
          v-if="context.badge"
          class="shrink-0 rounded-full border border-warning/25 bg-warning/10 px-2 py-0.5 text-[10px] font-bold text-warning"
        >
          {{ context.badge }}
        </span>
      </div>

      <p class="text-xs leading-relaxed text-secondary">
        {{ $tv("Los productos se guardan en Inventario con stock inicial 0. No se modifican los productos existentes.") }}
      </p>

      <!-- 空状态：上传 + 粘贴 + 手工行 -->
      <div v-if="!loaded" class="grid gap-3 md:grid-cols-2">
        <div class="flex flex-col gap-3">
          <div
            class="flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-7 text-center transition-colors"
            :class="dragging ? 'border-accent bg-accent/10' : 'border-line bg-surface-raised/50 hover:border-accent/70 hover:bg-accent/[0.04]'"
            role="button"
            tabindex="0"
            data-testid="bulk-dropzone"
            @click="fileInput?.click()"
            @keydown.enter.prevent="fileInput?.click()"
            @keydown.space.prevent="fileInput?.click()"
            @dragover.prevent="dragging = true"
            @dragleave.prevent="dragging = false"
            @drop.prevent="handleDrop"
          >
            <div class="mb-2 flex h-11 w-11 items-center justify-center rounded-xl bg-accent/10 text-accent">
              <Upload v-if="!parsing" :size="22" />
              <Loader2 v-else :size="22" class="animate-spin" />
            </div>
            <p class="text-sm font-bold text-primary">
              {{ parsing ? $tv("Leyendo archivo…") : $tv("Arrastra tu archivo Excel o CSV aquí") }}
            </p>
            <p class="mt-1 text-[11px] text-muted">{{ $tv("o selecciona un archivo desde tu computadora") }}</p>
            <div class="mt-3 flex flex-wrap justify-center gap-1.5">
              <span class="rounded-md border border-line bg-surface px-1.5 py-0.5 text-[10px] font-bold text-secondary">.xlsx</span>
              <span class="rounded-md border border-line bg-surface px-1.5 py-0.5 text-[10px] font-bold text-secondary">.csv</span>
              <span class="rounded-md border border-line bg-surface px-1.5 py-0.5 text-[10px] font-bold text-secondary">{{ $tv("Máx. 5 MB") }}</span>
            </div>
          </div>
          <input
            ref="fileInput"
            data-testid="bulk-file-input"
            type="file"
            accept=".csv,.xlsx"
            class="hidden"
            @change="handleFileSelect"
          />

          <div class="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised/60 px-3 py-2.5">
            <div class="flex min-w-0 items-center gap-2.5">
              <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-muted text-secondary">
                <FileSpreadsheet :size="16" />
              </div>
              <div class="min-w-0">
                <p class="truncate text-xs font-bold text-primary">{{ $tv("Plantilla de creación masiva") }}</p>
                <p class="mt-0.5 truncate text-[10px] text-muted">
                  {{ $tv("Código · Descripción · Marca · Categoría · Unidad · Empaque · Uds. · IVA · Costo · Margen · Precio") }}
                </p>
              </div>
            </div>
            <AppButton variant="secondary" size="xs" :icon="Download" data-testid="bulk-template-download" @click="downloadTemplate">
              {{ $tv("Descargar") }}
            </AppButton>
          </div>
        </div>

        <div class="flex flex-col rounded-xl border border-line bg-surface-raised/40 p-3">
          <div class="mb-2 flex items-center justify-between gap-2">
            <p class="text-xs font-bold text-primary">{{ $tv("Pegar lista de productos") }}</p>
            <span class="text-[10px] text-muted">{{ $tv("Una línea por producto") }}</span>
          </div>
          <textarea
            v-model="pasteText"
            data-testid="bulk-paste-input"
            rows="9"
            spellcheck="false"
            class="min-h-[168px] w-full flex-1 resize-none rounded-xl border border-line bg-surface px-3 py-2 font-mono text-[11px] leading-relaxed text-primary outline-none transition-colors placeholder:text-muted/60 focus:border-accent"
            :placeholder="$tv('SKU-001, Producto de ejemplo\nSKU-002, Segundo producto, GENERAL, General')"
          ></textarea>
          <div class="mt-2 flex items-center justify-between gap-2">
            <p class="text-[10px] leading-relaxed text-muted">
              {{ $tv("Si pegas desde Excel, la primera fila puede incluir los encabezados.") }}
            </p>
            <AppButton variant="secondary" size="sm" :icon="ListPlus" data-testid="bulk-paste-analyze" @click="applyPaste">
              {{ $tv("Analizar lista") }}
            </AppButton>
          </div>
          <button
            type="button"
            class="mt-2 self-start text-[11px] font-bold text-accent hover:underline"
            data-testid="bulk-start-manual"
            @click="startManual"
          >
            {{ $tv("O empieza con una fila vacía") }}
          </button>
        </div>
      </div>

      <!-- 已加载：批量应用 + 行内编辑表格 -->
      <div v-else class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-raised/60 px-3 py-2">
          <div class="flex min-w-0 items-center gap-2.5">
            <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
              <FileSpreadsheet v-if="sourceKind === 'file'" :size="16" />
              <ClipboardList v-else-if="sourceKind === 'paste'" :size="16" />
              <PackagePlus v-else :size="16" />
            </div>
            <span class="max-w-[300px] truncate text-xs font-bold text-primary">{{ activeSourceName || $tv("Productos faltantes") }}</span>
            <span class="rounded-full bg-accent/10 px-2 py-0.5 text-[10px] font-bold text-accent">{{ sourceCountLabel }}</span>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <AppButton variant="secondary" size="xs" :icon="Plus" data-testid="bulk-add-row" @click="addManualRow">
              {{ $tv("Agregar fila") }}
            </AppButton>
            <AppButton variant="secondary" size="xs" :icon="RefreshCw" data-testid="bulk-change-source" @click="resetSource">
              {{ $tv("Cambiar origen") }}
            </AppButton>
            <AppButton variant="ghost" size="xs" :icon="Download" @click="downloadTemplate">
              {{ $tv("Plantilla") }}
            </AppButton>
          </div>
        </div>

        <!-- 批量应用栏 -->
        <div class="flex flex-wrap items-end gap-2 rounded-xl border border-accent/15 bg-accent/[0.04] px-3 py-2.5">
          <div class="min-w-[94px] pr-1">
            <p class="text-[11px] font-black text-primary">{{ $tv("Aplicar a todos") }}</p>
            <p class="mt-0.5 text-[10px] text-muted">{{ $tv("Rellena lo repetido") }}</p>
          </div>
          <label class="flex min-w-[110px] flex-1 flex-col gap-1">
            <span class="text-[10px] font-bold uppercase tracking-wide text-secondary">{{ $tv("Categoría") }}</span>
            <select v-model="applyForm.category" class="h-8 w-full rounded-lg border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
              <option value="">{{ $tv("Sin cambio") }}</option>
              <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ cat }}</option>
            </select>
          </label>
          <label class="flex min-w-[104px] flex-1 flex-col gap-1">
            <span class="text-[10px] font-bold uppercase tracking-wide text-secondary">{{ $tv("Unidad de venta") }}</span>
            <select v-model="applyForm.unit" class="h-8 w-full rounded-lg border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
              <option value="">{{ $tv("Sin cambio") }}</option>
              <option v-for="unit in unitOptions" :key="unit" :value="unit">{{ unit }}</option>
            </select>
          </label>
          <label class="flex min-w-[104px] flex-1 flex-col gap-1">
            <span class="text-[10px] font-bold uppercase tracking-wide text-secondary">{{ $tv("Empaque") }}</span>
            <select v-model="applyForm.pack" class="h-8 w-full rounded-lg border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
              <option value="">{{ $tv("Sin cambio") }}</option>
              <option value="__none__">{{ $tv("Sin empaque") }}</option>
              <option v-for="pack in packagingOptions" :key="pack" :value="pack">{{ pack }}</option>
            </select>
          </label>
          <label class="flex w-[86px] flex-col gap-1">
            <span class="text-[10px] font-bold uppercase tracking-wide text-secondary">{{ $tv("Uds./Emp.") }}</span>
            <input
              v-model="applyForm.units"
              type="number"
              min="1"
              step="1"
              :disabled="applyForm.pack === '__none__'"
              class="h-8 w-full rounded-lg border border-line bg-surface px-2 font-mono text-xs font-bold text-primary outline-none focus:border-accent disabled:cursor-not-allowed disabled:bg-surface-muted"
              placeholder="—"
            />
          </label>
          <label class="flex w-[114px] flex-col gap-1">
            <span class="text-[10px] font-bold uppercase tracking-wide text-secondary">{{ $tv("IVA") }}</span>
            <select v-model="applyForm.iva" class="h-8 w-full rounded-lg border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
              <option value="">{{ $tv("Sin cambio") }}</option>
              <option value="16">16%</option>
              <option value="8">8%</option>
              <option value="0">{{ $tv("Exento") }}</option>
            </select>
          </label>
          <label class="flex w-[108px] flex-col gap-1">
            <span class="text-[10px] font-bold uppercase tracking-wide text-secondary">{{ $tv("Margen") }}</span>
            <select v-model="applyForm.margin" class="h-8 w-full rounded-lg border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
              <option value="">{{ $tv("Sin cambio") }}</option>
              <option value="30">+30%</option>
              <option value="35">+35%</option>
              <option value="40">+40%</option>
            </select>
          </label>
          <AppButton variant="secondary" size="sm" :icon="Wand2" data-testid="bulk-apply-all" @click="applyToAll">
            {{ $tv("Aplicar") }}
          </AppButton>
        </div>

        <!-- 行内编辑表格 -->
        <div class="overflow-auto rounded-xl border border-line bg-surface" style="max-height: 42vh" data-testid="bulk-table-scroll">
          <table class="w-full border-collapse text-xs" style="min-width: 1200px; table-layout: fixed" data-testid="bulk-products-table">
            <colgroup>
              <col style="width: 112px" />
              <col />
              <col style="width: 92px" />
              <col style="width: 122px" />
              <col style="width: 94px" />
              <col style="width: 120px" />
              <col style="width: 68px" />
              <col style="width: 68px" />
              <col style="width: 82px" />
              <col style="width: 66px" />
              <col style="width: 88px" />
              <col style="width: 106px" />
              <col style="width: 38px" />
            </colgroup>
            <thead>
              <tr class="bg-surface-raised text-left text-[10px] font-black uppercase tracking-wide text-secondary">
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Código") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Descripción") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Marca") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Categoría") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Unidad") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Empaque") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2 text-center">{{ $tv("Uds./Emp.") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("IVA") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Costo") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Margen") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Precio reg.") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-2 py-2">{{ $tv("Estado") }}</th>
                <th class="sticky top-0 z-10 bg-surface-raised px-1 py-2"></th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(row, index) in rows"
                :key="row.uid"
                class="border-t border-line/60 align-middle"
                :class="rowStatus(row).type === 'error' ? 'bg-danger/[0.025]' : rowStatus(row).type === 'existing' ? 'bg-warning/[0.035]' : ''"
                :data-testid="`bulk-row-${index}`"
              >
                <td class="px-1.5 py-1.5">
                  <input
                    v-model="row.code"
                    type="text"
                    spellcheck="false"
                    class="h-8 w-full rounded-md border border-line bg-surface px-2 font-mono text-[11px] font-bold uppercase text-primary outline-none transition-colors focus:border-accent"
                    :title="row.code"
                    :aria-label="$tv('Código')"
                    @blur="normalizeRowCode(row)"
                  />
                </td>
                <td class="px-1.5 py-1.5">
                  <input
                    v-model="row.name"
                    type="text"
                    class="h-8 w-full rounded-md border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none transition-colors focus:border-accent"
                    :title="row.name"
                    :aria-label="$tv('Descripción')"
                  />
                </td>
                <td class="px-1.5 py-1.5">
                  <input
                    v-model="row.brand"
                    type="text"
                    spellcheck="false"
                    class="h-8 w-full rounded-md border border-line bg-surface px-2 font-mono text-[11px] font-bold uppercase text-primary outline-none transition-colors focus:border-accent"
                    :title="row.brand"
                    :aria-label="$tv('Marca')"
                    @blur="normalizeRowBrand(row)"
                  />
                </td>
                <td class="px-1.5 py-1.5">
                  <select v-model="row.category" class="h-8 w-full rounded-md border border-line bg-surface px-1.5 text-[11px] font-semibold text-primary outline-none focus:border-accent" :aria-label="$tv('Categoría')">
                    <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ cat }}</option>
                  </select>
                </td>
                <td class="px-1.5 py-1.5">
                  <select v-model="row.base_unit" class="h-8 w-full rounded-md border border-line bg-surface px-1.5 text-[11px] font-semibold text-primary outline-none focus:border-accent" :aria-label="$tv('Unidad')">
                    <option v-for="unit in unitOptions" :key="unit" :value="unit">{{ unit }}</option>
                  </select>
                </td>
                <td class="px-1.5 py-1.5">
                  <select v-model="row.packaging_unit" class="h-8 w-full rounded-md border border-line bg-surface px-1.5 text-[11px] font-semibold text-primary outline-none focus:border-accent" :aria-label="$tv('Empaque')" @change="onPackagingChange(row)">
                    <option value="">{{ $tv("Sin empaque") }}</option>
                    <option v-for="pack in packagingOptions" :key="pack" :value="pack">{{ pack }}</option>
                  </select>
                </td>
                <td class="px-1.5 py-1.5">
                  <input
                    v-model="row.packaging_qty"
                    type="number"
                    min="1"
                    step="1"
                    :disabled="!row.packaging_unit"
                    class="h-8 w-full rounded-md border border-line bg-surface px-1.5 text-center font-mono text-[11px] font-bold text-primary outline-none focus:border-accent disabled:cursor-not-allowed disabled:bg-surface-muted disabled:text-muted"
                    :aria-label="$tv('Uds./Emp.')"
                  />
                </td>
                <td class="px-1.5 py-1.5">
                  <select v-model="row.iva_pct" class="h-8 w-full rounded-md border border-line bg-surface px-1.5 font-mono text-[11px] font-bold text-primary outline-none focus:border-accent" :aria-label="$tv('IVA')">
                    <option v-for="iva in ivaOptionsFor(row)" :key="iva" :value="iva">{{ iva === "0" ? $tv("0%") : iva + "%" }}</option>
                  </select>
                </td>
                <td class="px-1.5 py-1.5">
                  <div class="relative">
                    <span class="pointer-events-none absolute left-1.5 top-1/2 -translate-y-1/2 text-[10px] font-bold text-muted">$</span>
                    <input
                      v-model="row.cost_price"
                      type="text"
                      inputmode="decimal"
                      class="h-8 w-full rounded-md border border-line bg-surface pl-4 pr-1.5 text-right font-mono text-[11px] font-bold text-primary outline-none transition-colors focus:border-accent"
                      :aria-label="$tv('Costo')"
                      @input="onCostInput(row)"
                    />
                  </div>
                </td>
                <td class="px-1.5 py-1.5">
                  <div class="relative">
                    <input
                      v-model="row.margin_pct"
                      type="text"
                      inputmode="decimal"
                      class="h-8 w-full rounded-md border border-line bg-surface pl-1.5 pr-4 text-right font-mono text-[11px] font-bold text-primary outline-none transition-colors focus:border-accent"
                      :aria-label="$tv('Margen')"
                      @input="onMarginInput(row)"
                    />
                    <span class="pointer-events-none absolute right-1.5 top-1/2 -translate-y-1/2 text-[10px] font-bold text-muted">%</span>
                  </div>
                </td>
                <td class="px-1.5 py-1.5">
                  <div class="relative">
                    <span class="pointer-events-none absolute left-1.5 top-1/2 -translate-y-1/2 text-[10px] font-bold text-muted">$</span>
                    <input
                      v-model="row.price"
                      type="text"
                      inputmode="decimal"
                      class="h-8 w-full rounded-md border border-line bg-surface pl-4 pr-1.5 text-right font-mono text-[11px] font-black text-primary outline-none transition-colors focus:border-accent"
                      :aria-label="$tv('Precio regular')"
                      @input="onPriceInput(row)"
                    />
                  </div>
                </td>
                <td class="px-1.5 py-1.5">
                  <span
                    class="inline-flex max-w-full items-center gap-1 rounded-full px-2 py-1 text-[10px] font-bold"
                    :class="statusClass(rowStatus(row).type)"
                    :title="rowStatus(row).detail || rowStatus(row).label"
                  >
                    <CheckCircle2 v-if="rowStatus(row).type === 'ready'" :size="11" />
                    <AlertTriangle v-else-if="rowStatus(row).type === 'error'" :size="11" />
                    <Clock3 v-else :size="11" />
                    <span class="truncate">{{ rowStatus(row).label }}</span>
                  </span>
                </td>
                <td class="px-1 py-1.5 text-center">
                  <button
                    type="button"
                    :data-testid="`bulk-remove-${index}`"
                    class="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted transition-colors hover:bg-danger/10 hover:text-danger"
                    :title="$tv('Quitar fila')"
                    :aria-label="$tv('Quitar fila')"
                    @click="removeRow(index)"
                  >
                    <Trash2 :size="14" />
                  </button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="13" class="px-3 py-10 text-center text-xs font-semibold text-muted">
                  {{ $tv("No hay filas. Agrega una fila o cambia el origen.") }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 px-1 text-[10px] text-muted">
          <span>{{ $tv("El precio regular se calcula sobre el costo y puedes ajustarlo fila por fila.") }}</span>
          <span>
            {{ $tv("Stock inicial") }}: <b class="font-mono text-primary">0</b> · {{ $tv("Empaque opcional") }}
          </span>
        </div>
      </div>
    </div>

    <template #footer-meta>
      <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
        <span class="inline-flex items-center gap-1.5 text-[11px] font-bold" :class="footerTone">
          <CheckCircle2 v-if="stats.ready > 0 && stats.error === 0" :size="14" />
          <AlertTriangle v-else :size="14" />
          <span>{{ footerText }}</span>
        </span>
        <span class="hidden text-[10px] text-muted xl:inline">
          {{ $tv("Stock inicial 0 · No modifica productos existentes") }}
        </span>
      </div>
    </template>

    <template #footer>
      <AppButton variant="secondary" size="md" :disabled="submitting" @click="close">
        {{ $tv("Cancelar") }}
      </AppButton>
      <AppButton
        variant="primary"
        size="md"
        write-action
        :icon="Layers"
        :loading="submitting"
        :disabled="!canSubmit"
        data-testid="bulk-create-submit"
        @click="submit"
      >
        {{ submitLabel }}
      </AppButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from "vue";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock3,
  Download,
  FileSpreadsheet,
  Layers,
  ListPlus,
  Loader2,
  PackagePlus,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  Wand2,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiDownload } from "../../utils/download";
import { apiFetch, readApiError } from "../../utils/api";
import { formatPlainNumber } from "../../utils/money";
import { localize, localizeTemplate } from "../../composables/useI18n";
import { useNotifications } from "../../composables/useNotifications";

const props = defineProps({
  visible: { type: Boolean, default: false },
  existingParts: { type: Array, default: () => [] },
  categories: { type: Array, default: () => [] },
  initialRows: { type: Array, default: () => [] },
  context: { type: Object, default: null },
  sourceName: { type: String, default: "" },
});

const emit = defineEmits(["update:visible", "created"]);
const { showToast } = useNotifications();

const fileInput = ref(null);
const dragging = ref(false);
const parsing = ref(false);
const submitting = ref(false);
const loaded = ref(false);
const sourceKind = ref("file"); // file | paste | manual | context
const activeSourceName = ref("");
const pasteText = ref("");
const rows = ref([]);
let uidSeed = 1;

const applyForm = reactive({
  category: "",
  unit: "",
  pack: "",
  units: "",
  iva: "",
  margin: "",
});

const normalizeCode = (value) => String(value ?? "").trim().toUpperCase();
const normalizeBrand = (value) => String(value ?? "").trim().toUpperCase() || "GENERAL";
const normalizePack = (value) => {
  const text = String(value ?? "").trim();
  const lower = text.toLowerCase();
  if (!text || ["sin empaque", "ninguno", "none", "-", "—", "unidad"].includes(lower)) return "";
  return text;
};
const parseNum = (value) => {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  let text = String(value).trim();
  if (!text) return null;
  text = text.replace(/US\$/gi, "").replace(/\$/g, "").replace(/USD/gi, "").replace(/%/g, "").replace(/\s/g, "");
  if (text.includes(",") && text.includes(".")) {
    text = text.lastIndexOf(",") > text.lastIndexOf(".")
      ? text.replace(/\./g, "").replace(",", ".")
      : text.replace(/,/g, "");
  } else if (text.includes(",")) {
    text = text.replace(",", ".");
  }
  const num = Number(text);
  return Number.isFinite(num) ? num : null;
};
const round2 = (value) => Math.round((Number(value) + Number.EPSILON) * 100) / 100;

const mapRow = (data = {}) => {
  const code = normalizeCode(data.code ?? data.code ?? "");
  const name = String(data.name ?? data.description ?? "").trim();
  const brand = normalizeBrand(data.brand);
  const cost = parseNum(data.cost_price ?? data.cost ?? data.costo) ?? 0;
  let price = parseNum(data.price ?? data.precio ?? data.sale);
  let margin = parseNum(data.margin_pct ?? data.margin ?? data.margen);
  if ((price === null || price <= 0) && cost > 0) {
    const useMargin = margin === null ? 35 : margin;
    price = round2(cost * (1 + useMargin / 100));
    margin = useMargin;
  }
  if ((margin === null || margin === undefined) && cost > 0 && price > 0) {
    margin = round2(((price / cost) - 1) * 100);
  }
  let ivaPct;
  if (data.iva_pct !== undefined && data.iva_pct !== null && data.iva_pct !== "") {
    ivaPct = parseNum(data.iva_pct) ?? 16;
  } else {
    const rawTax = parseNum(data.tax_rate);
    if (rawTax === null) ivaPct = 16;
    else if (rawTax <= 1) ivaPct = Math.round(rawTax * 100);
    else ivaPct = Math.round(rawTax);
  }
  const pack = normalizePack(data.packaging_unit ?? data.empaque ?? data.pack);
  const qty = parseNum(data.packaging_qty ?? data.unitsPerPack);
  return {
    uid: uidSeed++,
    code,
    name,
    brand,
    category: String(data.category ?? data.categoria ?? "").trim() || "Sin categoría",
    base_unit: String(data.base_unit ?? data.unit ?? data.unidad ?? "").trim() || "Unidad",
    packaging_unit: pack,
    packaging_qty: String(pack && qty && qty >= 1 ? Math.trunc(qty) : 1),
    iva_pct: String(Math.max(0, Math.min(100, ivaPct))),
    cost_price: formatPlainNumber(cost, 2),
    margin_pct: margin === null || margin === undefined ? "35" : String(margin),
    price: formatPlainNumber(price ?? 0, 2),
  };
};

const categoryOptions = computed(() => {
  const set = new Set(["Sin categoría"]);
  for (const item of props.categories || []) {
    const name = typeof item === "string" ? item : item?.name;
    if (name) set.add(String(name));
  }
  for (const part of props.existingParts || []) {
    if (part?.category) set.add(String(part.category));
  }
  for (const row of rows.value) if (row.category) set.add(row.category);
  return Array.from(set);
});
const unitOptions = computed(() => {
  const set = new Set(["Unidad", "Juego", "Pieza", "Caja"]);
  for (const part of props.existingParts || []) {
    if (part?.base_unit) set.add(String(part.base_unit));
  }
  for (const row of rows.value) if (row.base_unit) set.add(row.base_unit);
  return Array.from(set);
});
const packagingOptions = computed(() => {
  const set = new Set(["Caja", "Paquete", "Docena"]);
  for (const part of props.existingParts || []) {
    const pack = normalizePack(part?.packaging_unit);
    if (pack) set.add(pack);
  }
  for (const row of rows.value) {
    const pack = normalizePack(row.packaging_unit);
    if (pack) set.add(pack);
  }
  return Array.from(set);
});
const ivaOptionsFor = (row) => {
  const base = ["16", "8", "0"];
  const current = String(parseNum(row.iva_pct) ?? 16);
  return base.includes(current) ? base : [...base, current];
};

const existingKeys = computed(() => {
  const set = new Set();
  for (const part of props.existingParts || []) {
    if (!part?.code) continue;
    set.add(`${normalizeCode(part.code)}|${normalizeBrand(part.brand)}`);
  }
  return set;
});
const pairKey = (row) => `${normalizeCode(row.code)}|${normalizeBrand(row.brand)}`;

const validationMap = computed(() => {
  const map = new Map();
  const seen = new Set();
  for (const row of rows.value) {
    const code = normalizeCode(row.code);
    const name = String(row.name || "").trim();
    const key = pairKey(row);
    if (!code) {
      map.set(row.uid, { type: "error", label: localize("Falta código") });
      continue;
    }
    if (seen.has(key)) {
      map.set(row.uid, { type: "error", label: localize("Duplicado en lote"), detail: localize("Código + Marca repetido en esta lista") });
      continue;
    }
    seen.add(key);
    if (existingKeys.value.has(key)) {
      map.set(row.uid, { type: "existing", label: localize("Ya existe"), detail: localize("Se omite: no se sobrescribe el producto existente") });
      continue;
    }
    if (!name) {
      map.set(row.uid, { type: "error", label: localize("Falta descripción") });
      continue;
    }
    const cost = parseNum(row.cost_price);
    const price = parseNum(row.price);
    const iva = parseNum(row.iva_pct);
    const qty = parseNum(row.packaging_qty);
    if (cost === null || cost < 0) {
      map.set(row.uid, { type: "error", label: localize("Costo inválido") });
    } else if (price === null || price <= 0) {
      map.set(row.uid, { type: "error", label: localize("Precio inválido") });
    } else if (iva === null || iva < 0 || 100 < iva) {
      map.set(row.uid, { type: "error", label: localize("IVA inválido") });
    } else if (row.packaging_unit && (qty === null || qty < 1 || Math.trunc(qty) !== qty)) {
      map.set(row.uid, { type: "error", label: localize("Uds. inválidas") });
    } else {
      map.set(row.uid, { type: "ready", label: localize("Listo") });
    }
  }
  return map;
});

const rowStatus = (row) => validationMap.value.get(row.uid) || { type: "error", label: localize("Revisar") };
const statusClass = (type) => {
  if (type === "ready") return "bg-success/10 text-success";
  if (type === "existing") return "bg-warning/10 text-warning";
  return "bg-danger/10 text-danger";
};

const stats = computed(() => {
  let ready = 0, existing = 0, error = 0;
  for (const row of rows.value) {
    const type = rowStatus(row).type;
    if (type === "ready") ready += 1;
    else if (type === "existing") existing += 1;
    else error += 1;
  }
  return { ready, existing, error, total: rows.value.length };
});

const canSubmit = computed(() => loaded.value && stats.value.ready > 0 && stats.value.error === 0 && !submitting.value && !parsing.value);
const footerTone = computed(() => {
  if (!loaded.value) return "text-muted";
  if (stats.value.error > 0) return "text-danger";
  if (stats.value.ready > 0) return "text-success";
  return "text-warning";
});
const sourceCountLabel = computed(() =>
  rows.value.length === 1
    ? localize("1 fila")
    : localizeTemplate("{n} filas", { n: rows.value.length })
);
const footerText = computed(() => {
  if (!loaded.value) return localize("Sube un archivo o pega una lista para continuar");
  if (!stats.value.total) return localize("Agrega al menos una fila");
  const ready = stats.value.ready;
  const partsText = ready === 1
    ? localize("1 producto listo para crear")
    : localizeTemplate("{n} productos listos para crear", { n: ready });
  if (stats.value.error > 0) {
    const reviewText = stats.value.error === 1
      ? localize("1 por revisar")
      : localizeTemplate("{n} por revisar", { n: stats.value.error });
    return `${partsText} · ${reviewText}`;
  }
  if (stats.value.existing > 0) {
    const existingText = stats.value.existing === 1
      ? localize("1 ya existe y se omitirá")
      : localizeTemplate("{n} ya existen y se omitirán", { n: stats.value.existing });
    return `${partsText} · ${existingText}`;
  }
  return partsText;
});
const submitLabel = computed(() => {
  if (stats.value.ready <= 0) return localize("Crear productos");
  if (props.context) {
    return stats.value.ready === 1
      ? localize("Crear 1 y vincular")
      : localizeTemplate("Crear {n} y vincular", { n: stats.value.ready });
  }
  return stats.value.ready === 1
    ? localize("Crear 1 producto")
    : localizeTemplate("Crear {n} productos", { n: stats.value.ready });
});

const resetApplyForm = () => {
  applyForm.category = "";
  applyForm.unit = "";
  applyForm.pack = "";
  applyForm.units = "";
  applyForm.iva = "";
  applyForm.margin = "";
};

const onVisibleChange = (value) => emit("update:visible", value);
const close = () => emit("update:visible", false);

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    resetApplyForm();
    pasteText.value = "";
    dragging.value = false;
    parsing.value = false;
    submitting.value = false;
    activeSourceName.value = "";
    sourceKind.value = "manual";
    if (Array.isArray(props.initialRows) && props.initialRows.length) {
      rows.value = props.initialRows.map(mapRow);
      loaded.value = true;
      sourceKind.value = "context";
      activeSourceName.value = props.sourceName || localize("Productos faltantes");
    } else {
      rows.value = [];
      loaded.value = false;
    }
    nextTick(() => {
      if (loaded.value) {
        document.querySelector('[data-testid="bulk-products-table"] input')?.focus({ preventScroll: true });
      } else {
        document.querySelector('[data-testid="bulk-paste-input"]')?.focus({ preventScroll: true });
      }
    });
  },
  { immediate: true }
);

const downloadTemplate = () => {
  apiDownload("/api/parts/bulk/template", "plantilla_creacion_masiva_productos.xlsx");
};

const resetSource = () => {
  loaded.value = false;
  rows.value = [];
  pasteText.value = "";
  resetApplyForm();
  nextTick(() => document.querySelector('[data-testid="bulk-paste-input"]')?.focus({ preventScroll: true }));
};

const startManual = () => {
  rows.value = [mapRow({})];
  loaded.value = true;
  sourceKind.value = "manual";
  activeSourceName.value = localize("Captura manual");
  nextTick(() => document.querySelector('[data-testid="bulk-products-table"] input')?.focus({ preventScroll: true }));
};

const addManualRow = () => {
  rows.value.push(mapRow({}));
  nextTick(() => {
    const lastRow = document.querySelector(`[data-testid="bulk-row-${rows.value.length - 1}"] input`);
    if (lastRow) lastRow.focus({ preventScroll: true });
  });
};
const removeRow = (index) => {
  rows.value.splice(index, 1);
};

const handleFileSelect = (event) => {
  const file = event.target.files?.[0];
  if (file) readFile(file);
  event.target.value = "";
};
const handleDrop = (event) => {
  dragging.value = false;
  const file = event.dataTransfer?.files?.[0];
  if (file) readFile(file);
};
const readFile = async (file) => {
  if (!file) return;
  if (file.size > 5 * 1024 * 1024) {
    showToast(localize("El archivo supera 5 MB"), "error");
    return;
  }
  const lowerName = String(file.name || "").toLowerCase();
  if (!lowerName.endsWith(".csv") && !lowerName.endsWith(".xlsx")) {
    showToast(localize("Usa un archivo Excel (.xlsx) o CSV"), "error");
    return;
  }
  parsing.value = true;
  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await apiFetch("/api/parts/bulk/parse", { method: "POST", body: fd });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    const parsedRows = (data.rows || []).map(mapRow);
    if (!parsedRows.length) {
      showToast(localize("No se encontraron filas válidas en el archivo"), "error");
      return;
    }
    rows.value = parsedRows;
    sourceKind.value = "file";
    activeSourceName.value = data.file_name || file.name;
    loaded.value = true;
    resetApplyForm();
  } catch (error) {
    console.error("[bulk-create] parse file failed", error);
    showToast(localize("No se pudo leer el archivo"), "error");
  } finally {
    parsing.value = false;
  }
};

/* ───── 粘贴列表解析 ───── */
const stripAccents = (value) => String(value || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^0-9a-z]+/g, "");
const HEADER_ALIASES = {
  code: ["codigo", "codigoproducto", "codigoarticulo", "referencia", "sku", "code"],
  name: ["descripcion", "nombre", "producto", "name", "descripcionproducto"],
  brand: ["marca", "brand"],
  category: ["categoria", "category"],
  base_unit: ["unidad", "unidaddeventa", "unidadbase", "baseunit"],
  packaging_unit: ["empaque", "unidaddeempaque", "empacado", "packaging", "packagingunit"],
  packaging_qty: ["udsporempaque", "udsemp", "udsxemp", "unidadesporempaque", "packagingqty"],
  iva_pct: ["iva", "ivapct", "ivatasa"],
  cost_price: ["costo", "costousd", "costoprecio", "costprice", "cost"],
  margin_pct: ["margen", "margenpct", "margin"],
  price: ["precio", "precioreg", "precioregular", "precioventa", "price", "precio venta"],
};
const splitDelimited = (line, delimiter) => {
  const out = [];
  let current = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (quoted && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        quoted = !quoted;
      }
    } else if (ch === delimiter && !quoted) {
      out.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  out.push(current.trim());
  return out;
};
const detectDelimiter = (line) => {
  const tabs = (line.match(/\t/g) || []).length;
  const semis = (line.match(/;/g) || []).length;
  const commas = (line.match(/,/g) || []).length;
  if (tabs >= semis && tabs >= commas && tabs > 0) return "\t";
  if (semis > commas) return ";";
  return ",";
};
const parsePasteText = (raw) => {
  const lines = String(raw || "").split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  if (!lines.length) return [];
  const delimiter = detectDelimiter(lines[0]);
  const firstCells = splitDelimited(lines[0], delimiter);
  const headerMap = {};
  firstCells.forEach((cell, index) => {
    const key = stripAccents(cell);
    for (const [field, aliases] of Object.entries(HEADER_ALIASES)) {
      if (aliases.some((alias) => stripAccents(alias) === key)) {
        if (headerMap[field] === undefined) headerMap[field] = index;
        break;
      }
    }
  });
  const hasHeader = headerMap.code !== undefined && headerMap.name !== undefined;
  const positional = ["code", "name", "brand", "category", "base_unit", "packaging_unit", "packaging_qty", "iva_pct", "cost_price", "margin_pct", "price"];
  const dataLines = hasHeader ? lines.slice(1) : lines;
  const out = [];
  for (const line of dataLines) {
    const cells = splitDelimited(line, detectDelimiter(line));
    if (!cells.some((cell) => cell !== "")) continue;
    const data = {};
    if (hasHeader) {
      for (const [field, index] of Object.entries(headerMap)) {
        data[field] = cells[index] ?? "";
      }
    } else {
      positional.forEach((field, index) => {
        if (cells[index] !== undefined) data[field] = cells[index];
      });
    }
    if (!String(data.code || "").trim() && !String(data.name || "").trim()) continue;
    out.push(mapRow(data));
  }
  return out;
};
const applyPaste = () => {
  const parsedRows = parsePasteText(pasteText.value);
  if (!parsedRows.length) {
    showToast(localize("No se encontraron filas en la lista pegada"), "error");
    return;
  }
  rows.value = parsedRows;
  sourceKind.value = "paste";
  activeSourceName.value = localize("Lista pegada");
  loaded.value = true;
  resetApplyForm();
  nextTick(() => document.querySelector('[data-testid="bulk-products-table"] input')?.focus({ preventScroll: true }));
};

/* ───── 行编辑计算 ───── */
const normalizeRowCode = (row) => { row.code = normalizeCode(row.code); };
const normalizeRowBrand = (row) => { row.brand = normalizeBrand(row.brand); };
const onPackagingChange = (row) => {
  if (!row.packaging_unit) row.packaging_qty = "1";
  else if (!(parseNum(row.packaging_qty) >= 1)) row.packaging_qty = "1";
};
const onCostInput = (row) => {
  const cost = parseNum(row.cost_price);
  const margin = parseNum(row.margin_pct);
  if (cost !== null && cost >= 0 && margin !== null) {
    row.price = String(round2(cost * (1 + margin / 100)));
  }
};
const onMarginInput = (row) => {
  const cost = parseNum(row.cost_price);
  const margin = parseNum(row.margin_pct);
  if (cost !== null && cost >= 0 && margin !== null) {
    row.price = String(round2(cost * (1 + margin / 100)));
  }
};
const onPriceInput = (row) => {
  const price = parseNum(row.price);
  const cost = parseNum(row.cost_price);
  if (price !== null && cost !== null && cost > 0) {
    row.margin_pct = String(round2(((price / cost) - 1) * 100));
  }
};

const applyToAll = () => {
  const hasAny = applyForm.category || applyForm.unit || applyForm.pack || applyForm.units !== "" || applyForm.iva !== "" || applyForm.margin !== "";
  if (!hasAny) {
    showToast(localize("Elige al menos un campo para aplicar"), "error");
    return;
  }
  const units = parseNum(applyForm.units);
  if (applyForm.units !== "" && !(units >= 1 && Math.trunc(units) === units)) {
    showToast(localize("Uds. por empaque debe ser un entero mayor a 0"), "error");
    return;
  }
  if (!rows.value.length) return;
  for (const row of rows.value) {
    if (applyForm.category) row.category = applyForm.category;
    if (applyForm.unit) row.base_unit = applyForm.unit;
    if (applyForm.pack === "__none__") {
      row.packaging_unit = "";
      row.packaging_qty = "1";
    } else if (applyForm.pack) {
      row.packaging_unit = applyForm.pack;
      if (!(parseNum(row.packaging_qty) >= 1)) row.packaging_qty = "1";
    }
    if (applyForm.units !== "" && units >= 1 && row.packaging_unit) {
      row.packaging_qty = String(units);
    }
    if (applyForm.iva !== "") row.iva_pct = applyForm.iva;
    if (applyForm.margin !== "") {
      row.margin_pct = applyForm.margin;
      const cost = parseNum(row.cost_price);
      if (cost !== null && cost >= 0) {
        row.price = String(round2(cost * (1 + Number(applyForm.margin) / 100)));
      }
    }
  }
  showToast(
    rows.value.length === 1
      ? localize("Valores aplicados a 1 producto")
      : localizeTemplate("Valores aplicados a {n} productos", { n: rows.value.length })
  );
};

const submit = async () => {
  if (!canSubmit.value || submitting.value) return;
  submitting.value = true;
  try {
    const itemsToSend = rows.value.filter((row) => {
      const type = rowStatus(row).type;
      return type === "ready" || type === "existing";
    }).map((row) => ({
      code: normalizeCode(row.code),
      name: String(row.name || "").trim(),
      brand: normalizeBrand(row.brand),
      category: row.category || "Sin categoría",
      base_unit: row.base_unit || "Unidad",
      packaging_unit: normalizePack(row.packaging_unit),
      packaging_qty: Math.max(1, Math.trunc(parseNum(row.packaging_qty) || 1)),
      price: formatPlainNumber(parseNum(row.price) ?? 0, 2),
      cost_price: formatPlainNumber(parseNum(row.cost_price) ?? 0, 2),
      tax_rate: String((parseNum(row.iva_pct) ?? 16) / 100),
    }));
    const res = await apiFetch("/api/parts/bulk", {
      method: "POST",
      body: JSON.stringify({ items: itemsToSend }),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const result = await res.json();
    const created = result.created || [];
    if (created.length > 0) {
      const createdText = created.length === 1
        ? localize("1 producto creado en Inventario")
        : localizeTemplate("{n} productos creados en Inventario", { n: created.length });
      showToast(
        result.skipped_count > 0
          ? `${createdText} · ${localizeTemplate("{s} omitidos", { s: result.skipped_count })}`
          : createdText,
        "success"
      );
    } else {
      showToast(localizeTemplate("No se crearon productos · {s} filas omitidas", { s: result.skipped_count || 0 }), "error");
    }
    emit("created", created, result);
    emit("update:visible", false);
  } catch (error) {
    console.error("[bulk-create] submit failed", error);
    showToast(localize("No se pudieron crear los productos"), "error");
  } finally {
    submitting.value = false;
  }
};
</script>
