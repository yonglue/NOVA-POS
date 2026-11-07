<!-- src/components/SuppliersView.vue -->
<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 class="text-xl font-bold text-primary flex items-center gap-2">
          <Building2 :size="20" class="text-accent dark:text-accent" />
          Proveedores
        </h2>
        <p class="text-xs text-muted mt-1">
          Gestión de cuentas por pagar y datos de proveedores.
        </p>
      </div>
    </div>
    <div
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <!-- 顶部操作栏 -->
      <div
        class="p-4 md:p-6 border-b border-line flex flex-wrap items-center justify-between gap-4"
      >
        <div class="flex items-center gap-3 w-full md:w-auto">
          <div class="w-full md:w-72">
            <BaseSearchInput
              v-model="searchQuery"
              :placeholder="tExt.searchPlaceholder"
            />
          </div>
        </div>

        <div class="flex items-center gap-3">
          <!-- 导出账龄分析表按钮 -->
          <button
            v-if="hasPermission('procurement:manage')"
            @click="exportAgingReport"
            class="flex items-center justify-center gap-2 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-500 text-white px-4 py-2.5 rounded-xl font-bold text-sm shadow-sm transition-all cursor-pointer"
          >
            <Download :size="16" />
            <span>{{ "Exportar Antigüedad" }}</span>
          </button>

          <transition name="fade">
            <div
              v-if="selectedIds.length > 0"
              class="flex items-center gap-3 mr-2"
            >
              <span
                class="text-xs font-bold text-accent dark:text-accent dark:text-accent bg-accent/10 dark:bg-accent/20 px-2 py-1 rounded-md border border-blue-100"
              >
                {{ tExt.selected }} {{ selectedIds.length }} {{ tExt.items }}
              </span>
              <!-- 增加权限判断 -->
              <button
                v-if="hasPermission('procurement:manage')"
                @click="batchDeleteModalVisible = true"
                class="text-xs bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 dark:hover:bg-rose-900/50 text-rose-600 dark:text-rose-400 dark:text-rose-400 border px-3.5 py-2 rounded-xl font-bold transition-colors cursor-pointer flex items-center gap-1.5 shadow-sm"
              >
                {{ tExt.batchDelete }}
              </button>
              <button
                @click="selectedIds = []"
                class="text-xs text-muted hover:text-secondary dark:hover:text-slate-200 underline cursor-pointer transition-colors"
              >
                {{ tExt.deselect }}
              </button>
            </div>
          </transition>

          <!-- 增加权限判断 -->
          <button
            v-if="hasPermission('procurement:manage')"
            @click="openDetailDrawer(null)"
            class="flex-1 md:flex-none flex items-center justify-center gap-2 bg-accent hover:bg-accent-hover text-white px-5 py-2.5 rounded-xl font-bold text-sm shadow-sm transition-all cursor-pointer"
          >
            <Plus :size="16" />
            <span>{{ tExt.addBtn }}</span>
          </button>
        </div>
      </div>

      <!-- 列表表格 -->
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[750px]">
          <thead>
            <tr
              class="bg-surface-raised/75 border-b border-line text-xs font-semibold text-muted uppercase tracking-wider"
            >
              <th class="py-3.5 px-4 w-12 text-center">
                <input
                  type="checkbox"
                  :checked="isAllSelected"
                  @change="toggleSelectAll"
                  class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </th>
              <th class="py-3.5 px-6">{{ tExt.colName }}</th>
              <th class="py-3.5 px-6">{{ tExt.colContact }}</th>
              <th class="py-3.5 px-6">{{ tExt.colPhone }}</th>
              <th class="py-3.5 px-6">{{ tExt.colDebt }}</th>
              <th class="py-3.5 px-6 text-center">{{ t.common.actions }}</th>
            </tr>
          </thead>
          <tbody
            class="divide-y divide-slate-100 dark:divide-slate-700 text-sm"
          >
            <tr v-if="filteredSuppliers.length === 0">
              <td
                colspan="6"
                class="text-center py-12 text-muted text-xs"
              >
                {{ tExt.emptyData }}
              </td>
            </tr>

            <tr
              v-for="s in paginatedSuppliers"
              :key="s.id"
              @click.stop="openDetailDrawer(s)"
              :class="[
                'transition-colors cursor-pointer border-l-4',
                detailDrawerVisible && currentSupplier?.id === s.id
                  ? 'bg-accent/5 dark:bg-accent/10 border-l-accent'
                  : selectedIds.includes(s.id)
                    ? 'bg-accent/10 dark:bg-accent/20 border-transparent'
                    : 'hover:bg-surface-raised/80 hover:bg-surface-raised/50 border-transparent',
              ]"
            >
              <td class="py-4 px-4 text-center" @click.stop>
                <input
                  type="checkbox"
                  :checked="selectedIds.includes(s.id)"
                  @change="toggleSelect(s.id)"
                  class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </td>
              <td class="py-4 px-6 font-bold text-primary">{{ s.name }}</td>
              <td class="py-4 px-6 text-secondary">
                {{ s.contact_person || "-" }}
              </td>
              <td class="py-4 px-6 font-mono text-secondary">
                {{ s.phone || "-" }}
              </td>
              <td
                class="py-4 px-6 font-bold"
                :class="
                  (s.debt_usd || 0) > 0
                    ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400 '
                    : 'text-muted'
                "
              >
                $ {{ (s.debt_usd || 0).toFixed(2) }}
              </td>
              <td class="py-4 px-6 text-center" @click.stop>
                <div class="flex items-center justify-center gap-2">
                  <!-- 增加权限判断 -->
                  <template v-if="hasPermission('procurement:manage')">
                    <button
                      @click="downloadStatement(s)"
                      class="text-xs bg-accent/10 dark:bg-accent/20 hover:bg-blue-100 /30 dark:hover:bg-blue-900/50 text-accent dark:text-accent dark:text-accent border px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer mr-2"
                    >
                      {{ "Estado de cuenta" }}
                    </button>
                    <button
                      v-if="(s.debt_usd || 0) > 0"
                      @click="openUnpaidDocs(s)"
                      class="text-xs bg-surface-muted hover:bg-slate-200 hover:bg-surface-raised text-primary border border-line px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer flex items-center gap-1"
                    >
                      <ClipboardList :size="12" />
                      {{ "Docs" }}
                    </button>
                    <button
                      v-if="(s.debt_usd || 0) > 0"
                      @click="openDrawerPayMode(s)"
                      class="text-xs bg-emerald-500/10 dark:bg-emerald-950/30 hover:bg-emerald-100 /30 dark:hover:bg-emerald-900/50 text-emerald-700 dark:text-emerald-400 border px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                    >
                      {{ tExt.payBtn }}
                    </button>
                    <button
                      @click="openDrawerEditMode(s)"
                      class="text-xs bg-surface-muted hover:bg-slate-200 hover:bg-surface-raised text-primary px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                    >
                      {{ t.common.edit }}
                    </button>
                    <button
                      @click="promptDelete(s)"
                      class="text-xs bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 dark:hover:bg-rose-900/50 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                    >
                      {{ t.common.delete }}
                    </button>
                  </template>
                  <span v-else class="text-xs text-muted"
                    >-</span
                  >
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页 -->
      <div
        v-if="totalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs"
      >
        <span class="text-muted font-medium">
          {{ tExt.showing }}
          <strong class="text-primary">{{
            (currentPage - 1) * pageSize + 1
          }}</strong>
          {{ tExt.to }}
          <strong class="text-primary">{{
            Math.min(currentPage * pageSize, filteredSuppliers.length)
          }}</strong>
          {{ tExt.of }}
          <strong class="text-primary">{{ filteredSuppliers.length }}</strong>
          {{ tExt.suppliers }}
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ tExt.jumpTo }}</span>
            <input
              type="number"
              min="1"
              :max="totalPages"
              v-model.number="jumpPageInput"
              @keyup.enter="handleJumpPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ totalPages }} {{ tExt.page }}</span
            >
            <button
              @click="handleJumpPage"
              class="bg-accent/10 dark:bg-accent/20 hover:bg-blue-100 dark:hover:bg-blue-800 text-accent dark:text-accent dark:text-accent px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ tExt.jumpBtn }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="currentPage--"
              :disabled="currentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ tExt.prevPage }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary"
              >{{ currentPage }} / {{ totalPages }}</span
            >
            <button
              @click="currentPage++"
              :disabled="currentPage === totalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ tExt.nextPage }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 通用右侧 Drawer -->
    <SideDrawer
      :overlay="false"
      :visible="detailDrawerVisible"
      :title="drawerTitle"
      :icon="drawerMode === 'read' ? 'Empresa' : drawerMode === 'edit' ? '✏️' : '💰'"
      @close="closeDrawer"
    >
      <!-- 只读态：头部操作 -->
      <template #header-actions>
      </template>

      <!-- 内容区 -->
      <div class="p-6 pb-24 relative">
        <!-- 只读态 -->
        <div v-if="drawerMode === 'read'" class="space-y-5">
          <div
            v-if="currentSupplier?.id"
            class="bg-rose-500/10 dark:bg-rose-950/20 p-4 rounded-xl border border-rose-100 space-y-1"
          >
            <div class="text-xs text-rose-500 dark:text-rose-400 dark:text-rose-400 font-semibold">
              {{ tExt.colDebt }}
            </div>
            <div class="font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 text-2xl font-mono">
              $ {{ (currentSupplier?.debt_usd || 0).toFixed(2) }}
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4 text-sm">
            <div class="col-span-2">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colName }}
              </p>
              <p class="font-bold text-primary text-base">
                {{ currentSupplier?.name }}
              </p>
            </div>
            <div>
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colContact }}
              </p>
              <p class="text-primary">
                {{ currentSupplier?.contact_person || "-" }}
              </p>
            </div>
            <div>
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colPhone }}
              </p>
              <p class="font-mono text-primary">
                {{ currentSupplier?.phone || "-" }}
              </p>
            </div>
            <div class="col-span-2">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colAddress }}
              </p>
              <p class="text-primary">{{ currentSupplier?.address || "-" }}</p>
            </div>
          </div>
        </div>

        <!-- 新增/编辑态 -->
        <div v-else-if="drawerMode === 'edit'" class="space-y-4">
          <BaseInput
            v-model="formData.name"
            :label="tExt.colName + ' *'"
            :placeholder="tExt.phName"
          />
          <div class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model="formData.contact_person"
              :label="tExt.colContact"
              :placeholder="tExt.phContact"
            />
            <BaseInput
              v-model="formData.phone"
              :label="tExt.colPhone"
              :placeholder="tExt.phPhone"
            />
          </div>
          <BaseInput
            v-model="formData.address"
            :label="tExt.colAddress"
            :placeholder="tExt.optional"
          />
        </div>

        <!-- 付款态 -->
        <div v-else-if="drawerMode === 'pay'" class="space-y-4">
          <div
            class="bg-rose-500/10 dark:bg-rose-950/20 p-3 rounded-xl border border-rose-100"
          >
            <div class="text-xs text-rose-500 dark:text-rose-400 dark:text-rose-400 font-bold">
              {{ tExt.colDebt }}:
            </div>
            <div class="text-lg font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 font-mono">
              $ {{ (currentSupplier?.debt_usd || 0).toFixed(2) }}
            </div>
          </div>
          <BaseInput
            v-model.number="payForm.amount_paid"
            type="number"
            step="0.01"
            :label="tExt.amountPaid + ' *'"
          />

          <div class="grid grid-cols-2 gap-3">
            <BaseSelect
              v-model="payForm.payment_method"
              :label="tExt.payMethod"
              :options="[
                { label: tExt.pmCashUsd, value: 'Cash_USD' },
                { label: tExt.pmCashBs, value: 'Cash_BS' },
                { label: tExt.pmTransfer, value: 'Bank_Transfer' },
                { label: 'Zelle', value: 'Zelle' },
              ]"
            />
            <BaseInput
              v-model="payForm.reference_no"
              :label="tExt.referenceNo"
              :placeholder="tExt.optional"
            />
          </div>
        </div>
      </div>

      <!-- 底部操作区 -->
      <template #footer>
        <!-- Read 模式：展示「付款登记」快捷按钮 -->
        <div
          v-if="drawerMode === 'read' && currentSupplier?.id && hasPermission('procurement:manage') && (currentSupplier?.debt_usd || 0) > 0"
          class="px-6 py-4 border-t border-line flex items-center justify-end gap-3 bg-surface shrink-0"
        >
          <button
            @click="switchToPay"
            class="flex items-center gap-2 px-5 py-2.5 bg-emerald-500/10 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/20 rounded-xl font-bold text-xs transition-colors cursor-pointer"
          >
            {{ tExt.payBtn }}
          </button>
        </div>
        <!-- Edit/Pay 模式：取消/保存 -->
        <div
          v-if="drawerMode !== 'read'"
          class="px-6 py-4 border-t border-line flex items-center justify-end gap-3 bg-surface shrink-0"
        >
          <button
            @click="switchToRead"
            class="px-5 py-2.5 bg-surface-muted hover:bg-slate-200 hover:bg-surface-raised text-secondary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ t.common.cancel }}
          </button>
          <button
            v-if="drawerMode === 'edit'"
            @input="isDirty = true"
            @click="saveSupplier"
            :disabled="isSubmitting"
            class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer disabled:opacity-50"
          >
            {{ isSubmitting ? tExt.saving : t.common.save }}
          </button>
          <button
            v-if="drawerMode === 'pay'"
            @click="submitPay"
            :disabled="isSubmittingPay"
            class="px-6 py-2.5 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer disabled:opacity-50"
          >
            {{ isSubmittingPay ? tExt.processing : tExt.confirmPay }}
          </button>
        </div>
      </template>

      
    </SideDrawer>

    <!-- 未付单据明细 Modal -->
    <SupplierUnpaidDocsModal
      :visible="unpaidDocsVisible"
      :supplier="unpaidDocsSupplier"
      :data="unpaidDocsData"
      :loading="unpaidDocsLoading"
      @close="unpaidDocsVisible = false"
    />

    <!-- 付款成功核销反馈 Modal -->
    <PaymentSuccessModal
      :visible="paySuccessVisible"
      :data="paySuccessData"
      :supplier="paySuccessSupplier"
      @close="paySuccessVisible = false"
    />

    <!-- 批量删除确认弹窗 -->
    <ConfirmDialog
      :visible="batchDeleteModalVisible"
      overlay-class="bg-slate-900/60"
      :title="tExt.batchDeleteTitle"
      :message="tExt.batchDeleteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="batchDeleteModalVisible = false"
      @confirm="confirmBatchDelete"
    />

    <!-- 单个删除确认弹窗 -->
    <ConfirmDialog
      :visible="isSingleDeleteVisible"
      overlay-class="bg-slate-900/60"
      :title="tExt.deleteTitle"
      :message="tExt.deleteMsg.replace('{name}', deleteTarget?.name || '')"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="isSingleDeleteVisible = false"
      @confirm="executeSingleDelete"
    />

    <ConfirmDialog
      :visible="unsavedModalVisible"
      title="Cambios sin guardar"
      message="¿Está seguro de que desea salir? Los cambios que ha realizado se perderán."
      icon="⚠"
      :cancel-text="t.common.cancel"
      confirm-text="Salir sin guardar"
      :is-danger="true"
      @cancel="
        unsavedModalVisible = false;
        pendingAction = null;
      "
      @confirm="executePendingAction"
    />
  </div>
