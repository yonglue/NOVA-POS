<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="px-4 pb-4 pt-3"
    @close="requestClose"
  >
    <template #actions>
      <MobileIconButton
        tone="accent"
        :aria-label="$tv('Plantilla')"
        :disabled="!isMobileOnline || parsing"
        data-testid="btn-mobile-bulk-template"
        @click="downloadTemplate"
      >
        <Download :size="18" />
      </MobileIconButton>
    </template>

    <div class="space-y-3">
      <p
        v-if="!isMobileOnline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span>{{ labels.offlineNote }}</span>
      </p>

      <p
        v-if="!loaded"
        class="rounded-xl border border-line bg-surface px-3 py-2.5 text-[11px] leading-relaxed text-secondary shadow-sm"
      >
        {{ labels.intro }}
      </p>

      <!-- 上传 / 粘贴 / 手工开始 -->
      <div v-if="!loaded" class="space-y-3">
        <button
          type="button"
          class="flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed border-line bg-surface px-4 py-6 text-center transition-all active:scale-[0.99] disabled:opacity-50"
          :disabled="!isMobileOnline || parsing"
          data-testid="bulk-dropzone"
          @click="fileInput?.click()"
        >
          <span class="flex h-11 w-11 items-center justify-center rounded-xl bg-accent/10 text-accent">
            <Loader2 v-if="parsing" :size="22" class="animate-spin" />
            <Upload v-else :size="22" />
          </span>
          <span class="mt-2.5 text-sm font-bold text-primary">
            {{ parsing ? labels.reading : labels.uploadTitle }}
          </span>
          <span class="mt-1 text-[11px] text-muted">{{ labels.uploadHint }}</span>
          <span class="mt-2 flex flex-wrap justify-center gap-1.5">
            <span class="rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-secondary">.xlsx</span>
            <span class="rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-secondary">.csv</span>
            <span class="rounded-md border border-line bg-surface-raised px-1.5 py-0.5 text-[10px] font-bold text-secondary">{{ $tv("Máx. 5 MB") }}</span>
          </span>
        </button>
        <input
          ref="fileInput"
          data-testid="bulk-file-input"
          type="file"
          accept=".csv,.xlsx"
          class="hidden"
          @change="handleFileSelect"
        />

        <div class="flex items-center gap-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
          <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-muted text-secondary">
            <FileSpreadsheet :size="17" />
          </div>
          <div class="min-w-0 flex-1">
            <p class="line-clamp-2 text-xs font-bold leading-tight text-primary">{{ $tv("Plantilla de creación masiva") }}</p>
            <p class="mt-0.5 line-clamp-2 text-[10px] leading-relaxed text-muted">{{ labels.templateHint }}</p>
          </div>
          <MobileButton
            variant="secondary"
            size="sm"
            :disabled="!isMobileOnline"
            data-testid="bulk-template-download"
            @click="downloadTemplate"
          >
            <Download :size="14" />
            {{ labels.download }}
          </MobileButton>
        </div>

        <section class="space-y-2.5 rounded-2xl border border-line bg-surface p-3 shadow-sm">
          <div class="flex items-center justify-between gap-2">
            <p class="text-xs font-bold text-primary">{{ $tv("Pegar lista de productos") }}</p>
            <span class="text-[10px] text-muted">{{ $tv("Una línea por producto") }}</span>
          </div>
          <textarea
            v-model="pasteText"
            data-testid="bulk-paste-input"
            rows="5"
            spellcheck="false"
            class="min-h-[120px] w-full resize-none rounded-xl border border-line bg-surface px-3 py-2 font-mono text-[11px] leading-relaxed text-primary outline-none transition-colors placeholder:text-muted/60 focus:border-accent"
            :placeholder="$tv('ABC-123, Producto de ejemplo\nDEF-456, Artículo de ejemplo, GENÉRICA, Varios')"
          ></textarea>
          <p class="text-[10px] leading-relaxed text-muted">
            {{ $tv("Si pegas desde Excel, la primera fila puede incluir los encabezados.") }}
          </p>
          <MobileButton
            variant="secondary"
            size="sm"
            block
            :disabled="!pasteText.trim()"
            data-testid="bulk-paste-analyze"
            @click="applyPaste"
          >
            <ListPlus :size="14" />
            {{ labels.analyze }}
          </MobileButton>
          <button
            type="button"
            class="w-full py-1 text-center text-xs font-bold text-accent active:opacity-70"
            data-testid="bulk-start-manual"
            @click="startManual"
          >
            {{ labels.manualStart }}
          </button>
        </section>
      </div>

      <!-- 已加载：来源信息 + 批量应用 + 行卡片 -->
      <div v-else class="space-y-3">
        <div class="rounded-2xl border border-line bg-surface p-3 shadow-sm">
          <div class="flex items-center gap-2.5">
            <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
              <FileSpreadsheet v-if="sourceKind === 'file'" :size="17" />
              <ClipboardList v-else-if="sourceKind === 'paste'" :size="17" />
              <PackagePlus v-else :size="17" />
            </div>
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary">{{ sourceName || labels.title }}</p>
              <p class="mt-0.5 text-[10px] text-muted">{{ sourceCountLabel }} · {{ labels.zeroStockHint }}</p>
            </div>
            <MobileBadge tone="accent">{{ sourceCountLabel }}</MobileBadge>
          </div>
          <div class="mt-2.5 grid grid-cols-2 gap-2">
            <MobileButton variant="secondary" size="sm" block data-testid="bulk-add-row" @click="addManualRow">
              <Plus :size="14" />
              {{ labels.addRow }}
            </MobileButton>
            <MobileButton
              variant="secondary"
              size="sm"
              block
              :disabled="parsing || submitting"
              data-testid="bulk-change-source"
              @click="resetSource"
            >
              <RefreshCw :size="14" />
              {{ labels.changeSource }}
            </MobileButton>
          </div>
        </div>

        <section class="overflow-hidden rounded-2xl border border-line bg-surface shadow-sm">
          <button
            type="button"
            class="flex w-full items-center gap-2.5 px-3 py-2.5 text-left active:bg-surface-muted/60"
            :aria-expanded="applyOpen"
            data-testid="bulk-apply-toggle"
            @click="applyOpen = !applyOpen"
          >
            <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
              <Wand2 :size="16" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="block text-xs font-bold text-primary">{{ labels.applyTitle }}</span>
              <span class="mt-0.5 block text-[10px] text-muted">{{ labels.applyHint }}</span>
            </span>
            <ChevronDown :size="17" class="shrink-0 text-muted transition-transform" :class="applyOpen ? 'rotate-180' : ''" />
          </button>
          <div v-if="applyOpen" class="border-t border-line px-3 py-3" data-testid="bulk-apply-panel">
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label for="bulk-apply-category" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.category }}</label>
                <select id="bulk-apply-category" v-model="applyForm.category" class="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
                  <option value="">{{ labels.noChange }}</option>
                  <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ cat }}</option>
                </select>
              </div>
              <div>
                <label for="bulk-apply-unit" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.baseUnit }}</label>
                <select id="bulk-apply-unit" v-model="applyForm.unit" class="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
                  <option value="">{{ labels.noChange }}</option>
                  <option v-for="unit in unitOptions" :key="unit" :value="unit">{{ unit }}</option>
                </select>
              </div>
              <div>
                <label for="bulk-apply-pack" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packaging }}</label>
                <select id="bulk-apply-pack" v-model="applyForm.pack" class="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
                  <option value="">{{ labels.noChange }}</option>
                  <option value="__none__">{{ $tv("Sin empaque") }}</option>
                  <option v-for="pack in packagingOptions" :key="pack" :value="pack">{{ pack }}</option>
                </select>
              </div>
              <div>
                <label for="bulk-apply-units" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packagingQty }}</label>
                <input
                  id="bulk-apply-units"
                  v-model="applyForm.units"
                  type="number"
                  min="1"
                  step="1"
                  :disabled="applyForm.pack === '__none__'"
                  class="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-2 font-mono text-xs font-bold text-primary outline-none focus:border-accent disabled:bg-surface-muted disabled:text-muted"
                  placeholder="—"
                />
              </div>
              <div>
                <label for="bulk-apply-iva" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.iva }}</label>
                <select id="bulk-apply-iva" v-model="applyForm.iva" class="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
                  <option value="">{{ labels.noChange }}</option>
                  <option value="16">16%</option>
                  <option value="8">8%</option>
                  <option value="0">0%</option>
                </select>
              </div>
              <div v-if="includeCost">
                <label for="bulk-apply-margin" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.margin }}</label>
                <select id="bulk-apply-margin" v-model="applyForm.margin" class="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent">
                  <option value="">{{ labels.noChange }}</option>
                  <option value="30">+30%</option>
                  <option value="35">+35%</option>
                  <option value="40">+40%</option>
                </select>
              </div>
            </div>
            <MobileButton class="mt-3" size="sm" block :disabled="rows.length === 0" data-testid="bulk-apply-all" @click="applyToAll">
              <Wand2 :size="14" />
              {{ labels.apply }}
            </MobileButton>
          </div>
        </section>

        <div class="flex items-center justify-between gap-2 px-0.5">
          <MobileSectionTitle :title="labels.rowsTitle" />
          <span class="font-mono text-[11px] font-bold text-muted">{{ sourceCountLabel }}</span>
        </div>

        <div
          v-if="rows.length === 0"
          class="rounded-xl border border-dashed border-line bg-surface-muted px-4 py-8 text-center text-xs font-medium text-muted"
        >
          {{ $tv("No hay filas. Agrega una fila o cambia el origen.") }}
        </div>

        <div v-else class="space-y-2.5">
          <article
            v-for="(row, index) in rows"
            :key="row.uid"
            class="overflow-hidden rounded-2xl border bg-surface shadow-sm"
            :class="rowStatus(row).type === 'error' ? 'border-danger/30' : rowStatus(row).type === 'existing' ? 'border-warning/30' : 'border-line'"
            :data-testid="`bulk-row-${index}`"
          >
            <button
              type="button"
              class="flex w-full items-start gap-2.5 p-3 text-left active:bg-surface-muted/60"
              :aria-expanded="expandedUid === row.uid"
              :data-testid="`bulk-row-toggle-${index}`"
              @click="toggleRow(row)"
            >
              <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-surface-muted font-mono text-[11px] font-black text-muted">{{ index + 1 }}</span>
              <span class="min-w-0 flex-1">
                <span class="block truncate text-sm font-bold text-primary">{{ row.name || row.code || labels.newRow }}</span>
                <span class="mt-1 flex flex-wrap items-center gap-1.5">
                  <span class="truncate font-mono text-[10px] text-muted">{{ row.code || "—" }}</span>
                  <span class="text-[10px] text-muted">· {{ row.brand }}</span>
                  <MobileBadge :tone="badgeTone(rowStatus(row).type)">{{ rowStatus(row).label }}</MobileBadge>
                </span>
              </span>
              <span class="shrink-0 text-right">
                <span class="block font-mono text-sm font-black tabular-nums text-accent">{{ formatMoney(parseBulkNum(row.price) || 0) }}</span>
                <ChevronDown :size="16" class="mt-1 inline-block text-muted transition-transform" :class="expandedUid === row.uid ? 'rotate-180' : ''" />
              </span>
            </button>

            <div v-if="expandedUid === row.uid" class="space-y-3 border-t border-line px-3 py-3" :data-testid="`bulk-row-editor-${index}`">
              <p
                v-if="rowStatus(row).detail"
                class="rounded-lg px-2.5 py-2 text-[11px] font-semibold leading-relaxed"
                :class="rowStatus(row).type === 'existing' ? 'bg-warning/10 text-warning-dark' : 'bg-danger/10 text-danger'"
              >
                {{ rowStatus(row).detail }}
              </p>

              <div class="grid grid-cols-2 gap-3">
                <div class="col-span-2">
                  <label :for="`bulk-code-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.code }} *</label>
                  <input
                    :id="`bulk-code-${row.uid}`"
                    v-model="row.code"
                    type="text"
                    spellcheck="false"
                    autocapitalize="characters"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold uppercase text-primary outline-none focus:border-accent"
                    :data-testid="`bulk-code-${index}`"
                    @blur="normalizeRowCode(row)"
                  />
                </div>
                <div class="col-span-2">
                  <label :for="`bulk-name-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.name }} *</label>
                  <input
                    :id="`bulk-name-${row.uid}`"
                    v-model="row.name"
                    type="text"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
                    :data-testid="`bulk-name-${index}`"
                  />
                </div>
                <div>
                  <label :for="`bulk-brand-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.brand }}</label>
                  <input
                    :id="`bulk-brand-${row.uid}`"
                    v-model="row.brand"
                    type="text"
                    spellcheck="false"
                    autocapitalize="characters"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold uppercase text-primary outline-none focus:border-accent"
                    @blur="normalizeRowBrand(row)"
                  />
                </div>
                <div>
                  <label :for="`bulk-category-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.category }}</label>
                  <select
                    :id="`bulk-category-${row.uid}`"
                    v-model="row.category"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent"
                  >
                    <option v-for="cat in categoryOptions" :key="cat" :value="cat">{{ cat }}</option>
                  </select>
                </div>
                <div>
                  <label :for="`bulk-unit-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.baseUnit }}</label>
                  <select
                    :id="`bulk-unit-${row.uid}`"
                    v-model="row.base_unit"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent"
                  >
                    <option v-for="unit in optionWith(unitOptions, row.base_unit)" :key="unit" :value="unit">{{ unit }}</option>
                  </select>
                </div>
                <div>
                  <label :for="`bulk-pack-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packaging }}</label>
                  <select
                    :id="`bulk-pack-${row.uid}`"
                    v-model="row.packaging_unit"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-xs font-semibold text-primary outline-none focus:border-accent"
                    @change="onPackagingChange(row)"
                  >
                    <option value="">{{ $tv("Sin empaque") }}</option>
                    <option v-for="pack in optionWith(packagingOptions, row.packaging_unit)" :key="pack" :value="pack">{{ pack }}</option>
                  </select>
                </div>
                <div>
                  <label :for="`bulk-pack-qty-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.packagingQty }}</label>
                  <input
                    :id="`bulk-pack-qty-${row.uid}`"
                    v-model="row.packaging_qty"
                    type="number"
                    min="1"
                    step="1"
                    :disabled="!row.packaging_unit"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-center font-mono text-sm font-bold text-primary outline-none focus:border-accent disabled:bg-surface-muted disabled:text-muted"
                  />
                </div>
                <div>
                  <label :for="`bulk-iva-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.iva }}</label>
                  <select
                    :id="`bulk-iva-${row.uid}`"
                    v-model="row.iva_pct"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 font-mono text-xs font-bold text-primary outline-none focus:border-accent"
                  >
                    <option v-for="iva in ivaOptionsFor(row)" :key="iva" :value="iva">{{ iva === "0" ? "0%" : iva + "%" }}</option>
                  </select>
                </div>
                <template v-if="includeCost">
                  <div>
                    <label :for="`bulk-cost-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.cost }}</label>
                    <input
                      :id="`bulk-cost-${row.uid}`"
                      v-model="row.cost_price"
                      type="text"
                      inputmode="decimal"
                      class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
                      @input="onCostInput(row)"
                    />
                  </div>
                  <div>
                    <label :for="`bulk-margin-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.margin }}</label>
                    <input
                      :id="`bulk-margin-${row.uid}`"
                      v-model="row.margin_pct"
                      type="text"
                      inputmode="decimal"
                      class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
                      @input="onMarginInput(row)"
                    />
                  </div>
                </template>
                <div class="col-span-2">
                  <label :for="`bulk-price-${row.uid}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.price }} *</label>
                  <input
                    :id="`bulk-price-${row.uid}`"
                    v-model="row.price"
                    type="text"
                    inputmode="decimal"
                    class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-right font-mono text-base font-black tabular-nums text-primary outline-none focus:border-accent"
                    :data-testid="`bulk-price-${index}`"
                    @input="onPriceInput(row)"
                  />
                </div>
              </div>

              <MobileButton
                variant="ghost"
                size="sm"
                block
                class="!text-danger"
                :data-testid="`bulk-remove-${index}`"
                @click="removeRow(index)"
              >
                <Trash2 :size="14" />
                {{ labels.removeRow }}
              </MobileButton>
            </div>
          </article>
        </div>

        <p class="px-0.5 text-[10px] leading-relaxed text-muted">
          {{ $tv("El precio regular se calcula sobre el costo y puedes ajustarlo fila por fila.") }}
          · {{ $tv("Stock inicial 0 · No modifica productos existentes") }}
        </p>
      </div>
    </div>

    <template #footer>
      <div class="space-y-2">
        <p class="flex items-center gap-1.5 text-[11px] font-bold" :class="footerTone" data-testid="bulk-footer-status">
          <CheckCircle2 v-if="stats.ready > 0 && stats.error === 0" :size="14" class="shrink-0" />
          <AlertTriangle v-else :size="14" class="shrink-0" />
          <span>{{ footerText }}</span>
        </p>
        <div class="grid grid-cols-2 gap-2">
          <MobileButton variant="secondary" block :disabled="submitting" data-testid="bulk-cancel" @click="requestClose">
            {{ labels.cancel }}
          </MobileButton>
          <MobileButton block :disabled="!canSubmit" data-testid="bulk-create-submit" @click="openConfirm">
            <Loader2 v-if="submitting" :size="16" class="animate-spin" />
            <Layers v-else :size="16" />
            {{ submitLabel }}
          </MobileButton>
        </div>
      </div>
    </template>
  </MobileDetailSheet>

  <MobileConfirmDialog
    :visible="confirmOpen"
    :title="labels.title"
    :message="confirmMessage"
    :cancel-text="labels.cancel"
    :confirm-text="labels.create"
    @cancel="confirmOpen = false"
    @confirm="submit"
  />
