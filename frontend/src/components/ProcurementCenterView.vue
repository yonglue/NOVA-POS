<!-- src/components/ProcurementCenterView.vue -->
<template>
  <div ref="rootRef" class="w-full min-w-0 space-y-5">

    <!-- 一级导航：统一使用 AppSegmented，与 Inventarios / Clientes 的二级 tab 对齐 -->
    <div class="sticky top-0 z-30 -mx-4 -mt-4 mb-6 flex flex-wrap items-center gap-3 border-b border-line bg-surface-raised px-4 py-2 md:-mx-5 md:-mt-5 md:px-5 xl:-mx-6 xl:-mt-6 xl:px-6">
      <AppSegmented :model-value="activeTab" :items="procurementTabs" size="md" @update:model-value="onTabChange" />
    </div>

    <!-- 第二层：统一操作栏（订单） -->
    <div
      v-if="activeTab === 'orders'"
      class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-2"
    >
      <!-- 左侧：筛选、搜索、日期 -->
      <div class="flex flex-nowrap items-center gap-2 min-w-0">
        <div class="w-[204px] shrink-0">
          <BaseSearchInput
            data-testid="search-procurement"
            v-model="orderSearchQuery"
            :placeholder="$tv('Buscar orden...')"
          />
        </div>

        <!-- 订单专属筛选 (子Tab) -->
        <AppSegmented
          v-if="activeTab === 'orders'"
          :model-value="orderSubTab"
          :items="orderSubTabItems"
          size="sm"
          :aria-label="$tv('Estado de órdenes')"
          @update:model-value="onOrderSubTabChange"
        />

        <BaseDateRange
          v-model:start-date="orderStartDate"
          v-model:end-date="orderEndDate"
        />
      </div>

      <!-- 右侧：按钮 -->
      <div class="flex flex-wrap items-center justify-end gap-2 shrink-0 max-w-full">
        <div v-if="activeTab === 'orders' && canCreatePurchase" class="w-px h-6 bg-line mx-1"></div>

        <AppButton
          v-if="activeTab === 'orders' && canCreatePurchase"
          variant="primary"
          size="md"
          :icon="Plus"
          write-action
          @click="openCreateModal"
        >{{ tExt.newPo }}</AppButton>
      </div>
    </div>

    <!-- ================= 模块一：采购订单列表 ================= -->
    <div
      v-if="activeTab === 'orders'"
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col"
    >
      <div
        v-if="selectedOrderIds.length"
        class="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-surface-raised/60 px-4 py-2"
        data-testid="orders-selection-bar"
      >
        <span class="text-xs font-semibold text-secondary">
          {{ tExt.selected }}: <span class="font-mono font-black text-primary">{{ selectedOrderIds.length }}</span>
        </span>
        <div class="flex items-center gap-2">
          <AppButton variant="ghost" size="sm" :icon="X" @click="clearOrderSelection">
            {{ tExt.deselect }}
          </AppButton>
          <AppButton
            variant="danger-soft"
            size="sm"
            write-action
            :icon="XCircle"
            @click="batchCancelOrders"
          >
            {{ tExt.batchVoid }} ({{ selectedOrderIds.length }})
          </AppButton>
        </div>
      </div>
      <BaseTable
          embedded
          :columns="poColumns"
          :data="paginatedOrders"
          selectable
          sticky-first-column
          row-key="id"
          v-model:selected-ids="selectedOrderIds"
          min-width="min-w-[900px]"
          :max-height="selectedOrderIds.length ? 'calc(100vh - 390px)' : 'calc(100vh - 342px)'"
          fixed
          :empty-text="orderSubTab === 'current' ? tExt.emptyCurrent : tExt.emptyHistory"
          :empty-description="orderSubTab === 'current' ? $tv('Crea una nueva orden de compra o genera una desde Reabastecimiento') : $tv('Las órdenes recibidas o anuladas aparecerán aquí')"
          :empty-icon="ClipboardList"
          @row-click="openOrderModal"
        >
          <template v-if="orderSubTab === 'current' && canCreatePurchase" #empty-action>
            <AppButton size="sm" :icon="Plus" @click="openCreateModal">{{ tExt.newPo }}</AppButton>
          </template>
          <template #cell-po_no="{ row: order }">
            <span class="font-mono font-bold text-accent">{{ order.po_no }}</span>
          </template>
          <template #cell-supplier="{ row: order }">
            <span
              class="block whitespace-normal leading-snug font-bold text-primary"
              :title="getSupplierName(order.supplier_id)"
            >{{ getSupplierName(order.supplier_id) }}</span>
          </template>
          <template #cell-debt="{ row: order }">
            <span class="font-mono font-bold text-danger">
              {{ formatMoney(getSupplierDebt(order.supplier_id)) }}
            </span>
          </template>
          <template #cell-items="{ row: order }">
            <span class="text-secondary">{{ getItemsCount(order.items_json) }} SKUs</span>
          </template>
          <template #cell-status="{ row: order }">
            <div class="flex flex-col items-start gap-1">
              <StatusBadge :type="orderStatusTone(order)">
                {{ orderStatusLabel(order) }}
              </StatusBadge>
              <span
                v-if="isOrderOverdue(order)"
                class="whitespace-nowrap rounded-sm bg-danger/10 px-2 py-0.5 text-[10px] font-bold text-danger"
              >
                {{ tExt.stOverdue }}
              </span>
            </div>
          </template>
          <template #cell-payment="{ row: order }">
            <div class="flex flex-col items-start gap-1">
              <StatusBadge
                :type="order.payment_status === 'PAID' ? 'success' : order.payment_status === 'PARTIAL' ? 'warning' : 'danger'"
                dot
              >
                {{ orderPaymentStatusLabel(order.payment_status) }}
              </StatusBadge>
              <span
                v-if="orderUnpaidAmount(order) > 0"
                class="font-mono text-[10px] font-bold text-warning"
              >
                {{ $tv("Saldo") }} {{ formatMoney(orderUnpaidAmount(order)) }}
              </span>
            </div>
          </template>
          <template #cell-time="{ row: order }">
            <div class="flex flex-col leading-tight">
              <span class="font-mono text-[13px] text-primary">{{ orderDateParts(order.created_at).date }}</span>
              <span v-if="orderDateParts(order.created_at).time" class="font-mono text-[11px] text-muted">{{ orderDateParts(order.created_at).time }}</span>
            </div>
          </template>
          <template #cell-actions="{ row: order }">
            <div class="flex items-center justify-center gap-1.5" @click.stop>
              <ActionButton
                icon="Eye"
                color="blue"
                :tooltip="tExt.btnDetail"
                @click="openOrderModal(order)"
              />
              <ActionButton
                v-if="order.status === 'PENDING' && canCreatePurchase"
                icon="Pencil"
                color="blue"
                data-testid="btn-edit-order"
                :tooltip="$tv('Editar orden')"
                @click="openEditOrder(order)"
              />
              <ActionButton
                v-if="order.status === 'PENDING' && canCancelPurchase"
                icon="XCircle"
                color="rose"
                :tooltip="tExt.btnVoid"
                @click="cancelOrder(order.id)"
              />
              <ActionButton
                v-if="(order.status === 'PENDING' || order.status === 'PARTIALLY_RECEIVED') && canReceivePurchase"
                icon="PackageCheck"
                color="emerald"
                data-testid="btn-receive-order"
                :tooltip="tExt.btnReceive"
                @click="openReceiveModal(order)"
              />
              <ActionButton
                v-if="canReturnOrder(order) && canReceivePurchase"
                icon="RotateCcw"
                color="rose"
                data-testid="btn-return-order"
                :tooltip="tExt.btnReturn"
                @click="openReturnModal(order)"
              />
              <ActionButton
                v-if="canPaySupplier && order.payment_status !== 'PAID' && orderUnpaidAmount(order) > 0"
                icon="Banknote"
                color="emerald"
                data-testid="btn-pay-order"
                :tooltip="$tv('Registrar pago')"
                @click="openPaymentForOrder(order)"
              />
            </div>
          </template>
      </BaseTable>

      <!-- 分页 -->
      <div v-if="ordersTotalPages > 1">
        <BasePagination
          :currentPage="ordersCurrentPage"
          :totalPages="ordersTotalPages"
          :totalItems="displayedOrders.length"
          :infoText="`${tExt.showing} ${(ordersCurrentPage - 1) * ordersPageSize + 1} ${tExt.to} ${Math.min(ordersCurrentPage * ordersPageSize, displayedOrders.length)} ${tExt.of} ${displayedOrders.length} ${tExt.items}`"
          @change-page="ordersCurrentPage = $event"
        />
      </div>
    </div>

    <!-- 第二层：统一操作栏（补货） -->
    <div
      v-if="activeTab === 'suggestions'"
      class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-2"
    >
      <div class="flex flex-nowrap items-center gap-2 min-w-0">
        <div class="w-[204px] shrink-0">
          <BaseSearchInput
            data-testid="search-suggestions"
            v-model="orderSearchQuery"
            :placeholder="$tv('Buscar producto...')"
          />
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-end gap-2 shrink-0 max-w-full">
        <transition name="fade">
          <div
            v-if="selectedSuggestionIds.length > 0"
            class="flex items-center gap-2"
          >
            <span class="rounded-md bg-accent/10 px-2 py-1 text-xs font-bold text-accent">
              {{ tExt.selected }} {{ selectedSuggestionIds.length }}
            </span>
            <AppButton
              variant="primary"
              size="md"
              :icon="Plus"
              write-action
              @click="generatePOFromSuggestions"
            >{{ tExt.addToPo }}</AppButton>
            <AppButton variant="link" size="xs" @click="selectedSuggestionIds = []">{{ tExt.deselect }}</AppButton>
          </div>
        </transition>
      </div>
    </div>

    <!-- ================= 模块二：智能补货 ================= -->
    <ProcurementSuggestions
      v-if="activeTab === 'suggestions'"
      :tExt="tExt"
      :t="t"
      :selectedSuggestionIds="selectedSuggestionIds"
      :suggestionsCurrentPage="suggestionsCurrentPage"
      @update:suggestionsCurrentPage="suggestionsCurrentPage = $event"
      :isAllSuggestionsSelected="isAllSuggestionsSelected"
      :paginatedSuggestions="paginatedSuggestions"
      :suggestionsTotalPages="suggestionsTotalPages"
      :suggestionsPageSize="suggestionsPageSize"
      :filteredSuggestions="filteredSuggestions"
      :show-cost="canViewCost"
      @fetch-suggestions="fetchSuggestions"
      @toggle-select-all="toggleSelectAllSuggestions"
      @toggle-select="toggleSuggestionSelect"
      @open-detail="openSuggestionModal"
    />

    <!-- ================= 模块三：供应商管理 ================= -->
    <SuppliersView
      v-if="activeTab === 'suppliers'"
      v-model:search="orderSearchQuery"
      @create-po="openCreateModalForSupplier"
    />

    <SupplierPaymentModal
      v-model:visible="paymentModalVisible"
      :purchase-order="paymentTargetOrder"
      :supplier-name="paymentSupplierName"
      :supplier-debt="Number(getSupplierDebt(paymentTargetOrder?.supplier_id)) || 0"
      @paid="onOrderPaid"
    />

    <!-- 订单详情弹窗 -->
    <BaseModal
      :visible="isOrderModalVisible"
      :title="currentOrderDetail?.po_no || tExt.orderDetailTitle"
      size="2xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @close="isOrderModalVisible = false"
    >
      <template v-if="currentOrderDetail" #header-actions>
        <StatusBadge :type="orderStatusTone(currentOrderDetail)">
          {{ orderStatusLabel(currentOrderDetail) }}
        </StatusBadge>
      </template>
      <div v-if="currentOrderDetail" class="space-y-4">
        <section class="rounded-xl border border-line bg-surface-raised/50 p-4">
          <div class="grid grid-cols-2 gap-x-6 gap-y-3 text-xs">
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailSupplier }}</p>
              <p class="mt-1 font-bold text-primary">{{ getSupplierName(currentOrderDetail.supplier_id) }}</p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailStatus }}</p>
              <p class="mt-1 font-bold" :class="orderStatusTextClass(currentOrderDetail)">
                {{ orderStatusLabel(currentOrderDetail) }}
              </p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailCreated }}</p>
              <p class="mt-1 font-mono text-secondary">{{ formatDate(currentOrderDetail.created_at) }}</p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailExpected }}</p>
              <p class="mt-1 font-mono" :class="isOrderOverdue(currentOrderDetail) ? 'font-bold text-danger' : 'text-secondary'">
                {{ currentOrderDetail.expected_date ? formatDate(currentOrderDetail.expected_date) : tExt.noExpectedDate }}
              </p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailTerms }}</p>
              <p class="mt-1 font-mono text-secondary">{{ currentOrderDetail.payment_terms_days ?? 0 }} {{ $tv("días") }}</p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailInvoice }}</p>
              <p class="mt-1 font-mono text-secondary">{{ currentOrderDetail.supplier_invoice_no || "—" }}</p>
            </div>
          </div>
          <div v-if="currentOrderDetail.notes" class="mt-4 border-t border-line/70 pt-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ tExt.detailNotes }}</p>
            <p class="mt-1 whitespace-pre-wrap text-xs leading-5 text-secondary">{{ currentOrderDetail.notes }}</p>
          </div>
        </section>

        <section class="rounded-xl border border-line bg-surface p-4">
          <div class="mb-3 flex items-center justify-between">
            <p class="text-xs font-bold uppercase tracking-wider text-muted">{{ tExt.receiveProgress }}</p>
            <span class="font-mono text-xs font-bold text-accent">{{ orderProgressPercent(currentOrderDetail) }}%</span>
          </div>
          <div class="h-2 overflow-hidden rounded-full bg-surface-muted">
            <div class="h-full rounded-full bg-accent transition-all duration-500" :style="{ width: orderProgressPercent(currentOrderDetail) + '%' }"></div>
          </div>
          <div v-if="canViewCost" class="mt-3 grid grid-cols-3 gap-3 text-xs">
            <div>
              <p class="text-muted">{{ tExt.detailOrderedAmount }}</p>
              <p class="mt-1 font-mono tabular-nums font-bold text-primary">{{ formatMoney(currentOrderDetail.total_amount_usd) }}</p>
            </div>
            <div>
              <p class="text-muted">{{ tExt.detailReceivedAmount }}</p>
              <p class="mt-1 font-mono tabular-nums font-bold text-success">{{ formatMoney(orderReceivedAmount(currentOrderDetail)) }}</p>
            </div>
            <div>
              <p class="text-muted">{{ tExt.detailPending }}</p>
              <p class="mt-1 font-mono tabular-nums font-bold text-warning">{{ formatMoney(orderPendingAmount(currentOrderDetail)) }}</p>
            </div>
          </div>
          <div v-if="canViewCost" class="mt-2 grid grid-cols-3 gap-3 text-[10px] text-muted">
            <div>
              <p>{{ tExt.baseLabel }}</p>
              <p class="mt-0.5 font-mono tabular-nums font-bold text-secondary">{{ formatMoney(currentOrderDetail.base_amount_usd || 0) }}</p>
            </div>
            <div>
              <p>{{ tExt.ivaLabel }}</p>
              <p class="mt-0.5 font-mono tabular-nums font-bold text-secondary">{{ formatMoney(currentOrderDetail.iva_amount_usd || 0) }}</p>
            </div>
            <div>
              <p>{{ tExt.igtfLabel }}</p>
              <p class="mt-0.5 font-mono tabular-nums font-bold text-secondary">{{ formatMoney(currentOrderDetail.igtf_amount_usd || 0) }}</p>
            </div>
          </div>
          <div v-else class="mt-3 text-xs text-muted">
            {{ parsedDetailItems.length }} SKUs · {{ orderProgressPercent(currentOrderDetail) }}%
          </div>
          <div v-if="canViewCost && orderReceivedAmount(currentOrderDetail) > 0" class="mt-4 grid grid-cols-3 gap-3 border-t border-line/70 pt-3 text-[11px]">
            <div>
              <p class="text-muted">{{ $tv("Pagado") }}</p>
              <p class="mt-1 font-mono tabular-nums font-bold text-success">{{ formatMoney(currentOrderDetail.paid_amount_usd || 0) }}</p>
            </div>
            <div>
              <p class="text-muted">{{ $tv("Saldo") }}</p>
              <p class="mt-1 font-mono font-bold" :class="orderUnpaidAmount(currentOrderDetail) > 0 ? 'text-warning' : 'text-success'">
                {{ formatMoney(orderUnpaidAmount(currentOrderDetail)) }}
              </p>
            </div>
            <div>
              <p class="text-muted">{{ $tv("Vencimiento") }}</p>
              <p class="mt-1 font-bold text-secondary">
                {{ orderPaymentStatusLabel(currentOrderDetail.payment_status) }}
                <span v-if="currentOrderDetail.due_date" class="font-mono font-normal text-muted">· {{ formatDate(currentOrderDetail.due_date) }}</span>
              </p>
            </div>
          </div>
        </section>

        <section>
          <div class="mb-2 flex items-center justify-between">
            <h4 class="text-sm font-bold text-primary">{{ tExt.detailLines }}</h4>
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ parsedDetailItems.length }} SKUs</span>
          </div>
          <div class="overflow-hidden rounded-xl border border-line">
            <BaseTable
              embedded
              class="text-xs"
              :columns="detailLineColumns"
              :data="detailLineRows"
              row-key="__key"
              min-width="min-w-[600px]"
              :sticky-first-column="false"
              :empty-text="localize('Sin líneas')"
            >
              <template #cell-name="{ row: item }">
                <p class="font-bold text-primary">{{ item.name }}</p>
                <p class="font-mono text-[10px] text-muted">{{ item.code }} · {{ item.brand || "GENERAL" }}</p>
              </template>
              <template #cell-quantity="{ row: item }">
                <span class="font-mono tabular-nums text-secondary">{{ formatQty(item.quantity) }}</span>
              </template>
              <template #cell-received="{ row: item }">
                <span class="font-mono font-bold text-success">{{ receivedQtyForItem(currentOrderDetail, item) }}</span>
              </template>
              <template #cell-pending="{ row: item }">
                <span class="font-mono font-bold text-warning">{{ pendingQtyForItem(currentOrderDetail, item) }}</span>
              </template>
              <template #cell-subtotal="{ row: item }">
                <span class="font-mono tabular-nums text-secondary">{{ formatMoney(item.quantity * item.unit_price) }}</span>
              </template>
            </BaseTable>
          </div>
        </section>
      </div>
      <template #footer>
        <div class="flex w-full items-center justify-between gap-3">
          <AppButton variant="secondary" size="md" :icon="Printer" @click="printA4PurchaseOrder(currentOrderDetail)">
            {{ tExt.btnPrintA4 }}
          </AppButton>
          <div class="flex items-center gap-3">
            <AppButton variant="secondary" size="md" @click="isOrderModalVisible = false">{{ $tv('Cerrar') }}</AppButton>
            <AppButton
              v-if="canReturnOrder(currentOrderDetail) && canReceivePurchase"
              variant="danger-soft"
              size="md"
              :icon="rotateCcwIcon"
              write-action
              @click="openReturnModal(currentOrderDetail)"
            >
              {{ tExt.btnReturn }}
            </AppButton>
            <AppButton
              v-if="canReceiveOrder(currentOrderDetail) && canReceivePurchase"
              variant="primary"
              size="md"
              :icon="packageCheckIcon"
              write-action
              @click="openReceiveModal(currentOrderDetail)"
            >
              {{ tExt.receiveTitle }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 补货详情弹窗 -->
    <BaseModal
      :visible="isSuggestionModalVisible"
      :title="currentSuggestion?.name || tExt.suggestionDetailTitle"
      size="xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @close="isSuggestionModalVisible = false"
    >
      <div v-if="currentSuggestion" class="space-y-4">
        <section class="rounded-xl border border-line bg-surface-raised/50 p-4">
          <div class="grid grid-cols-2 gap-x-6 gap-y-3 text-xs">
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ $tv('Código') }}</p>
              <p class="mt-1 font-mono font-bold text-accent">{{ currentSuggestion.code }}</p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ $tv("Marca") }}</p>
              <p class="mt-1 font-bold text-primary">{{ currentSuggestion.brand || "GENERAL" }}</p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ $tv("Categoría") }}</p>
              <p class="mt-1 text-secondary">{{ currentSuggestion.category || "—" }}</p>
            </div>
            <div>
              <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.colStock }}</p>
              <p class="mt-1 font-mono tabular-nums font-black" :class="currentSuggestion.current_stock <= 5 ? 'text-danger' : 'text-warning'">
                {{ formatQty(currentSuggestion.current_stock) }}
              </p>
            </div>
          </div>
        </section>

        <section class="rounded-xl border border-line bg-surface p-4">
          <h4 class="mb-3 text-xs font-bold uppercase tracking-wider text-muted">{{ tExt.suggestionTitle }}</h4>
          <div class="space-y-3">
            <div class="flex items-center justify-between text-sm">
              <span class="text-secondary">{{ tExt.colSuggestQty }}</span>
              <span class="font-mono font-black text-success">+ {{ currentSuggestion.suggested_qty }}</span>
            </div>
            <div v-if="canViewCost" class="flex items-center justify-between text-sm">
              <span class="text-secondary">{{ tExt.colLastPrice }}</span>
              <span class="font-mono tabular-nums font-bold text-primary">{{ formatMoney(currentSuggestion.cost_price ?? currentSuggestion.unit_price) }}</span>
            </div>
            <div v-if="canViewCost" class="flex items-center justify-between border-t border-line pt-3 text-sm">
              <span class="font-bold text-secondary">{{ tExt.colEstCost }}</span>
              <span class="font-mono tabular-nums font-black text-accent">{{ formatMoney(currentSuggestion.estimated_cost) }}</span>
            </div>
          </div>
        </section>

        <p class="text-[11px] leading-5 text-muted">{{ tExt.suggestionSubtitle }}</p>
      </div>
      <template #footer>
        <div class="flex w-full items-center justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="isSuggestionModalVisible = false">{{ $tv('Cerrar') }}</AppButton>
          <AppButton variant="primary" size="md" :icon="Plus" write-action @click="addSuggestionToCart">
            {{ tExt.addToPo }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 新建采购单弹窗 -->
    <BaseModal
      :visible="isCreateModalVisible"
      :title="editingOrderId ? $tv('Editar orden de compra') : tExt.createPoTitle"
      size="2xl"
      :auto-focus="false"
      panel-class="max-h-[96vh] overflow-visible"
      body-class="p-3 sm:p-4 flex flex-col min-h-0"
      @update:visible="isCreateModalVisible = $event"
    >
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4 shrink-0 mb-6">
            <!-- 供应商选择：与 Inventarios 行内选择器一致的点击展开模式 -->
            <div class="relative">
              <div class="flex gap-2 items-end">
                <div
                  ref="supplierPickerRef"
                  class="relative flex-1"
                  @keydown.esc.stop.prevent="showSupplierDropdown = false"
                >
                  <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ tExt.colSupplier }}</label>
                  <button
                    ref="supplierPickerBtnRef"
                    type="button"
                    class="flex h-10 w-full items-center justify-between rounded-lg border border-line bg-surface px-3 text-left text-sm outline-none transition-colors hover:border-accent focus:border-accent"
                    :aria-expanded="showSupplierDropdown"
                    aria-haspopup="listbox"
                    @click="toggleSupplierPicker"
                  >
                    <span
                      :class="poForm.supplier_name ? 'text-primary' : 'text-muted'"
                      class="truncate"
                    >{{ poForm.supplier_name || tExt.phSupplier }}</span>
                    <ChevronDown :size="16" class="shrink-0 text-muted" />
                  </button>

                  <div
                    v-if="showSupplierDropdown"
                    class="absolute left-0 top-full z-[120] mt-1 w-full min-w-[420px] space-y-2 rounded-xl border border-line bg-surface p-2 shadow-2xl"
                  >
                    <div data-supplier-search>
                      <BaseSearchInput
                        v-model="supplierSearchQuery"
                        :placeholder="tExt.phSupplier"
                        autocomplete="off"
                      />
                    </div>
                    <div class="max-h-[320px] overflow-y-auto">
                      <button
                        v-for="sup in filteredSuppliers"
                        :key="sup.id"
                        type="button"
                        class="flex w-full flex-col items-start gap-0.5 rounded-lg border-b border-line px-3 py-2 text-left transition-colors last:border-0 hover:bg-surface-raised"
                        @mousedown.prevent
                        @click="selectSupplier(sup)"
                      >
                        <span class="w-full truncate text-sm font-bold text-primary">{{ sup.name }}</span>
                        <span
                          v-if="canViewSupplierDebt"
                          class="font-mono text-[11px] text-muted"
                        >
                          {{ tExt.colSupplierDebt }}: ${{ sup.debt_usd || 0 }}
                        </span>
                      </button>
                      <div v-if="filteredSuppliers.length === 0" class="px-3 py-4 text-center text-xs text-muted">
                        {{ tExt.noSupplierFound }}
                      </div>
                    </div>
                  </div>
                </div>
                <AppButton
                  variant="secondary"
                  size="md"
                  class="shrink-0"
                  write-action
                  @click="openSupplierModal"
                >{{ tExt.newSupBtn }}</AppButton>
              </div>
            </div>

            <!-- 单号 -->
            <div>
              <BaseInput
                v-model="poForm.po_no"
                :label="tExt.poRefLabel"
                :placeholder="tExt.poRefPlaceholder"
              />
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-5 gap-4 shrink-0 mb-4">
            <BaseInput
              v-model="poForm.expected_date"
              type="date"
              :label="tExt.expectedDateLabel"
            />
            <BaseInput
              v-model.number="poForm.payment_terms_days"
              type="number"
              min="0"
              max="365"
              :label="tExt.termsLabel"
            />
            <BaseInput
              v-model="poForm.supplier_invoice_no"
              :label="tExt.invoiceNoLabel"
              :placeholder="tExt.optional"
            />
            <BaseInput
              v-model.number="poForm.iva_amount_usd"
              type="number"
              min="0"
              step="0.01"
              :label="tExt.ivaLabel"
              :placeholder="'0.00'"
            />
            <BaseInput
              v-model.number="poForm.igtf_amount_usd"
              type="number"
              min="0"
              step="0.01"
              :label="tExt.igtfLabel"
              :placeholder="'0.00'"
            />
          </div>

          <div class="shrink-0 mb-4">
            <label class="mb-1.5 block text-xs font-bold text-muted uppercase">{{ tExt.notesLabel }}</label>
            <textarea
              v-model="poForm.notes"
              rows="2"
              :placeholder="tExt.poMetaHint"
              class="w-full resize-none rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary outline-none transition-colors placeholder:text-muted/60 focus:border-accent"
            ></textarea>
          </div>

          <div class="flex-1 flex flex-col min-h-0">
            <div
              class="flex items-center justify-between border-b border-line pb-2 shrink-0 mb-3"
            >
              <label class="block text-xs font-bold text-muted uppercase">{{
                tExt.poItemsLabel
              }}</label>
              <div class="flex items-center gap-3">
                <AppButton variant="link" size="xs" @click="$emit('navigate', 'parts')">{{ tExt.findPartLink }}</AppButton>
                <AppButton variant="secondary" size="xs" :icon="Plus" @click="addPOLine">{{ tExt.addLineBtn }}</AppButton>
              </div>
            </div>

            <div class="flex-1 overflow-y-auto space-y-3 pr-2 pb-10">
              <div
                v-for="(item, index) in poForm.items"
                :key="index"
                class="grid grid-cols-12 gap-3 items-start bg-surface-raised/50 p-3 rounded-xl border border-line/60 relative"
              >
                <div class="col-span-5 relative">
                  <div
                    @click="openPartDropdown(item)"
                    class="w-full bg-surface border border-line rounded-lg px-3 py-2 text-sm font-medium outline-none cursor-pointer flex items-center justify-between hover:border-accent transition-colors"
                  >
                    <span v-if="item.code" class="truncate text-primary"
                      >{{ item.code }} - {{ item.name }}</span
                    >
                    <span v-else class="text-muted">{{
                      tExt.searchPartPlaceholder
                    }}</span>
                    <svg
                      class="w-4 h-4 text-muted shrink-0"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        stroke-linecap="round"
                        stroke-linejoin="round"
                        stroke-width="2"
                        d="M19 9l-7 7-7-7"
                      ></path>
                    </svg>
                  </div>
                  <div
                    v-if="item.showDropdown"
                    class="absolute top-full left-0 mt-1 w-[560px] max-w-[78vw] bg-surface border border-line rounded-xl shadow-2xl z-[100] p-2 space-y-2"
                  >
                    <div data-part-search>
                      <BaseSearchInput
                        v-model="item.searchQuery"
                        :placeholder="tExt.searchPartDropdown"
                      />
                    </div>
                    <div class="max-h-[320px] overflow-y-auto space-y-1">
                      <div
                        v-for="p in getFilteredParts(item.searchQuery)"
                        :key="p.id"
                        @click="selectPartForItem(item, p)"
                        class="p-2 rounded-lg hover:bg-accent/10 hover:bg-surface-raised cursor-pointer transition-colors border hover:border-transparent"
                      >
                        <div class="text-sm font-bold text-primary">
                          {{ p.code }} - {{ p.name }}
                        </div>
                        <div class="text-[10px] text-muted font-mono">
                          {{ tExt.stockLabel }}: {{ formatQty(p.stock) }} |
                          {{ tExt.lastPriceLabel }}: ${{ p.cost_price || 0 }}
                        </div>
                      </div>
                      <div
                        v-if="getFilteredParts(item.searchQuery).length === 0"
                        class="text-center py-4 text-xs text-muted"
                      >
                        {{ tExt.noPartFound }}
                      </div>
                    </div>
                    <div class="border-t border-line/60 pt-1">
                      <button
                        type="button"
                        data-testid="po-open-bulk-create"
                        class="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs font-bold text-accent transition-colors hover:bg-accent/10"
                        @click.stop="openBulkFromLine(item, index)"
                      >
                        <PackagePlus :size="14" class="shrink-0" />
                        <span class="min-w-0 flex-1 truncate">
                          {{ $tv("Crear producto en lote") }}
                          <span v-if="item.searchQuery" class="font-mono text-[10px] font-semibold text-muted">“{{ item.searchQuery }}”</span>
                        </span>
                      </button>
                    </div>
                  </div>
                </div>

                <div class="col-span-2">
                  <BaseInput
                    v-model.number="item.quantity"
                    type="number"
                    :min="lineAllowsDecimal(item) ? '0.001' : '1'"
                    :step="qtyStep(lineAllowsDecimal(item))"
                    :inputmode="lineAllowsDecimal(item) ? 'decimal' : 'numeric'"
                    :placeholder="tExt.qtyLabel"
                  />
                </div>

                <div class="col-span-2">
                  <BaseInput
                    v-model.number="item.unit_price"
                    type="number"
                    step="0.01"
                    min="0"
                    :placeholder="tExt.priceLabel"
                  />
                </div>

                <div
                  class="col-span-2 text-right font-mono tabular-nums font-bold text-primary mt-2"
                >
                  {{ formatMoney((item.quantity || 0) * (item.unit_price || 0))
                  }}
                </div>
                <div class="col-span-1 text-center mt-2">
                  <AppButton
                    variant="danger-soft"
                    size="xs"
                    icon-only
                    write-action
                    :icon="Trash2"
                    :tooltip="$tv('Quitar línea')"
                    @click="removePOLine(index)"
                  />
                </div>
              </div>
            </div>
          </div>
      <template #footer>
        <div class="flex w-full items-center justify-between gap-4">
          <div class="text-sm text-secondary">
            {{ tExt.poTotalLabel }}:
            <span class="font-mono tabular-nums text-secondary">{{ formatMoney(poSubtotalAmount) }}</span>
            <span class="text-muted mx-1">+ IVA + IGTF</span>
            <span class="font-black text-accent text-xl font-mono tabular-nums ml-1">{{ formatMoney(totalPOAmount) }}</span>
          </div>
          <div class="flex items-center gap-3">
            <AppButton variant="secondary" size="md" @click="isCreateModalVisible = false">
              {{ $tv("Cancelar") }}
            </AppButton>
            <AppButton variant="primary" size="md" write-action data-kb-submit :loading="isSubmittingPO" @click="submitPO">
              {{ isSubmittingPO ? tExt.creating : tExt.createPoBtn }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 新建供应商弹窗 -->
    <BaseModal
      :visible="isSupplierModalVisible"
      :title="tExt.newSupTitle"
      size="xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @update:visible="isSupplierModalVisible = $event"
    >
      <SupplierFormFields v-model="newSupplierForm" />

      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="isSupplierModalVisible = false">
            {{ t.common.cancel || "Cancelar" }}
          </AppButton>
          <AppButton variant="primary" size="md" write-action data-kb-submit :loading="isSavingSupplier" @click="saveNewSupplier">
            {{ tExt.saveSupBtn }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 部分收货弹窗 -->
    <BaseModal
      :visible="isReceiveModalVisible"
      :title="tExt.receiveTitle"
      size="2xl"
      :auto-focus="false"
      panel-class="max-h-[96vh]"
      body-class="p-3 sm:p-4 flex flex-col min-h-0"
      @update:visible="isReceiveModalVisible = $event"
    >
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised/50 px-4 py-3">
        <div>
          <p class="font-mono text-sm font-bold text-accent">{{ receiveOrderRef?.po_no }}</p>
          <p class="mt-1 text-xs text-muted">{{ getSupplierName(receiveOrderRef?.supplier_id) }}</p>
        </div>
        <div class="text-right">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ canViewCost ? tExt.receiveTotal : tExt.receiveNow }}</p>
          <p class="font-mono tabular-nums text-xl font-black text-accent">{{ canViewCost ? formatMoney(receiveAmount) : `${formatQty(receiveQtyTotal)} / ${formatQty(receivePendingTotal)}` }}</p>
        </div>
      </div>

      <p class="mb-4 shrink-0 text-xs leading-5 text-muted">{{ tExt.receiveSubtitle }}</p>

      <BaseTable
        fill
        embedded
        class="rounded-xl border border-line text-xs"
        :columns="receiveColumns"
        :data="receiveLines"
        row-key="key"
        min-width="min-w-[720px]"
        :sticky-first-column="false"
        :empty-text="localize('Sin líneas')"
      >
        <template #cell-product="{ row: line }">
          <p class="font-bold text-primary">{{ line.name }}</p>
          <p class="font-mono text-[10px] text-muted">{{ line.code }} · {{ line.brand }}</p>
        </template>
        <template #cell-quantity="{ row: line }">
          <span class="font-mono tabular-nums text-secondary">{{ formatQty(line.quantity) }}</span>
        </template>
        <template #cell-received="{ row: line }">
          <span class="font-mono font-bold tabular-nums text-success">{{ formatQty(line.received) }}</span>
        </template>
        <template #cell-pending="{ row: line }">
          <span class="font-mono font-bold tabular-nums text-warning">{{ formatQty(line.pending) }}</span>
        </template>
        <template #cell-receive_now="{ row: line }">
          <div class="mx-auto w-24" data-receive-qty>
            <BaseInput
              v-model.number="line.receive_qty"
              type="number"
              min="0"
              :step="qtyStep(Boolean(line.base_unit_allows_decimal))"
              :inputmode="line.base_unit_allows_decimal ? 'decimal' : 'numeric'"
              :max="line.pending"
              :disabled="line.pending === 0"
              class="text-center"
            />
            <p v-if="line.receive_qty > line.pending" class="mt-1 text-[10px] font-bold text-danger">
              {{ tExt.receiveExcess }}
            </p>
          </div>
        </template>
      </BaseTable>

      <template #footer>
        <div class="flex w-full flex-wrap items-center justify-between gap-3">
          <p class="text-xs text-muted">
            {{ formatQty(receivePendingTotal) }} {{ tExt.pendingQty }}
          </p>
          <div class="flex items-center gap-3">
            <AppButton variant="secondary" size="md" :disabled="!receiveHasPending" @click="fillReceiveAll">
              {{ tExt.receiveAll }}
            </AppButton>
            <AppButton variant="secondary" size="md" @click="isReceiveModalVisible = false">
              {{ $tv("Cancelar") }}
            </AppButton>
            <AppButton
              variant="primary"
              size="md"
              data-testid="btn-confirm-receive"
              data-kb-submit
              :icon="packageCheckIcon"
              write-action
              :loading="isReceiving"
              :disabled="!receivePayloadValid"
              @click="submitReceive()"
            >
              {{ isReceiving ? tExt.receiving : tExt.receiveConfirm }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 采购价异常确认 / 管理员授权 -->
    <ApprovalPasswordModal
      :visible="priceAnomalyVisible"
      :title="$tv('Precio de compra anormal')"
      :message="priceAnomalyMessage"
      :require-password="priceAnomalyRequiresAdmin"
      :confirm-text="priceAnomalyRequiresAdmin ? $tv('Autorizar recepción') : $tv('Continuar')"
      :cancel-text="$tv('Cancelar')"
      :loading="isReceiving"
      :error="priceAnomalyError"
      @cancel="closePriceAnomaly"
      @confirm="handlePriceAnomalyConfirm"
    />

    <!-- 采购退货弹窗 -->
    <BaseModal
      :visible="isReturnModalVisible"
      :title="tExt.returnTitle"
      size="2xl"
      :auto-focus="false"
      panel-class="max-h-[96vh]"
      body-class="p-3 sm:p-4 flex flex-col min-h-0"
      @update:visible="isReturnModalVisible = $event"
    >
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised/50 px-4 py-3">
        <div>
          <p class="font-mono text-sm font-bold text-accent">{{ returnOrderRef?.po_no }}</p>
          <p class="mt-1 text-xs text-muted">{{ getSupplierName(returnOrderRef?.supplier_id) }}</p>
        </div>
        <div class="text-right">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ canViewCost ? tExt.returnTotal : tExt.returnQty }}</p>
          <p class="font-mono tabular-nums text-xl font-black text-danger">{{ canViewCost ? formatMoney(returnAmount) : `${formatQty(returnQtyTotal)} / ${formatQty(returnAvailableTotal)}` }}</p>
        </div>
      </div>

      <p class="mb-4 shrink-0 text-xs leading-5 text-muted">{{ tExt.returnSubtitle }}</p>

      <div class="mb-4 shrink-0">
        <BaseInput
          v-model="returnReason"
          :label="tExt.returnReasonLabel"
          :placeholder="tExt.returnReasonPlaceholder"
        />
      </div>

      <BaseTable
        fill
        embedded
        class="rounded-xl border border-line text-xs"
        :columns="returnColumns"
        :data="returnLines"
        row-key="key"
        min-width="min-w-[680px]"
        :sticky-first-column="false"
        :empty-text="localize('Sin líneas')"
      >
        <template #cell-product="{ row: line }">
          <p class="font-bold text-primary">{{ line.name }}</p>
          <p class="font-mono text-[10px] text-muted">{{ line.code }} · {{ line.brand }}</p>
        </template>
        <template #cell-quantity="{ row: line }">
          <span class="font-mono tabular-nums text-secondary">{{ formatQty(line.quantity) }}</span>
        </template>
        <template #cell-received="{ row: line }">
          <span class="font-mono font-bold tabular-nums text-success">{{ formatQty(line.received) }}</span>
        </template>
        <template #cell-return_qty="{ row: line }">
          <div class="mx-auto w-24" data-return-qty>
            <BaseInput
              v-model.number="line.return_qty"
              type="number"
              min="0"
              :step="qtyStep(Boolean(line.base_unit_allows_decimal))"
              :inputmode="line.base_unit_allows_decimal ? 'decimal' : 'numeric'"
              :max="line.received"
              :disabled="line.received === 0"
              class="text-center"
            />
            <p v-if="line.return_qty > line.received" class="mt-1 text-[10px] font-bold text-danger">
              {{ tExt.returnExcess }}
            </p>
          </div>
        </template>
      </BaseTable>

      <template #footer>
        <div class="flex w-full flex-wrap items-center justify-between gap-3">
          <p class="text-xs text-muted">
            {{ formatQty(returnAvailableTotal) }} {{ tExt.detailReceived }}
          </p>
          <div class="flex items-center gap-3">
            <AppButton variant="secondary" size="md" :disabled="returnAvailableTotal <= 0" @click="fillReturnAll">
              {{ tExt.returnAll }}
            </AppButton>
            <AppButton variant="secondary" size="md" @click="isReturnModalVisible = false">
              {{ $tv("Cancelar") }}
            </AppButton>
            <AppButton
              variant="danger"
              size="md"
              data-testid="btn-confirm-return"
              data-kb-submit
              :icon="rotateCcwIcon"
              write-action
              :loading="isReturning"
              :disabled="!returnPayloadValid"
              @click="submitReturn"
            >
              {{ isReturning ? tExt.returning : tExt.returnConfirm }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 确认弹窗 -->
    <ConfirmDialog
      write-action
      :visible="isConfirmVisible"
      :title="confirmTitle"
      :message="confirmMessage"
      :cancel-text="t.value?.common?.cancel || 'Cancel'"
      :confirm-text="tExt.confirmBtn"
      @cancel="isConfirmVisible = false"
      @confirm="executeConfirm"
    />
  </div>

  <PdfPreviewModal
    v-model:visible="pdfPreviewVisible"
    :src="pdfPreviewUrl"
    :title="pdfPreviewTitle"
    :filename="pdfPreviewName"
  />

  <BulkCreateProductsModal
    v-model:visible="bulkCreateVisible"
    :existing-parts="partsList"
    :initial-rows="bulkCreateInitialRows"
    :context="bulkCreateContext"
    :source-name="$tv('Productos faltantes de la orden')"
    @created="handleBulkCreated"
  />
</template>

<script setup>
import { pdfPaperQuery } from "../utils/print/pdfPaper";
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from "vue";
import {
  Package,
  XCircle,
  Trash2,
  Printer,
  Plus,
  ShoppingCart,
  Zap,
  CheckCircle2,
  FileText,
  Building2,
  ClipboardList,
  PackageCheck,
  PackagePlus,
  RotateCcw,
  ChevronDown,
  X,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { useInventory } from "../composables/useInventory";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch, readApiError } from "../utils/api";
import ApprovalPasswordModal from "./ApprovalPasswordModal.vue";
import SuppliersView from "./SuppliersView.vue";
import SupplierFormFields from "./procurement/SupplierFormFields.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import ActionButton from "./ui/ActionButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import StatusBadge from "./ui/StatusBadge.vue";
import BasePagination from "./ui/BasePagination.vue";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import BaseModal from "./ui/BaseModal.vue";
import { formatMoney, formatPercent } from "../utils/money";
import { formatQty, qtyStep, normalizeQty } from "../utils/quantity";
import ProcurementSuggestions from "./procurement/ProcurementSuggestions.vue";
import BulkCreateProductsModal from "./parts/BulkCreateProductsModal.vue";
import SupplierPaymentModal from "./procurement/SupplierPaymentModal.vue";
import { notifyInventoryChanged } from "../composables/useInventorySync";
import {
  parsePurchaseItems,
  purchaseItemKey,
  receivedPurchaseQty,
  pendingPurchaseQty,
  purchaseReceivedAmount,
  purchasePendingAmount,
  purchaseUnpaidAmount,
  purchaseProgressPercent,
  purchaseItemsCount,
  formatProcurementDate,
} from "../utils/procurementFormat";

const packageCheckIcon = PackageCheck;
const rotateCcwIcon = RotateCcw;

const { t } = useI18n();
const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canViewCost = hasPermission("data:cost_view");
const canViewSupplierDebt = computed(
  () => hasPermission("procurement:pay") || hasPermission("financial:view"),
);
const canCreatePurchase = hasPermission("procurement:create") && canViewCost;
const canCancelPurchase = hasPermission("procurement:cancel");
const canReceivePurchase = hasPermission("procurement:receive");
const canPaySupplier = hasPermission("procurement:pay");
const { partsList, fetchParts, bcvRate } = useInventory();

const emit = defineEmits(["navigate"]);

const tExt = computed(() => {
  return localize({
    tabOrders: "Órdenes de Compra",
    tabSuggestions: "Reabastecimiento",
    tabSuppliers: "Proveedores",
    newPo: "Nueva Orden",
    subTabCurrent: "Pendientes",
    subTabHistory: "Historial",
    selected: "Seleccionados",
    batchVoid: "Anular Lote",
    deselect: "Deseleccionar",
    colPoNo: "Nro. Orden",
    colSupplier: "Proveedor",
    colSupplierDebt: "Deuda Proveedor",
    colItems: "Detalle",
    colStatus: "Estado",
    colDelivery: "Entrega",
    colPayment: "Pago",
    colTime: "Fecha",
    actions: "Acciones",
  emptyCurrent: "No hay órdenes pendientes",
    emptyHistory: "No hay historial de órdenes",
    stReceived: "Cargado al inventario",
    stPending: "Pendiente",
    stPartial: "Parcialmente recibida",
    stOverdue: "Vencida",
    stCancelled: "Anulado",
    btnDetail: "Detalle",
    btnVoid: "Anular",
    btnReceive: "Entrada de mercancía",
    showing: "Mostrando",
    to: "a",
    of: "de",
    items: "registros",
    jumpTo: "Ir a",
    page: "Página",
    jumpBtn: "Ir",
    prevPage: localize("Anterior"),
    nextPage: localize("Siguiente"),
    suggestionTitle: "Sugerencias de Reabastecimiento",
    suggestionSubtitle: "Sistema filtra productos con stock menor a 5",
    addToPo: "Añadir a Orden",
    colPart: "Producto",
    colStock: "Stock Actual",
    colSuggestQty: "Cant. Sugerida",
    colLastPrice: "Último Costo",
    colEstCost: "Costo Estimado",
    searchOrderSupplier: "Buscar orden/proveedor...",
    colUnitPrice: "P. Unitario (USD)",
    colSubtotal: "Subtotal (USD)",
    emptySuggestion: "¡Stock saludable, no hay sugerencias!",
    unit: "uds",
    suggestions: "sugerencias",
    orderDetailTitle: "Detalle de Orden",
    totalAmount: "Costo Total",
    suggestionDetailTitle: "Detalle de Reabastecimiento",
    createPoTitle: "Nueva Orden de Compra (PO)",
    expectedDateLabel: "Fecha estimada de llegada",
    termsLabel: "Días de crédito",
    invoiceNoLabel: "Nro. Factura Proveedor",
    ivaLabel: "IVA (USD)",
    igtfLabel: "IGTF (USD)",
    baseLabel: "Base (USD)",
    rifLabel: "RIF / C.I.",
    notesLabel: "Notas",
    poMetaHint: "Opcional: estos datos se guardan con la orden y se usan al recibir.",
    phSupplier: "Buscar o seleccionar proveedor...",
    noSupplierFound: 'No encontrado, use "+Nuevo"',
    newSupBtn: "Nuevo",
    poRefLabel: "Nro. de Orden (Ref)",
    poRefPlaceholder: "Dejar vacío para autogenerar",
    poItemsLabel: "Detalle de Productos",
    findPartLink: "¿No encuentra? Ir a inventario",
    addLineBtn: "Añadir línea",
    searchPartPlaceholder: "Buscar y seleccionar...",
    searchPartDropdown: "Buscar por código o nombre...",
    stockLabel: "Stock",
    lastPriceLabel: "Costo",
    noPartFound: "No se encontraron productos",
    qtyLabel: "Cantidad",
    priceLabel: "Precio Costo",
    poTotalLabel: "Costo Total",
    creating: "Creando...",
    createPoBtn: "Confirmar Orden",
    newSupTitle: "Nuevo Proveedor",
    contactLabel: "Contacto",
    phoneLabel: "Teléfono",
    addressLabel: "Dirección",
    optional: "Opcional",
    phContact: "Ej: Juan",
    phPhone: "Ej: +58 412...",
    saving: "Guardando...",
    saveSupBtn: "Guardar Proveedor",
    confirmBtn: "Confirmar",
    btnPrintA4: "Imprimir A4",
    confirmVoidTitle: "Confirmar Anulación",
    confirmVoidMsg: "¿Anular esta orden? No se puede deshacer.",
    confirmReceiveTitle: "Confirmar carga de inventario",
    confirmReceiveMsg: "¿Confirmar carga de inventario? El inventario aumentará.",
    receiveTitle: "Recibir mercancía",
    receiveSubtitle: "Indique la cantidad real recibida. Solo se cargará al inventario lo que registre aquí.",
    receiveAll: "Recibir todo",
    receiveConfirm: "Confirmar recepción",
    receiving: "Procesando...",
    orderedQty: "Ordenado",
    receivedQty: "Recibido",
    pendingQty: "Pendiente por recibir",
    receiveNow: "Recibir ahora",
    receiveTotal: "Total a recibir",
    receiveProgress: "Progreso de recepción",
    receiveNothing: "Nada pendiente por recibir",
    receiveExcess: "La cantidad no puede superar lo pendiente",
    receiveSuccess: "Recepción registrada",
    receivePartialSuccess: "Recepción parcial registrada",
    detailOverview: "Resumen de la orden",
    detailLines: "Productos",
    detailReceived: "Recibido",
    detailPending: "Pendiente por recibir",
    detailProgress: "Progreso",
    detailExpected: "Llegada estimada",
    detailTerms: "Días de crédito",
    detailInvoice: "Factura proveedor",
    detailNotes: "Notas",
    detailPayment: "Estado de pago",
    payPaid: "Pagado",
    payPartial: "Pago parcial",
    payUnpaid: "Sin pagar",
    detailCreated: "Creada",
    detailReceivedAt: "Última recepción",
    detailReceivedAmount: "Monto recibido",
    detailOrderedAmount: "Monto ordenado",
    detailSupplier: "Proveedor",
    detailStatus: "Estado",
    overdueShort: "Vencida",
    noExpectedDate: "Sin fecha",
    toastNoName: "Ingrese el nombre del proveedor",
    toastSupCreated: "Proveedor creado",
    toastOrderVoided: "Orden anulada",
    toastReceiveSuccess: "Entrada de mercancía exitosa",
    toastPoCreated: "Orden creada",
    toastBatchVoided: "Anulados",
    btnReturn: "Devolver mercancía",
    returnTitle: "Devolución de compra",
    returnSubtitle: "Indique la cantidad a devolver al proveedor. Se descontará del inventario y de la cuenta por pagar.",
    returnQty: "Devolver ahora",
    returnAll: "Devolver todo",
    returnReasonLabel: "Motivo (Opcional)",
    returnReasonPlaceholder: "Ej: mercancía dañada o equivocada",
    returnTotal: "Total a descontar",
    returnConfirm: "Confirmar devolución",
    returning: "Procesando...",
    returnExcess: "No puede superar lo recibido",
    returnSuccess: "Devolución registrada",
  });
});

const rootRef = ref(null);

// 切换一级页签 / 二级页签后把光标落到该页第一个输入框（与 Inventario 各页一致）：
// 订单→搜索订单、供应商→搜索供应商、补货→搜索补货商品。
const focusFirstField = () => {
  const el = rootRef.value?.querySelector(
    'input:not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([disabled]):not([readonly]), textarea, select',
  );
  el?.focus({ preventScroll: true });
};

const activeTab = ref("orders");
const orderSearchQuery = ref("");
const orderStartDate = ref("");
const orderEndDate = ref("");
const ordersList = ref([]);
const suppliersList = ref([]);

// 订单状态与分页
const orderSubTab = ref("current");

const orderSubTabItems = computed(() => [
  { value: "current", label: tExt.value.subTabCurrent },
  { value: "history", label: tExt.value.subTabHistory },
]);

const onOrderSubTabChange = (v) => {
  orderSubTab.value = v;
  resetOrderPagination();
  clearOrderSelection();
  nextTick(() => focusFirstField());
};
const selectedOrderIds = ref([]);
const ordersCurrentPage = ref(1);
const ordersPageSize = 10;
const jumpOrdersPageInput = ref(1);

const displayedOrders = computed(() => {
  let result = ordersList.value;

  // 1. 子Tab过滤
  if (orderSubTab.value === "current") {
    result = result.filter(
      (o) => o.status === "PENDING" || o.status === "PARTIALLY_RECEIVED",
    );
  } else {
    result = result.filter(
      (o) => o.status === "RECEIVED" || o.status === "CANCELLED",
    );
  }

  // 2. 搜索词过滤 (单号或供应商名)
  const q = orderSearchQuery.value?.toLowerCase() || "";
  if (q) {
    result = result.filter(
      (o) =>
        o.po_no?.toLowerCase().includes(q) ||
        o.supplier_name?.toLowerCase().includes(q) ||
        (o.supplier && o.supplier.toLowerCase().includes(q)),
    );
  }

  // 3. 日期过滤
  if (orderStartDate.value)
    result = result.filter(
      (o) => o.created_at && o.created_at.slice(0, 10) >= orderStartDate.value,
    );
  if (orderEndDate.value)
    result = result.filter(
      (o) => o.created_at && o.created_at.slice(0, 10) <= orderEndDate.value,
    );

  return result;
});

const displayedSuppliers = computed(() => {
  let result = suppliersList.value || [];
  const q = orderSearchQuery.value?.toLowerCase() || "";
  if (q) {
    result = result.filter(
      (s) =>
        s.name?.toLowerCase().includes(q) ||
        s.contact_person?.toLowerCase().includes(q) ||
        s.phone?.includes(q),
    );
  }
  // 供应商数据通常没有精确的创建日期，这里我们暂时跳过日期过滤，或者如果后端有 created_at 可以加上
  return result;
});

const ordersTotalPages = computed(
  () => Math.ceil(displayedOrders.value.length / ordersPageSize) || 1,
);
const paginatedOrders = computed(() => {
  const start = (ordersCurrentPage.value - 1) * ordersPageSize;
  return displayedOrders.value.slice(start, start + ordersPageSize);
});

// 列宽已按实际内容测过：订单号/日期/状态/按钮一列一行，不再折成两三行。
// 供应商列不设固定宽，吃掉剩余空间；超长时表格横向滚动而不是把字挤碎。
const poColumns = computed(() => [
  { key: "po_no", label: tExt.value.colPoNo, headerClass: "px-2.5 w-[136px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "supplier", label: tExt.value.colSupplier, headerClass: "px-2.5", cellClass: "px-2.5 min-w-0" },
  ...(canViewSupplierDebt.value
    ? [{
        key: "debt",
        label: tExt.value.colSupplierDebt,
        align: "right",
        headerClass: "px-2.5 text-right w-[110px] leading-tight whitespace-normal",
        cellClass: "px-2.5 whitespace-nowrap text-danger font-semibold",
      }]
    : []),
  { key: "items", label: tExt.value.colItems, headerClass: "px-2.5 w-[68px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "status", label: tExt.value.colDelivery, headerClass: "px-2.5 w-[164px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "payment", label: tExt.value.colPayment, headerClass: "px-2.5 w-[120px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "time", label: tExt.value.colTime, headerClass: "px-2.5 w-[102px]", cellClass: "px-2.5 whitespace-nowrap" },
  {
    key: "actions",
    label: tExt.value.actions,
    align: "center",
    headerClass: "px-2.5 text-center w-[150px]",
    cellClass: "px-2.5 text-center whitespace-nowrap",
  },
]);

const resetOrderPagination = () => {
  ordersCurrentPage.value = 1;
  jumpOrdersPageInput.value = 1;
};

const handleJumpOrdersPage = () => {
  let target = parseInt(jumpOrdersPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > ordersTotalPages.value) target = ordersTotalPages.value;
  ordersCurrentPage.value = target;
};

const isAllOrdersSelected = computed(() => {
  if (paginatedOrders.value.length === 0) return false;
  return paginatedOrders.value.every((o) =>
    selectedOrderIds.value.includes(o.id),
  );
});

const toggleSelectAllOrders = (e) => {
  if (e.target.checked) {
    const currentIds = paginatedOrders.value.map((o) => o.id);
    selectedOrderIds.value = Array.from(
      new Set([...selectedOrderIds.value, ...currentIds]),
    );
  } else {
    const currentIds = paginatedOrders.value.map((o) => o.id);
    selectedOrderIds.value = selectedOrderIds.value.filter(
      (id) => !currentIds.includes(id),
    );
  }
};

const toggleSelectOrder = (order) => {
  if (selectedOrderIds.value.includes(order.id)) {
    selectedOrderIds.value = selectedOrderIds.value.filter(
      (id) => id !== order.id,
    );
  } else {
    selectedOrderIds.value.push(order.id);
  }
};

const clearOrderSelection = () => {
  selectedOrderIds.value = [];
};

watch(ordersCurrentPage, (val) => {
  jumpOrdersPageInput.value = val;
});

const batchCancelOrders = () => {
  const pendingIds = selectedOrderIds.value.filter((id) => {
    const order = ordersList.value.find((o) => o.id === id);
    return order && order.status === "PENDING";
  });
  if (pendingIds.length === 0)
    return showToast("" + tExt.value.emptyCurrent);
  showConfirm(
    tExt.value.confirmVoidTitle,
    tExt.value.confirmVoidMsg,
    async () => {
      let successCount = 0;
      for (const id of pendingIds) {
        try {
          const res = await apiFetch(`/api/purchase-orders/${id}/cancel`, {
            method: "PUT",
          });
          if (res.ok) successCount++;
        } catch (e) {}
      }
      showToast(`${tExt.value.toastBatchVoided} ${successCount}`);
      selectedOrderIds.value = [];
      fetchOrders();
    },
  );
};

// 智能补货状态与分页
const suggestionsList = ref([]);
const selectedSuggestionIds = ref([]);
const suggestionsCurrentPage = ref(1);
const suggestionsPageSize = 10;

const filteredSuggestions = computed(() => {
  const query = orderSearchQuery.value.trim().toLowerCase();
  if (!query) return suggestionsList.value;
  return suggestionsList.value.filter(
    (item) =>
      item.code?.toLowerCase().includes(query) ||
      item.name?.toLowerCase().includes(query) ||
      item.brand?.toLowerCase().includes(query),
  );
});
const suggestionsTotalPages = computed(
  () => Math.ceil(filteredSuggestions.value.length / suggestionsPageSize) || 1,
);
const paginatedSuggestions = computed(() => {
  const start = (suggestionsCurrentPage.value - 1) * suggestionsPageSize;
  return filteredSuggestions.value.slice(start, start + suggestionsPageSize);
});

const resetSuggestionPagination = () => {
  suggestionsCurrentPage.value = 1;
};

watch(orderSearchQuery, () => {
  if (activeTab.value === "suggestions") resetSuggestionPagination();
});

const isAllSuggestionsSelected = computed(() => {
  if (paginatedSuggestions.value.length === 0) return false;
  return paginatedSuggestions.value.every((item) =>
    selectedSuggestionIds.value.includes(item.code),
  );
});

const toggleSelectAllSuggestions = (e) => {
  if (e.target.checked) {
    const currentCodes = paginatedSuggestions.value.map((item) => item.code);
    selectedSuggestionIds.value = Array.from(
      new Set([...selectedSuggestionIds.value, ...currentCodes]),
    );
  } else {
    const currentCodes = paginatedSuggestions.value.map((item) => item.code);
    selectedSuggestionIds.value = selectedSuggestionIds.value.filter(
      (code) => !currentCodes.includes(code),
    );
  }
};

const toggleSuggestionSelect = (code) => {
  if (selectedSuggestionIds.value.includes(code))
    selectedSuggestionIds.value = selectedSuggestionIds.value.filter(
      (id) => id !== code,
    );
  else selectedSuggestionIds.value.push(code);
};

// 详情弹窗与表单弹窗状态
const isOrderModalVisible = ref(false);
const currentOrderDetail = ref(null);

const isSuggestionModalVisible = ref(false);
const currentSuggestion = ref(null);

const isCreateModalVisible = ref(false);
const isSubmittingPO = ref(false);
const editingOrderId = ref(null);
const poForm = ref({
  supplier_name: "",
  po_no: "",
  expected_date: "",
  payment_terms_days: 30,
  supplier_invoice_no: "",
  iva_amount_usd: 0,
  igtf_amount_usd: 0,
  notes: "",
  items: [],
});
const showSupplierDropdown = ref(false);
const supplierSearchQuery = ref("");
const supplierPickerRef = ref(null);
const supplierPickerBtnRef = ref(null);

const procurementTabs = computed(() => [
  { value: "suppliers", label: tExt.value.tabSuppliers, testId: "tab-suppliers" },
  { value: "orders", label: tExt.value.tabOrders, testId: "tab-orders" },
  { value: "suggestions", label: tExt.value.tabSuggestions, testId: "tab-suggestions" },
]);

// 切换 tab 时保留原来的分页重置行为
const onTabChange = (value) => {
  if (value === activeTab.value) return;
  activeTab.value = value;
  // 各 tab 独立检索，切换时清空共享搜索，避免上一页的过滤词污染下一页
  orderSearchQuery.value = "";
  if (value === "orders") resetOrderPagination();
  if (value === "suggestions") resetSuggestionPagination();
  nextTick(() => focusFirstField());
};

const isSupplierModalVisible = ref(false);
const isSavingSupplier = ref(false);
const newSupplierForm = ref({
  name: "",
  contact_person: "",
  phone: "",
  rif_or_cedula: "",
  address: "",
  payment_terms: 30,
  credit_limit: 5000,
});

const isConfirmVisible = ref(false);
const confirmTitle = ref("");
const confirmMessage = ref("");
let confirmCallback = null;

const showConfirm = (title, message, action) => {
  confirmTitle.value = title;
  confirmMessage.value = message;
  confirmCallback = action;
  isConfirmVisible.value = true;
};

const executeConfirm = async () => {
  if (confirmCallback) await confirmCallback();
  isConfirmVisible.value = false;
};

const handleKeydown = (e) => {
  if (e.key === "Escape") {
    if (showSupplierDropdown.value) {
      showSupplierDropdown.value = false;
      return;
    }
    if (isConfirmVisible.value) isConfirmVisible.value = false;
    else if (isReturnModalVisible.value) isReturnModalVisible.value = false;
    else if (isSupplierModalVisible.value) isSupplierModalVisible.value = false;
    else if (isCreateModalVisible.value) isCreateModalVisible.value = false;
  }
};

const openOrderModal = (order) => {
  currentOrderDetail.value = order;
  isOrderModalVisible.value = true;
};

const openSuggestionModal = (item) => {
  currentSuggestion.value = item;
  isSuggestionModalVisible.value = true;
};

const addSuggestionToCart = () => {
  if (!currentSuggestion.value) return;
  if (!selectedSuggestionIds.value.includes(currentSuggestion.value.code)) {
    selectedSuggestionIds.value.push(currentSuggestion.value.code);
  }
  isSuggestionModalVisible.value = false;
  showToast("" + tExt.value.addToPo);
};

const parsedDetailItems = computed(() => parseItems(currentOrderDetail.value));

const detailLineColumns = computed(() => {
  const cols = [
    { key: "name", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3" },
    { key: "quantity", label: tExt.value.orderedQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
    { key: "received", label: tExt.value.detailReceived, align: "center", headerClass: "px-3", cellClass: "px-3" },
    { key: "pending", label: tExt.value.detailPending, align: "center", headerClass: "px-3", cellClass: "px-3" },
  ];
  if (canViewCost) {
    cols.push({ key: "subtotal", label: localize("Subtotal"), align: "right", headerClass: "px-3", cellClass: "px-3" });
  }
  return cols;
});

const detailLineRows = computed(() =>
  parsedDetailItems.value.map((item, index) => ({ ...item, __key: `line-${index}` })),
);

const receiveColumns = computed(() => [
  { key: "product", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "quantity", label: tExt.value.orderedQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "received", label: tExt.value.detailReceived, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "pending", label: tExt.value.detailPending, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "receive_now", label: tExt.value.receiveNow, align: "center", headerClass: "px-3", cellClass: "px-3" },
]);

const returnColumns = computed(() => [
  { key: "product", label: localize("Producto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "quantity", label: tExt.value.orderedQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "received", label: tExt.value.detailReceived, align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "return_qty", label: tExt.value.returnQty, align: "center", headerClass: "px-3", cellClass: "px-3" },
]);

const parseItems = (order) => parsePurchaseItems(order);

const isReceiveModalVisible = ref(false);
const receiveOrderRef = ref(null);
const receiveLines = ref([]);
const priceAnomalyVisible = ref(false);
const priceAnomalyItems = ref([]);
const priceAnomalyRequiresAdmin = ref(false);
const priceAnomalyError = ref("");
const priceAnomalyHeader = ref("");
const isReceiving = ref(false);
const receiveRequestId = ref("");
const makeReceiveRequestId = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `receive-${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

const receivedQtyForItem = (order, item) =>
  receivedPurchaseQty(order, item);

const pendingQtyForItem = (order, item) =>
  pendingPurchaseQty(order, item);

const orderReceivedAmount = (order) => purchaseReceivedAmount(order);

const orderPendingAmount = (order) => purchasePendingAmount(order);

const orderUnpaidAmount = (order) => purchaseUnpaidAmount(order);

const orderPaymentStatusLabel = (status) => {
  if (status === "PAID") return tExt.value.payPaid;
  if (status === "PARTIAL") return tExt.value.payPartial;
  return tExt.value.payUnpaid;
};

const orderProgressPercent = (order) => purchaseProgressPercent(order);

const canReceiveOrder = (order) =>
  order && ["PENDING", "PARTIALLY_RECEIVED"].includes(order.status);

const canReturnOrder = (order) =>
  order && ["PARTIALLY_RECEIVED", "RECEIVED"].includes(order.status);

const isReturnModalVisible = ref(false);
const returnOrderRef = ref(null);
const returnLines = ref([]);
const returnReason = ref("");
const isReturning = ref(false);
const returnRequestId = ref("");
const makeReturnRequestId = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `return-${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

const returnAvailableTotal = computed(() =>
  returnLines.value.reduce((sum, line) => sum + Number(line.received || 0), 0),
);

const returnQtyTotal = computed(() =>
  returnLines.value.reduce((sum, line) => sum + Number(line.return_qty || 0), 0),
);

const returnAmount = computed(() => {
  const order = returnOrderRef.value;
  const base = Number(order?.base_amount_usd || 0);
  const tax = Number(order?.iva_amount_usd || 0) + Number(order?.igtf_amount_usd || 0);
  const taxRatio = base > 0 ? tax / base : 0;
  return returnLines.value.reduce(
    (sum, line) => sum + Number(line.return_qty || 0) * Number(line.unit_price || 0) * (1 + taxRatio),
    0,
  );
});

const returnPayloadValid = computed(() => {
  if (!returnLines.value.some((line) => Number(line.return_qty || 0) > 0)) {
    return false;
  }
  return returnLines.value.every((line) => {
    const qty = Number(line.return_qty || 0);
    return (
      (lineAllowsDecimal(line) || Number.isInteger(qty)) &&
      qty >= 0 &&
      qty <= Number(line.received || 0)
    );
  });
});

const openReturnModal = (order) => {
  if (!canReturnOrder(order)) return;
  returnOrderRef.value = order;
  returnReason.value = "";
  returnRequestId.value = makeReturnRequestId();
  returnLines.value = parsedItemsFromOrder(order).map((item) => {
    const received = receivedQtyForItem(order, item);
    return {
      key: purchaseItemKey(item.code, item.brand),
      code: item.code,
      name: item.name,
      brand: item.brand || "GENERAL",
      unit_price: Number(item.unit_price || 0),
      quantity: Number(item.quantity || 0),
      received,
      return_qty: 0,
      base_unit_allows_decimal: Boolean(partForLine(item)?.base_unit_allows_decimal),
    };
  });
  isReturnModalVisible.value = true;
  nextTick(() => {
    const el = document.querySelector("[data-return-qty] input:not([disabled])");
    el?.focus({ preventScroll: true });
    el?.select?.();
  });
};

const fillReturnAll = () => {
  returnLines.value.forEach((line) => {
    line.return_qty = line.received;
  });
};

const submitReturn = async () => {
  if (!returnPayloadValid.value || !returnOrderRef.value) return;
  const order = returnOrderRef.value;
  isReturning.value = true;
  try {
    if (!returnRequestId.value) returnRequestId.value = makeReturnRequestId();
    const payload = {
      items: returnLines.value
        .filter((line) => Number(line.return_qty) > 0)
        .map((line) => ({
          code: line.code,
          brand: line.brand,
          quantity: normalizeQty(line.return_qty, {
            allowDecimal: lineAllowsDecimal(line),
            min: 0.001,
          }),
        })),
      reason: returnReason.value.trim() || null,
      request_id: returnRequestId.value,
    };
    const res = await apiFetch(`/api/purchase-orders/${order.id}/return`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    notifyInventoryChanged({ source: "purchase-return" });
    showToast(tExt.value.returnSuccess, "success");
    isReturnModalVisible.value = false;
    returnRequestId.value = "";
    await fetchOrders();
    await fetchParts();
    await fetchSuppliers();
    const refreshed = ordersList.value.find((item) => item.id === order.id);
    if (refreshed) {
      currentOrderDetail.value = refreshed;
      returnOrderRef.value = refreshed;
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar", "error");
  } finally {
    isReturning.value = false;
  }
};

// P2：行内登记付款。只对「这一张单」定向核销，金额上限 = 已收货未付部分。
const paymentModalVisible = ref(false);
const paymentTargetOrder = ref(null);
const paymentSupplierName = computed(() =>
  paymentTargetOrder.value ? getSupplierName(paymentTargetOrder.value.supplier_id) : "",
);

const openPaymentForOrder = (order) => {
  if (!order) return;
  paymentTargetOrder.value = order;
  paymentModalVisible.value = true;
};

const onOrderPaid = async () => {
  fetchOrders();
  fetchSuppliers();
  // 详情抽屉开着时，单独刷新这一单，避免看到的还是付款前的余额
  const id = currentOrderDetail.value?.id;
  if (!id || id !== paymentTargetOrder.value?.id) return;
  try {
    const res = await apiFetch(`/api/purchase-orders/${id}`);
    if (res.ok) currentOrderDetail.value = await res.json();
  } catch (_) {
    /* 拉不到就保留旧值，下次打开会刷新 */
  }
};

const todayVe = () =>
  new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });

const isOrderOverdue = (order) =>
  Boolean(
    order?.expected_date &&
      ["PENDING", "PARTIALLY_RECEIVED"].includes(order.status) &&
      order.expected_date < todayVe()
  );

const orderStatusLabel = (order) => {
  if (!order) return "";
  if (order.status === "RECEIVED") return tExt.value.stReceived;
  if (order.status === "PARTIALLY_RECEIVED") return tExt.value.stPartial;
  if (order.status === "PENDING") return tExt.value.stPending;
  return tExt.value.stCancelled;
};

/** 与 StatusBadge 的五档色板对齐：部分收货是"还有没到"的待办，用 warning */
const orderStatusTone = (order) => {
  if (order?.status === "RECEIVED") return "success";
  if (order?.status === "PARTIALLY_RECEIVED") return "warning";
  if (order?.status === "PENDING") return "warning";
  return "gray";
};

const orderStatusTextClass = (order) => {
  if (order?.status === "RECEIVED") return "text-success";
  if (order?.status === "PARTIALLY_RECEIVED") return "text-accent";
  if (order?.status === "PENDING") return "text-warning";
  return "text-muted";
};

const receiveAmount = computed(() =>
  receiveLines.value.reduce(
    (sum, line) =>
      sum + Number(line.receive_qty || 0) * Number(line.unit_price || 0),
    0,
  ),
);

const partForLine = (line) =>
  (partsList.value || []).find(
    (part) =>
      String(part.code || "").trim() === String(line?.code || "").trim() &&
      String(part.brand || "GENERAL").trim() ===
        String(line?.brand || "GENERAL").trim(),
  );

const lineAllowsDecimal = (line) =>
  Boolean(
    line?.base_unit_allows_decimal ??
      partForLine(line)?.base_unit_allows_decimal,
  );

const receivePendingTotal = computed(() =>
  receiveLines.value.reduce((sum, line) => sum + Number(line.pending || 0), 0),
);

const receiveQtyTotal = computed(() =>
  receiveLines.value.reduce((sum, line) => sum + Number(line.receive_qty || 0), 0),
);

const priceAnomalyMessage = computed(() => {
  if (!canViewCost) {
    return `${priceAnomalyHeader.value}\n${tExt.value.receiveSubtitle}`;
  }
  const lines = priceAnomalyItems.value.map((item) => {
    const direction = Number(item.deviation_pct || 0) > 0 ? "+" : "";
    const tierNote = Array.isArray(item.above_tiers) && item.above_tiers.length
      ? ` · ${item.above_tiers.join(" / ")}`
      : "";
    return `${item.code}: ${formatMoney(item.unit_price)} vs costo ${formatMoney(item.baseline_cost)} (${direction}${formatPercent(Number(item.deviation_pct || 0), 2)})${tierNote}`;
  });
  return [priceAnomalyHeader.value, ...lines].filter(Boolean).join("\n");
});

const receiveHasPending = computed(() =>
  receiveLines.value.some((line) => Number(line.pending || 0) > 0),
);

const receivePayloadValid = computed(() => {
  if (!receiveLines.value.some((line) => Number(line.receive_qty || 0) > 0)) {
    return false;
  }
  return receiveLines.value.every((line) => {
    const qty = Number(line.receive_qty || 0);
    return (
      (lineAllowsDecimal(line) || Number.isInteger(qty)) &&
      qty >= 0 &&
      qty <= Number(line.pending || 0)
    );
  });
});

const closePriceAnomaly = () => {
  if (isReceiving.value) return;
  priceAnomalyVisible.value = false;
  priceAnomalyError.value = "";
  priceAnomalyItems.value = [];
};

const handlePriceAnomalyConfirm = (pin = null) => {
  if (priceAnomalyRequiresAdmin.value && !pin) {
    priceAnomalyError.value = "Ingrese la contraseña de administrador.";
    return;
  }
  priceAnomalyVisible.value = false;
  priceAnomalyError.value = "";
  submitReceive(true, pin);
};

const openReceiveModal = (order) => {
  if (!canReceiveOrder(order)) return;
  receiveOrderRef.value = order;
  receiveRequestId.value = makeReceiveRequestId();
  receiveLines.value = parsedItemsFromOrder(order).map((item) => {
    const received = receivedQtyForItem(order, item);
    const pending = Math.max(0, Number(item.quantity || 0) - received);
    return {
      key: purchaseItemKey(item.code, item.brand),
      code: item.code,
      name: item.name,
      brand: item.brand || "GENERAL",
      unit_price: Number(item.unit_price || 0),
      quantity: Number(item.quantity || 0),
      received,
      pending,
      receive_qty: pending,
      base_unit_allows_decimal: Boolean(
        partForLine(item)?.base_unit_allows_decimal,
      ),
    };
  });
  isReceiveModalVisible.value = true;
  nextTick(() => {
    const el = document.querySelector("[data-receive-qty] input:not([disabled])");
    el?.focus({ preventScroll: true });
    el?.select?.();
  });
};

const parsedItemsFromOrder = (order) => {
  if (!order?.items_json) return [];
  try {
    return JSON.parse(order.items_json);
  } catch {
    return [];
  }
};

const fillReceiveAll = () => {
  receiveLines.value.forEach((line) => {
    line.receive_qty = line.pending;
  });
};

const submitReceive = async (confirmAnomaly = false, approvalPin = null) => {
  if (!receivePayloadValid.value || !receiveOrderRef.value) return;
  const order = receiveOrderRef.value;
  isReceiving.value = true;
  try {
    if (!receiveRequestId.value) receiveRequestId.value = makeReceiveRequestId();
    const payload = {
      items: receiveLines.value
        .filter((line) => Number(line.receive_qty) > 0)
        .map((line) => ({
          code: line.code,
          brand: line.brand,
          quantity: normalizeQty(line.receive_qty, {
            allowDecimal: lineAllowsDecimal(line),
            min: 0.001,
          }),
        })),
      ...(confirmAnomaly ? { confirm_price_anomaly: true } : {}),
      ...(approvalPin ? { approval_pin: approvalPin } : {}),
      request_id: receiveRequestId.value || makeReceiveRequestId(),
    };
    const res = await apiFetch(`/api/purchase-orders/${order.id}/receive`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let errorPayload = null;
      try { errorPayload = await res.json(); } catch (e) {}
      const detail = errorPayload?.detail;
      if (res.status === 409 && detail?.code === "PURCHASE_PRICE_ANOMALY") {
        priceAnomalyItems.value = detail.items || [];
        priceAnomalyRequiresAdmin.value = !!detail.requires_admin;
        priceAnomalyHeader.value = detail.message || "";
        priceAnomalyError.value = "";
        priceAnomalyVisible.value = true;
        return;
      }
      if (res.status === 409 && detail?.code === "PURCHASE_PRICE_REQUIRES_ADMIN") {
        priceAnomalyItems.value = detail.items || [];
        priceAnomalyRequiresAdmin.value = true;
        priceAnomalyHeader.value = detail.message || "";
        priceAnomalyError.value = detail.message || "";
        priceAnomalyVisible.value = true;
        return;
      }
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    const receivedPartIds = receiveLines.value
      .filter((line) => Number(line.receive_qty) > 0 && line.part_id != null)
      .map((line) => line.part_id);
    notifyInventoryChanged({ source: "purchase-receive", partIds: receivedPartIds });
    showToast(
      data.po_status === "RECEIVED"
        ? tExt.value.receiveSuccess
        : tExt.value.receivePartialSuccess,
      "success",
    );
    isReceiveModalVisible.value = false;
    receiveRequestId.value = "";
    await fetchOrders();
    await fetchParts();
    await fetchSuppliers();
    const refreshed = ordersList.value.find((item) => item.id === order.id);
    if (refreshed) {
      currentOrderDetail.value = refreshed;
      receiveOrderRef.value = refreshed;
    }
    if (refreshed?.status === "RECEIVED") {
      isOrderModalVisible.value = false;
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar", "error");
  } finally {
    isReceiving.value = false;
  }
};

const cancelOrder = (id) => {
  showConfirm(
    tExt.value.confirmVoidTitle,
    tExt.value.confirmVoidMsg,
    async () => {
      try {
        const res = await apiFetch(`/api/purchase-orders/${id}/cancel`, {
          method: "PUT",
        });
        if (res.ok) {
          showToast("" + tExt.value.toastOrderVoided);
          fetchOrders();
          if (currentOrderDetail.value?.id === id)
            isOrderModalVisible.value = false;
        }
      } catch (e) {
        showToast(t.value?.common_extra?.updateError || "Error al actualizar");
      }
    },
  );
};

const getSupplierDebt = (id) => {
  const sup = suppliersList.value.find((s) => s.id === id);
  return sup ? sup.debt_usd || 0 : 0;
};

const fetchSuppliers = async () => {
  try {
    const res = await apiFetch("/api/suppliers");
    if (res.ok) suppliersList.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};


watch(activeTab, (newVal) => {
  if (newVal === "suggestions") fetchSuggestions();
  else if (newVal === "orders") fetchOrders();
});

const formatDate = (dateStr) => formatProcurementDate(dateStr);

// 列表里的日期拆成"日期一行 + 时间一行"，列更窄、行高更矮。
const orderDateParts = (dateStr) => {
  const [date = "", time = ""] = String(formatDate(dateStr) || "").split(" ");
  return { date, time };
};

const getSupplierName = (id) => {
  const sup = suppliersList.value.find((s) => s.id === id);
  return sup ? sup.name : `Supplier #${id}`;
};

const getItemsCount = (jsonStr) => purchaseItemsCount(jsonStr);

const fetchOrders = async () => {
  try {
    const res = await apiFetch("/api/purchase-orders");
    if (res.ok) {
      ordersList.value = await res.json();
      clearOrderSelection();
      if (ordersCurrentPage.value > ordersTotalPages.value)
        ordersCurrentPage.value = ordersTotalPages.value;
    }
  } catch (e) {
    console.error(e);
  }
};

const fetchSuggestions = async () => {
  try {
    const res = await apiFetch("/api/procurement/suggestions");
    if (res.ok) {
      const data = await res.json();
      suggestionsList.value = Array.isArray(data) ? data.filter(Boolean) : [];
      selectedSuggestionIds.value = [];
      resetSuggestionPagination();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (error) {
    console.error("Failed to load procurement suggestions", error);
    showToast(t.common_extra.networkError, "error");
  }
};

const generatePOFromSuggestions = () => {
  if (selectedSuggestionIds.value.length === 0) return;
  poForm.value = { supplier_name: "", po_no: "", items: [] };
  selectedSuggestionIds.value.forEach((code) => {
    const item = suggestionsList.value.find((s) => s.code === code);
    if (item) {
      poForm.value.items.push({
        code: item.code,
        name: item.name,
        brand: item.brand || "GENERAL",
        quantity: item.suggested_qty,
        unit_price: item.cost_price || 0,
        base_unit_allows_decimal: Boolean(
          partForLine({ code: item.code, brand: item.brand })
            ?.base_unit_allows_decimal,
        ),
        searchQuery: "",
        showDropdown: false,
      });
    }
  });
  showSupplierDropdown.value = false;
  isCreateModalVisible.value = true;
  
  // 🚀 交互闭环：关闭弹窗后清空选中，并重新拉取补货数据
  // (注意：这里只是重置UI状态，实际提交采购单由后续弹窗内逻辑处理)
  selectedSuggestionIds.value = [];
  if (typeof fetchSuggestions === 'function') {
    fetchSuggestions();
  }
};

const openCreateModal = () => {
  editingOrderId.value = null;
  poForm.value = {
    supplier_name: "",
    po_no: "",
    expected_date: "",
    payment_terms_days: 30,
    supplier_invoice_no: "",
    iva_amount_usd: 0,
    igtf_amount_usd: 0,
    notes: "",
    items: [],
  };
  addPOLine();
  showSupplierDropdown.value = false;
  supplierSearchQuery.value = "";
  isCreateModalVisible.value = true;
  // 打开弹窗后焦点落到"Proveedor"选择按钮（第一步就是选供应商）
  nextTick(() => supplierPickerBtnRef.value?.focus({ preventScroll: true }));
};

// P4：供应商行内直接开单。不切 tab，直接弹建单框预填供应商与账期。
const openCreateModalForSupplier = (sup) => {
  if (!sup) return;
  openCreateModal();
  poForm.value.supplier_name = sup.name || "";
  if (sup.payment_terms !== undefined && sup.payment_terms !== null) {
    poForm.value.payment_terms_days = Number(sup.payment_terms);
  }
  supplierSearchQuery.value = "";
  showSupplierDropdown.value = false;
};

const addPOLine = () => {
  poForm.value.items.push({
    code: "",
    name: "",
    brand: "",
    quantity: 1,
    unit_price: 0,
    base_unit_allows_decimal: false,
    searchQuery: "",
    showDropdown: false,
  });
};

const removePOLine = (index) => {
  poForm.value.items.splice(index, 1);
};

const filteredSuppliers = computed(() => {
  let result = suppliersList.value || [];
  const q = supplierSearchQuery.value?.toLowerCase().trim() || "";
  if (q) {
    result = result.filter(
      (s) =>
        s.name?.toLowerCase().includes(q) ||
        s.contact_person?.toLowerCase().includes(q) ||
        s.phone?.includes(q),
    );
  }
  return result;
});

const selectSupplier = (sup) => {
  poForm.value.supplier_name = sup.name;
  if (sup.payment_terms !== undefined && sup.payment_terms !== null) {
    poForm.value.payment_terms_days = Number(sup.payment_terms);
  }
  supplierSearchQuery.value = "";
  showSupplierDropdown.value = false;
  nextTick(() => supplierPickerBtnRef.value?.focus({ preventScroll: true }));
};

const toggleSupplierPicker = () => {
  if (showSupplierDropdown.value) {
    showSupplierDropdown.value = false;
    return;
  }
  supplierSearchQuery.value = "";
  showSupplierDropdown.value = true;
  fetchSuppliers();
  // 展开后光标直接进下拉里的搜索框，不用再点一下
  nextTick(() => {
    document.querySelector("[data-supplier-search] input")?.focus({ preventScroll: true });
  });
};

const onSupplierOutsideClick = (event) => {
  if (!showSupplierDropdown.value) return;
  if (supplierPickerRef.value?.contains(event.target)) return;
  showSupplierDropdown.value = false;
};

const openPartDropdown = (item) => {
  poForm.value.items.forEach((i) => {
    if (i !== item) i.showDropdown = false;
  });
  item.showDropdown = !item.showDropdown;
  item.searchQuery = "";
  if (item.showDropdown) {
    // 展开商品下拉后光标直接进下拉搜索框
    nextTick(() => {
      document.querySelector("[data-part-search] input")?.focus({ preventScroll: true });
    });
  }
};

const getFilteredParts = (query) => {
  if (!query || !query.trim()) return partsList.value.slice(0, 10);
  const q = query.toLowerCase().trim();
  return partsList.value
    .filter(
      (p) =>
        p.code.toLowerCase().includes(q) || p.name.toLowerCase().includes(q),
    )
    .slice(0, 20);
};

const selectPartForItem = (item, part) => {
  item.code = part.code;
  item.name = part.name;
  item.brand = part.brand;
  item.unit_price = part.cost_price || part.price || 0;
  item.base_unit_allows_decimal = Boolean(part.base_unit_allows_decimal);
  item.showDropdown = false;
};

/* ───── 缺失商品：复用商品批量建档弹窗并回填采购行 ───── */
const bulkCreateVisible = ref(false);
const bulkCreateInitialRows = ref([]);
const bulkCreateContext = ref(null);
const bulkTargetLineIndex = ref(-1);

const openBulkFromLine = (item, index) => {
  item.showDropdown = false;
  bulkTargetLineIndex.value = index;
  const query = String(item.searchQuery || "").trim();
  if (query) {
    const looksLikeCode = query.length >= 3 && !query.includes(" ");
    bulkCreateInitialRows.value = [
      looksLikeCode ? { code: query, name: "", brand: "GENERAL" } : { code: "", name: query, brand: "GENERAL" },
    ];
  } else {
    bulkCreateInitialRows.value = [];
  }
  bulkCreateContext.value = {
    title: localize("Crear producto desde Orden de Compra"),
    subtitle: localize("Los productos creados en Inventario se vincularán automáticamente a las líneas de esta orden."),
    badge: query ? localizeTemplate("Buscando: {q}", { q: query }) : localize("Nueva orden"),
  };
  bulkCreateVisible.value = true;
};

const fillPOLineFromCreatedPart = (line, part) => {
  line.code = part.code;
  line.name = part.name;
  line.brand = part.brand || "GENERAL";
  line.unit_price = Number(part.cost_price || part.price || 0);
  line.base_unit_allows_decimal = Boolean(part.base_unit_allows_decimal ?? partForLine(part)?.base_unit_allows_decimal);
  line.searchQuery = "";
  line.showDropdown = false;
};

const handleBulkCreated = async (created = []) => {
  const products = (created || []).filter(Boolean);
  if (!products.length) return;
  await fetchParts();
  let queue = [...products];
  const targetIndex = bulkTargetLineIndex.value;
  const target = poForm.value.items[targetIndex];
  const targetQuery = String(target?.searchQuery || "").trim().toUpperCase();
  const canFillTarget =
    target &&
    (!target.code || String(target.code).trim().toUpperCase() === targetQuery);
  if (canFillTarget) {
    fillPOLineFromCreatedPart(target, queue[0]);
    queue = queue.slice(1);
  }
  for (const product of queue) {
    const line = {
      code: "",
      name: "",
      brand: "",
      quantity: 1,
      unit_price: 0,
      base_unit_allows_decimal: false,
      searchQuery: "",
      showDropdown: false,
    };
    fillPOLineFromCreatedPart(line, product);
    poForm.value.items.push(line);
  }
  poForm.value.items.forEach((line) => { line.showDropdown = false; });
  bulkTargetLineIndex.value = -1;
};

const poSubtotalAmount = computed(() => {
  return poForm.value.items.reduce(
    (sum, item) =>
      sum + (Number(item.quantity) || 0) * (Number(item.unit_price) || 0),
    0,
  );
});
const totalPOAmount = computed(
  () =>
    poSubtotalAmount.value +
    (Number(poForm.value.iva_amount_usd) || 0) +
    (Number(poForm.value.igtf_amount_usd) || 0),
);

const openSupplierModal = () => {
  showSupplierDropdown.value = false;
  newSupplierForm.value = {
    name: "",
    contact_person: "",
    phone: "",
    rif_or_cedula: "",
    address: "",
    payment_terms: 30,
    credit_limit: 5000,
  };
  isSupplierModalVisible.value = true;
};

const saveNewSupplier = async () => {
  if (!newSupplierForm.value.name.trim())
    return showToast("" + tExt.value.toastNoName);
  if (isSavingSupplier.value) return;
  isSavingSupplier.value = true;
  try {
    const res = await apiFetch("/api/suppliers", {
      method: "POST",
      body: JSON.stringify(newSupplierForm.value),
    });
    if (res.ok) {
      const data = await res.json();
      showToast("" + tExt.value.toastSupCreated);
      await fetchSuppliers();
      poForm.value.supplier_name = data.name;
      isSupplierModalVisible.value = false;
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar", "error");
  } finally {
    isSavingSupplier.value = false;
  }
};

const openEditOrder = async (order) => {
  try {
    const res = await apiFetch(`/api/purchase-orders/${order.id}`);
    if (!res.ok) throw new Error("load_failed");
    const detail = await res.json();
    const rawItems = Array.isArray(detail.items) ? detail.items : [];
    editingOrderId.value = order.id;
    poForm.value = {
      supplier_name: detail.supplier_name || getSupplierName(detail.supplier_id) || "",
      po_no: detail.po_no || "",
      expected_date: detail.expected_date || "",
      payment_terms_days: detail.payment_terms_days ?? 30,
      supplier_invoice_no: detail.supplier_invoice_no || "",
      iva_amount_usd: Number(detail.iva_amount_usd) || 0,
      igtf_amount_usd: Number(detail.igtf_amount_usd) || 0,
      notes: detail.notes || "",
      items: rawItems.map((item) => ({
        code: item.code || "",
        name: item.name || "",
        brand: item.brand || "GENERAL",
        quantity: Number(item.quantity) || 1,
        unit_price: Number(item.unit_price) || 0,
        searchQuery: "",
        showDropdown: false,
        searchResults: [],
      })),
    };
    if (poForm.value.items.length === 0) addPOLine();
    showSupplierDropdown.value = false;
    supplierSearchQuery.value = "";
    isCreateModalVisible.value = true;
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al cargar la orden");
  }
};

const submitPO = async () => {
  const finalSupplierName = poForm.value.supplier_name.trim() || "Default";
  const validItems = poForm.value.items.filter((i) => i.code && i.quantity > 0);
  if (validItems.length === 0) return showToast(t.value?.common_extra?.updateError || "Error al actualizar");

  isSubmittingPO.value = true;
  try {
    const payload = {
      supplier_name: finalSupplierName,
      po_no: poForm.value.po_no.trim() || null,
      expected_date: poForm.value.expected_date || null,
      payment_terms_days:
        poForm.value.payment_terms_days === "" ||
        poForm.value.payment_terms_days === null
          ? null
          : Number(poForm.value.payment_terms_days),
      supplier_invoice_no: poForm.value.supplier_invoice_no.trim() || null,
      iva_amount_usd: Number(poForm.value.iva_amount_usd) || 0,
      igtf_amount_usd: Number(poForm.value.igtf_amount_usd) || 0,
      notes: poForm.value.notes.trim() || null,
      items: validItems.map((i) => ({
        code: i.code,
        name: i.name,
        brand: i.brand,
        quantity: normalizeQty(i.quantity, {
          allowDecimal: lineAllowsDecimal(i),
          min: 1,
        }),
        unit_price: Number(i.unit_price),
      })),
    };
    const isEditing = Boolean(editingOrderId.value);
    const res = await apiFetch(
      isEditing ? `/api/purchase-orders/${editingOrderId.value}` : "/api/purchase-orders",
      {
        method: isEditing ? "PUT" : "POST",
        body: JSON.stringify(payload),
      },
    );
    if (res.ok) {
      showToast(isEditing ? "Orden de compra actualizada" : "" + tExt.value.toastPoCreated);
      editingOrderId.value = null;
      isCreateModalVisible.value = false;
      fetchOrders();
      fetchSuppliers();
      fetchSuggestions();
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar");
  } finally {
    isSubmittingPO.value = false;
  }
};

const pdfPreviewVisible = ref(false);
const pdfPreviewUrl = ref("");
const pdfPreviewName = ref("");
const pdfPreviewTitle = ref("");
let pdfPreviewObjectUrl = "";

const releasePdfPreview = () => {
  if (pdfPreviewObjectUrl) URL.revokeObjectURL(pdfPreviewObjectUrl);
  pdfPreviewObjectUrl = "";
  pdfPreviewUrl.value = "";
};

watch(pdfPreviewVisible, (open) => {
  if (!open) releasePdfPreview();
});

const printA4PurchaseOrder = async (order) => {
  const id = Number(order?.id ?? order?.po_id);
  if (!Number.isInteger(id) || id <= 0) {
    showToast(localize("No se pudo identificar la orden."), "error");
    return;
  }
  try {
    const copy = hasPermission("data:cost_view") ? "full" : "receipt";
    const res = await apiFetch(`/api/purchase-orders/${id}/pdf?copy=${copy}${pdfPaperQuery()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    releasePdfPreview();
    pdfPreviewObjectUrl = URL.createObjectURL(blob);
    pdfPreviewUrl.value = pdfPreviewObjectUrl;
    pdfPreviewName.value = `orden_compra_${order?.po_no || id}_${copy}.pdf`;
    pdfPreviewTitle.value = `${localize("Orden de compra")} ${order?.po_no || id}`;
    pdfPreviewVisible.value = true;
  } catch (e) {
    showToast(e.message || localize("Error al imprimir"), "error");
  }
};

onMounted(() => {
  fetchOrders();
  fetchSuppliers();
  window.addEventListener("keydown", handleKeydown);
  document.addEventListener("mousedown", onSupplierOutsideClick);
  nextTick(() => focusFirstField());
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
  document.removeEventListener("mousedown", onSupplierOutsideClick);
});
</script>

<style>
/* 屏幕端永远隐藏打印区域 */
</style>