</template>

<script setup>
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";

import { usePermissions } from "../composables/usePermissions";
import { ref, computed, onMounted, watch, onUnmounted } from "vue";
import {
  Search,
  AlertTriangle,
  XCircle,
  Trash2,
  Plus,
  CheckCircle2,
  Wallet,
  Building2,
  Download,
  ClipboardList,
} from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useInventory } from "../composables/useInventory";
import { useI18n } from "../composables/useI18n";
import { localeDate } from "../utils/date";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";
import SupplierUnpaidDocsModal from "./SupplierUnpaidDocsModal.vue";
import PaymentSuccessModal from "./PaymentSuccessModal.vue";

const { hasPermission } = usePermissions();
const { t } = useI18n();
const { showToast } = useNotifications();
const { bcvRate } = useInventory();

const tExt = computed(() => {
  return {
    searchPlaceholder: "Buscar proveedor / teléfono...",
    addBtn: "Nuevo Proveedor",
    selected: "Seleccionados",
    items: "ítems",
    batchDelete: "Eliminar Lote",
    deselect: "Deseleccionar",
    colName: "Proveedor",
    colContact: "Contacto",
    colPhone: "Teléfono",
    colDebt: "Deuda Pendiente",
    colAddress: "Dirección",
    emptyData: "No se encontraron proveedores",
    payBtn: "Pagar",
    showing: "Mostrando",
    to: "a",
    of: "de",
    suppliers: "proveedores",
    jumpTo: "Ir a",
    page: "Página",
    jumpBtn: "Ir",
    prevPage: "Anterior",
    nextPage: "Siguiente",
    addTitle: "Nuevo Proveedor",
    editTitle: "Editar Proveedor",
    payTitle: "Pago a Proveedor",
    amountPaid: "Monto a Pagar",
    payMethod: "Método de Pago",
    referenceNo: "Referencia",
    optional: "Opcional",
    saving: "Guardando...",
    processing: "Procesando...",
    confirmPay: "Confirmar Pago",
    pmCashUsd: "Efectivo USD",
    pmCashBs: "Efectivo Bs.",
    pmTransfer: "Transferencia",
    phName: "Ej: Distribuidora CA",
    phContact: "Ej: Juan",
    phPhone: "Ej: +58 412...",
    batchDeleteTitle: "Confirmar Eliminación en Lote",
    batchDeleteMsg:
      "¿Eliminar los proveedores seleccionados? No se puede deshacer.",
    fetchReportFailed: "Error al obtener reporte",
    csvAgingHeader:
      "Proveedor,Deuda_Total_USD,No_Vencido_USD,Vencido_1_30_USD,Vencido_30+_USD,Total_Vencido_USD,Nro_Orden,Vencimiento,Días_Vencido,No_Pagado_USD",
    csvAgingFilename: "Analisis_Vencimientos_Proveedor",
    exportSuccess: "Exportación exitosa",
    exportFailed: "Exportación fallida",
    downloadFailed: "Error de descarga",
    statementFilename: "Estado_Cuenta",
    statementFailed: "Error al generar estado de cuenta, reintente",
    deleteTitle: "Confirmar Eliminación",
    deleteMsg: "¿Eliminar al proveedor {name}? No se puede deshacer.",
    toastNoName: "Ingrese el nombre del proveedor",
    toastSaved: "Guardado con éxito",
    toastSaveFailed: "Error al guardar",
    toastNetworkError: "Error de conexión",
    toastDeleted: "Eliminado",
    toastPaySuccess: "Pago exitoso",
    toastPayFailed: "Pago fallido",
    toastInvalidAmount: "El monto debe ser mayor a 0",
  };
});