</template>

<script setup>
import { computed, onDeactivated, reactive, ref, watch } from "vue";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ClipboardList,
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
  WifiOff,
} from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiDownload } from "../utils/download";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { isMobileOnline } from "./offline";
import {
  applyBulkFormToRows,
  buildBulkPayload,
  createBulkUidFactory,
  mapBulkRow,
  normalizeBulkBrand,
  normalizeBulkCode,
  parseBulkNum,
  parseBulkPasteRows,
  roundBulk2,
  summarizeBulkRows,
  validateBulkRows,
} from "./bulkCreate";

const props = defineProps({
  open: { type: Boolean, default: false },
  existingParts: { type: Array, default: () => [] },
});
const emit = defineEmits(["close", "created"]);

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const includeCost = computed(() => hasPermission("data:cost_view"));

const labels = localizeReactive({
  title: "Crear productos en lote",
  intro: "Los productos se guardan en Inventario con stock inicial 0. No se modifican los productos existentes.",
  offlineNote: "Sin conexión: puedes preparar filas o pegar una lista; para crear productos necesitas señal.",
  uploadTitle: "Toca para subir Excel o CSV",
  uploadHint: "Una fila por producto. La primera fila debe incluir los encabezados.",
  reading: "Leyendo archivo…",
  templateHint: "Código · Descripción · Marca · Categoría · Unidad · Empaque · Uds. · IVA · Costo · Margen · Precio",
  download: "Descargar",
  analyze: "Analizar lista",
  manualStart: "O empieza con una fila vacía",
  addRow: "Agregar fila",
  changeSource: "Cambiar origen",
  applyTitle: "Aplicar a todos",
  applyHint: "Rellena lo repetido",
  apply: "Aplicar",
  noChange: "Sin cambio",
  category: "Categoría",
  baseUnit: "Unidad",
  packaging: "Empaque",
  packagingQty: "Uds./Emp.",
  iva: "IVA",
  margin: "Margen",
  cost: "Costo",
  code: "Código",
  name: "Descripción",
  brand: "Marca",
  price: "Precio reg.",
  removeRow: "Quitar fila",
  rowsTitle: "Productos",
  newRow: "Nuevo producto",
  zeroStockHint: "Stock inicial 0",
  cancel: "Cancelar",
  create: "Crear",
  missingCode: "Falta código",
  duplicate: "Duplicado en lote",
  duplicateDetail: "Código + Marca repetido en esta lista",
  existing: "Ya existe",
  existingDetail: "Se omite: no se sobrescribe el producto existente",
  missingName: "Falta descripción",
  invalidCost: "Costo inválido",
  invalidPrice: "Precio inválido",
  invalidIva: "IVA inválido",
  invalidUnits: "Uds. inválidas",
  ready: "Listo",
  review: "Revisar",
  noFileDownload: "No se pudo descargar la plantilla",
  creating: "Creando...",
});

