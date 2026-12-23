<!-- src/components/SuppliersView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 顶部操作栏（与 Inventarios 对齐：独立卡片，单行筛选 + 竖线分隔主操作） -->
    <div
      class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap xl:flex-nowrap items-center justify-between gap-2"
    >
      <div class="flex flex-nowrap items-center gap-2 shrink-0">
        <div class="w-[184px] shrink-0">
          <BaseSearchInput
            v-model="searchQuery"
            :placeholder="tExt.searchPlaceholder"
            data-testid="search-procurement"
          />
        </div>
        <button
          v-if="canViewSupplierDebt"
          type="button"
          class="h-9 shrink-0 rounded-lg border px-2.5 text-xs font-semibold transition-colors whitespace-nowrap"
          :class="onlyWithDebt
            ? 'border-danger/30 bg-danger/10 text-danger'
            : 'border-line bg-surface-raised text-secondary'"
          :aria-pressed="onlyWithDebt"
          data-testid="filter-suppliers-with-debt"
          @click="onlyWithDebt = !onlyWithDebt"
        >
          {{ $tv("Solo con deuda") }}
          <span v-if="withDebtCount" class="ml-1 font-mono">· {{ withDebtCount }}</span>
        </button>
      </div>

      <div class="flex flex-nowrap items-center justify-end gap-1.5 shrink-0 max-w-full">
        <BaseDateRange
          v-model:start-date="agingAsOf"
          mode="single"
          size="sm"
          :clearable="false"
          test-id="supplier-aging-as-of"
          @change="onAgingAsOfChange"
        />
        <!-- 导出账龄分析表按钮 -->
        <AppButton
          v-if="canViewSupplierDebt"
          variant="secondary"
          size="md"
          :icon="Download"
          @click="exportAgingReport"
        >{{ $tv("Exportar Antigüedad") }}</AppButton>

        <AppButton
          v-if="hasPermission('procurement:suppliers')"
          variant="secondary"
          size="md"
          :icon="Upload"
          write-action
          @click="bulkImportVisible = true"
        >{{ tExt.importSuppliers }}</AppButton>

        <div v-if="hasPermission('procurement:suppliers')" class="w-px h-6 bg-line mx-0.5 shrink-0"></div>

        <AppButton
          v-if="hasPermission('procurement:suppliers')"
          variant="primary"
          size="md"
          :icon="Plus"
          write-action
          @click="openDetailModal(null)"
        >{{ tExt.addBtn }}</AppButton>
      </div>
    </div>

    <!-- 列表卡片 -->
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col">
      <div
        v-if="selectedIds.length"
        class="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-surface-raised/60 px-4 py-2"
        data-testid="suppliers-selection-bar"
      >
        <span class="text-xs font-semibold text-secondary">
          {{ tExt.selected }}: <span class="font-mono font-black text-primary">{{ selectedIds.length }}</span>
        </span>
        <div class="flex items-center gap-2">
          <AppButton variant="ghost" size="sm" :icon="X" @click="selectedIds = []">
            {{ tExt.deselect }}
          </AppButton>
          <AppButton
            v-if="hasPermission('procurement:suppliers')"
            variant="danger-soft"
            size="sm"
            write-action
            :icon="Trash2"
            @click="batchDeleteModalVisible = true"
          >
            {{ tExt.batchDelete }} ({{ selectedIds.length }})
          </AppButton>
        </div>
      </div>
      <!-- 列表表格（统一走 BaseTable） -->
      <BaseTable
        embedded
        v-model:selectedIds="selectedIds"
        :columns="supplierColumns"
        :data="paginatedSuppliers"
        min-width="min-w-[900px]"
        :max-height="selectedIds.length ? 'calc(100vh - 390px)' : 'calc(100vh - 342px)'"
        selectable
        sticky-first-column
        row-key="id"
        :empty-text="tExt.emptyData"
        :empty-description="$tv('Registra el primer proveedor o impórtalos desde Excel')"
        :empty-icon="Building2"
        :is-row-active="isSupplierActive"
        @row-click="openDetailModal"
      >
        <template v-if="hasPermission('procurement:suppliers')" #empty-action>
          <AppButton size="sm" :icon="Plus" @click="openDetailModal(null)">{{ tExt.addBtn }}</AppButton>
        </template>
        <template #cell-contact_person="{ row }">
          <span class="text-secondary">{{ row.contact_person || "-" }}</span>
        </template>

        <template #cell-phone="{ row }">
          <span class="font-mono text-secondary">{{ row.phone || "-" }}</span>
        </template>

        <template #cell-debt="{ row }">
          <span :class="['font-bold', (row.debt_usd || 0) > 0 ? 'text-danger' : 'text-muted']">
            {{ formatMoney(row.debt_usd) }}
          </span>
        </template>

        <template #cell-actions="{ row }">
          <div class="flex items-center justify-center gap-2">
            <ActionButton
              v-if="canViewSupplierDebt"
              icon="FileText"
              color="blue"
              :tooltip="$tv('Estado de cuenta')"
              @click.stop="downloadStatement(row)"
            />
            <ActionButton
              v-if="canViewSupplierDebt && (row.debt_usd || 0) > 0"
              icon="ClipboardList"
              color="gray"
              tooltip="Docs"
              @click.stop="openUnpaidDocs(row)"
            />
            <ActionButton
              v-if="hasPermission('procurement:create')"
              icon="ShoppingCart"
              color="blue"
              data-testid="btn-new-po-from-supplier"
              :tooltip="$tv('Crear orden de compra')"
              @click.stop="emit('create-po', row)"
            />
            <ActionButton
              v-if="(row.debt_usd || 0) > 0 && hasPermission('procurement:pay')"
              icon="Banknote"
              color="emerald"
              :tooltip="tExt.payBtn"
              @click.stop="openPayModal(row)"
            />
            <ActionButton
              v-if="hasPermission('procurement:suppliers')"
              icon="Pencil"
              color="blue"
              :tooltip="t.common.edit"
              @click.stop="openEditModal(row)"
            />
            <ActionButton
              v-if="hasPermission('procurement:suppliers')"
              icon="Trash2"
              color="rose"
              :tooltip="t.common.delete"
              @click.stop="promptDelete(row)"
            />
          </div>
        </template>
      </BaseTable>

      <!-- 分页 -->
      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="filteredSuppliers.length"
          :infoText="`${tExt.showing} ${(currentPage - 1) * pageSize + 1} ${tExt.to} ${Math.min(currentPage * pageSize, filteredSuppliers.length)} ${tExt.of} ${filteredSuppliers.length} ${tExt.suppliers}`"
          @change-page="currentPage = $event"
        />
      </div>
    </div>

    <!-- 供应商详情 / 编辑 / 付款弹窗 -->
    <BaseModal
      :visible="detailModalVisible"
      :title="modalTitle"
      size="2xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @close="closeModal"
    >
      <template v-if="modalMode === 'read' && canViewSupplierDebt && currentSupplier?.id" #header-actions>
        <span
          class="max-w-[220px] truncate rounded-md border px-2 py-1 font-mono text-[10px] font-bold"
          :class="(currentSupplier?.debt_usd || 0) > 0 ? 'border-danger/30 bg-danger/10 text-danger' : 'border-line bg-surface-muted text-secondary'"
        >
          {{ tExt.colDebt }}: {{ formatMoney(currentSupplier?.debt_usd) }}
        </span>
      </template>
      <!-- 内容区 -->
      <div class="w-full">
        <Transition name="fade-slide" mode="out-in">
          <div :key="modalMode + '-' + (currentSupplier?.id || 'new')" class="w-full">
            <!-- 只读态 -->
            <div v-if="modalMode === 'read'" class="space-y-5">
          <div
            v-if="canViewSupplierDebt && currentSupplier?.id"
            class="bg-danger/10 p-4 rounded-xl border border-danger space-y-1"
          >
            <div class="text-xs text-danger font-semibold">
              {{ tExt.colDebt }}
            </div>
            <div class="font-black text-danger text-2xl font-mono">
              {{ formatMoney(currentSupplier?.debt_usd) }}
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4 text-sm">
            <div class="col-span-2">
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colName }}
              </p>
              <p class="font-bold text-primary text-base">
                {{ currentSupplier?.name }}
              </p>
            </div>
            <div>
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colRif }}
              </p>
              <p class="font-mono text-primary">
                {{ currentSupplier?.rif_or_cedula || "-" }}
              </p>
            </div>
            <div>
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colContact }}
              </p>
              <p class="text-primary">
                {{ currentSupplier?.contact_person || "-" }}
              </p>
            </div>
            <div>
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colPhone }}
              </p>
              <p class="font-mono text-primary">
                {{ currentSupplier?.phone || "-" }}
              </p>
            </div>
            <div class="col-span-2">
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ tExt.colAddress }}
              </p>
              <p class="text-primary">{{ currentSupplier?.address || "-" }}</p>
            </div>
            <div>
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ $tv("Días de crédito") }}
              </p>
              <p class="font-mono text-primary">{{ currentSupplier?.payment_terms ?? 30 }}</p>
            </div>
            <div>
              <p
                class="block text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ $tv("Límite de crédito (USD)") }}
              </p>
              <p class="font-mono tabular-nums text-primary">{{ formatMoney(currentSupplier?.credit_limit ?? 5000) }}</p>
            </div>
          </div>

          <div v-if="paymentHistory" class="space-y-3 pt-4 border-t border-line/70">
            <div class="flex items-center justify-between">
              <div class="text-[11px] font-semibold text-muted uppercase">
                {{ tExt.paymentSummary }}
              </div>
              <div class="text-sm font-bold text-primary">
                {{ tExt.paidTotal }}: {{ formatMoney(paymentHistory.summary.paid_total_usd) }}
              </div>
            </div>
            <div class="flex flex-wrap gap-2">
              <span
                v-for="row in paymentHistory.method_totals"
                :key="`${row.payment_method}-${row.currency}`"
                class="rounded-full bg-surface-2 px-2.5 py-1 text-[11px] font-bold text-secondary"
              >{{ row.payment_method }} · {{ formatMoney(row.amount_usd) }}</span>
            </div>
            <div
              v-for="payment in paymentHistory.payments.slice(0, 5)"
              :key="payment.id"
              class="rounded-xl border border-line/70 p-3 space-y-2"
              :class="{ 'opacity-70': payment.voided }"
            >
              <div class="flex items-center justify-between gap-3 text-xs">
                <div class="flex items-center gap-2 font-bold text-primary">
                  <span :class="{ 'line-through text-muted': payment.voided }">
                    {{ payment.payment_method }} · {{ formatMoney(payment.amount_usd) }}
                  </span>
                  <span
                    v-if="payment.voided"
                    class="rounded-sm bg-danger/15 px-1.5 py-0.5 text-[10px] font-bold text-danger"
                  >{{ tExt.voidedBadge }}</span>
                </div>
                <div class="flex items-center gap-2">
                  <a
                    v-if="payment.attachment_url"
                    :href="payment.attachment_url"
                    target="_blank"
                    class="text-accent underline"
                  >{{ tExt.proofView }}</a>
                  <AppButton
                    v-if="isAdmin && !payment.voided"
                    variant="danger-soft"
                    size="xs"
                    :data-testid="`void-supplier-payment-${payment.id}`"
                    @click="openVoidPaymentModal(payment)"
                  >{{ tExt.btnVoid }}</AppButton>
                </div>
              </div>
              <div class="text-[11px] text-muted">
                {{ payment.created_at?.slice(0, 16).replace("T", " ") }} ·
                {{ payment.allocation_mode }}
              </div>
              <div v-if="payment.voided && payment.void_reason" class="text-[11px] text-danger">
                {{ tExt.voidReasonLabel }}: {{ payment.void_reason }}
                <span v-if="payment.voided_by" class="text-muted"> · {{ payment.voided_by }}</span>
              </div>
              <div class="flex flex-wrap gap-1.5">
                <span
                  v-for="allocation in payment.allocations"
                  :key="allocation.po_no"
                  class="rounded-md bg-accent/10 px-2 py-0.5 text-[11px] font-mono text-accent"
                >{{ allocation.po_no }} · {{ formatMoney(allocation.amount_usd) }}</span>
              </div>
            </div>
            <div v-if="paymentHistory.payments.length === 0" class="text-xs text-muted">
              {{ tExt.noPayments }}
            </div>
          </div>
        </div>

        <!-- 新增/编辑态 -->
        <div v-else-if="modalMode === 'edit'">
          <SupplierFormFields v-model="formData" />
        </div>

        <!-- 付款态 -->
        <div v-else-if="modalMode === 'pay'" class="space-y-4">
          <div class="bg-danger/10 p-3 rounded-xl border border-danger">
            <div class="text-xs text-danger font-bold">{{ tExt.colDebt }}:</div>
            <div class="text-lg font-black text-danger font-mono">
              {{ formatMoney(currentSupplier?.debt_usd) }}
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <BaseInput
              v-model.number="payForm.amount_paid"
              type="number"
              step="0.01"
              :label="tExt.amountPaid + ' *'"
            />
            <BaseSelect
              v-model="payForm.payment_method"
              :label="tExt.payMethod"
              :options="paymentMethodOptions"
            />
          </div>

          <div v-if="payCurrency === 'CNY' || payCurrency === 'BS'" class="grid grid-cols-2 gap-3">
            <BaseInput
              v-model.number="payForm.exchange_rate"
              type="number"
              step="0.0001"
              :label="payCurrency === 'CNY' ? tExt.rateCny : tExt.rateBs"
            />
            <BaseInput
              v-model="payForm.exchange_rate_note"
              :label="tExt.rateNote"
              :placeholder="tExt.optional"
            />
          </div>

          <BaseInput
            v-model="payForm.reference_no"
            :label="tExt.referenceNo"
            :placeholder="tExt.optional"
          />

          <div class="space-y-2">
            <div class="text-[11px] font-semibold text-muted uppercase">
              {{ tExt.proofLabel }} *
            </div>
            <input
              ref="proofInput"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.webp"
              class="hidden"
              @change="uploadProof"
            />
            <div class="flex items-center gap-2">
              <AppButton
                variant="secondary"
                size="sm"
                :loading="proofUploading"
                @click="proofInput?.click()"
              >{{ payForm.attachment_url ? tExt.proofReplace : tExt.proofUpload }}</AppButton>
              <a
                v-if="payForm.attachment_url"
                :href="payForm.attachment_url"
                target="_blank"
                class="text-xs text-accent underline truncate"
              >{{ payForm.attachment_name }}</a>
            </div>
          </div>

          <div class="space-y-2">
            <div class="text-[11px] font-semibold text-muted uppercase">
              {{ tExt.allocationLabel }}
            </div>
            <div class="flex gap-2">
              <AppButton
                :variant="payForm.allocation_mode === 'AUTO' ? 'primary' : 'secondary'"
                size="sm"
                @click="setAllocationMode('AUTO')"
              >{{ tExt.allocAuto }}</AppButton>
              <AppButton
                :variant="payForm.allocation_mode === 'MANUAL' ? 'primary' : 'secondary'"
                size="sm"
                @click="setAllocationMode('MANUAL')"
              >{{ tExt.allocManual }}</AppButton>
            </div>

            <div v-if="payForm.allocation_mode === 'AUTO'" class="space-y-2">
              <div
                v-for="po in openOrders"
                :key="po.id"
                class="flex items-center justify-between rounded-lg border border-line/70 px-3 py-2 text-xs"
              >
                <div class="min-w-0">
                  <div class="font-bold text-primary">{{ po.po_no }}</div>
                  <div class="text-muted">
                    {{ tExt.dueDate }}: {{ po.due_date ? localeDate(po.due_date) : "-" }}
                  </div>
                </div>
                <div class="font-mono font-bold text-danger">
                  {{ formatMoney(po.unpaid_usd) }}
                </div>
              </div>
              <div v-if="openOrders.length === 0" class="text-xs text-muted">
                {{ tExt.noOpenOrders }}
              </div>
            </div>

            <div v-else class="space-y-2">
              <div
                v-for="po in openOrders"
                :key="po.id"
                class="grid grid-cols-[1fr_120px] items-center gap-3 rounded-lg border border-line/70 px-3 py-2"
              >
                <div class="min-w-0">
                  <div class="font-bold text-primary text-xs">{{ po.po_no }}</div>
                  <div class="text-muted text-[11px]">
                    {{ tExt.dueDate }}: {{ po.due_date ? localeDate(po.due_date) : "-" }} · {{ tExt.unpaid }}:
                    {{ formatMoney(po.unpaid_usd) }}
                  </div>
                </div>
                <BaseInput
                  v-model.number="manualAllocations[po.id]"
                  type="number"
                  step="0.01"
                  placeholder="0.00"
                />
              </div>
              <div class="text-xs text-muted">
                {{ tExt.manualHint }} {{ formatMoney(manualAllocatedTotal) }}
              </div>
            </div>
          </div>
        </div>
          </div>
        </Transition>
      </div>

      <!-- 底部操作区 -->
      <template #footer>
        <div class="flex w-full flex-wrap items-center justify-end gap-3">
          <template v-if="modalMode === 'read'">
            <AppButton variant="secondary" size="md" @click="closeModal()">{{ $tv("Cerrar") }}</AppButton>
            <AppButton
              v-if="currentSupplier?.id && hasPermission('procurement:suppliers')"
              variant="secondary"
              size="md"
              @click="switchToEdit"
            >{{ t.common.edit }}</AppButton>
            <AppButton
              v-if="canViewSupplierDebt && currentSupplier?.id && hasPermission('procurement:pay') && (currentSupplier?.debt_usd || 0) > 0"
              variant="ghost"
              size="md"
              class="text-success bg-success/10 ring-1 ring-success/25 hover:bg-success/15"
              write-action
              @click="switchToPay"
            >{{ tExt.payBtn }}</AppButton>
          </template>
          <template v-else>
            <AppButton variant="secondary" size="md" @click="cancelEditOrPay">{{ t.common.cancel }}</AppButton>
            <AppButton
              v-if="modalMode === 'edit'"
              variant="primary"
              size="md"
              write-action
              data-kb-submit
              :loading="isSubmitting"
              @click="saveSupplier"
            >{{ isSubmitting ? tExt.saving : t.common.save }}</AppButton>
            <AppButton
              v-if="modalMode === 'pay'"
              variant="success"
              size="md"
              write-action
              data-kb-submit
              :loading="isSubmittingPay"
              @click="submitPay"
            >{{ isSubmittingPay ? tExt.processing : tExt.confirmPay }}</AppButton>
          </template>
        </div>
      </template>
    </BaseModal>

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
      write-action
      :visible="batchDeleteModalVisible"
      :title="tExt.batchDeleteTitle"
      :message="tExt.batchDeleteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="batchDeleteModalVisible = false"
      @confirm="confirmBatchDelete"
    />

    <!-- 单个删除确认弹窗 -->
    <ConfirmDialog
      write-action
      :visible="isSingleDeleteVisible"
      :title="tExt.deleteTitle"
      :message="tExt.deleteMsg.replace('{name}', deleteTarget?.name || '')"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="isSingleDeleteVisible = false"
      @confirm="executeSingleDelete"
    />

    <ConfirmDialog
      :visible="unsavedModalVisible"
      :title="$tv('Cambios sin guardar')"
      :message="$tv('¿Está seguro de que desea salir? Los cambios que ha realizado se perderán.')"
      icon="⚠"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Salir sin guardar')"
      :is-danger="true"
      @cancel="
        unsavedModalVisible = false;
        pendingAction = null;
      "
      @confirm="executePendingAction"
    />

    <BaseModal
      :visible="voidPaymentVisible"
      :title="tExt.voidTitle"
      size="standard"
      body-class="p-3 sm:p-4"
      @update:visible="voidPaymentVisible = $event"
      @close="closeVoidPaymentModal"
    >
      <div class="space-y-4">
        <p class="text-xs leading-relaxed text-secondary">
          {{ tExt.voidDesc }}
        </p>
        <div v-if="voidPaymentTarget" class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs">
          <p class="font-semibold text-primary">
            {{ currentSupplier?.name }} · {{ voidPaymentTarget.payment_method }}
          </p>
          <p class="mt-1 font-mono tabular-nums text-secondary">
            {{ formatMoney(voidPaymentTarget.amount_usd) }}
          </p>
        </div>
        <div>
          <BaseInput
            v-model="voidPaymentReason"
            :label="tExt.voidReasonLabel + ' *'"
            :placeholder="tExt.voidReasonPlaceholder"
            maxlength="255"
            data-testid="supplier-payment-void-reason"
          />
        </div>
      </div>
      <template #footer>
        <div class="flex w-full justify-end gap-3">
          <AppButton variant="secondary" size="md" :disabled="isVoidingPayment" @click="closeVoidPaymentModal">
            {{ t.common.cancel }}
          </AppButton>
          <AppButton
            variant="danger"
            size="md"
            data-kb-submit
            data-testid="supplier-payment-void-confirm"
            :disabled="voidPaymentReason.trim().length < 3 || isVoidingPayment"
            :loading="isVoidingPayment"
            @click="executeVoidPayment"
          >
            {{ isVoidingPayment ? tExt.voiding : tExt.btnVoid }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <BulkImportModal
      :visible="bulkImportVisible"
      kind="suppliers"
      @close="bulkImportVisible = false"
      @imported="fetchSuppliers()"
    />
  </div>
</template>

<script setup>
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import ActionButton from "./ui/ActionButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import { formatMoney } from "../utils/money";

import { usePagedList } from "../composables/usePagedList";
import { usePermissions } from "../composables/usePermissions";
import { useAuth } from "../composables/useAuth";
import { ref, computed, onMounted, watch } from "vue";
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
  Upload,
  X,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useInventory } from "../composables/useInventory";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { localeDate } from "../utils/date";