const suppliersList = ref([]);
const props = defineProps({
  search: { type: String, default: "" },
});
const emit = defineEmits(["update:search"]);
const searchQuery = computed({
  get: () => props.search,
  set: (val) => emit("update:search", val),
});
const selectedIds = ref([]);
const batchDeleteModalVisible = ref(false);
const pageSize = 10;
const currentPage = ref(1);
const jumpPageInput = ref(1);

const detailDrawerVisible = ref(false);

// === 未付单据 Modal ===
const unpaidDocsVisible = ref(false);
const unpaidDocsLoading = ref(false);
const unpaidDocsSupplier = ref(null);
const unpaidDocsData = ref(null);

// === 付款成功反馈 Modal ===
const paySuccessVisible = ref(false);
const paySuccessData = ref(null);
const paySuccessSupplier = ref(null);

const openUnpaidDocs = async (supplier) => {
  unpaidDocsSupplier.value = supplier;
  unpaidDocsData.value = null;
  unpaidDocsVisible.value = true;
  unpaidDocsLoading.value = true;
  try {
    const res = await apiFetch("/api/suppliers/aging-report");
    if (res && res.ok) {
      const arr = await res.json();
      if (Array.isArray(arr)) {
        const found = arr.find((x) => x.supplier_id === supplier.id);
        unpaidDocsData.value = found || null;
      }
    }
  } catch (e) {
    unpaidDocsData.value = null;
  } finally {
    unpaidDocsLoading.value = false;
  }
};
const drawerMode = ref("read");
const currentSupplier = ref(null);
const isSubmitting = ref(false);
const isSubmittingPay = ref(false);