const fileInput = ref(null);
const parsing = ref(false);
const submitting = ref(false);
const loaded = ref(false);
const sourceKind = ref("file");
const sourceName = ref("");
const pasteText = ref("");
const rows = ref([]);
const expandedUid = ref(null);
const applyOpen = ref(false);
const confirmOpen = ref(false);
const categoriesFromApi = ref([]);
const unitsFromApi = ref([]);
const applyForm = reactive({
  category: "",
  unit: "",
  pack: "",
  units: "",
  iva: "",
  margin: "",
});
const nextUid = createBulkUidFactory();

const validationMap = computed(() =>
  validateBulkRows(rows.value, props.existingParts || [], { includeCost: includeCost.value }),
);
const stats = computed(() => summarizeBulkRows(validationMap.value, rows.value));
const canSubmit = computed(
  () =>
    loaded.value &&
    stats.value.ready > 0 &&
    stats.value.error === 0 &&
    !submitting.value &&
    !parsing.value &&
    isMobileOnline.value,
);

const categoryOptions = computed(() => {
  const set = new Set(["Sin categoría", "General"]);
  for (const name of categoriesFromApi.value) if (name) set.add(name);
  for (const row of rows.value) if (row.category) set.add(row.category);
  return Array.from(set);
});
const unitOptions = computed(() => {
  const set = new Set(["Unidad", "Juego", "Pieza", "Caja"]);
  for (const name of unitsFromApi.value) if (name) set.add(name);
  for (const row of rows.value) if (row.base_unit) set.add(row.base_unit);
  return Array.from(set);
});
const packagingOptions = computed(() => {
  const set = new Set(["Caja", "Paquete", "Docena"]);
  for (const row of rows.value) if (row.packaging_unit) set.add(row.packaging_unit);
  return Array.from(set);
});
const optionWith = (options, current) => {
  const list = [...options];
  if (current && !list.includes(current)) list.push(current);
  return list;
};
const ivaOptionsFor = (row) => {
  const base = ["16", "8", "0"];
  const current = String(parseBulkNum(row.iva_pct) ?? 16);
  return base.includes(current) ? base : [...base, current];
};

