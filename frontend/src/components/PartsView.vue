<!-- src/components/PartsView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 操作工具栏 -->
    <div class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-2">
      <!-- 左侧：搜索与筛选（桌面端固定一行，不换行） -->
      <div class="flex flex-nowrap items-center gap-2">
        <div class="w-[204px] shrink-0">
          <BaseSearchInput
            data-testid="parts-search"
            :model-value="searchQuery"
            @update:model-value="$emit('update:searchQuery', $event)"
            :placeholder="tExt.searchOemName"
          />
        </div>

        <!-- 分类下拉 -->
        <div class="w-[188px] shrink-0">
          <BaseSelect
            v-model="selectedCategory"
            :options="[
              { label: tExt.allCategories, value: 'ALL' },
              ...categoriesList.filter((c) => c !== 'ALL').map((c) => ({ label: c, value: c })),
            ]"
          />
        </div>

        <!-- 品牌下拉 -->
        <div class="w-[166px] shrink-0">
          <BaseSelect
            :model-value="selectedBrand"
            @update:model-value="$emit('update:selectedBrand', $event)"
            :options="[
              { label: tExt.allBrands, value: 'ALL' },
              ...brandsList.filter((b) => b !== 'ALL').map((b) => ({ label: b, value: b })),
            ]"
          />
        </div>

      </div>

      <!-- 右侧：操作按钮 -->
      <div class="flex flex-wrap items-center justify-end gap-2 shrink-0 max-w-full">
        <div ref="labelMenuRef" class="relative flex items-center">
          <AppButton
            variant="secondary"
            size="md"
            :icon="Tag"
            class="!rounded-r-none"
            data-testid="parts-label-menu"
            :data-mode="selectedIds.length ? 'add-selected' : 'queue'"
            @click="handleLabelMainAction"
          >
            <template v-if="selectedIds.length">
              {{ $tv("Agregar etiquetas") }} ({{ selectedIds.length }})
            </template>
            <template v-else>
              {{ $tv("Etiquetas") }}<template v-if="labelQueueTotalCount"> ({{ labelQueueTotalCount }})</template>
            </template>
          </AppButton>
          <button
            type="button"
            class="flex h-[34px] w-7 items-center justify-center rounded-r-md border border-l-0 border-line bg-surface text-secondary transition-colors hover:bg-surface-raised hover:text-primary"
            :aria-label="$tv('Más opciones de etiquetas')"
            :aria-expanded="labelMenuOpen"
            aria-haspopup="menu"
            data-testid="parts-label-options"
            @click.stop="labelMenuOpen = !labelMenuOpen"
          >
            <ChevronDown :size="15" />
          </button>
          <div
            v-if="labelMenuOpen"
            class="absolute right-0 top-full z-30 mt-2 w-72 overflow-hidden rounded-xl border border-line bg-surface p-1 shadow-xl"
          >
            <button
              type="button"
              data-testid="parts-label-add-filtered"
              class="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-semibold text-primary transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
              :disabled="!filteredParts.length"
              @click="addFilteredToLabelQueue"
            >
              <span>{{ $tv("Agregar filtrados a la lista") }}</span>
              <span class="font-mono text-xs text-muted">{{ filteredParts.length }}</span>
            </button>
            <div class="my-1 h-px bg-line"></div>
            <button
              type="button"
              data-testid="parts-label-list"
              class="flex w-full items-center rounded-lg px-3 py-2 text-left text-sm font-semibold text-primary transition-colors hover:bg-surface-raised"
              @click="openLabelListModal"
            >
              {{ $tv("Por lista / Excel") }}
            </button>
          </div>
        </div>

        <AppButton
          v-if="selectedIds.length > 0"
          variant="danger-soft"
          size="md"
          write-action
          :icon="Trash2"
          @click="openBatchDeleteModal"
        >
          {{ tExt.batchDelete }} ({{ selectedIds.length }})
        </AppButton>

        <AppButton
          v-if="selectedIds.length > 0"
          variant="ghost"
          size="md"
          class="!px-2.5"
          :icon="X"
          data-testid="parts-clear-selection"
          @click="clearSelectedIds"
        >
          {{ $tv("Deseleccionar") }}
        </AppButton>

        <AppButton
          variant="secondary"
          size="md"
          :icon="Download"
          @click="openExportDialog()"
        >
          {{ tExt.exportData }}
        </AppButton>

        <AppButton
          v-if="hasPermission('parts:manage')"
          variant="secondary"
          size="md"
          :icon="Archive"
          @click="openArchived"
        >
          {{ $tv("Archivados") }}
        </AppButton>

        <div class="w-px h-6 bg-line mx-1"></div>

        <AppButton
          v-if="hasPermission('parts:manage')"
          variant="primary"
          size="md"
          :icon="Plus"
          write-action
          @click.stop="openCreateDrawer"
        >
          {{ t.inventory.addBtn }}
        </AppButton>
      </div>
    </div>

    <!-- 数据表格 -->
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <BaseTable
        embedded
        v-model:selectedIds="selectedIds"
        :columns="partColumns"
        :data="paginatedParts"
        min-width="min-w-[1000px]"
        max-height="calc(100vh - 342px)"
        selectable
        sticky-first-column
        row-key="id"
        :row-attrs="partRowAttrs"
        :empty-text="tExt.emptyParts"
        :empty-description="$tv('Registra el primer producto o impórtalos desde Excel')"
        :empty-icon="PackageX"
        :is-row-active="isPartActive"
        @row-click="openDetailDrawer"
      >
        <template #empty-action>
          <AppButton size="sm" :icon="Plus" @click="openCreateDrawer">{{ $tv("Nuevo producto") }}</AppButton>
        </template>
        <!-- 图片 -->
        <template #cell-image="{ row }">
          <div @click.stop>
            <div
              v-if="parseImages(row.image_url).length > 0"
              class="w-10 h-10 rounded-lg overflow-hidden border border-line cursor-pointer hover:scale-105 transition-transform shadow-xs relative"
              @click="$emit('open-gallery', parseImages(row.image_url), 0)"
            >
              <img
                :src="parseImages(row.image_url)[0].startsWith('http') ? parseImages(row.image_url)[0] : apiUrl(parseImages(row.image_url)[0])"
                :alt="row.name || row.oem"
                class="w-full h-full object-cover"
              />
              <div
                v-if="parseImages(row.image_url).length > 1"
                class="absolute bottom-0 right-0 bg-surface-sunken/70 text-white text-[8px] px-1 rounded-tl"
              >
                +{{ parseImages(row.image_url).length - 1 }}
              </div>
            </div>
            <div
              v-else
              class="w-10 h-10 rounded-lg bg-surface-muted border border-line flex items-center justify-center text-muted text-[10px] font-bold"
            >
              {{ t.inventory.noImage }}
            </div>
          </div>
        </template>

        <!-- OEM -->
        <template #cell-oem="{ row }">
          <span class="font-mono font-bold text-primary">{{ row.oem }}</span>
          <span v-if="row.internal_code" class="block font-mono text-[10px] text-muted">{{ row.internal_code }}</span>
        </template>

        <!-- 名称 -->
        <template #cell-name="{ row }">
          <span class="font-medium text-primary">{{ row.name }}</span>
        </template>

        <!-- 库位 -->
        <template #cell-bin_location="{ row }">
          <span
            class="inline-flex items-center bg-surface-muted border border-line text-secondary px-2 py-1 rounded-md text-[11px] font-bold font-mono"
          >
            {{ row.bin_location || "—" }}
          </span>
        </template>

        <!-- 库存 + 单位 -->
        <template #cell-stock="{ row }">
          <div class="flex items-center justify-end gap-1.5">
            <span
              class="font-mono text-sm font-black leading-tight"
              :class="Number(row.stock) <= 5 ? 'text-danger' : 'text-primary'"
              :title="`${formatQty(row.stock)} ${unitLabel(row.base_unit)}`"
            >
              {{ formatStockBreakdown(row) }}
            </span>
          </div>
        </template>

        <!-- 售价 -->
        <template #cell-price="{ row }">
          <span class="font-mono font-bold text-accent">{{ formatMoney(row.price) }}</span>
        </template>

        <!-- 成本 -->
        <template #cell-cost_price="{ row }">
          <span class="font-mono text-warning">{{ formatMoney(row.cost_price) }}</span>
        </template>

        <!-- 利润 -->
        <template #cell-profit="{ row }">
          <div class="flex flex-col items-end">
            <span
              class="font-mono font-black"
              :class="row.profit_usd == null ? 'text-muted' : Number(row.profit_usd) >= 0 ? 'text-success' : 'text-danger'"
            >
              {{ row.profit_usd == null ? '—' : formatMoney(Number(row.profit_usd)) }}
            </span>
            <span
              v-if="row.profit_margin_pct != null"
              class="text-[10px]"
              :class="Number(row.profit_margin_pct) < 0 ? 'text-danger' : 'text-muted'"
            >
              ({{ Number(row.profit_margin_pct).toFixed(1) }}%)
            </span>
          </div>
        </template>

        <!-- 操作 -->
        <template #cell-actions="{ row }">
          <div class="flex items-center justify-center gap-1" @click.stop>
            <div class="relative inline-flex">
              <ActionButton
                icon="Tag"
                :color="labelQueueQty(row.id) ? 'emerald' : 'blue'"
                :tooltip="labelRowTooltip(row)"
                :data-testid="`part-add-label-${row.oem}`"
                @click="handleRowLabelAction(row)"
              />
              <span
                v-if="labelQueueQty(row.id)"
                class="pointer-events-none absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-success px-1 font-mono text-[9px] font-black leading-none text-white"
                data-testid="label-queue-badge"
              >
                {{ labelQueueQty(row.id) }}
              </span>
            </div>
            <ActionButton
              icon="Trash2"
              color="rose"
              :tooltip="t.common.delete"
              @click="$emit('delete-part', row)"
            />
          </div>
        </template>
      </BaseTable>

      <!-- 分页 -->
      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="filteredParts.length"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total} productos', {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, filteredParts.length),
              total: filteredParts.length,
            })
          "
          @change-page="currentPage = $event"
        />
      </div>
    </div>

    <!-- ==================== 商品详情/编辑弹窗 ==================== -->
    <BaseModal
      :visible="detailDrawerVisible"
      :title="drawerMode === 'read' ? 'Detalles del Producto' : drawerMode === 'create' ? $tv('Nuevo producto') : 'Editar Producto'"
      size="2xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @close="closeDrawer"
    >
      <template v-if="drawerMode === 'read' && editingPart.internal_code" #header-actions>
        <span
          data-testid="part-internal-code-title"
          class="max-w-[220px] truncate rounded-md border border-line bg-surface-muted px-2 py-1 font-mono text-[10px] font-bold text-secondary"
          :title="editingPart.internal_code"
        >
          {{ $tv('Cód. interno') }}: {{ editingPart.internal_code }}
        </span>
      </template>

      <div class="w-full">
        <Transition name="fade-slide" mode="out-in">
          <div :key="drawerMode + '-' + (editingPart.id || 'new')" class="w-full">
            <PartReadView
              v-if="drawerMode === 'read'"
              :part="editingPart"
              :show-cost="hasPermission('data:cost_view')"
              :show-profit="hasPermission('data:profit_view')"
              :can-adjust-stock="hasPermission('parts:stock_adjust')"
              @open-gallery="(imgs, idx) => emit('open-gallery', imgs, idx)"
              @correct-initial-stock="openInitialStockCorrection"
            />
            <PartEditForm
              v-else-if="drawerMode === 'edit' || drawerMode === 'create'"
              :part="editingPart"
              :field-errors="fieldErrors"
              :categoriesList="managedCategories"
              :unitsList="managedUnits"
              :show-cost="hasPermission('data:cost_view')"
              :show-profit="hasPermission('data:profit_view')"
              :existing-images="keptImages"
              :new-previews="editPreviews"
              :max-images="MAX_IMAGES"
              @add-files="addImageFiles"
              @remove-existing="removeExistingImage"
              @remove-new="removeNewImage"
            />
          </div>
        </Transition>
      </div>

      <!-- 弹窗底部操作栏：详情固定右下角；编辑/新建保留保存按钮 -->
      <template #footer>
        <div v-if="drawerMode === 'read'" class="flex justify-end gap-2">
          <AppButton
            v-if="hasPermission('parts:manage')"
            variant="danger"
            size="md"
            write-action
            @click.stop="onDeleteFromDrawer()"
          >{{ $tv("Eliminar") }}</AppButton>
          <AppButton variant="secondary" size="md" :icon="Printer" data-testid="part-label-btn" @click.stop="openLabelPrinter(editingPart)">
            {{ $tv('Etiqueta') }}
          </AppButton>
          <AppButton
            v-if="hasPermission('parts:manage')"
            variant="primary"
            size="md"
            write-action
            data-testid="part-edit-btn"
            @click.stop="switchToEdit"
          >{{ $tv("Editar") }}</AppButton>
        </div>
        <div v-else class="flex justify-end gap-3">
          <AppButton variant="secondary" size="md" @click.stop="cancelEditOrCreate">{{ t.common.cancel }}</AppButton>
          <AppButton variant="primary" size="md" write-action data-kb-submit data-testid="part-save-btn" :loading="savingPart" :disabled="savingPart" @click.stop="savePart">
            {{ drawerMode === "create" ? $tv("Crear Producto") : $tv("Guardar Cambios") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 批量删除确认 -->
    <ConfirmDialog
      write-action
      :visible="batchDeleteModalVisible"
      :title="tExt.batchDeleteTitle"
      :message="tExt.batchDeleteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="batchDeleteModalVisible = false"
      @confirm="confirmBatchDelete"
    />

    <!-- 零售价低于成本：保存前二次确认，后端同时留专项审计 -->
    <ConfirmDialog
      write-action
      :visible="lowMarginModalVisible"
      :title="$tv('Precio por debajo del costo')"
      :message="lowMarginMessage"
      :cancel-text="$tv('Revisar precio')"
      :confirm-text="$tv('Guardar de todos modos')"
      :is-danger="true"
      @cancel="cancelLowMarginSave"
      @confirm="confirmLowMarginSave"
    />

    <!-- 防丢失温馨提示弹窗 -->
    <ConfirmDialog
      :visible="unsavedModalVisible"
      :title="$tv('Cambios sin guardar')"
      :message="$tv('¿Está seguro de que desea salir? Los cambios que ha realizado se perderán.')"
      icon="⚠"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Salir sin guardar')"
      :is-danger="true"
      @cancel="unsavedModalVisible = false; pendingAction = null;"
      @confirm="executePendingAction"
    />

    <!-- 已归档商品：默认列表不混入，管理员可查看并恢复 -->
    <BaseModal
      :visible="archivedVisible"
      :title="$tv('Productos archivados')"
      size="3xl"
      body-class="p-0"
      @update:visible="(value) => { if (!value) archivedVisible = false }"
    >
      <div class="border-b border-line/60 px-6 py-4">
        <p class="text-sm text-secondary">
          {{ $tv("Los productos archivados no aparecen en el catálogo ni en el POS. Restaurar no borra su historial.") }}
        </p>
      </div>
      <div v-if="archivedLoading" class="p-10 text-center text-sm text-muted">
        {{ $tv("Cargando...") }}
      </div>
      <div v-else-if="!archivedParts.length" class="p-10 text-center text-sm text-muted">
        {{ $tv("No hay productos archivados.") }}
      </div>
      <div v-else class="max-h-[60vh] overflow-auto">
        <table class="w-full min-w-[680px] text-left text-sm">
          <thead class="sticky top-0 border-b border-line/60 bg-surface-raised text-[10px] uppercase tracking-wider text-muted">
            <tr>
              <th class="px-5 py-3 font-bold">Código</th>
              <th class="px-5 py-3 font-bold">{{ $tv("Producto") }}</th>
              <th class="px-5 py-3 text-right font-bold">{{ $tv("Precio") }}</th>
              <th class="px-5 py-3 text-right font-bold">{{ $tv("Stock") }}</th>
              <th class="px-5 py-3 text-right font-bold">{{ $tv("Acciones") }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line/50">
            <tr v-for="row in archivedParts" :key="row.id">
              <td class="px-5 py-3 font-mono font-bold text-primary">{{ row.oem }}</td>
              <td class="px-5 py-3 text-primary">{{ row.name }}</td>
              <td class="px-5 py-3 text-right font-mono text-accent">{{ formatMoney(row.price) }}</td>
              <td class="px-5 py-3 text-right font-mono">{{ formatQty(row.stock) }}</td>
              <td class="px-5 py-3 text-right">
                <AppButton
                  variant="secondary"
                  size="sm"
                  :icon="RotateCcw"
                  :disabled="restoringId === row.id"
                  @click="restoreArchived(row)"
                >
                  {{ restoringId === row.id ? $tv("Restaurando...") : $tv("Restaurar") }}
                </AppButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <template #footer>
        <div class="flex justify-end">
          <AppButton variant="secondary" size="md" @click="archivedVisible = false">
            {{ $tv("Cerrar") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <ExportDialog
      :visible="exportDialogVisible"
      :default-lang="exportLang"
      default-format="xlsx"
      show-scope
      :scope-options="exportScopeOptions"
      default-scope="all"
      @cancel="exportDialogVisible = false"
      @confirm="handleExportConfirm"
    />

    <!-- 期初修正单：独立入口，保留原始 INIT 流水 -->
    <InitialStockCorrectionModal
      :visible="initialCorrectionVisible"
      :part="editingPart"
      :info="initialCorrectionInfo"
      :saving="initialCorrectionSaving"
      @close="closeInitialStockCorrection"
      @submit="submitInitialStockCorrection"
    />

    <!-- 打印标签弹窗 -->
    <PartLabelModal ref="labelModalRef" />
    <LabelQueueModal
      v-model:visible="labelQueueVisible"
      :items="labelQueueEntries"
      @increment="incrementLabelQueueCopies"
      @decrement="decrementLabelQueueCopies"
      @set-copies="setLabelQueueCopies"
      @remove="removeFromLabelQueue"
      @clear="clearLabelQueue"
      @print="printLabelQueue"
      @open-list="openLabelListFromQueue"
    />
    <LabelListModal
      v-model:visible="labelListVisible"
      :parts-list="partsList"
      @print="handleLabelListPrint"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from "vue";
import { usePagedList } from "../composables/usePagedList";
import { usePermissions } from "../composables/usePermissions";
import { useI18n, localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiUrl, apiFetch, readApiError } from "../utils/api";
import { formatQty, normalizeQty } from "../utils/quantity";
import { getEffectiveBaseUnit, formatStockBreakdown } from "../utils/packaging";
import { compressImage } from "../utils/image";
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS_WITH_CONTEXT } from "../utils/searchUtils";

import PartLabelModal from "./parts/PartLabelModal.vue";
import LabelQueueModal from "./parts/LabelQueueModal.vue";
import LabelListModal from "./parts/LabelListModal.vue";
import PartReadView from "./parts/PartReadView.vue";
import PartEditForm from "./parts/PartEditForm.vue";
import InitialStockCorrectionModal from "./parts/InitialStockCorrectionModal.vue";
import ActionButton from "./ui/ActionButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import { formatMoney } from "../utils/money";
import ConfirmDialog from "./ConfirmDialog.vue";
import BaseModal from "./ui/BaseModal.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import { useExports } from "../composables/useExports";
import {
  addLabelQueueItem,
  addLabelQueueItems,
  buildLabelPrintParts,
  buildLabelQueueEntries,
  labelQueueTotalCopies,
  normalizeLabelQueue,
  removeLabelQueueItem,
  updateLabelQueueCopies,
} from "../utils/labelQueue";

// 图标
import { Plus, Trash2, PackageX, Printer, DollarSign, Download, Tag, Archive, RotateCcw, ChevronDown, X } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";

const props = defineProps({
  partsList: Array,
  searchQuery: String,
  selectedBrand: String,
  brandsList: Array,
  bcvRate: Number,
});

const emit = defineEmits([
  "update:dirty", "open-add-modal", "open-tx-modal", "open-gallery", "delete-part", "refresh-data", "open-audit"
]);

const { t } = useI18n();
const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const { exportPartsExcel, exportLowStock } = useExports();
const exportDialogVisible = ref(false);
const exportLang = computed(() => getLanguage());
const exportScopeOptions = computed(() => [
  { label: tExt.value.exportAll, value: "all" },
  { label: tExt.value.lowStockList, value: "low" },
]);
const openExportDialog = () => {
  exportDialogVisible.value = true;
};
const loadArchived = async () => {
  archivedLoading.value = true;
  try {
    const res = await apiFetch("/api/products/archived");
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    archivedParts.value = Array.isArray(data) ? data : [];
  } catch (e) {
    showToast(localize("No se pudo cargar la lista de archivados"), "error");
  } finally {
    archivedLoading.value = false;
  }
};

const openArchived = async () => {
  archivedVisible.value = true;
  await loadArchived();
};

const restoreArchived = async (row) => {
  restoringId.value = row.id;
  try {
    const res = await apiFetch(`/api/products/${row.id}/restore`, { method: "POST" });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    archivedParts.value = archivedParts.value.filter((item) => item.id !== row.id);
    showToast(localize("Producto restaurado"), "success");
    emit("refresh-data");
  } catch (e) {
    showToast(localize("No se pudo restaurar el producto"), "error");
  } finally {
    restoringId.value = null;
  }
};

const handleExportConfirm = ({ lang, format, scope }) => {
  exportDialogVisible.value = false;
  if (scope === "low") {
    exportLowStock({ lang, format });
    return;
  }
  exportPartsExcel({ lang, format });
};

// 单位防乱码
const UNIT_LABELS = {
  Unidad: { zh: "单位", en: "Unit", es: "Unidad" },
  Caja: { zh: "箱", en: "Box", es: "Caja" },
  Docena: { zh: "打", en: "Dozen", es: "Docena" },
  Par: { zh: "对", en: "Pair", es: "Par" },
  Litro: { zh: "升", en: "Liter", es: "Litro" },
  Kilo: { zh: "千克", en: "Kilogram", es: "Kilo" },
  Metro: { zh: "米", en: "Meter", es: "Metro" },
  Galón: { zh: "加仑", en: "Gallon", es: "Galón" },
};

const allowsDecimalForPart = (part) => {
  const name = String(part?.base_unit || getEffectiveBaseUnit(part) || "")
    .trim()
    .toLowerCase();
  const unit = managedUnits.value.find(
    (row) => String(row?.name || "").trim().toLowerCase() === name,
  );
  if (unit) return Boolean(unit.allows_decimal);
  return Boolean(part?.base_unit_allows_decimal);
};

const unitLabel = (unit) => {
  const canonical = normalizeUnit(unit);
  const labels = UNIT_LABELS[canonical];
  if (!labels) return canonical;
  return labels[getLanguage()] || labels.es;
};

const normalizeUnit = (unit) => {
  if (unit === "个") return "Unidad";
  if (unit === "箱") return "Caja";
  return unit || "Unidad";
};

// --- 状态数据 ---
const jumpPageInput = ref(1);
const selectedIds = ref([]);
const batchDeleteModalVisible = ref(false);
const selectedCategory = ref("ALL");

const managedUnits = ref([]);
const managedCategories = ref([]);
const fetchManagedData = async () => {
  try {
    const [unitsRes, catsRes] = await Promise.all([
      apiFetch("/api/units"),
      apiFetch("/api/categories")
    ]);
    if (unitsRes.ok) managedUnits.value = await unitsRes.json();
    if (catsRes.ok) managedCategories.value = await catsRes.json();
  } catch (e) {
    console.error("Error fetching units/categories", e);
  }
};





// --- 计算属性与过滤 ---
const tExt = computed(() => {
  return localize({
    exportData: "Exportar",
    exportAll: "Todos los productos",
    lowStockList: "Solo bajo stock",
    allBrands: "Todas las Marcas",
    allCategories: "Todas las Categorías",
    batchDelete: "Eliminar",
    emptyParts: "No se encontraron productos",
    showing: "Mostrando",
    to: "a", of: "de", products: "productos",
    jumpTo: "Ir a",
    searchOemName: "Buscar código / nombre...",
    batchDeleteTitle: "Confirmar Eliminación en Lote",
    batchDeleteMsg: localizeTemplate("¿Eliminar {n} productos seleccionados? No se puede deshacer.", { n: selectedIds.value.length }),
  });
});

const categoriesList = computed(() => {
  return [
    "ALL",
    ...Array.from(new Set(props.partsList.map((p) => p.category || "Sin categoría")))
  ];
});

const SEARCH_FIELDS = PRODUCT_SEARCH_FIELDS_WITH_CONTEXT;

const filteredParts = computed(() => {
  let result = props.partsList || [];

  result = result.filter((i) => {
    const matchBrand = props.selectedBrand === "ALL" || i.brand === props.selectedBrand;
    const itemCat = i.category || "Sin categoría";
    const matchCategory = selectedCategory.value === "ALL" || itemCat === selectedCategory.value;
    return matchBrand && matchCategory;
  });

  // 有关键词时按匹配分排序，无关键词保持原有顺序
  return props.searchQuery?.trim()
    ? filterBySmartSearch(result, props.searchQuery, SEARCH_FIELDS)
    : result;
});

const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedParts,
  goToPage,
} = usePagedList(filteredParts, { pageSize: 20 });

const handleJumpPage = () => {
  const target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  jumpPageInput.value = goToPage(target);
};

watch([() => props.searchQuery, () => props.selectedBrand, selectedCategory], () => {
  currentPage.value = 1;
  jumpPageInput.value = 1;
  selectedIds.value = [];
});

// --- 弹窗与表单逻辑 ---
const detailDrawerVisible = ref(false);
const drawerMode = ref("read");
const labelModalRef = ref(null);
const labelMenuRef = ref(null);
const labelMenuOpen = ref(false);
const labelListVisible = ref(false);

// 标签打印清单：独立于表格勾选，搜索/筛选变化不会清空。
const LABEL_QUEUE_STORAGE_KEY = "tostiyk_label_queue";
const readStoredLabelQueue = () => {
  if (typeof sessionStorage === "undefined") return [];
  try {
    return normalizeLabelQueue(JSON.parse(sessionStorage.getItem(LABEL_QUEUE_STORAGE_KEY) || "[]"));
  } catch {
    return [];
  }
};
const labelQueue = ref(readStoredLabelQueue());
const labelQueueVisible = ref(false);
watch(
  labelQueue,
  (queue) => {
    if (typeof sessionStorage === "undefined") return;
    try {
      sessionStorage.setItem(LABEL_QUEUE_STORAGE_KEY, JSON.stringify(queue));
    } catch {
      // 隐私模式等禁用存储时仍保留内存队列
    }
  },
  { deep: true },
);
watch(
  () => props.partsList,
  (list) => {
    if (!Array.isArray(list) || list.length === 0) return;
    const existing = new Set(list.map((part) => Number(part?.id)));
    const next = labelQueue.value.filter((item) => existing.has(Number(item.id)));
    if (next.length !== labelQueue.value.length) labelQueue.value = next;
  },
  { immediate: true },
);
const labelQueueEntries = computed(() => buildLabelQueueEntries(labelQueue.value, props.partsList));
const labelQueueTotalCount = computed(() => labelQueueTotalCopies(labelQueue.value));
const labelQueueQty = (partId) => {
  const entry = labelQueueEntries.value.find((item) => Number(item.part.id) === Number(partId));
  return entry?.copies || 0;
};
const labelRowTooltip = (part) => {
  const copies = labelQueueQty(part.id);
  return copies
    ? localizeTemplate("En la lista de etiquetas: {n}", { n: copies })
    : localize("Agregar a lista de etiquetas");
};
const openLabelQueueModal = () => {
  labelMenuOpen.value = false;
  labelQueueVisible.value = true;
};
const handleRowLabelAction = (part) => {
  if (!part?.id) return;
  if (labelQueueQty(part.id)) {
    openLabelQueueModal();
    return;
  }
  const { queue, added } = addLabelQueueItem(labelQueue.value, part.id);
  if (!added) return;
  labelQueue.value = queue;
  showToast(localize("Agregado a la lista de etiquetas"), "success");
};
const clearSelectedIds = () => {
  labelMenuOpen.value = false;
  selectedIds.value = [];
};
const handleLabelMainAction = () => {
  if (selectedIds.value.length) {
    addSelectedToLabelQueue();
    return;
  }
  openLabelQueueModal();
};
const addSelectedToLabelQueue = () => {
  labelMenuOpen.value = false;
  const ids = selectedLabelParts.value.map((part) => part.id);
  if (!ids.length) return;
  const { queue, added } = addLabelQueueItems(labelQueue.value, ids);
  labelQueue.value = queue;
  selectedIds.value = [];
  showToast(
    added > 0
      ? localizeTemplate("Productos agregados a la lista de etiquetas: {n}", { n: added })
      : localize("Todos los productos ya estaban en la lista."),
    "success",
  );
};
const addFilteredToLabelQueue = () => {
  labelMenuOpen.value = false;
  const ids = filteredParts.value.map((part) => part.id);
  if (!ids.length) return;
  const { queue, added } = addLabelQueueItems(labelQueue.value, ids);
  labelQueue.value = queue;
  showToast(
    added > 0
      ? localizeTemplate("Productos agregados a la lista de etiquetas: {n}", { n: added })
      : localize("Todos los productos ya estaban en la lista."),
    "success",
  );
};
const incrementLabelQueueCopies = (partId) => {
  const entry = labelQueue.value.find((item) => Number(item.id) === Number(partId));
  if (!entry) return;
  labelQueue.value = updateLabelQueueCopies(labelQueue.value, partId, entry.copies + 1);
};
const decrementLabelQueueCopies = (partId) => {
  const entry = labelQueue.value.find((item) => Number(item.id) === Number(partId));
  if (!entry) return;
  labelQueue.value = updateLabelQueueCopies(labelQueue.value, partId, entry.copies - 1);
};
const setLabelQueueCopies = (partId, copies) => {
  labelQueue.value = updateLabelQueueCopies(labelQueue.value, partId, copies);
};
const removeFromLabelQueue = (partId) => {
  labelQueue.value = removeLabelQueueItem(labelQueue.value, partId);
};
const clearLabelQueue = () => {
  labelQueue.value = [];
};
const printLabelQueue = () => {
  const entries = labelQueueEntries.value;
  const parts = buildLabelPrintParts(entries);
  if (!parts.length) return;
  labelQueueVisible.value = false;
  labelModalRef.value?.open(parts, { mode: "thermal", productCount: entries.length });
};
const openLabelListFromQueue = () => {
  labelQueueVisible.value = false;
  labelListVisible.value = true;
};
const openLabelPrinter = (part, options = {}) => labelModalRef.value?.open(part, options);
const selectedLabelParts = computed(() =>
  filteredParts.value.filter((part) => selectedIds.value.includes(part.id)),
);
const openLabelListModal = () => {
  labelMenuOpen.value = false;
  labelListVisible.value = true;
};
const handleLabelListPrint = (parts) => {
  labelListVisible.value = false;
  if (parts.length) labelModalRef.value?.open(parts, { mode: "thermal" });
};
const closeLabelMenuOnOutside = (event) => {
  if (!labelMenuOpen.value) return;
  if (labelMenuRef.value && !labelMenuRef.value.contains(event.target)) {
    labelMenuOpen.value = false;
  }
};
const isDirty = ref(false);
const pendingAction = ref(null);
const unsavedModalVisible = ref(false);
let initFlag = false;

const defaultPart = {
  id: null, oem: "", internal_code: "", name: "", brand: "", category: "General",
  stock: 0, price: 0, cost_price: 0, mayorista_price: 0, taller_price: 0, mayor3_price: 0,
  tax_rate: 0.16, bin_location: "", cross_references: "",
  min_stock: 0,
  image_url: "", base_unit: "Unidad", packaging_unit: "Unidad", packaging_qty: 1
};
const editingPart = ref({ ...defaultPart });

// ---- 列表表格列定义（BaseTable） ----
const partColumns = computed(() => {
  const columns = [
  { key: "image", label: t.value.inventory.colImage, cellClass: "px-3 whitespace-nowrap" },
  { key: "oem", label: t.value.inventory.colOem, cellClass: "px-3", headerClass: "px-3 w-[110px]" },
  { key: "name", label: t.value.inventory.colName, cellClass: "px-3" },
  { key: "bin_location", label: t.value.inventory.colBin, cellClass: "px-3", headerClass: "px-3 w-[92px]" },
  {
    key: "stock",
    label: t.value.inventory.colStock,
    align: "right",
    headerClass: "px-3 text-right w-[150px]",
    cellClass: "px-3 whitespace-nowrap",
  },
  {
    key: "price",
    label: t.value.inventory.colPriceUsd,
    align: "right",
    headerClass: "px-3 text-right w-[92px]",
    cellClass: "px-3 whitespace-nowrap",
  },
  {
    key: "cost_price",
    label: localize("Costo"),
    align: "right",
    headerClass: "px-3 text-right text-warning w-[88px]",
    cellClass: "px-3 whitespace-nowrap",
  },
  {
    key: "profit",
    label: localize("Ganancia"),
    align: "right",
    headerClass: "px-3 text-right text-success w-[84px]",
    cellClass: "px-3 whitespace-nowrap",
  },
  {
    key: "actions",
    label: t.value.common.actions,
    align: "center",
    headerClass: "px-3 text-center w-[84px]",
    cellClass: "px-3 text-center",
  },
  ];

  return columns.filter((column) => {
    if (column.key === "cost_price") return hasPermission("data:cost_view");
    if (column.key === "profit") return hasPermission("data:profit_view");
    return true;
  });
});

// E2E 依赖的行标识，迁移后保留
const partRowAttrs = (row) => ({ "data-testid": "part-row-" + row.oem });

const isPartActive = (row) =>
  detailDrawerVisible.value && editingPart.value?.id === row.id;
const fieldErrors = ref({ oem: "", name: "", price: "" });
const initialCorrectionVisible = ref(false);
const initialCorrectionInfo = ref(null);
const initialCorrectionSaving = ref(false);
const initialCorrectionPartId = ref(null);
const lowMarginModalVisible = ref(false);
const lowMarginConfirmed = ref(false);
const lowMarginMessage = computed(() => {
  const price = Number(editingPart.value?.price) || 0;
  const cost = Number(editingPart.value?.cost_price) || 0;
  return localizeTemplate(
    "El precio regular ({price}) es menor que el costo ({cost}). ¿Desea guardar de todos modos?",
    { price: formatMoney(price), cost: formatMoney(cost) },
  );
});
const cancelLowMarginSave = () => {
  lowMarginConfirmed.value = false;
  lowMarginModalVisible.value = false;
};
const confirmLowMarginSave = () => {
  lowMarginConfirmed.value = true;
  lowMarginModalVisible.value = false;
  savePart();
};
const archivedVisible = ref(false);
const archivedLoading = ref(false);
const archivedParts = ref([]);
const restoringId = ref(null);
const editFiles = ref([]);
const editPreviews = ref([]);      // 新增图片的本地预览 URL
const keptImages = ref([]);        // 编辑时保留的旧图路径
const MAX_IMAGES = 5;
const savingPart = ref(false);

const openCreateDrawer = () => {
  lowMarginModalVisible.value = false;
  lowMarginConfirmed.value = false;
  initFlag = true;
  isDirty.value = false;
  editingPart.value = { ...defaultPart };
  editFiles.value = [];
  editPreviews.value = [];
  keptImages.value = [];
  fieldErrors.value = { oem: "", name: "", price: "" };
  drawerMode.value = "create";
  detailDrawerVisible.value = true;
  nextTick(() => { initFlag = false; });
};

// 编辑表单加载时的库存快照：保存时作为 expected_stock 回传，
// 服务端据此做 CAS 校验，防止旧表单覆盖并发发生的销售/收货（审计批次2 G1）。
const editLoadedStock = ref(null);

const openDetailDrawer = (item, force = false) => {
  lowMarginModalVisible.value = false;
  lowMarginConfirmed.value = false;
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => { drawerMode.value = "read"; openDetailDrawer(item, true); };
    unsavedModalVisible.value = true;
    return;
  }
  initFlag = true;
  isDirty.value = false;
  drawerMode.value = "read";
  editLoadedStock.value = Number(item.stock ?? 0);
  editingPart.value = {
    ...item,
    cost_price: item.cost_price ?? 0,
    mayorista_price: item.mayorista_price ?? 0,
    taller_price: item.taller_price ?? 0,
    mayor3_price: item.mayor3_price ?? 0,
    tax_rate: item.tax_rate ?? 0.16,
    bin_location: item.bin_location || "",
    cross_references: item.cross_references || "",
    min_stock: item.min_stock ?? 0,
    image_url: item.image_url || "",
    base_unit: normalizeUnit(item.base_unit),
    packaging_unit: normalizeUnit(item.packaging_unit),
    packaging_qty: item.packaging_qty ?? 1,
  };
  editFiles.value = [];
  editPreviews.value = [];
  keptImages.value = parseImages(item.image_url);
  detailDrawerVisible.value = true;
  nextTick(() => { initFlag = false; });
};

const switchToEdit = () => {
  lowMarginModalVisible.value = false;
  lowMarginConfirmed.value = false;
  initFlag = true;
  fieldErrors.value = { oem: "", name: "", price: "" };
  drawerMode.value = "edit";
  nextTick(() => { initFlag = false; });
};

const switchToRead = () => {
  const latest = props.partsList.find((p) => p.id === editingPart.value.id);
  if (latest) {
    editingPart.value = {
      ...latest,
      base_unit: normalizeUnit(latest.base_unit),
      packaging_unit: normalizeUnit(latest.packaging_unit),
      packaging_qty: latest.packaging_qty ?? 1,
    };
  }
  editFiles.value = [];
  editPreviews.value = [];
  drawerMode.value = "read";
  isDirty.value = false;
};

const cancelEditOrCreate = () => drawerMode.value === "create" ? closeDrawer() : switchToRead();

const closeDrawer = (force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => closeDrawer(true);
    unsavedModalVisible.value = true;
    return;
  }
  detailDrawerVisible.value = false;
  editFiles.value = [];
  editPreviews.value = [];
  drawerMode.value = "read";
  isDirty.value = false;
};

const executePendingAction = () => {
  unsavedModalVisible.value = false;
  if (pendingAction.value) { pendingAction.value(); pendingAction.value = null; }
};

const onDeleteFromDrawer = () => { emit("delete-part", editingPart.value); closeDrawer(); };

watch(editingPart, () => {
  if (initFlag) return;
  if (drawerMode.value === "edit" || drawerMode.value === "create") isDirty.value = true;
}, { deep: true });

watch(isDirty, (val) => emit("update:dirty", val));

const parseImages = (imageUrlStr) => {
  if (!imageUrlStr) return [];
  try {
    const parsed = JSON.parse(imageUrlStr);
    if (Array.isArray(parsed)) return parsed.slice(0, 5);
  } catch (e) {
    if (imageUrlStr.startsWith("http") || imageUrlStr.startsWith("/uploads/")) return [imageUrlStr];
  }
  return [];
};

// 批量删除
const openBatchDeleteModal = () => { if (selectedIds.value.length === 0) return; batchDeleteModalVisible.value = true; };
const confirmBatchDelete = async () => {
  try {
    let archived = 0;
    let deleted = 0;
    let failed = 0;
    for (const id of selectedIds.value) {
      const res = await apiFetch(`/api/products/${id}`, { method: "DELETE" });
      if (!res.ok) {
        failed += 1;
        continue;
      }
      const data = await res.json().catch(() => ({}));
      if (data.status === "archived") archived += 1;
      else deleted += 1;
    }
    batchDeleteModalVisible.value = false;
    selectedIds.value = [];
    if (failed > 0) {
      showToast(
        localizeTemplate("Eliminación completa: {deleted} eliminados, {archived} archivados, {failed} fallidos", { deleted, archived, failed }),
        "error",
      );
    } else if (archived > 0) {
      showToast(
        localizeTemplate("Eliminación completa: {deleted} eliminados, {archived} archivados (con historial)", { deleted, archived }),
        "success",
      );
    } else {
      showToast(localize("Producto eliminado"), "success");
    }
    emit("refresh-data");
  } catch (e) {
    batchDeleteModalVisible.value = false;
    showToast("" + t.value.common.error, "error");
  }
};

// 保存商品
const addImageFiles = async (files) => {
  if (!files.length) return;
  const room = MAX_IMAGES - keptImages.value.length - editFiles.value.length;
  if (room <= 0) {
    showToast(localizeTemplate("Máximo {n} imágenes por producto", { n: MAX_IMAGES }), "error");
    return;
  }
  const accepted = files.filter((f) => f.type.startsWith("image/")).slice(0, room);
  if (files.filter((f) => f.type.startsWith("image/")).length > room) {
    showToast(localizeTemplate("Solo se añadieron {n} imagen(es): límite {max}", { n: accepted.length, max: MAX_IMAGES }), "error");
  }
  for (const f of accepted) {
    const optimized = await compressImage(f);
    editFiles.value.push(optimized);
    editPreviews.value.push(URL.createObjectURL(optimized));
  }
};

const removeNewImage = (idx) => {
  const url = editPreviews.value[idx];
  if (url) URL.revokeObjectURL(url);
  editPreviews.value.splice(idx, 1);
  editFiles.value.splice(idx, 1);
};

const removeExistingImage = (idx) => {
  keptImages.value.splice(idx, 1);
};

const openInitialStockCorrection = async () => {
  const partId = editingPart.value?.id;
  if (!partId) return;
  try {
    const res = await apiFetch(`/api/products/${partId}/initial-stock`);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const info = await res.json();
    if (info.initial_quantity == null) {
      showToast(localize("No hay carga inicial registrada para este producto."), "error");
      return;
    }
    if (!info.can_correct) {
      showToast(localize("Restaure el producto antes de corregir la carga inicial."), "error");
      return;
    }
    initialCorrectionInfo.value = info;
    initialCorrectionPartId.value = partId;
    initialCorrectionVisible.value = true;
  } catch (e) {
    console.error(e);
    showToast("" + t.value.common.error, "error");
  }
};

const closeInitialStockCorrection = () => {
  if (initialCorrectionSaving.value) return;
  initialCorrectionVisible.value = false;
};

const newInitialStockRequestId = () =>
  typeof crypto !== "undefined" && crypto.randomUUID
    ? crypto.randomUUID()
    : `init-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;

const submitInitialStockCorrection = async (payload) => {
  if (initialCorrectionSaving.value || !initialCorrectionPartId.value) return;
  initialCorrectionSaving.value = true;
  try {
    const res = await apiFetch(
      `/api/products/${initialCorrectionPartId.value}/initial-stock/correction`,
      {
        method: "POST",
        body: JSON.stringify({
          ...payload,
          request_id: newInitialStockRequestId(),
        }),
      },
    );
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    initialCorrectionVisible.value = false;
    if (editingPart.value?.id === initialCorrectionPartId.value) {
      editingPart.value.stock = data.new_stock;
      editLoadedStock.value = data.new_stock;
    }
    showToast(
      localizeTemplate("Carga inicial corregida: {old} → {new}", {
        old: data.original_quantity,
        new: data.new_quantity,
      }),
      "success",
    );
    emit("refresh-data");
  } catch (e) {
    console.error(e);
    showToast("" + t.value.common.error, "error");
  } finally {
    initialCorrectionSaving.value = false;
  }
};

const savePart = async () => {
  if (savingPart.value) return;

  const missing = [];
  if (!String(editingPart.value.oem || "").trim()) missing.push("oem");
  if (!String(editingPart.value.name || "").trim()) missing.push("name");
  const priceValue = Number(editingPart.value.price);
  const roundedPrice = Math.round(priceValue * 100) / 100;
  const priceInvalid = !Number.isFinite(priceValue) || roundedPrice <= 0;
  if (missing.length || priceInvalid) {
    fieldErrors.value = {
      oem: missing.includes("oem") ? "Obligatorio" : "",
      name: missing.includes("name") ? "Obligatorio" : "",
      price: priceInvalid ? localize("El precio regular debe ser mayor que 0") : "",
    };
    showToast(
      priceInvalid
        ? localize("El precio regular debe ser mayor que 0")
        : t.value.parts_extra?.requiredFields || "Campos requeridos" + missing.join(", "),
      "error",
    );
    return;
  }
  fieldErrors.value = { oem: "", name: "", price: "" };

  // 低于成本不是非法价格，但必须让有成本权限的人明确确认一次；
  // 后端会独立记一条 LOW_MARGIN_PRICE 审计，前端确认不是唯一防线。
  const costValue = Number(editingPart.value.cost_price);
  if (
    !lowMarginConfirmed.value &&
    hasPermission("data:cost_view") &&
    Number.isFinite(costValue) &&
    costValue > 0 &&
    roundedPrice < costValue
  ) {
    lowMarginModalVisible.value = true;
    return;
  }

  savingPart.value = true;

  try {
    const isCreate = drawerMode.value === "create";
    const payload = {
      oem: editingPart.value.oem,
      name: editingPart.value.name,
      brand: editingPart.value.brand || "GENERAL",
      category: editingPart.value.category || "General",
      // 新建可填初始数量（后端会同步写一条 IN「Carga inicial」流水）；编辑回传现值
      stock: normalizeQty(
        isCreate ? editingPart.value.stock : editingPart.value.stock,
        { allowDecimal: allowsDecimalForPart(editingPart.value), min: 0 },
      ),
      // 并发防线：编辑保存时回传表单加载时的库存快照（后端 CAS 校验）
      ...(isCreate ? {} : { expected_stock: editLoadedStock.value }),
      price: String(editingPart.value.price ?? 0.0),
      cost_price: String(editingPart.value.cost_price ?? 0.0),
      mayorista_price: String(editingPart.value.mayorista_price ?? 0.0),
      taller_price: String(editingPart.value.taller_price ?? 0.0),
      mayor3_price: String(editingPart.value.mayor3_price ?? 0.0),
      base_unit: String(editingPart.value.base_unit || "Unidad").trim(),
      // Sin empaque = packaging_qty 1. No guardar "Caja" por defecto:
      // el detalle y el POS deben seguir mostrando la unidad de venta.
      packaging_unit: Number(editingPart.value.packaging_qty) > 1
        ? String(editingPart.value.packaging_unit || "Caja").trim()
        : String(editingPart.value.base_unit || "Unidad").trim(),
      packaging_qty: Math.max(1, Math.trunc(Number(editingPart.value.packaging_qty ?? 1))),
      tax_rate: String(editingPart.value.tax_rate ?? 0.16),
      bin_location: editingPart.value.bin_location || "",
      cross_references: editingPart.value.cross_references || "",
      min_stock: normalizeQty(editingPart.value.min_stock, {
        allowDecimal: allowsDecimalForPart(editingPart.value),
        min: 0,
      }),
    };

    if (!isCreate) {
      if (editingPart.value.cost_price == null) delete payload.cost_price;
      if (editingPart.value.mayorista_price == null) delete payload.mayorista_price;
      if (editingPart.value.taller_price == null) delete payload.taller_price;
    }

    // 商品字段和图片走同一个 multipart 请求：后端在同一个事务里落库，
    // 图片保存失败或商品校验失败时整单回滚，不会留下“有商品没图片”的半成品。
    const fd = new FormData();
    fd.append("payload", JSON.stringify(payload));
    if (!isCreate) {
      fd.append("keep_paths", JSON.stringify(keptImages.value));
    }
    editFiles.value.forEach((f) => fd.append("files", f));

    const url = isCreate
      ? "/api/products/with-images"
      : `/api/products/${editingPart.value.id}/with-images`;
    const method = isCreate ? "POST" : "PUT";

    const res = await apiFetch(url, { method, body: fd });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();

    if (!isCreate && data.image_url !== undefined) {
      editingPart.value.image_url = data.image_url || "";
      keptImages.value = parseImages(data.image_url);
    }

    editPreviews.value.forEach((u) => URL.revokeObjectURL(u));
    editPreviews.value = [];
    editFiles.value = [];
    isDirty.value = false;
    if (isCreate) { closeDrawer(true); showToast(t.value.common.success || localize("Creado con éxito"), "success"); }
    else { drawerMode.value = "read"; showToast(t.value.common.success, "success"); }
    emit("refresh-data");
  } catch (e) {
    console.error(e);
    showToast("" + t.value.common.error, "error");
  } finally {
    savingPart.value = false;
    lowMarginConfirmed.value = false;
  }
};

const handleKeydown = (e) => {
  if (e.key === "Escape") {
    if (detailDrawerVisible.value) closeDrawer();
    if (batchDeleteModalVisible.value) batchDeleteModalVisible.value = false;
  }
};

onMounted(() => {
  fetchManagedData();
  window.addEventListener("keydown", handleKeydown);
  document.addEventListener("click", closeLabelMenuOnOutside);
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
  document.removeEventListener("click", closeLabelMenuOnOutside);
});
</script>