const formData = ref({ name: "", contact_person: "", phone: "", address: "" });
const payForm = ref({
  amount_paid: 0,
  payment_method: "Cash_USD",
  reference_no: "",
});

const isSingleDeleteVisible = ref(false);
const deleteTarget = ref(null);

const drawerTitle = computed(() => {
  if (drawerMode.value === "read")
    return currentSupplier.value?.id
      ? tExt.value.editTitle
      : tExt.value.addTitle;
  if (drawerMode.value === "edit")
    return currentSupplier.value?.id
      ? tExt.value.editTitle
      : tExt.value.addTitle;
  return tExt.value.payTitle;
});

const exportAgingReport = async () => {
  try {
    const res = await apiFetch("/api/suppliers/aging-report");
    if (!res.ok) throw new Error(tExt.value.fetchReportFailed);
    const data = await res.json();

    // 生成带 BOM 的 CSV，防止 Excel 乱码
    let csvContent = tExt.value.csvAgingHeader + "\n";

    data.forEach((sup) => {
      if (sup.details.length === 0) {
        csvContent += `"${sup.supplier_name}",${sup.total_debt},${sup.current_due},${sup.overdue_1_30},${sup.overdue_31_plus},${sup.total_overdue},,,,\n`;
      } else {
        sup.details.forEach((d) => {
          csvContent += `"${sup.supplier_name}",${sup.total_debt},${sup.current_due},${sup.overdue_1_30},${sup.overdue_31_plus},${sup.total_overdue},"${d.po_no}","${d.due_date}",${d.overdue_days},${d.unpaid}\n`;
        });
      }
    });

    const blob = new Blob(["\uFEFF" + csvContent], {
      type: "text/csv;charset=utf-8;",
    });
    const link = document.createElement("a");
    const url = URL.createObjectURL(blob);
    link.setAttribute("href", url);
    link.setAttribute(
      "download",
      `${tExt.value.csvAgingFilename}_${localeDate(new Date())}.csv`,
    );
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast(tExt.value.exportSuccess);
  } catch (e) {
    showToast(tExt.value.exportFailed + ": " + e.message);
  }
};