const sourceCountLabel = computed(() =>
  rows.value.length === 1
    ? localize("1 fila")
    : localizeTemplate("{n} filas", { n: rows.value.length }),
);
const statusMeta = (row) => {
  const result = validationMap.value.get(row.uid) || { type: "error", code: "missingCode" };
  const textMap = {
    missingCode: labels.missingCode,
    duplicate: labels.duplicate,
    existing: labels.existing,
    missingName: labels.missingName,
    invalidCost: labels.invalidCost,
    invalidPrice: labels.invalidPrice,
    invalidIva: labels.invalidIva,
    invalidUnits: labels.invalidUnits,
    ready: labels.ready,
  };
  const detailMap = {
    duplicate: labels.duplicateDetail,
    existing: labels.existingDetail,
  };
  return {
    type: result.type,
    label: textMap[result.code] || labels.review,
    detail: detailMap[result.code] || "",
  };
};
const rowStatus = (row) => statusMeta(row);
const badgeTone = (type) => (type === "ready" ? "success" : type === "existing" ? "warning" : "danger");

const footerTone = computed(() => {
  if (!loaded.value) return "text-muted";
  if (stats.value.error > 0) return "text-danger";
  if (stats.value.ready > 0) return "text-success";
  return "text-warning";
});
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
  if (submitting.value) return labels.creating;
  if (stats.value.ready <= 0) return localize("Crear productos");
  return stats.value.ready === 1
    ? localize("Crear 1 producto")
    : localizeTemplate("Crear {n} productos", { n: stats.value.ready });
});
const confirmMessage = computed(() => {
  const n = stats.value.ready;
  if (n === 1) return localize("¿Crear 1 producto en Inventario con stock inicial 0?");
  return localizeTemplate("¿Crear {n} productos en Inventario con stock inicial 0?", { n });
});