import ConfirmDialog from "./ConfirmDialog.vue";
import BaseModal from "./ui/BaseModal.vue";
import BulkImportModal from "./BulkImportModal.vue";
import SupplierUnpaidDocsModal from "./SupplierUnpaidDocsModal.vue";
import SupplierFormFields from "./procurement/SupplierFormFields.vue";
import PaymentSuccessModal from "./PaymentSuccessModal.vue";

const { hasPermission } = usePermissions();
const { currentUserObj } = useAuth();
const isAdmin = computed(() =>
  ["admin", "super_admin"].includes(String(currentUserObj.value?.role || "").toLowerCase()),
);
const canViewSupplierDebt = computed(
  () => hasPermission("procurement:pay") || hasPermission("financial:view"),
);
const { t } = useI18n();
const { showToast } = useNotifications();
const { bcvRate } = useInventory();

const tExt = computed(() => {
  return localize({
    searchPlaceholder: "Buscar proveedor / teléfono...",
    addBtn: "Nuevo Proveedor",
    importSuppliers: "Importar Proveedores",
    selected: "Seleccionados",
    items: "ítems",
    batchDelete: "Eliminar Lote",
    deselect: "Deseleccionar",
    colName: "Proveedor",
    colRif: "RIF / C.I.",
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
    prevPage: localize("Anterior"),
    nextPage: localize("Siguiente"),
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
    pmTransfer: "Transferencia BS",
    pmZelle: "Zelle",
    pmUsdt: "USDT",
    pmCny: "RMB / CNY",
    rateBs: "Tasa Bs/USD",
    rateCny: "Tasa CNY/USD",
    rateNote: "Nota de tasa",
    proofLabel: "Comprobante de pago",
    proofUpload: "Subir comprobante",
    proofReplace: "Cambiar comprobante",
    proofView: "Ver comprobante",
    allocationLabel: "Asignación a órdenes",
    allocAuto: "Automático por vencimiento",
    allocManual: "Manual",
    dueDate: "Vencimiento",
    unpaid: "Saldo",
    noOpenOrders: "No hay órdenes pendientes; el pago quedará como saldo a favor.",
    manualHint: "Total asignado:",
    paymentSummary: "Resumen de pagos",
    paidTotal: "Pagado total",
    noPayments: "Sin pagos registrados.",
    proofRequired: "Debe subir el comprobante de pago",
    proofTooLarge: "El comprobante supera 10MB",
    proofUploaded: "Comprobante cargado",
    proofUploadFailed: "Error al subir el comprobante",
    manualMismatch: "La suma manual debe igualar el monto a pagar en USD",
    manualOver: "El monto asignado supera el saldo de la orden",
    rateRequired: "La tasa CNY/USD es obligatoria",
    openOrdersFailed: "No se pudieron cargar las órdenes pendientes",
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
    toastNetworkError: t.value.common_extra.connectionError,
    toastDeleted: "Eliminado",
    toastPaySuccess: "Pago exitoso",
    toastPayFailed: "Pago fallido",
    toastInvalidAmount: "El monto debe ser mayor a 0",
    asOf: "Al",
    agingReport: "Antigüedad de Proveedores",
    btnVoid: "Anular",
    voiding: "Anulando...",
    voidedBadge: "Anulado",
    voidTitle: "Anular pago a proveedor",
    voidDesc: "El pago no se borra: queda registrado como anulado. Se restaurará la deuda del proveedor y se revertirán las órdenes aplicadas.",
    voidReasonLabel: "Motivo de anulación",
    voidReasonPlaceholder: "Ej.: pago duplicado o error de monto",
    voidSuccess: "Pago anulado con éxito",
    voidFailed: "No se pudo anular el pago",
  });
});