const fetchSuppliers = async () => {
  try {
    const res = await apiFetch("/api/suppliers");
    if (res.ok) suppliersList.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};

const saveSupplier = async () => {
  if (!formData.value.name?.trim()) {
    showToast("El nombre del proveedor es obligatorio", "error");
    return;
  }
  if (isSubmitting.value) return;
  isSubmitting.value = true;
  try {
    const isEdit = !!currentSupplier.value?.id;
    const url = isEdit ? `/api/suppliers/${currentSupplier.value.id}` : "/api/suppliers";
    const method = isEdit ? "PUT" : "POST";

    const res = await apiFetch(url, {
      method,
      body: JSON.stringify(formData.value),
    });

    if (res.ok) {
      showToast(isEdit ? "Proveedor actualizado" : "Proveedor creado", "success");
      await fetchSuppliers();
      if (isEdit) {
        // 编辑成功：刷新当前详情并切回只读
        try {
          const updated = await res.json();
          if (updated && updated.id) currentSupplier.value = updated;
        } catch (_) {}
        switchToRead();
      } else {
        closeDrawer();
      }
    } else {
      let errMsg = "Error al guardar";
      try {
        const err = await res.json();
        if (typeof err.detail === "string") errMsg = err.detail;
      } catch (_) {}
      showToast(errMsg, "error");
    }
  } catch (e) {
    showToast("Error de conexión", "error");
  } finally {
    isSubmitting.value = false;
  }
};

const filteredSuppliers = computed(() => {
  if (!String(searchQuery.value || '').trim()) return suppliersList.value;
  const q = String(searchQuery.value || '').toLowerCase().trim();
  return suppliersList.value.filter(
    (s) => s.name.toLowerCase().includes(q) || (s.phone && s.phone.includes(q)),
  );
});

const totalPages = computed(
  () => Math.ceil(filteredSuppliers.value.length / pageSize) || 1,
);
const paginatedSuppliers = computed(() =>
  filteredSuppliers.value.slice(
    (currentPage.value - 1) * pageSize,
    currentPage.value * pageSize,
  ),
);

watch(searchQuery, () => {
  currentPage.value = 1;
  jumpPageInput.value = 1;
  selectedIds.value = [];
});
watch(currentPage, (val) => {
  jumpPageInput.value = val;
});

const handleJumpPage = () => {
  let target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > totalPages.value) target = totalPages.value;
  currentPage.value = target;
};