const resetApplyForm = () => {
  applyForm.category = "";
  applyForm.unit = "";
  applyForm.pack = "";
  applyForm.units = "";
  applyForm.iva = "";
  applyForm.margin = "";
};

const resetAll = () => {
  if (fileInput.value) fileInput.value.value = "";
  parsing.value = false;
  submitting.value = false;
  loaded.value = false;
  sourceKind.value = "file";
  sourceName.value = "";
  pasteText.value = "";
  rows.value = [];
  expandedUid.value = null;
  applyOpen.value = false;
  confirmOpen.value = false;
  resetApplyForm();
};

async function loadOptions() {
  if (!isMobileOnline.value) return;
  try {
    const [catRes, unitRes] = await Promise.all([
      apiFetch("/api/categories", { silent: true }),
      apiFetch("/api/units", { silent: true }),
    ]);
    if (catRes.ok) {
      const data = await catRes.json().catch(() => []);
      if (Array.isArray(data)) {
        categoriesFromApi.value = data
          .map((item) => (typeof item === "string" ? item : item?.name))
          .filter(Boolean);
      }
    }
    if (unitRes.ok) {
      const data = await unitRes.json().catch(() => []);
      if (Array.isArray(data)) {
        unitsFromApi.value = data
          .map((item) => (typeof item === "string" ? item : item?.name))
          .filter(Boolean);
      }
    }
  } catch {
    /* 离线或加载失败时保留默认选项 */
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    resetAll();
    loadOptions();
  },
  { immediate: true },
);