const suppliersList = ref([]);
const props = defineProps({
  search: { type: String, default: "" },
});
const emit = defineEmits(["update:search", "create-po"]);
const searchQuery = computed({
  get: () => props.search,
  set: (val) => emit("update:search", val),
});
const selectedIds = ref([]);
const bulkImportVisible = ref(false);
const batchDeleteModalVisible = ref(false);

const jumpPageInput = ref(1);

const detailModalVisible = ref(false);

// === 未付单据 Modal ===
const agingAsOf = ref(new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }));
const unpaidDocsVisible = ref(false);
const unpaidDocsLoading = ref(false);
const unpaidDocsSupplier = ref(null);
const unpaidDocsData = ref(null);

// === 付款成功反馈 Modal ===
const paySuccessVisible = ref(false);
const paySuccessData = ref(null);
const paySuccessSupplier = ref(null);

const onAgingAsOfChange = () => {
  if (unpaidDocsVisible.value && unpaidDocsSupplier.value) {
    openUnpaidDocs(unpaidDocsSupplier.value);
  }
  // 汇总卡的「逾期」跟着截止日走
  fetchAgingRows();
};

const openUnpaidDocs = async (supplier) => {
  unpaidDocsSupplier.value = supplier;
  unpaidDocsData.value = null;
  unpaidDocsVisible.value = true;
  unpaidDocsLoading.value = true;
  try {
    const params = new URLSearchParams({ as_of: agingAsOf.value });
    const res = await apiFetch(`/api/suppliers/aging-report?${params.toString()}`);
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
const modalMode = ref("read");
const currentSupplier = ref(null);

// ---- 列表表格列定义（BaseTable） ----
// 列宽按内容给：名称列吃剩余空间并单行省略，其余列一行排开不折行。
const supplierColumns = computed(() => [
  {
    key: "name",
    label: tExt.value.colName,
    headerClass: "px-3",
    cellClass: "px-3 font-bold text-primary whitespace-nowrap",
  },
  {
    key: "rif_or_cedula",
    label: tExt.value.colRif,
    headerClass: "px-3 w-[148px]",
    cellClass: "px-3 whitespace-nowrap font-mono",
  },
  {
    key: "contact_person",
    label: tExt.value.colContact,
    headerClass: "px-3 w-[160px]",
    cellClass: "px-3 whitespace-nowrap",
  },
  {
    key: "phone",
    label: tExt.value.colPhone,
    headerClass: "px-3 w-[140px]",
    cellClass: "px-3 whitespace-nowrap",
  },
  ...(canViewSupplierDebt.value
    ? [{
        key: "debt",
        label: tExt.value.colDebt,
        align: "right",
        headerClass: "px-3 text-right w-[150px]",
        cellClass: "px-3 whitespace-nowrap text-right",
      }]
    : []),
  {
    key: "actions",
    stickyRight: true,
    label: t.value.common.actions,
    align: "center",
    headerClass: "px-3 text-center w-[236px]",
    cellClass: "px-3 text-center whitespace-nowrap",
  },
]);

const isSupplierActive = (row) =>
  detailModalVisible.value && currentSupplier.value?.id === row.id;
const isSubmitting = ref(false);
const isSubmittingPay = ref(false);

const formData = ref({ name: "", contact_person: "", phone: "", rif_or_cedula: "", address: "", payment_terms: 30, credit_limit: 5000 });
const formSnapshot = ref("");
const paySnapshot = ref("");
const manualSnapshot = ref("");
const markFormClean = () => {
  formSnapshot.value = JSON.stringify(formData.value);
};
const markPayClean = () => {
  paySnapshot.value = JSON.stringify(payForm.value);
  manualSnapshot.value = JSON.stringify(manualAllocations.value);
};
const payForm = ref({
  amount_paid: 0,
  payment_method: "Cash_USD",
  reference_no: "",
  exchange_rate: 0,
  exchange_rate_note: "",
  allocation_mode: "AUTO",
  attachment_url: "",
  attachment_name: "",
  request_id: "",
});
const openOrders = ref([]);
const manualAllocations = ref({});
const proofInput = ref(null);
const proofUploading = ref(false);
const paymentHistory = ref(null);

const paymentMethods = computed(() => [
  { label: tExt.value.pmCashUsd, value: "Cash_USD", currency: "USD" },
  { label: tExt.value.pmCashBs, value: "Cash_BS", currency: "BS" },
  { label: tExt.value.pmTransfer, value: "Bank_Transfer", currency: "BS" },
  { label: tExt.value.pmZelle, value: "Zelle", currency: "USD" },
  { label: tExt.value.pmUsdt, value: "USDT", currency: "USDT" },
  { label: tExt.value.pmCny, value: "CNY", currency: "CNY" },
]);
const paymentMethodOptions = computed(() =>
  paymentMethods.value.map(({ label, value }) => ({ label, value })),
);
const payCurrency = computed(
  () =>
    paymentMethods.value.find((row) => row.value === payForm.value.payment_method)
      ?.currency || "USD",
);
const manualAllocatedTotal = computed(() =>
  Object.values(manualAllocations.value).reduce(
    (sum, value) => sum + (Number(value) || 0),
    0,
  ),
);

const isSingleDeleteVisible = ref(false);
const deleteTarget = ref(null);

const modalTitle = computed(() => {
  if (modalMode.value === "read")
    return currentSupplier.value?.name || tExt.value.colName;
  if (modalMode.value === "edit")
    return currentSupplier.value?.id
      ? tExt.value.editTitle
      : tExt.value.addTitle;
  return tExt.value.payTitle;
});

const exportAgingReport = async () => {
  try {
    const params = new URLSearchParams({ as_of: agingAsOf.value });
    const res = await apiFetch(`/api/suppliers/aging-report?${params.toString()}`);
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
      `${tExt.value.csvAgingFilename}_${agingAsOf.value}.csv`,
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
    showToast(t.suppliers_extra.nameRequired, "error");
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
      showToast(isEdit ? localize("Proveedor actualizado") : localize("Proveedor creado"), "success");
      await fetchSuppliers();
      if (isEdit) {
        // 编辑成功：刷新当前详情并切回只读
        try {
          const updated = await res.json();
          if (updated && updated.id) currentSupplier.value = updated;
        } catch (_) {}
        switchToRead();
      } else {
        closeModal(true);
      }
    } else {
      let errMsg = localize("Error al guardar");
      try {
        errMsg = await readApiError(res);
      } catch (_) {}
      showToast(errMsg, "error");
    }
  } catch (e) {
    showToast(t.common_extra.connectionError, "error");
  } finally {
    isSubmitting.value = false;
  }
};

// P3：只看有欠款 + 应付汇总（数据来自账龄报告，口径与「导出账龄」一致）
const onlyWithDebt = ref(false);
const agingRows = ref([]);

const withDebtCount = computed(
  () => (suppliersList.value || []).filter((row) => Number(row.debt_usd || 0) > 0).length,
);

const totalPayable = computed(() => {
  if (agingRows.value.length) {
    return agingRows.value.reduce((sum, row) => sum + Number(row.total_debt || 0), 0);
  }
  return (suppliersList.value || []).reduce((sum, row) => sum + Number(row.debt_usd || 0), 0);
});

const overduePayable = computed(() =>
  agingRows.value.reduce((sum, row) => sum + Number(row.total_overdue || 0), 0),
);

const fetchAgingRows = async () => {
  if (!canViewSupplierDebt.value) return;
  try {
    const res = await apiFetch(`/api/suppliers/aging-report?as_of=${agingAsOf.value}`);
    if (res && res.ok) {
      const data = await res.json();
      if (Array.isArray(data)) agingRows.value = data;
    }
  } catch (_) {
    /* 汇总卡是辅助信息，拉不到就不显示逾期 */
  }
};

const filteredSuppliers = computed(() => {
  if (onlyWithDebt.value) {
    const debtOnly = (suppliersList.value || []).filter((row) => Number(row.debt_usd || 0) > 0);
    const q0 = String(searchQuery.value || '').toLowerCase().trim();
    if (!q0) return debtOnly;
    return debtOnly.filter(
      (s) =>
        s.name?.toLowerCase().includes(q0) ||
        s.rif_or_cedula?.toLowerCase().includes(q0) ||
        s.contact_person?.toLowerCase().includes(q0),
    );
  }
  if (!String(searchQuery.value || '').trim()) return suppliersList.value;
  const q = String(searchQuery.value || '').toLowerCase().trim();
  return suppliersList.value.filter(
    (s) => s.name.toLowerCase().includes(q) || (s.phone && s.phone.includes(q)),
  );
});

const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedSuppliers,
} = usePagedList(filteredSuppliers, { pageSize: 10 });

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
      if (currentSupplier.value?.id === deleteTarget.value.id) closeModal(true);
    } else if (res.status !== 403) {
      showToast(`${t.common.error}: ${await readApiError(res)}`);
    }
  } catch (e) {
    showToast("" + tExt.value.toastNetworkError);
  } finally {
    isSingleDeleteVisible.value = false;
    deleteTarget.value = null;
  }
};