const isAllSelected = computed(
  () =>
    paginatedSuppliers.value.length > 0 &&
    paginatedSuppliers.value.every((item) =>
      selectedIds.value.includes(item.id),
    ),
);
const toggleSelectAll = (e) => {
  if (e.target.checked)
    selectedIds.value = Array.from(
      new Set([
        ...selectedIds.value,
        ...paginatedSuppliers.value.map((i) => i.id),
      ]),
    );
  else
    selectedIds.value = selectedIds.value.filter(
      (id) => !paginatedSuppliers.value.map((i) => i.id).includes(id),
    );
};

const toggleSelect = (id) => {
  if (selectedIds.value.includes(id))
    selectedIds.value = selectedIds.value.filter((i) => i !== id);
  else selectedIds.value.push(id);
};

const promptDelete = (sup) => {
  deleteTarget.value = sup;
  isSingleDeleteVisible.value = true;
};

const executeSingleDelete = async () => {
  if (!deleteTarget.value) return;
  try {
    const res = await apiFetch(`/api/suppliers/${deleteTarget.value.id}`, {
      method: "DELETE",
    });
    if (res.ok) {
      showToast("" + tExt.value.toastDeleted);
      fetchSuppliers();
      if (currentSupplier.value?.id === deleteTarget.value.id) closeDrawer();
    } else if (res.status !== 403) {
      const err = await res.json();
      showToast(`${t.common.error}: ${err.detail}`);
    }
  } catch (e) {
    showToast("" + tExt.value.toastNetworkError);
  } finally {
    isSingleDeleteVisible.value = false;
    deleteTarget.value = null;
  }
};