function requestClose() {
  if (submitting.value) return;
  emit("close");
}

function normalizeRowCode(row) {
  row.code = normalizeBulkCode(row.code);
}
function normalizeRowBrand(row) {
  row.brand = normalizeBulkBrand(row.brand);
}
function onPackagingChange(row) {
  if (!row.packaging_unit) row.packaging_qty = "1";
  else if (!(parseBulkNum(row.packaging_qty) >= 1)) row.packaging_qty = "1";
}
function onCostInput(row) {
  const cost = parseBulkNum(row.cost_price);
  const margin = parseBulkNum(row.margin_pct);
  if (cost !== null && cost >= 0 && margin !== null) {
    row.price = String(roundBulk2(cost * (1 + margin / 100)));
  }
}
function onMarginInput(row) {
  const cost = parseBulkNum(row.cost_price);
  const margin = parseBulkNum(row.margin_pct);
  if (cost !== null && cost >= 0 && margin !== null) {
    row.price = String(roundBulk2(cost * (1 + margin / 100)));
  }
}
function onPriceInput(row) {
  const price = parseBulkNum(row.price);
  const cost = parseBulkNum(row.cost_price);
  if (price !== null && cost !== null && cost > 0) {
    row.margin_pct = String(roundBulk2((price / cost - 1) * 100));
  }
}