// ================= 弹窗状态逻辑 =================

const openEditModal = (sup) => {
  currentSupplier.value = { ...sup };
  formData.value = { ...sup };
  modalMode.value = "edit";
  detailModalVisible.value = true;
  markFormClean();
};

const openPayModal = (sup) => {
  currentSupplier.value = { ...sup };
  switchToPay();
  detailModalVisible.value = true;
};

const switchToEdit = () => {
  formData.value = { ...currentSupplier.value };
  modalMode.value = "edit";
  markFormClean();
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
    showToast(tExt.value.statementFailed, 'error');
  }
};

const loadOpenOrders = async () => {
  if (!currentSupplier.value?.id) return;
  openOrders.value = [];
  try {
    const res = await apiFetch(
      `/api/suppliers/${currentSupplier.value.id}/open-purchase-orders`,
    );
    if (res.ok) openOrders.value = await res.json();
    else showToast(`${tExt.value.openOrdersFailed}: ${await readApiError(res)}`);
  } catch (e) {
    showToast(tExt.value.openOrdersFailed);
  }
};

const loadPaymentHistory = async () => {
  if (!currentSupplier.value?.id) return;
  paymentHistory.value = null;
  try {
    const res = await apiFetch(
      `/api/suppliers/${currentSupplier.value.id}/payments`,
    );
    if (res.ok) paymentHistory.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};

const voidPaymentVisible = ref(false);
const voidPaymentTarget = ref(null);
const voidPaymentReason = ref("");
const isVoidingPayment = ref(false);

const openVoidPaymentModal = (payment) => {
  voidPaymentTarget.value = payment;
  voidPaymentReason.value = "";
  voidPaymentVisible.value = true;
};

const closeVoidPaymentModal = () => {
  if (isVoidingPayment.value) return;
  voidPaymentVisible.value = false;
  voidPaymentTarget.value = null;
  voidPaymentReason.value = "";
};

const executeVoidPayment = async () => {
  const target = voidPaymentTarget.value;
  const reason = voidPaymentReason.value.trim();
  if (!target?.id || reason.length < 3 || isVoidingPayment.value) return;
  isVoidingPayment.value = true;
  try {
    const res = await apiFetch(`/api/suppliers/payments/${target.id}/void`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) {
      showToast(`${tExt.value.voidFailed}: ${await readApiError(res)}`, "error");
      return;
    }
    const data = await res.json();
    if (currentSupplier.value) {
      currentSupplier.value.debt_usd = data.remaining_debt ?? currentSupplier.value.debt_usd;
    }
    showToast(tExt.value.voidSuccess, "success");
    voidPaymentVisible.value = false;
    voidPaymentTarget.value = null;
    voidPaymentReason.value = "";
    await Promise.all([fetchSuppliers(), fetchAgingRows(), loadPaymentHistory()]);
  } catch (e) {
    showToast(tExt.value.voidFailed, "error");
  } finally {
    isVoidingPayment.value = false;
  }
};

const switchToPay = () => {
  payForm.value = {
    amount_paid: currentSupplier.value?.debt_usd || 0,
    payment_method: "Cash_USD",
    reference_no: "",
    exchange_rate: 0,
    exchange_rate_note: "",
    allocation_mode: "AUTO",
    attachment_url: "",
    attachment_name: "",
    request_id:
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : Date.now().toString(36),
  };
  manualAllocations.value = {};
  modalMode.value = "pay";
  markPayClean();
  loadOpenOrders();
};

const setAllocationMode = (mode) => {
  payForm.value.allocation_mode = mode;
  if (mode === "MANUAL") {
    manualAllocations.value = Object.fromEntries(
      openOrders.value.map((po) => [po.id, 0]),
    );
  }
};

const uploadProof = async (event) => {
  const file = event?.target?.files?.[0];
  if (!file) return;
  if (file.size > 10 * 1024 * 1024) {
    showToast(tExt.value.proofTooLarge || "El comprobante supera 10MB");
    event.target.value = "";
    return;
  }
  proofUploading.value = true;
  try {
    const body = new FormData();
    body.append("file", file);
    const res = await apiFetch("/api/suppliers/payment-attachment", {
      method: "POST",
      body,
    });
    if (res.ok) {
      const data = await res.json();
      payForm.value.attachment_url = data.url;
      payForm.value.attachment_name = data.name;
      showToast(tExt.value.proofUploaded || "Comprobante cargado");
    } else {
      showToast(`${tExt.value.proofUploadFailed || "Error al subir"}: ${await readApiError(res)}`);
    }
  } catch (e) {
    showToast(tExt.value.toastNetworkError);
  } finally {
    proofUploading.value = false;
    if (event?.target) event.target.value = "";
  }
};

const switchToRead = () => {
  modalMode.value = "read";
};

const confirmBatchDelete = async () => {
  let errs = [];
  for (const id of selectedIds.value) {
    const res = await apiFetch(`/api/suppliers/${id}`, { method: "DELETE" });
    if (!res.ok && res.status !== 403) {
      errs.push(await readApiError(res));
    }
  }
  batchDeleteModalVisible.value = false;
  selectedIds.value = [];
  fetchSuppliers();
  if (errs.length > 0) showToast(`${errs[0]}`);
  else showToast("" + tExt.value.toastDeleted);
};

const payAmountUsd = computed(() => {
  const amount = Number(payForm.value.amount_paid) || 0;
  if (payCurrency.value === "USD" || payCurrency.value === "USDT") return amount;
  const rate =
    Number(payForm.value.exchange_rate) ||
    (payCurrency.value === "BS" ? Number(bcvRate.value) || 0 : 0);
  if (rate <= 0) return 0;
  return Math.round((amount / rate) * 100) / 100;
});

const submitPay = async () => {
  if (payForm.value.amount_paid <= 0)
    return showToast(tExt.value.toastInvalidAmount);
  if (!payForm.value.attachment_url)
    return showToast(tExt.value.proofRequired);
  if (payCurrency.value === "CNY" && !(Number(payForm.value.exchange_rate) > 0))
    return showToast(tExt.value.rateRequired || "La tasa CNY/USD es obligatoria");

  let allocations = [];
  if (payForm.value.allocation_mode === "MANUAL") {
    allocations = openOrders.value
      .map((po) => ({
        purchase_order_id: po.id,
        amount_usd: Number(manualAllocations.value[po.id]) || 0,
      }))
      .filter((row) => row.amount_usd > 0);
    if (allocations.length === 0)
      return showToast(tExt.value.manualMismatch);
    const over = allocations.find((row) => {
      const po = openOrders.value.find((item) => item.id === row.purchase_order_id);
      return po && row.amount_usd > Number(po.unpaid_usd) + 0.001;
    });
    if (over)
      return showToast(tExt.value.manualOver || "El monto asignado supera el saldo de la orden");
    if (Math.abs(manualAllocatedTotal.value - payAmountUsd.value) > 0.005)
      return showToast(tExt.value.manualMismatch);
  }

  isSubmittingPay.value = true;
  try {
    const payload = {
      amount_paid: payForm.value.amount_paid,
      currency: payCurrency.value,
      payment_method: payForm.value.payment_method,
      reference_no: payForm.value.reference_no,
      exchange_rate_note: payForm.value.exchange_rate_note,
      allocation_mode: payForm.value.allocation_mode,
      attachment_url: payForm.value.attachment_url,
      attachment_name: payForm.value.attachment_name,
      request_id: payForm.value.request_id,
    };
    if (payCurrency.value === "BS" || payCurrency.value === "CNY") {
      payload.exchange_rate = Number(payForm.value.exchange_rate) || 0;
    }
    if (payForm.value.allocation_mode === "MANUAL") {
      payload.allocations = allocations;
    }
    const res = await apiFetch(
      `/api/suppliers/${currentSupplier.value.id}/pay`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
    if (res.ok) {
      const data = await res.json();
      paySuccessData.value = data;
      paySuccessSupplier.value = currentSupplier.value;
      paySuccessVisible.value = true;
      if (currentSupplier.value)
        currentSupplier.value.debt_usd = data.remaining_debt || 0;
      modalMode.value = "read";
      fetchSuppliers();
      loadPaymentHistory();
    } else if (res.status !== 403) {
      showToast(`${tExt.value.toastPayFailed}: ${await readApiError(res)}`);
    }
  } catch (e) {
    showToast(tExt.value.toastNetworkError);
  } finally {
    isSubmittingPay.value = false;
  }
};

onMounted(() => {
  fetchSuppliers();
  fetchAgingRows();
});

const isDirty = computed(() => {
  if (!detailModalVisible.value) return false;
  if (modalMode.value === "edit")
    return JSON.stringify(formData.value) !== formSnapshot.value;
  if (modalMode.value === "pay")
    return (
      JSON.stringify(payForm.value) !== paySnapshot.value ||
      JSON.stringify(manualAllocations.value) !== manualSnapshot.value
    );
  return false;
});
const pendingAction = ref(null);
const unsavedModalVisible = ref(false);

const openDetailModal = (sup, force = false) => {
  if (!force && detailModalVisible.value && isDirty.value) {
    pendingAction.value = () => openDetailModal(sup, true);
    unsavedModalVisible.value = true;
    return;
  }
  if (sup) {
    currentSupplier.value = { ...sup };
    modalMode.value = "read";
    loadPaymentHistory();
  } else {
    paymentHistory.value = null;
    currentSupplier.value = {};
    formData.value = { name: "", contact_person: "", phone: "", rif_or_cedula: "", address: "", payment_terms: 30, credit_limit: 5000 };
    modalMode.value = "edit";
    markFormClean();
  }
  detailModalVisible.value = true;
};

const cancelEditOrPay = () => {
  if (modalMode.value === "edit" && !currentSupplier.value?.id) {
    closeModal(true);
  } else {
    switchToRead();
  }
};

const closeModal = (force = false) => {
  if (!force && detailModalVisible.value && isDirty.value) {
    pendingAction.value = () => closeModal(true);
    unsavedModalVisible.value = true;
    return;
  }
  detailModalVisible.value = false;
  modalMode.value = "read";
  formSnapshot.value = "";
  paySnapshot.value = "";
  manualSnapshot.value = "";
};

const executePendingAction = () => {
  unsavedModalVisible.value = false;
  if (pendingAction.value) {
    pendingAction.value();
    pendingAction.value = null;
  }
};
</script>