// ================= Drawer 逻辑 =================

const openDrawerEditMode = (sup) => {
  currentSupplier.value = { ...sup };
  formData.value = { ...sup };
  drawerMode.value = "edit";
  detailDrawerVisible.value = true;
};

const openDrawerPayMode = (sup) => {
  currentSupplier.value = { ...sup };
  payForm.value = {
    amount_paid: sup.debt_usd,
    payment_method: "Cash_USD",
    reference_no: "",
  };
  drawerMode.value = "pay";
  detailDrawerVisible.value = true;
};

const switchToEdit = () => {
  formData.value = { ...currentSupplier.value };
  drawerMode.value = "edit";
};

const downloadStatement = async (supplier) => {
  if (!supplier) return;
  try {
    const res = await apiFetch(
      `/api/suppliers/${supplier.id}/statement?lang=es`,
    );
    if (!res.ok) throw new Error(tExt.value.downloadFailed);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${tExt.value.statementFilename}_${supplier.name}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    console.error(e);
    alert(tExt.value.statementFailed);
  }
};

const switchToPay = () => {
  payForm.value = {
    amount_paid: currentSupplier.value?.debt_usd || 0,
    payment_method: "Cash_USD",
    reference_no: "",
  };
  drawerMode.value = "pay";
};
const switchToRead = () => {
  drawerMode.value = "read";
};