function toggleRow(row) {
  expandedUid.value = expandedUid.value === row.uid ? null : row.uid;
}

function handleFileSelect(event) {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (file) readFile(file);
}

async function readFile(file) {
  if (!file) return;
  if (!isMobileOnline.value) {
    showToast(labels.offlineNote, "error");
    return;
  }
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
    const res = await apiFetch("/api/products/bulk/parse", { method: "POST", body: fd });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    const parsedRows = (data.rows || []).map((item) => mapBulkRow(item, nextUid()));
    if (!parsedRows.length) {
      showToast(localize("No se encontraron filas válidas en el archivo"), "error");
      return;
    }
    rows.value = parsedRows;
    sourceKind.value = "file";
    sourceName.value = data.file_name || file.name;
    loaded.value = true;
    expandedUid.value = parsedRows[0].uid;
    resetApplyForm();
  } catch (error) {
    console.error("[mobile-bulk-create] parse file failed", error);
    showToast(localize("No se pudo leer el archivo"), "error");
  } finally {
    parsing.value = false;
  }
}

function applyPaste() {
  const parsedRows = parseBulkPasteRows(pasteText.value, nextUid);
  if (!parsedRows.length) {
    showToast(localize("No se encontraron filas en la lista pegada"), "error");
    return;
  }
  rows.value = parsedRows;
  sourceKind.value = "paste";
  sourceName.value = localize("Lista pegada");
  loaded.value = true;
  expandedUid.value = parsedRows[0].uid;
  resetApplyForm();
}

