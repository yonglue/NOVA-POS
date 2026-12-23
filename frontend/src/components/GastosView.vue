<!-- src/components/GastosView.vue -->
<!--
  Gastos · 高频作业页（第 2 批 C / X1–X8）

  口径说明：
  * 「Origen」由 shift_id 推导，不新增字段：
      有 shift_id → 这笔钱从收银员抽屉出，关班对账时算这个班次的支出；
      无 shift_id → 公司账户/银行出，只进损益，不进收银员抽屉。
  * Bs 金额折 USD 一律用该记录自己的 exchange_rate 快照，不取当前汇率，
    否则补录或改汇率后历史金额会变。
  * X4（删除改作废）不在本批，删除按钮仍然直接删；界面已写明不可恢复。
-->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- ==================== 工具栏 ==================== -->
    <div
      class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap xl:flex-nowrap items-center justify-between gap-2"
    >
      <div class="flex flex-wrap items-center gap-2 flex-1 min-w-0">
        <div class="w-52 shrink-0">
          <BaseSearchInput
            data-testid="search-expenses"
            v-model="searchQuery"
            :placeholder="$tv('Buscar gasto...')"
          />
        </div>
        <BaseDateRange
          v-model:start-date="expenseStartDate"
          v-model:end-date="expenseEndDate"
          test-id="expense-date-range"
          @change="onExpenseDateChange"
        />
        <select
          v-model="filterCategory"
          class="h-9 min-w-[140px] rounded-lg border border-line bg-surface-raised px-2.5 text-xs font-semibold text-primary outline-none focus:border-accent"
          :aria-label="$tv('Filtrar por categoría')"
        >
          <option value="">{{ $tv("Todas las categorías") }}</option>
          <option v-for="cat in categoryOptions" :key="cat" :value="cat">
            {{ getCategoryLabel(cat) }}
          </option>
        </select>
        <select
          v-model="filterMethod"
          class="h-9 min-w-[140px] rounded-lg border border-line bg-surface-raised px-2.5 text-xs font-semibold text-primary outline-none focus:border-accent"
          :aria-label="$tv('Filtrar por método de pago')"
        >
          <option value="">{{ $tv("Todos los métodos") }}</option>
          <option value="cash_usd">{{ $tv("Efectivo USD") }}</option>
          <option value="cash_bs">{{ $tv("Efectivo Bs") }}</option>
          <option value="electronic">{{ $tv("Pago electrónico") }}</option>
        </select>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <AppButton variant="secondary" size="md" :icon="Download" @click="exportExpenses">
          {{ $tv("Exportar") }}
        </AppButton>
        <div class="w-px h-6 bg-line mx-0.5 shrink-0"></div>
        <AppButton data-testid="new-expense" variant="primary" size="md" :icon="Plus" write-action @click="openNewExpense">
          {{ $tv("Registrar gasto") }}
        </AppButton>
      </div>
    </div>

    <!-- ==================== X1 区间汇总 ==================== -->
    <div class="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="expenses-summary">
      <div class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs">
        <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">
          {{ $tv("Total del período") }}
        </div>
        <div class="mt-1 font-mono text-xl font-bold text-primary">
          {{ formatMoney(summary.totalUsd) }}
        </div>
        <div class="mt-0.5 text-[11px] text-muted">
          {{ localizeTemplate("{count} gastos · equivalente en USD", { count: filteredExpenses.length }) }}
        </div>
      </div>
      <div class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs">
        <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">
          {{ $tv("Efectivo USD") }}
        </div>
        <div class="mt-1 font-mono text-xl font-bold text-success">
          {{ formatMoney(summary.cashUsd) }}
        </div>
        <div class="mt-0.5 text-[11px] text-muted">{{ $tv("Sale del bolsillo en dólares") }}</div>
      </div>
      <div class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs">
        <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">
          {{ $tv("Efectivo Bs") }}
        </div>
        <div class="mt-1 font-mono text-xl font-bold text-accent">
          Bs. {{ formatNumber(summary.cashBs) }}
        </div>
        <div class="mt-0.5 text-[11px] text-muted">
          ≈ {{ formatMoney(summary.cashBsUsd) }}
        </div>
      </div>
      <div class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs">
        <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">
          {{ $tv("Pago electrónico") }}
        </div>
        <div class="mt-1 font-mono text-xl font-bold text-primary">
          {{ formatMoney(summary.electronicUsd) }}
        </div>
        <div class="mt-0.5 text-[11px] text-muted">
          {{ $tv("Pago Móvil · Punto de venta · Transferencia") }}
        </div>
      </div>
    </div>

    <!-- ==================== 数据表格 ==================== -->
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <BaseTable
        embedded
        sticky-first-column
        :columns="expenseColumns"
        :data="paginatedExpenses"
        :emptyText="tExt.empty"
        :emptyDescription="$tv('Registra el primer gasto del período')"
        :empty-icon="Receipt"
        :isRowActive="(item) => detailModalVisible && currentExpense?.id === item.id"
        @row-click="openDetailModal"
        minWidth="min-w-[820px]"
      >
        <template #empty-action>
          <AppButton size="sm" :icon="Plus" write-action @click="openNewExpense">
            {{ $tv("Registrar gasto") }}
          </AppButton>
        </template>

        <template #cell-expense_date="{ row: item }">
          <span class="font-mono text-xs font-bold text-primary">{{ item.expense_date }}</span>
        </template>

        <template #cell-description="{ row: item }">
          <div class="min-w-0 max-w-[340px]">
            <p class="truncate text-[13px] font-semibold text-primary" :title="item.description">
              {{ item.description || "-" }}
            </p>
            <div class="mt-0.5 flex items-center gap-1.5">
              <span class="whitespace-nowrap rounded border border-line/60 bg-surface-muted px-1.5 py-0.5 text-[10px] font-medium text-secondary">
                {{ getCategoryLabel(item.category) }}<span v-if="item.is_payroll_legacy"> · {{ $tv('Histórico') }}</span>
              </span>
            </div>
          </div>
        </template>

        <template #cell-amount="{ row: item }">
          <div class="leading-tight">
            <p class="font-mono text-[13px] font-bold" :class="isUsd(item.currency) ? 'text-success' : 'text-accent'">
              {{ isUsd(item.currency) ? formatMoney(item.amount) : "Bs. " + formatNumber(item.amount) }}
            </p>
            <p v-if="!isUsd(item.currency)" class="mt-0.5 font-mono text-[10px] font-medium text-muted">
              ≈ {{ formatMoney(toUsd(item)) }}
            </p>
          </div>
        </template>

        <template #cell-payment_method="{ row: item }">
          <div class="leading-tight">
            <p class="text-xs font-semibold text-secondary">{{ getPaymentMethodLabel(item.payment_method) }}</p>
            <p class="mt-0.5 flex items-center gap-1 text-[10px] text-muted">
              <span
                class="h-1.5 w-1.5 shrink-0 rounded-full"
                :class="item.shift_id ? 'bg-info' : 'bg-line-strong'"
              ></span>
              {{ item.shift_id ? $tv("Caja del turno") : $tv("Cuenta de la empresa") }}
            </p>
          </div>
        </template>

        <template #cell-action="{ row: item }">
          <div @click.stop>
            <ActionButton
              icon="XCircle"
              color="rose"
              :tooltip="$tv('Anular')"
              :data-testid="`void-expense-${item.id}`"
              @click="confirmDelete(item)"
            />
          </div>
        </template>
      </BaseTable>

      <div v-if="totalPages > 1" class="border-t border-line">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="filteredExpenses.length"
          :infoText="
            localizeTemplate('Mostrando {start} - {end} de {total} gastos', {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, filteredExpenses.length),
              total: filteredExpenses.length,
            })
          "
          @change-page="handlePageChange($event)"
        />
      </div>
    </div>

    <!-- ==================== 弹窗：详情 / 新建 / 编辑 ==================== -->
    <BaseModal
      :visible="detailModalVisible"
      :title="
        modalMode === 'read'
          ? tExt.detailTitle
          : currentExpense?.id
            ? tExt.editTitle
            : tExt.addTitle
      "
      size="2xl"
      body-class="p-0"
      panel-class="max-h-[96vh]"
      @close="closeModal"
    >
      <template v-if="modalMode === 'read' && currentExpense?.id" #header-actions>
        <StatusBadge :type="currentExpense?.shift_id ? 'info' : 'gray'" dot>
          {{ currentExpense?.shift_id ? $tv("Caja del turno") : $tv("Cuenta de la empresa") }}
        </StatusBadge>
      </template>
      <Transition name="fade-slide" mode="out-in">
        <div :key="modalMode + '-' + (currentExpense?.id || 'new')" class="w-full">
      <!-- 只读 -->
      <div v-if="modalMode === 'read'" class="p-6 space-y-5">
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Descripción") }}</div>
          <div class="text-base font-bold text-primary">{{ currentExpense?.description || "-" }}</div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Fecha") }}</div>
            <div class="font-mono font-bold text-primary">{{ currentExpense?.expense_date }}</div>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Categoría") }}</div>
            <div class="font-bold text-primary">{{ getCategoryLabel(currentExpense?.category) }}</div>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Monto") }}</div>
            <div class="font-mono text-lg font-bold text-primary">
              {{ isUsd(currentExpense?.currency) ? formatMoney(currentExpense?.amount) : "Bs. " + formatNumber(currentExpense?.amount) }}
            </div>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Equiv. USD") }}</div>
            <div class="font-mono tabular-nums text-lg font-bold text-muted">{{ formatMoney(toUsd(currentExpense)) }}</div>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Método de Pago") }}</div>
            <div class="font-bold text-primary">{{ getPaymentMethodLabel(currentExpense?.payment_method) }}</div>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Origen del dinero") }}</div>
            <StatusBadge :type="currentExpense?.shift_id ? 'info' : 'gray'" dot>
              {{ currentExpense?.shift_id ? $tv("Caja del turno") : $tv("Cuenta de la empresa") }}
            </StatusBadge>
          </div>
          <div v-if="!isUsd(currentExpense?.currency)" class="col-span-2 rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Tasa de Cambio") }}</div>
            <div class="font-mono font-bold text-primary">{{ currentExpense?.exchange_rate }} Bs/$</div>
          </div>
          <div v-if="currentExpense?.receipt_url" class="col-span-2 rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-2 text-xs font-medium text-muted">{{ $tv("Comprobante") }}</div>
            <a
              v-if="isImageReceiptUrl(currentExpense.receipt_url)"
              :href="currentExpense.receipt_url"
              target="_blank"
              rel="noopener"
              class="inline-block overflow-hidden rounded-lg border border-line bg-white receipt-paper"
              :title="$tv('Ver comprobante')"
            >
              <img
                :src="currentExpense.receipt_url"
                :alt="$tv('Comprobante')"
                class="max-h-52 max-w-full object-contain"
              />
            </a>
            <a v-else :href="currentExpense.receipt_url" target="_blank" rel="noopener" class="break-all text-sm font-semibold text-accent underline">
              {{ currentExpense.receipt_url }}
            </a>
          </div>
          <div class="col-span-2 rounded-xl border border-line bg-surface-raised p-4">
            <div class="mb-1 text-xs font-medium text-muted">{{ $tv("Registrado por") }}</div>
            <div class="font-bold text-primary">{{ currentExpense?.created_by || "-" }}</div>
          </div>
        </div>
      </div>

      <!-- 新建 / 编辑 -->
      <div v-else class="grid grid-cols-1 gap-3 p-3 sm:p-4 xl:grid-cols-[1.15fr_0.85fr]">
        <FormSection :icon="Receipt" :title="$tv('Datos del gasto')">
          <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
            <div class="sm:col-span-2">
              <label :class="fieldLabelClass">{{ $tv("Descripción") }} *</label>
              <BaseInput
                data-testid="expense-description"
                v-model="formData.description"
                :placeholder="tExt.phDesc"
                maxlength="255"
              />
            </div>

            <div>
              <label :class="fieldLabelClass">{{ $tv("Categoría") }}</label>
              <select data-testid="expense-category" v-model="formData.category" :class="fieldSelectClass">
                <option v-for="opt in EXPENSE_CATEGORY_OPTIONS" :key="opt.value" :value="opt.value">
                  {{ categoryOptionLabel(opt) }}
                </option>
                <option v-if="isSalaryCategory(formData.category)" :value="formData.category">{{ tExt.catSalary }} · {{ $tv("Histórico") }}</option>
              </select>
              <BaseInput
                v-if="formData.category === EXPENSE_CUSTOM_CATEGORY"
                data-testid="expense-category-custom"
                v-model="formData.custom_category"
                class="mt-2"
                :placeholder="$tv('Escribe la categoría')"
                maxlength="50"
              />
            </div>

            <div>
              <label :class="fieldLabelClass">{{ $tv("Fecha") }}</label>
              <input
                data-testid="expense-date"
                v-model="formData.expense_date"
                type="date"
                :class="fieldControlClass"
              />
            </div>

            <div>
              <label :class="fieldLabelClass">{{ $tv("Monto") }} *</label>
              <input
                data-testid="expense-amount"
                v-model.number="formData.amount"
                type="number"
                step="0.01"
                min="0"
                placeholder="0.00"
                :class="[fieldControlClass, 'font-mono font-semibold tabular-nums']"
              />
            </div>

            <div>
              <label :class="fieldLabelClass">{{ $tv("Moneda") }}</label>
              <select data-testid="expense-currency" v-model="formData.currency" :class="fieldSelectClass">
                <option value="USD">{{ tExt.curUsd }}</option>
                <option value="VES">{{ tExt.curBs }}</option>
              </select>
            </div>

            <!-- X5：VES 才要汇率，默认 BCV，可改，实时预览折 USD -->
            <div v-if="!isUsd(formData.currency)" class="sm:col-span-2 rounded-lg border border-line bg-surface p-3">
              <div class="flex items-end gap-3">
                <div class="flex-1">
                  <label :class="fieldLabelClass">{{ $tv("Tasa de Cambio (Bs/$)") }}</label>
                  <input
                    data-testid="expense-rate"
                    v-model.number="formData.exchange_rate"
                    type="number"
                    step="0.01"
                    min="0"
                    :class="[fieldControlClass, 'font-mono font-semibold tabular-nums']"
                  />
                </div>
                <div class="pb-2 text-right">
                  <div class="text-[11px] text-muted">{{ $tv("Equivale a") }}</div>
                  <div class="font-mono tabular-nums text-base font-bold text-success">{{ formatMoney(formPreviewUsd) }}</div>
                </div>
              </div>
              <div v-if="bcvRate > 0" class="mt-1.5 flex items-center gap-2 text-[11px] text-muted">
                <span>{{ localizeTemplate("BCV del día: {rate} Bs/$", { rate: bcvRate }) }}</span>
                <button type="button" class="font-semibold text-accent underline" @click="formData.exchange_rate = bcvRate">
                  {{ $tv("Usar BCV") }}
                </button>
              </div>
            </div>
          </div>
        </FormSection>

        <FormSection :icon="Wallet" :title="$tv('Pago')">
          <div class="space-y-3">
            <div>
              <label :class="fieldLabelClass">{{ $tv("Método de Pago") }}</label>
              <select data-testid="expense-payment-method" v-model="formData.payment_method" :class="fieldSelectClass">
                <option value="Cash_USD">{{ tExt.pmCashUsd }}</option>
                <option value="Cash_BS">{{ tExt.pmCashBs }}</option>
                <option value="Pago_Movil">{{ tExt.pmPagoMovil }}</option>
                <option value="Card_POS">{{ tExt.pmCardPos }}</option>
                <option value="Bank_Transfer">{{ tExt.pmTransfer }}</option>
              </select>
            </div>

            <!-- X7：这笔钱从哪出，必须明确 -->
            <label class="flex cursor-pointer items-start gap-3 rounded-lg border border-line bg-surface p-3">
              <input data-testid="expense-pay-from-shift" v-model="formData.pay_from_shift" type="checkbox" class="mt-0.5 h-4 w-4 shrink-0 accent-accent" />
              <span class="min-w-0">
                <span class="block text-[13px] font-semibold text-primary">{{ $tv("Pagado desde la caja del turno") }}</span>
                <span class="mt-0.5 block text-[11px] leading-relaxed text-muted">
                  {{ $tv("Márcalo solo si el dinero salió del cajón del cajero. Si lo pagó el dueño o por banco, déjalo desmarcado y quedará como cuenta de la empresa.") }}
                </span>
              </span>
            </label>

            <!-- X8：凭证等次要信息默认收起 -->
            <AppDisclosure :summary="$tv('Comprobante y datos de respaldo')">
              <div class="space-y-3">
                <div>
                  <label :class="fieldLabelClass">{{ $tv("Comprobante") }}</label>
                  <input
                    ref="receiptInput"
                    data-testid="expense-receipt-file"
                    type="file"
                    accept="image/*"
                    class="hidden"
                    @change="onReceiptSelected"
                  />
                  <div v-if="formData.receipt_url" class="flex flex-wrap items-center gap-3">
                    <a
                      v-if="isImageReceiptUrl(formData.receipt_url)"
                      :href="formData.receipt_url"
                      target="_blank"
                      rel="noopener"
                      class="inline-block overflow-hidden rounded-lg border border-line bg-white receipt-paper"
                      :title="$tv('Ver comprobante')"
                    >
                      <img :src="formData.receipt_url" :alt="$tv('Comprobante')" class="h-24 w-24 object-cover" />
                    </a>
                    <a
                      v-else
                      :href="formData.receipt_url"
                      target="_blank"
                      rel="noopener"
                      class="max-w-[220px] truncate text-xs font-semibold text-accent underline"
                    >
                      {{ formData.receipt_url }}
                    </a>
                    <div class="flex flex-wrap gap-2">
                      <AppButton variant="secondary" size="sm" :icon="Upload" :loading="receiptUploading" @click="pickReceipt">
                        {{ $tv("Cambiar imagen") }}
                      </AppButton>
                      <AppButton variant="ghost" size="sm" @click="removeReceipt">
                        {{ $tv("Quitar") }}
                      </AppButton>
                    </div>
                  </div>
                  <div v-else>
                    <AppButton variant="secondary" size="sm" :icon="Upload" :loading="receiptUploading" data-testid="expense-receipt-upload" @click="pickReceipt">
                      {{ receiptUploading ? $tv("Subiendo…") : $tv("Subir imagen") }}
                    </AppButton>
                  </div>
                  <p class="mt-1 text-[11px] leading-relaxed text-muted">
                    {{ $tv("JPG, PNG o WebP, máximo 5MB. La imagen se comprime automáticamente.") }}
                  </p>
                  <p v-if="receiptError" class="mt-1 text-[11px] font-semibold text-danger">{{ receiptError }}</p>
                </div>
                <div v-if="currentExpense?.id" class="text-[11px] text-muted">
                  {{ $tv("Registrado por") }}: <span class="font-semibold text-secondary">{{ currentExpense.created_by }}</span>
                </div>
              </div>
            </AppDisclosure>
          </div>
        </FormSection>
      </div>
        </div>
      </Transition>

      <template #footer>
        <div v-if="modalMode === 'read'" class="flex w-full items-center justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="switchToEdit">
            {{ $tv("Editar") }}
          </AppButton>
          <AppButton variant="danger-soft" size="md" write-action @click="confirmDelete(currentExpense)">
            {{ $tv("Anular") }}
          </AppButton>
        </div>
        <div v-else class="flex w-full items-center justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="closeModal">
            {{ t.common.cancel || "Cancelar" }}
          </AppButton>
          <AppButton variant="primary" size="md" write-action data-kb-submit :loading="isSubmitting" data-testid="expense-save" @click="saveExpense">
            {{ t.common.save || "Guardar" }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 作废：必须写原因。记录留着，钱从汇总里回滚。 -->
    <BaseModal
      :visible="isDeleteVisible"
      :title="$tv('Anular gasto')"
      size="standard"
      body-class="p-3 sm:p-4"
      @update:visible="isDeleteVisible = $event"
      @close="isDeleteVisible = false"
    >
      <div class="space-y-4">
        <p class="text-xs leading-relaxed text-secondary">
          {{ $tv("El gasto no se borra: queda registrado como anulado y deja de contar en caja, utilidad y reportes.") }}
        </p>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Motivo de anulación") }} *</label>
          <BaseInput
            v-model="voidReason"
            data-testid="expense-void-reason"
            :placeholder="$tv('Ej.: cargado dos veces')"
            maxlength="255"
          />
        </div>
      </div>
      <template #footer>
        <div class="flex w-full justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="isDeleteVisible = false">
            {{ t.common.cancel }}
          </AppButton>
          <AppButton
            variant="danger"
            size="md"
            write-action
            data-kb-submit
            data-testid="expense-void-confirm"
            :disabled="voidReason.trim().length < 3 || isVoiding"
            @click="executeDelete"
          >
            {{ isVoiding ? $tv("Anulando…") : $tv("Anular") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { Download, Plus, Receipt, Upload, Wallet } from "lucide-vue-next";

import AppButton from "./ui/AppButton.vue";
import AppDisclosure from "./ui/AppDisclosure.vue";
import ActionButton from "./ui/ActionButton.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseInput from "./ui/BaseInput.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import FormSection from "./ui/FormSection.vue";
import StatusBadge from "./ui/StatusBadge.vue";

import { apiFetch, readApiError } from "../utils/api";
import { apiDownload } from "../utils/download";
import { formatMoney, formatNumber } from "../utils/money";
import {
  EXPENSE_CATEGORY_OPTIONS,
  EXPENSE_CATEGORY_VALUES,
  EXPENSE_CUSTOM_CATEGORY,
  resolveExpenseCategory,
} from "../utils/expenseCategories";
import { isImageReceiptUrl, uploadExpenseReceipt } from "../utils/expenseReceipt";
import { useInventory } from "../composables/useInventory";
import { usePagedList } from "../composables/usePagedList";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const { t } = useI18n();
const { showToast } = useNotifications();
// 只借汇率，不触发库存取数
const { bcvRate, fetchBcvRate } = useInventory();

const tExt = computed(() =>
  localize({
    detailTitle: "Detalle de Gasto",
    addTitle: "Nuevo Gasto",
    editTitle: "Editar Gasto",
    colDate: "Fecha",
    colDesc: "Descripción",
    colAmount: "Monto",
    colMethod: "Método de Pago",
    empty: "No hay gastos registrados en este período",
    phDesc: "Ej: Alquiler de octubre",
    curUsd: "Dólar (USD)",
    curBs: "Bolívar (Bs)",
    catRent: "Alquiler",
    catSalary: "Nómina",
    catUtilities: "Servicios",
    catLogistics: "Flete / Logística",
    catMisc: "Varios",
    catTaxes: "Impuestos",
    pmCashUsd: "Efectivo USD",
    pmCashBs: "Efectivo Bs.",
    pmPagoMovil: "Pago Móvil",
    pmCardPos: "Punto de Venta",
    pmTransfer: "Transferencia",
    deleteTitle: "Eliminar gasto",
    deleteMsg: "¿Está seguro de eliminar este gasto?",
    toastSaved: "Gasto guardado con éxito",
    toastDeleted: "Registro eliminado",
    toastInvalid: "Ingrese un monto válido",
    toastNeedDesc: "Escriba una descripción",
  }),
);

// ==================== 数据与筛选 ====================
const fieldControlClass =
  "h-[34px] w-full rounded-md border border-line bg-surface px-2.5 text-[13px] font-medium text-primary outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20";
const fieldSelectClass = `${fieldControlClass} pr-8`;
const fieldLabelClass = "mb-1.5 block text-xs font-semibold text-secondary";
const expenses = ref([]);
const searchQuery = ref("");
const filterCategory = ref("");
const filterMethod = ref("");

const expenseStartDate = ref("");
const expenseEndDate = ref("");

const isUsd = (currency) => String(currency || "USD").toUpperCase() === "USD";

// 历史数据里 Bs 记成 "BS"、新单记 "VES"，读的时候都当 Bs。
const toUsd = (item) => {
  if (!item) return 0;
  const amount = Number(item.amount) || 0;
  if (isUsd(item.currency)) return amount;
  const rate = Number(item.exchange_rate) || 1;
  return amount / rate;
};

// 支付方式在库里有两代写法（Cash_USD / "Efectivo USD"），归成三类再筛选、汇总。
const methodGroup = (pm) => {
  const value = String(pm || "").toUpperCase().replace(/[\s-]+/g, "_");
  if (value.includes("CASH_USD") || value.includes("EFECTIVO_USD") || value === "EFECTIVO_USD") return "cash_usd";
  if (value.includes("CASH_BS") || value.includes("EFECTIVO_BS")) return "cash_bs";
  if (
    value.includes("PAGO_MOVIL") ||
    value.includes("PAGO_MOVI") ||
    value.includes("CARD_POS") ||
    value.includes("PUNTO_DE_VENTA") ||
    value.includes("BANK_TRANSFER") ||
    value.includes("TRANSFERENCIA") ||
    value.includes("ZELLE")
  ) {
    return "electronic";
  }
  return "other";
};

const categoryOptions = computed(() => {
  const seen = new Set();
  for (const item of expenses.value || []) {
    if (item.category) seen.add(item.category);
  }
  return [...seen].sort((a, b) => a.localeCompare(b, "es"));
});

const filteredExpenses = computed(() => {
  let result = expenses.value || [];

  const q = searchQuery.value.trim().toLowerCase();
  if (q) {
    result = result.filter(
      (e) =>
        (e.description && e.description.toLowerCase().includes(q)) ||
        (e.category && e.category.toLowerCase().includes(q)) ||
        (e.created_by && e.created_by.toLowerCase().includes(q)),
    );
  }
  if (filterCategory.value) result = result.filter((e) => e.category === filterCategory.value);
  if (filterMethod.value) result = result.filter((e) => methodGroup(e.payment_method) === filterMethod.value);

  if (expenseStartDate.value) result = result.filter((e) => e.expense_date >= expenseStartDate.value);
  if (expenseEndDate.value) result = result.filter((e) => e.expense_date <= expenseEndDate.value);

  return result;
});

// X1：区间汇总。只看过滤后的集合，和表格看到的行数对得上。
const summary = computed(() => {
  let totalUsd = 0;
  let cashUsd = 0;
  let cashBs = 0;
  let cashBsUsd = 0;
  let electronicUsd = 0;

  for (const item of filteredExpenses.value) {
    const usd = toUsd(item);
    totalUsd += usd;
    const group = methodGroup(item.payment_method);
    if (group === "cash_usd") cashUsd += usd;
    else if (group === "cash_bs") {
      cashBs += isUsd(item.currency) ? 0 : Number(item.amount) || 0;
      cashBsUsd += usd;
    } else if (group === "electronic") electronicUsd += usd;
  }

  return { totalUsd, cashUsd, cashBs, cashBsUsd, electronicUsd };
});

const expenseColumns = computed(() => [
  { key: "expense_date", label: tExt.value.colDate, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { key: "description", label: tExt.value.colDesc, headerClass: "px-3", cellClass: "px-3" },
  { key: "amount", label: tExt.value.colAmount, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap", align: "right" },
  { key: "payment_method", label: tExt.value.colMethod, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { stickyRight: true, key: "action", label: t.value.common.actions, headerClass: "px-3 text-center", cellClass: "px-3 text-center whitespace-nowrap", align: "center" },
]);

// ==================== 分页 ====================
const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedExpenses,
  goToPage,
} = usePagedList(filteredExpenses, { pageSize: 20 });
const handlePageChange = (page) => {
  goToPage(page);
};
watch([searchQuery, filterCategory, filterMethod], () => {
  currentPage.value = 1;
});

// ==================== 标签字典 ====================
const isSalaryCategory = (value) => {
  const normalized = String(value || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase()
    .replace(/[^A-Z0-9\u4e00-\u9fff]/g, "");
  return ["NOMINA", "NOMINAS", "SALARIO", "SALARIOS", "SUELDO", "SUELDOS", "工资", "薪资", "薪水"].includes(normalized);
};

const getCategoryLabel = (cat) => {
  const map = {
    Alquiler: tExt.value.catRent,
    Servicios: tExt.value.catUtilities,
    Flete: tExt.value.catLogistics,
    Varios: tExt.value.catMisc,
    Impuestos: tExt.value.catTaxes,
    Transporte: localize("Transporte"),
    Publicidad: localize("Publicidad"),
    Suministros: localize("Suministros"),
    Comunicaciones: localize("Comunicaciones"),
    Mantenimiento: localize("Mantenimiento"),
  };
  if (isSalaryCategory(cat)) return tExt.value.catSalary;
  if (EXPENSE_CATEGORY_VALUES.includes(cat)) return map[cat] || localize(cat);
  return map[cat] || cat;
};

const categoryOptionLabel = (opt) => {
  if (opt.value === EXPENSE_CUSTOM_CATEGORY) return localize("Otros (personalizado)");
  return getCategoryLabel(opt.value);
};

const getPaymentMethodLabel = (pm) => {
  const map = {
    Cash_USD: tExt.value.pmCashUsd,
    Cash_BS: tExt.value.pmCashBs,
    Pago_Movil: tExt.value.pmPagoMovil,
    Card_POS: tExt.value.pmCardPos,
    Bank_Transfer: tExt.value.pmTransfer,
    Transferencia: tExt.value.pmTransfer,
    "Pago Móvil": tExt.value.pmPagoMovil,
    "Pago Movil": tExt.value.pmPagoMovil,
    "Efectivo USD": tExt.value.pmCashUsd,
    "Efectivo Bs": tExt.value.pmCashBs,
    "Efectivo Bs.": tExt.value.pmCashBs,
    "Punto de Venta": tExt.value.pmCardPos,
    Zelle: "Zelle",
  };
  return map[pm] || pm;
};

// ==================== 取数 ====================
const fetchExpenses = async () => {
  try {
    const params = new URLSearchParams();
    if (expenseStartDate.value) params.set("start_date", expenseStartDate.value);
    if (expenseEndDate.value) params.set("end_date", expenseEndDate.value);
    const url = params.toString() ? `/api/expenses?${params.toString()}` : "/api/expenses";
    const res = await apiFetch(url);
    if (res.ok) expenses.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};

const onExpenseDateChange = () => {
  currentPage.value = 1;
  fetchExpenses();
};

const exportExpenses = async () => {
  try {
    const params = new URLSearchParams({ section: "expenses", format: "xlsx" });
    if (expenseStartDate.value) params.set("start_date", expenseStartDate.value);
    if (expenseEndDate.value) params.set("end_date", expenseEndDate.value);
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    const ok = await apiDownload(
      `/api/export/reportes?${params.toString()}`,
      `NOVA_POS_Gastos_${new Date().toISOString().slice(0, 10)}.xlsx`,
    );
    if (ok) showToast(localize("Exportación iniciada."), "success");
  } catch (_) {
    showToast(localize("No se pudo exportar."), "error");
  }
};

// ==================== 弹窗 ====================
const detailModalVisible = ref(false);
const modalMode = ref("read");
const currentExpense = ref(null);
const isSubmitting = ref(false);
const formData = ref({});

const todayVe = () =>
  new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });

const receiptInput = ref(null);
const receiptUploading = ref(false);
const receiptError = ref("");

const pickReceipt = () => {
  if (receiptUploading.value) return;
  receiptInput.value?.click();
};

const onReceiptSelected = async (event) => {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (!file) return;
  receiptError.value = "";
  receiptUploading.value = true;
  try {
    formData.value.receipt_url = await uploadExpenseReceipt(file);
    showToast(localize("Comprobante subido"), "success");
  } catch (error) {
    const code = String(error?.message || "");
    if (code === "IMAGE_TOO_LARGE") receiptError.value = localize("La imagen supera 5MB");
    else if (code === "IMAGE_UNSUPPORTED") receiptError.value = localize("Formato no admitido. Use JPG, PNG o WebP");
    else receiptError.value = code || localize("No se pudo subir el comprobante");
    showToast(receiptError.value, "error");
  } finally {
    receiptUploading.value = false;
  }
};

const removeReceipt = () => {
  formData.value.receipt_url = "";
  receiptError.value = "";
};

const blankForm = () => ({
  category: "Alquiler",
  custom_category: "",
  description: "",
  amount: null,
  currency: "USD",
  exchange_rate: Number(bcvRate.value) || 0,
  payment_method: "Cash_USD",
  expense_date: todayVe(),
  pay_from_shift: false,
  receipt_url: "",
});

const openNewExpense = () => {
  currentExpense.value = null;
  formData.value = blankForm();
  receiptError.value = "";
  receiptUploading.value = false;
  modalMode.value = "edit";
  detailModalVisible.value = true;
};

const openDetailModal = (item) => {
  if (!item) return openNewExpense();
  currentExpense.value = { ...item };
  modalMode.value = "read";
  detailModalVisible.value = true;
};

const switchToEdit = () => {
  const source = currentExpense.value || {};
  const sourceCategory = String(source.category || "").trim();
  const isLegacySalary = isSalaryCategory(sourceCategory);
  const isKnown = EXPENSE_CATEGORY_VALUES.includes(sourceCategory);
  const useCustom = Boolean(sourceCategory) && !isKnown && !isLegacySalary;
  formData.value = {
    ...source,
    category: useCustom ? EXPENSE_CUSTOM_CATEGORY : sourceCategory || "Alquiler",
    custom_category: useCustom ? sourceCategory : "",
    // 老数据可能没有 expense_date，兜底当天，避免 date 控件空白
    expense_date: source.expense_date || todayVe(),
    // 库里 currency 可能是 "BS"，统一成下拉里的 "VES"
    currency: isUsd(source.currency) ? "USD" : "VES",
    exchange_rate: Number(source.exchange_rate) || Number(bcvRate.value) || 0,
    pay_from_shift: Boolean(source.shift_id),
    receipt_url: source.receipt_url || "",
  };
  receiptError.value = "";
  receiptUploading.value = false;
  modalMode.value = "edit";
};

const closeModal = () => {
  detailModalVisible.value = false;
  modalMode.value = "read";
};

// X5 的实时预览
const formPreviewUsd = computed(() => {
  const amount = Number(formData.value.amount) || 0;
  if (isUsd(formData.value.currency)) return amount;
  const rate = Number(formData.value.exchange_rate) || 0;
  return rate > 0 ? amount / rate : 0;
});

const saveExpense = async () => {
  if (!String(formData.value.description || "").trim()) {
    return showToast(tExt.value.toastNeedDesc, "warning");
  }
  if (!(Number(formData.value.amount) > 0)) {
    return showToast(tExt.value.toastInvalid, "warning");
  }
  if (!isUsd(formData.value.currency) && !(Number(formData.value.exchange_rate) > 0)) {
    return showToast(localize("Indique la tasa de cambio"), "warning");
  }
  const resolvedCategory = resolveExpenseCategory(formData.value.category, formData.value.custom_category);
  if (!resolvedCategory) {
    return showToast(localize("Escriba la categoría"), "warning");
  }

  const isEdit = Boolean(currentExpense.value?.id);
  const payload = { ...formData.value, category: resolvedCategory };
  delete payload.custom_category;
  // 后端只认这两类；货币统一成 USD / VES
  payload.currency = isUsd(payload.currency) ? "USD" : "VES";
  if (isUsd(payload.currency)) payload.exchange_rate = 1;

  isSubmitting.value = true;
  try {
    const res = await apiFetch(isEdit ? `/api/expenses/${currentExpense.value.id}` : "/api/expenses", {
      method: isEdit ? "PUT" : "POST",
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      const body = await res.json();
      showToast(tExt.value.toastSaved, "success");
      if (isEdit) {
        currentExpense.value = { ...currentExpense.value, ...body.data };
        modalMode.value = "read";
      } else {
        closeModal();
      }
      fetchExpenses();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    console.error(e);
  } finally {
    isSubmitting.value = false;
  }
};

// ==================== 作废 ====================
const isDeleteVisible = ref(false);
const deleteTargetId = ref(null);
const voidReason = ref("");
const isVoiding = ref(false);

const confirmDelete = (item) => {
  const id = typeof item === "object" ? item?.id : item;
  if (!id) return;
  deleteTargetId.value = id;
  voidReason.value = "";
  isDeleteVisible.value = true;
};

const executeDelete = async () => {
  if (!deleteTargetId.value || isVoiding.value) return;
  if (voidReason.value.trim().length < 3) return;
  isVoiding.value = true;
  try {
    const res = await apiFetch(`/api/expenses/${deleteTargetId.value}/void`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: voidReason.value.trim() }),
    });
    if (res.ok) {
      const payload = await res.json();
      // 班次还开着 → 抽屉立刻回滚；已关班 → 只改财务口径，不篡改历史签字。
      showToast(
        payload.shift_open
          ? localize("Gasto anulado; la caja del turno se actualizó")
          : localize("Gasto anulado"),
        "success",
      );
      fetchExpenses();
      if (currentExpense.value?.id === deleteTargetId.value) closeModal();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    console.error(e);
  } finally {
    isVoiding.value = false;
    isDeleteVisible.value = false;
    deleteTargetId.value = null;
  }
};

// ==================== 生命周期 ====================
onMounted(() => {
  fetchExpenses();
  if (!bcvRate.value) fetchBcvRate();
});
</script>