const confirmBatchDelete = async () => {
  let errs = [];
  for (const id of selectedIds.value) {
    const res = await apiFetch(`/api/suppliers/${id}`, { method: "DELETE" });
    if (!res.ok && res.status !== 403) {
      const err = await res.json();
      errs.push(err.detail);
    }
  }
  batchDeleteModalVisible.value = false;
  selectedIds.value = [];
  fetchSuppliers();
  if (errs.length > 0) showToast(`${errs[0]}`);
  else showToast("" + tExt.value.toastDeleted);
};

const submitPay = async () => {
  if (payForm.value.amount_paid <= 0)
    return showToast(tExt.value.toastInvalidAmount);
  isSubmittingPay.value = true;
  try {
    const res = await apiFetch(
      `/api/suppliers/${currentSupplier.value.id}/pay`,
      {
        method: "POST",
        body: JSON.stringify({
          amount_paid: payForm.value.amount_paid,
          currency: payForm.value.payment_method === "Cash_BS" ? "BS" : "USD",
          exchange_rate: bcvRate.value,
          payment_method: payForm.value.payment_method,
          reference_no: payForm.value.reference_no,
        }),
      },
    );
    if (res.ok) {
      const data = await res.json();
      // 详细核销反馈 Modal（大额付款需重点确认）
      paySuccessData.value = data;
      paySuccessSupplier.value = currentSupplier.value;
      paySuccessVisible.value = true;
      if (currentSupplier.value)
        currentSupplier.value.debt_usd = data.remaining_debt || 0;
      drawerMode.value = "read";
      fetchSuppliers();
    } else if (res.status !== 403) {
      const err = await res.json();
      showToast(`${tExt.value.toastPayFailed}: ${err.detail}`);
    }
  } catch (e) {
    showToast(tExt.value.toastNetworkError);
  } finally {
    isSubmittingPay.value = false;
  }
};

onMounted(() => {
  fetchSuppliers();
});

const isDirty = ref(false);
const pendingAction = ref(null);
const unsavedModalVisible = ref(false);

const openDetailDrawer = (sup, force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => openDetailDrawer(sup, true);
    unsavedModalVisible.value = true;
    return;
  }
  isDirty.value = false;
  if (sup) {
    currentSupplier.value = { ...sup };
    drawerMode.value = "read";
  } else {
    currentSupplier.value = {};
    formData.value = { name: "", contact_person: "", phone: "", address: "" };
    drawerMode.value = "edit";
  }
  detailDrawerVisible.value = true;
};

const cancelEditOrCreate = () => {
  if (!currentSupplier.value?.id) {
    closeDrawer();
  } else {
    drawerMode.value = "read";
    isDirty.value = false;
  }
};

const closeDrawer = (force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => closeDrawer(true);
    unsavedModalVisible.value = true;
    return;
  }
  detailDrawerVisible.value = false;
  drawerMode.value = "read";
  isDirty.value = false;
};

const executePendingAction = () => {
  unsavedModalVisible.value = false;
  if (pendingAction.value) {
    pendingAction.value();
    pendingAction.value = null;
  }
};

const handleDocumentClick = (e) => {
  if (!detailDrawerVisible.value) return;
  if (e.target.closest("#side-drawer-panel")) return;
  if (
    e.target.closest("tr") ||
    e.target.closest("button") ||
    e.target.closest("input") ||
    e.target.closest("select")
  )
    return;
  closeDrawer();
};

const handleKeydown = (e) => {
  if (e.key === "Escape" && detailDrawerVisible.value) closeDrawer();
};

onMounted(() => {
  document.addEventListener("mousedown", handleDocumentClick);
  window.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
  document.removeEventListener("mousedown", handleDocumentClick);
  window.removeEventListener("keydown", handleKeydown);
});
</script>