function startManual() {
  const row = mapBulkRow({}, nextUid());
  rows.value = [row];
  sourceKind.value = "manual";
  sourceName.value = localize("Captura manual");
  loaded.value = true;
  expandedUid.value = row.uid;
  resetApplyForm();
}

function addManualRow() {
  const row = mapBulkRow({}, nextUid());
  rows.value.push(row);
  expandedUid.value = row.uid;
}

function removeRow(index) {
  const removed = rows.value[index];
  rows.value.splice(index, 1);
  if (removed && expandedUid.value === removed.uid) {
    expandedUid.value = rows.value[index]?.uid ?? rows.value[index - 1]?.uid ?? null;
  }
}

function resetSource() {
  loaded.value = false;
  rows.value = [];
  pasteText.value = "";
  sourceName.value = "";
  sourceKind.value = "file";
  expandedUid.value = null;
  applyOpen.value = false;
  resetApplyForm();
}

function applyToAll() {
  const result = applyBulkFormToRows(rows.value, applyForm, { includeCost: includeCost.value });
  if (!result.ok) {
    if (result.code === "empty") showToast(localize("Elige al menos un campo para aplicar"), "error");
    else showToast(localize("Uds. por empaque debe ser un entero mayor a 0"), "error");
    return;
  }
  showToast(
    result.count === 1
      ? localize("Valores aplicados a 1 producto")
      : localizeTemplate("Valores aplicados a {n} productos", { n: result.count }),
    "success",
  );
  applyOpen.value = false;
}

async function downloadTemplate() {
  if (!isMobileOnline.value) {
    showToast(labels.offlineNote, "error");
    return;
  }
  const ok = await apiDownload("/api/products/bulk/template", "plantilla_creacion_masiva_productos.xlsx");
  if (!ok) showToast(labels.noFileDownload, "error");
}

function openConfirm() {
  if (!canSubmit.value) return;
  confirmOpen.value = true;
}

async function submit() {
  confirmOpen.value = false;
  if (!canSubmit.value || submitting.value) return;
  const items = buildBulkPayload(rows.value, validationMap.value, { includeCost: includeCost.value });
  if (!items.length) {
    showToast(localize("Agrega al menos una fila"), "error");
    return;
  }
  submitting.value = true;
  let shouldClose = false;
  try {
    const res = await apiFetch("/api/products/bulk", {
      method: "POST",
      body: JSON.stringify({ items }),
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
        "success",
      );
    } else {
      showToast(
        localizeTemplate("No se crearon productos · {s} filas omitidas", { s: result.skipped_count || 0 }),
        "error",
      );
    }
    emit("created", created, result);
    shouldClose = true;
  } catch (error) {
    console.error("[mobile-bulk-create] submit failed", error);
    showToast(localize("No se pudieron crear los productos"), "error");
  } finally {
    submitting.value = false;
    if (shouldClose) emit("close");
  }
}

onDeactivated(() => {
  if (props.open && !submitting.value) emit("close");
});
</script>