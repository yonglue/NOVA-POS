<!-- src/components/PosView.vue -->
<template>
  <div
    data-kb-ignore
    class="pos-soft fixed inset-0 bg-surface-raised z-40 flex flex-col overflow-hidden text-primary font-sans transition-all"
  >
    <!-- 正在出单的进度条遮罩层：中性色，避免被误读为成功 -->
    <Teleport to="body">
      <div
        v-if="isProcessingCheckout"
        data-testid="pos-checkout-processing"
        class="fixed inset-0 z-[999] erp-modal-overlay flex items-center justify-center"
      >
        <div
          class="bg-surface p-8 rounded-xl shadow-2xl flex flex-col items-center gap-4 border border-line animate-in zoom-in-95 duration-200"
        >
          <div
            class="w-12 h-12 border-4 border-accent border-t-transparent rounded-full animate-spin"
          ></div>
          <div class="text-primary font-black text-lg">
            {{ $tv("Emitiendo factura...") }}
          </div>
          <div
            class="w-56 h-2.5 bg-surface-muted rounded-full overflow-hidden mt-2"
          >
            <div
              class="h-full bg-accent rounded-full animate-progress"
            ></div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 结账成功的全屏绿色对勾遮罩 -->
    <div
      v-if="checkoutSuccessVisible"
      data-testid="pos-checkout-success"
      class="fixed inset-0 z-[100] erp-modal-overlay flex items-center justify-center flex-col transition-all duration-300"
    >
      <div
        class="w-40 h-40 bg-success rounded-full flex items-center justify-center shadow-sm animate-pop-in"
      >
        <svg
          class="w-24 h-24 text-white"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="3"
            d="M5 13l4 4L19 7"
          ></path>
        </svg>
      </div>
      <h2
        class="text-white text-2xl font-black mt-8 tracking-widest drop-shadow-lg"
      >
        {{ checkoutSuccessLabel }}
      </h2>
    </div>

    <!-- 右上角提示条：Teleport 到 body，避免被历史/预览弹窗遮罩盖住 -->
    <Teleport to="body">
      <transition name="fade">
        <div
          v-if="toastMessage"
          :class="
            toastType === 'success'
              ? 'bg-success/90 border-success'
              : 'bg-danger/90 border-danger'
          "
          class="fixed top-2 right-4 z-[300] text-white px-4 py-3 rounded-xl shadow-xl backdrop-blur-md border flex items-center gap-2 text-sm font-bold animate-bounce"
        >
          <span>{{ toastMessage }}</span>
        </div>
      </transition>
    </Teleport>

    <template v-if="!isMayor">
    <!-- 顶部状态栏 -->
    <PosHeader
      :clientName="quoteClientName"
      :quoteClientName="quoteClientName"
      :selectedClientDetails="selectedClientDetails"
      @open-client-modal="openClientSearchModal"
      :t="t"
      :currentUser="currentUser"
      :heldOrders="heldOrders"
      :isConnected="isConnected"
      :printer-ready="printerReady"
      :currentDateTime="currentDateTime"
      :bcvRate="bcvRate"
      :historyLabel="historyLabel"
      @open-recall="openRecallModal"
      :overdueCount="overdueSummary.clients_count || 0"
      :showOverdue="false"
      :showHoldActions="canHoldOrders && !isFiscalCheckout"
      :showHistory="canViewSalesHistory"
      :showCashClose="canViewCashClose"
      :shiftPendingFloat="shiftPendingFloat"
      :showQuotations="false"
      :mode="isFiscalCheckout ? 'fiscal' : 'pos'"
      :allowModeSwitch="!isFiscalCheckout"
      :fiscalPendingCount="fiscalPendingCount"
      @switch-mode="requestSwitchSaleMode"
      @open-history="handleHistoryClick"
      @open-display="openCustomerDisplay"
      @open-fiscal-queue="$emit('open-fiscal-queue')"
      @open-shift="openShiftReportModal"
      @open-help="helpModalVisible = true"
      @confirm-exit="confirmExitPos"
      @checkout="openCheckoutPanel"
    />

    <!-- 中间主工作区：独立扫码条 + 全宽表格 + 底部合计条 -->
    <div class="flex-1 min-h-0 flex flex-col overflow-hidden p-2 gap-2">
      <PosScanBar
        ref="scanBarRef"
        :partsList="partsList"
        :status="lastScan"
        @add-part="handleScanBarAdd"
        @not-found="handleScanNotFound"
        @move-selection="moveCartSelection"
        @adjust-qty="adjustSelectedQty"
      />
      <div class="flex-1 min-w-0 min-h-0 flex flex-col bg-surface rounded-xl border border-line/80 overflow-hidden shadow-sm">
        <PosCartTable
          ref="cartTableRef"
          :cartItems="cartItems"
          :partsList="partsList"
          :clientType="'Normal'"
          :bcvRate="bcvRate"
          :discountPercent="effectiveDiscountPercent"
          :selectedCartIndex="selectedCartIndex"
          :showDiscount="true"
          @select-item="(index) => (selectedCartIndex = index)"
          @update-cart="updateCart"
          @stock-error="handleStockError"
          @request-search="focusSearch"
          @request-checkout="openCheckoutPanel"
          @line-added="handleLineAdded"
          @duplicate-error="handleDuplicateError"
          @scan-not-found="handleScanNotFound"
        />
        <PosGridFooter
          mode="detal"
          :item="selectedCartItem"
          :itemCount="cartItems.length"
          :totalUnits="cartUnitCount"
          :priceLabel="footerPriceLabel"
          :totalBase="totalBaseUsd"
          :totalTax="totalTaxUsd"
          :discountPercent="effectiveDiscountPercent"
          :discountAmountUsd="discountAmountUsd"
          :totalUsd="totalUsd"
          :bcvRate="bcvRate"
          :hasItems="cartItems.length > 0"
              :checkoutLabel="footerCheckoutLabel"
          checkoutVariant="success"
          shortcutLabel="F9"
          @checkout="openCheckoutPanel"
        />
      </div>
    </div>

    <!-- 收款弹窗：居中、双栏，1111×843 下不出现内部滚动 -->
    <Teleport to="body">
      <div
        v-if="checkoutModalVisible"
        class="erp-modal-overlay fixed inset-0 z-[90] flex items-center justify-center bg-black/45 p-4 backdrop-blur-[2px]"
        @click.self="closeCheckoutPanel"
      >
        <div
          ref="checkoutDialogRef"
          role="dialog"
          aria-modal="true"
          aria-label="Facturar"
          class="max-h-[90vh] w-[95vw] max-w-[1280px] overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl animate-in fade-in zoom-in-95 duration-150"
          @keydown="handlePaymentPanelKeydown"
        >
          <PosPaymentPanel
            ref="paymentPanelRef"
            :cartItems="cartItems"
            :bcvRate="bcvRate"
            :rateReady="rateReady"
            :paymentSplit="paymentSplit"
            :primaryCurrency="primaryCurrency"
            :totalBaseUsd="totalBaseUsd"
            :totalTaxUsd="totalTaxUsd"
            :discountPercent="effectiveDiscountPercent"
            :clientDiscountPercent="clientDiscountPercent"
            :discountAmountUsd="discountAmountUsd"
            :canEditDiscount="canEditDiscount"
            :igtfAmountUsd="igtfAmountUsd"
            :maxIgtfUsd="maxIgtfUsd"
            :totalUsd="totalUsd"
            :totalPaidUsd="totalPaidUsd"
            :balanceRemaining="balanceRemaining"
            :isSubmitting="isSubmitting"
            :isProcessingCheckout="isProcessingCheckout"
            :t="t"
            :paymentReference="paymentReference"
            :checkoutLabel="checkoutButtonLabel"
            :fiscalCheckout="isFiscalCheckout"
            :clientRif="quoteClientRif || selectedClientDetails?.rif_or_cedula || ''"
            :checkoutError="checkoutError"
            @update:primaryCurrency="primaryCurrency = $event"
            @checkout="confirmAndPrint"
            @update:reference="paymentReference = $event"
            @update:discountPercent="setDiscountPercent"
            @reset-discount="resetClientDiscount"
            @focus-channel="focusPaymentChannel"
            @close="closeCheckoutPanel"
          />
        </div>
      </div>
    </Teleport>
    </template>

    <!-- 销售历史弹窗 -->
    <PosHistoryModal
      :visible="historyModalVisible"
      :orders="completedOrders"
      :total="ordersTotal"
      :loadingMore="ordersLoadingMore"
      :canRefund="canRefundOrders"
      :mode="historyPrintMode"
      :fiscalModeEnabled="isFiscalMode"
      :fiscalCheckout="isFiscalCheckout"
      @close="historyModalVisible = false"
      @load-more="fetchCompletedOrders({ append: true })"
      @preview="previewA4Pdf"
      @reprint="printA4Pdf"
      @thermal-preview="previewOrderTicket"
      @thermal="reprintOrderTicket"
      @return="confirmReturnOrder"
    />

    <!-- 历史报价单（A4） -->
    <QuotationHistoryModal
      :visible="quotationHistoryModalVisible"
      @close="quotationHistoryModalVisible = false"
      @print="printA4Pdf"
    />

    <!-- 挂单池 -->
    <PosRecallModal
      v-model:visible="recallModalVisible"
      :heldOrders="heldOrders"
      :t="t"
      :tExt="tExt"
      @recall="recallOrder"
      @delete="deleteHeldOrder"
    />

    <ConfirmDialog
      :visible="recallConfirmVisible"
      icon="⚠"
      :title="$tv('¿Reemplazar la venta actual?')"
      :message="$tv('La venta en curso se perderá y se cargará la venta pendiente.')"
      :confirm-text="$tv('Sí, recuperar')"
      :cancel-text="$tv('Cancelar')"
      @cancel="cancelRecallOrder"
      @confirm="confirmRecallOrder"
    />

    <!-- 交接班 Modal -->
    <!-- 移除了 Cierre Z 弹窗，请去侧边栏交班对账 -->

    <PosHelpModal
      :visible="helpModalVisible"
      :showOverdue="wholesaleVisible"
      :showModeSwitch="!isFiscalCheckout"
      :showHold="!isFiscalCheckout"
      :showQuickCash="!isFiscalCheckout"
      :showCashClose="canViewCashClose"
      :show-price-edit="!isRetailSale"
      @close="helpModalVisible = false"
    />

    <!-- 客户选择：与 Mayorista 共用同一组件 -->
    <PosClientPicker
      v-model:visible="clientModalVisible"
      :clients="localClientsList"
      :selected-client="selectedClientDetails"
      :selected-name="quoteClientName"
      allow-create
      :allow-walk-in="!isFiscalCheckout"
      :create-label="tExt.createThisClient"
      :not-found-label="tExt.clientNotFound"
      :search-clients="searchClientsForPicker"
      @select="selectClient"
      @clear="clearClient"
      @create="prepareCreateClient"
      :allow-edit="canEditClients"
      @edit="openEditClient"
    />

    <ClientFormModal
      v-model:visible="editClientModalVisible"
      mode="edit"
      :initial="editingClient"
      :saving="isSavingEditedClient"
      :require-tax-identity="isFiscalCheckout"
      @close="editClientModalVisible = false"
      @request-close="editClientModalVisible = false"
      @save="saveEditedClient"
    />

    <!-- 新建客户 Modal（统一 BaseModal 外壳） -->
    <BaseModal
      v-model:visible="newClientModalVisible"
      size="md"
      :title="tExt.createClientTitle"
      body-class="p-5 space-y-4"
      @close="closeNewClientModal"
    >
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ t.clients.colName }} *</label>
        <input
          v-model="newClientForm.name"
          type="text"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-bold text-primary"
          :placeholder="$tv('Ej: Empresa Ejemplo C.A.')"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Código Cliente") }}</label>
        <input
          v-model="newClientForm.client_code"
          type="text"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
          :placeholder="$tv('Ej: CLI-001')"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Tienda") }}</label>
        <input
          v-model="newClientForm.store_name"
          type="text"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent text-primary"
          :placeholder="$tv('Ej: Sucursal Centro')"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ t.clients.colPhone }}</label>
        <div class="flex">
          <span class="inline-flex items-center px-3 rounded-l-xl border border-r-0 border-line bg-surface-muted text-muted text-sm font-mono font-bold">+58</span>
          <input
            v-model="newClientForm.phone"
            @input="formatPhoneNumber"
            type="text"
            maxlength="10"
            class="flex-1 w-full bg-surface-raised border border-line rounded-r-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
            placeholder="4121234567"
          />
        </div>
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ t.clients.colRif }}</label>
        <div class="flex gap-2">
          <select
            v-model="newClientForm.rif_type"
            class="w-20 bg-surface-raised border border-line rounded-xl px-2 py-2.5 text-sm outline-none focus:border-accent font-bold text-primary cursor-pointer"
          >
            <option value="V">V</option>
            <option value="E">E</option>
            <option value="J">J</option>
            <option value="G">G</option>
          </select>
          <input
            v-model="newClientForm.rif_number"
            @input="formatRifNumber"
            type="text"
            maxlength="9"
            class="flex-1 w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
            placeholder="12345678"
          />
        </div>
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ t.clients.colAddress }}</label>
        <input
          v-model="newClientForm.address"
          type="text"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent text-primary"
          :placeholder="$tv('Ej: Av. Principal, Valencia')"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Límite de Crédito ($)") }}</label>
        <input
          v-model.number="newClientForm.credit_limit"
          type="number"
          min="0"
          step="0.01"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
          placeholder="500.00"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Descuento Cliente (%)") }}</label>
        <input
          v-model.number="newClientForm.discount_percent"
          type="number"
          min="0"
          max="100"
          step="0.01"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
          placeholder="0.00"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Plazo (Días)") }}</label>
        <input
          v-model.number="newClientForm.payment_terms"
          type="number"
          min="0"
          step="1"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
          placeholder="30"
        />
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ t.clients.colType }}</label>
        <select
          v-model="newClientForm.client_type"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-semibold text-primary cursor-pointer"
        >
          <option value="Normal">{{ tExt.clientTypeRegular }}</option>
          <option value="Mayor 1">{{ tExt.clientTypeMayor1 }}</option>
          <option value="Mayor 2">{{ tExt.clientTypeMayor2 }}</option>
          <option value="Mayor 3">{{ tExt.clientTypeMayor3 }}</option>
        </select>
      </div>
      <div>
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Condición fiscal") }}</label>
        <select
          v-model="newClientForm.tax_agent_type"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-semibold text-primary cursor-pointer"
        >
          <option value="NONE">{{ $tv("No agente / Consumidor final") }}</option>
          <option value="SPE">{{ $tv("Especial (SPE)") }}</option>
          <option value="STATE">{{ $tv("Ente público") }}</option>
          <option value="PRECIOUS_METALS">{{ $tv("Metales preciosos") }}</option>
        </select>
      </div>
      <div v-if="newClientForm.tax_agent_type === 'SPE'">
        <label class="block text-xs font-semibold text-muted mb-1">{{ $tv("Vigencia SPE") }}</label>
        <input
          v-model="newClientForm.spe_valid_until"
          type="date"
          class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
        />
      </div>

      <template #footer>
        <div class="flex justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="closeNewClientModal">
            {{ t.common.cancel }}
          </AppButton>
          <AppButton variant="primary" size="md" :loading="isSavingClient" @click="saveNewClient">
            {{ t.common.save }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <ConfirmDialog
      :visible="exitConfirmVisible"
      icon="⚠"
      :title="tExt.exitTitle"
      :message="tExt.exitMsg"
      :confirm-text="$tv('Salir de Detal')"
      @cancel="exitConfirmVisible = false"
      @confirm="executeExitPos"
    />

    <ConfirmDialog
      :visible="modeSwitchConfirmVisible"
      icon="⇄"
      :title="$tv('Cambiar de modo')"
      :message="modeSwitchConfirmMessage"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Vaciar y cambiar')"
      :is-danger="false"
      @cancel="modeSwitchConfirmVisible = false"
      @confirm="executeSwitchSaleMode"
    />

    <!-- 小票预览弹窗 (iframe) -->
    <!-- 小票预览 Modal (统一使用 BaseModal) -->
    <BaseModal
      :visible="receiptPreviewVisible"
      :title="$tv('Vista previa de recibo (80mm)')"
      size="md"
      @update:visible="receiptPreviewVisible = $event"
      @close="receiptPreviewVisible = false"
    >
      <div
        data-testid="pos-thermal-preview-modal"
        class="bg-surface-muted/50 flex justify-center h-[60vh] overflow-y-auto"
      >
        <iframe
          ref="previewIframe"
          class="bg-surface shadow-xl rounded-sm w-[320px] h-full border-none"
        ></iframe>
      </div>
      
      <template #footer>
        <div class="flex gap-3 w-full">
          <AppButton variant="secondary" size="lg" block @click="receiptPreviewVisible = false">
            {{ $tv('Cerrar') }}
          </AppButton>
          <AppButton variant="primary" size="lg" block :icon="Printer" @click="printFromPreview">
            {{ $tv('Imprimir') }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

  </div>
  <!-- 退款授权弹窗：选择实际出款渠道；非管理员必须管理员密码 -->
  <ApprovalPasswordModal
    :visible="refundApprovalVisible"
    :title="$tv('Autorización de devolución')"
    :message="refundApprovalError || $tv('Toda devolución requiere la contraseña de administrador para continuar.')"
    :require-password="!canRefundWithoutPin"
    :confirm-text="$tv('Autorizar devolución')"
    :cancel-text="$tv('Cancelar')"
    :loading="refundLoading"
    :error="refundApprovalError"
    size="md"
    :confirm-disabled="refundLines.length > 0 && refundSelectedCount === 0"
    @cancel="closeRefundApproval"
    @confirm="processReturnOrder"
  >
    <div class="space-y-3">
      <div v-if="refundLines.length" class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ $tv('Productos a devolver') }}</span>
          <button
            type="button"
            class="text-xs font-bold text-accent hover:underline"
            @click="toggleAllRefundLines"
          >
            {{ allRefundLinesSelected ? $tv('Deseleccionar todo') : $tv('Seleccionar todo') }}
          </button>
        </div>
        <div class="space-y-2 rounded-xl border border-line bg-surface-raised/60 p-2">
          <div
            v-for="line in refundLines"
            :key="line.itemId"
            class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 rounded-lg bg-surface px-2.5 py-2"
          >
            <label class="flex min-w-0 items-start gap-2">
              <input
                v-model="line.selected"
                data-testid="refund-line-select"
                type="checkbox"
                class="mt-0.5 h-4 w-4 shrink-0 accent-[var(--color-accent)]"
              />
              <span class="min-w-0">
                <span class="block truncate text-sm font-semibold text-primary">{{ line.name }}</span>
                <span class="block text-[11px] text-muted">
                  {{ line.unitLabel }} · {{ $tv('Disponible') }} {{ formatQty(line.maxQty) }}
                </span>
              </span>
            </label>
            <div class="flex items-center gap-1.5">
              <input
                v-model.number="line.qty"
                data-testid="refund-line-qty"
                type="number"
                :min="line.allowDecimal ? '0.001' : '1'"
                :step="qtyStep(Boolean(line.allowDecimal))"
                :inputmode="line.allowDecimal ? 'decimal' : 'numeric'"
                :max="line.maxQty"
                :disabled="!line.selected"
                class="w-20 rounded-lg border border-line bg-surface px-2 py-1.5 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent disabled:opacity-50"
                @input="normalizeRefundLine(line)"
              />
              <span class="w-10 text-[11px] font-semibold text-muted">/ {{ formatQty(line.maxQty) }}</span>
            </div>
          </div>
        </div>
      </div>
      <div class="flex items-center justify-between rounded-xl border border-line bg-surface-raised px-4 py-2.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ $tv('Monto a reembolsar') }}</span>
        <span data-testid="refund-total" class="font-mono text-sm font-black text-danger">{{ formatMoney(refundOrderTotal) }}</span>
      </div>
      <label class="block space-y-1.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ $tv('Forma de reembolso') }}</span>
        <select
          v-model="refundMethod"
          data-testid="refund-method"
          class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm font-semibold text-primary outline-none focus:border-accent"
        >
          <option value="Cash_USD">{{ $tv('Efectivo USD') }}</option>
          <option value="Cash_BS">{{ $tv('Efectivo Bs') }}</option>
          <option value="Card_POS">{{ $tv('Tarjeta / Punto') }}</option>
          <option value="Pago_Movil">{{ $tv('Pago Móvil') }}</option>
        </select>
      </label>
      <label v-if="refundNeedsReference" class="block space-y-1.5">
        <span class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ $tv('Referencia de la devolución') }}</span>
        <input
          v-model="refundReference"
          data-testid="refund-reference"
          class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm font-semibold text-primary outline-none focus:border-accent"
          :placeholder="$tv('Opcional: número de referencia')"
        />
      </label>
    </div>
  </ApprovalPasswordModal>

  <!-- 低于成本价授权弹窗：店长可直接确认，收银员必须输入店长/管理员密码 -->
  <ApprovalPasswordModal
    :visible="belowCostModalVisible"
    :title="$tv('Venta por debajo del costo')"
    :message="$tv('Hay productos vendidos por debajo del costo. Autorice para continuar.')"
    :require-password="!canApproveBelowCost"
    :confirm-text="canApproveBelowCost ? $tv('Continuar') : $tv('Autorizar y cobrar')"
    :cancel-text="$tv('Cancelar')"
    :loading="isSubmitting"
    :error="belowCostApprovalError"
    @cancel="closeBelowCostModal"
    @confirm="handleBelowCostApproval"
  />

  <!-- 手工改价授权弹窗：整单所有手工价一次确认 -->
  <PosPriceApprovalModal
    :visible="priceApprovalVisible"
    :loading="isSubmitting"
    :error="priceApprovalError"
    @cancel="closePriceApproval"
    @confirm="handlePriceApproval"
  />

  <!-- 结账成功提示动画 -->

    <!-- 逾期应收看板 -->
    <PosReceivablesModal
      v-model:visible="overdueModalVisible"
      :loading="overdueLoading"
      :summary="overdueSummary"
      :company-name="systemConfig?.company_name || ''"
      @refresh="fetchOverdue"
    />

    <PosShiftModal
      v-model:visible="shiftReportModalVisible"
      :can-close-cash="canCloseCash"
      :can-manage-shifts="hasPermission('shift:manage')"
      :fiscal-mode="isFiscalCheckout"
      @toast="({ message, type }) => showToast(message, type)"
      @shift-changed="refreshShiftStatus"
    />

    <!-- 批发开单（赊账 + 送货单） -->
    <WholesaleOrderView
      v-if="isMayor"
      ref="wholesaleViewRef"
      :partsList="partsList"
      :clientsList="localClientsList"
      :bcvRate="bcvRate"
      :currentUser="currentUser"
      :t="t"
      :currentDateTime="currentDateTime"
      :isConnected="isConnected"
      :printer-ready="printerReady"
      :overdueCount="overdueSummary.clients_count || 0"
      :heldOrders="heldOrders"
      :systemConfig="systemConfig"
      @close="executeExitPos"
      @switch-sale-mode="$emit('switch-sale-mode', $event)"
      @refresh="refreshAfterWholesale"
      @open-history="handleHistoryClick"
      @open-overdue="openOverdueModal"
      @open-quotations="openQuotationHistoryModal"
      @open-help="helpModalVisible = true"
      @open-shift="openShiftReportModal"
      @create-client="(name) => prepareCreateClient(name, 'Mayorista')"
    />
</template>

<script setup>
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS } from "../utils/searchUtils";
import { pickPrice } from "../utils/pricing";
import { formatMoney, formatNumber, toMoney } from "../utils/money";
import { formatQty, qtyStep, normalizeQty, roundQty } from "../utils/quantity";
import AppButton from "./ui/AppButton.vue";
import PosHeader from "./pos/PosHeader.vue";
import PosReceivablesModal from "./pos/PosReceivablesModal.vue";
import WholesaleOrderView from "./pos/WholesaleOrderView.vue";
import PosGridFooter from "./pos/PosGridFooter.vue";
import PosPaymentPanel from "./pos/PosPaymentPanel.vue";
import PosRecallModal from "./pos/PosRecallModal.vue";
import PosClientPicker from "./pos/PosClientPicker.vue";
import ClientFormModal from "./clients/ClientFormModal.vue";
import PosShiftReportModal from "./pos/PosShiftReportModal.vue";
import {
  goodsTotalUsd as calcGoodsTotal,
  grossGoodsTotalUsd as calcGrossGoodsTotal,
  baseTotalUsd as calcBaseTotal,
  taxTotalUsd as calcTaxTotal,
  paidTotalUsd as calcPaidTotal,
  balanceUsd as calcBalance,
  lineAmountCents,
  cashUsdToSettle,
} from "../utils/pos/calc";
import { fmtPrimary, fmtBsChannel, fmtUsdChannel } from "../utils/pos/format";
import {
  Package,
  Lock,
  CreditCard,
  Banknote,
  Receipt,
  Trash2,
  Printer,
  Zap,
  CheckCircle2,
  DollarSign,
  Wallet,
  ChevronDown,
  AlertTriangle,
  X,
} from "lucide-vue-next";

const paymentPanelRef = ref(null);

import { ref, computed, onMounted, onUnmounted, watch, nextTick } from "vue";
import { apiFetch, formatApiError, readApiError } from "../utils/api";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { localeDateTime } from "../utils/date";
import { playScanFeedback } from "../utils/scanFeedback";
import PosCartTable from "./pos/PosCartTable.vue";
import PosScanBar from "./pos/PosScanBar.vue";
import { usePosPrint } from "../composables/usePosPrint";
import { printOrPreviewOrderA4 } from "../utils/print/orderA4";
import { useInventory } from "../composables/useInventory";
import {
  startPrintAgentMonitor,
  stopPrintAgentMonitor,
} from "../composables/usePrintAgent";
import ConfirmDialog from "./ConfirmDialog.vue";
import ApprovalPasswordModal from "./ApprovalPasswordModal.vue";
import PosPriceApprovalModal from "./pos/PosPriceApprovalModal.vue";
import BaseModal from "./ui/BaseModal.vue";
import PosHelpModal from "./pos/PosHelpModal.vue";
import PosHistoryModal from "./pos/PosHistoryModal.vue";
import QuotationHistoryModal from "./pos/QuotationHistoryModal.vue";
import PosShiftModal from "./pos/PosShiftModal.vue";

const { t } = useI18n();
const { fetchBcvRate } = useInventory();
const { hasPermission } = usePermissions();
const canApproveBelowCost = computed(() => hasPermission("pos:discount"));
const canHoldOrders = computed(() => hasPermission("pos:hold"));
const canRefundOrders = computed(() => hasPermission("pos:refund"));

const tExt = computed(() => {
  return localize({
    clientSelected: "Cliente Seleccionado",
    noClientSelected: "Sin cliente",
    cartOem: "Código",
    cartName: "Producto",
    cartPrice: "Precio ($ / Bs.)",
    cartQty: "Cantidad",
    cartSubtotal: "Subtotal ($ / Bs.)",
    cartAction: localize("Acción"),
    cartEmpty: "Agregue productos escaneando o presionando [/]",
    recallTitle: "Ventas pendientes",
    recallBtn: "Recuperar",
    recallVoid: "Descartar",
    recallTime: "Hora:",
    recallEmpty: "No hay ventas pendientes",
    recallNoMatch: "No hay ventas pendientes con esa búsqueda",
    recallSearch: "Buscar N° o cliente…",
    recallFound: "ventas",
    shiftTitle: "Cierre de caja y Resumen",
    shiftSystemTitle: "1. Esperado por Sistema",
    shiftTodayOnly: "Solo hoy",
    shiftTotalRevenue: "Total Ventas",
    shiftActualTitle: "2. Conteo Real del Cajero",
    shiftActualDesc: "Escriba el efectivo contado",
    shiftDiff: "Diferencia",
    shiftTotalDiff: "Diferencia Total",
    shiftNotes: "Notas de Diferencia",
    shiftNotesPlace: "Ej.: faltó sencillo…",
    shiftConfirm: "Confirmar Cierre",
    ticketTitle: "Vista Previa de Recibo",
    ticketClient: "Cliente",
    ticketOperator: "Cajero",
    ticketPayment: "Desglose de Pago",
    ticketTotal: "Total",
    ticketPrinting: "Emitiendo...",
    clientModalTitle: "Seleccionar cliente",
    clientModalSearch: "Buscar por nombre, teléfono o RIF…",
    clientNoPhone: "Sin teléfono",
    clientSelectBtn: "Elegir",
    clientNotFound: "No encontramos ese cliente. Puede crearlo ahora.",
    createThisClient: "Crear este cliente",
    typeToSearch: "Escriba para buscar…",
    createClientTitle: "Crear cliente",
    newClientBtn: "Nuevo cliente",
    clientTypeRegular: "Normal",
    clientTypeMayor1: "Mayor 1",
    clientTypeMayor2: "Mayor 2",
    clientTypeMayor3: "Mayor 3",
    isSpecialTaxpayer: "Contribuyente Especial (Retención IVA)",
    exitTitle: "¿Salir de Detal?",
    exitMsg: "Si sale ahora, la venta en curso se perderá.",
    toastStockError: "No hay stock suficiente.",
    toastHoldSuccess: "Venta pausada. Puede recuperarla en Pendientes.",
    toastHoldEmpty: "Agregue productos antes de pausar la venta.",
    toastHoldError: "No se pudo pausar la venta. Intente de nuevo.",
    toastRecallSuccess: "Venta recuperada.",
    toastRecallError: "No se pudo recuperar la venta.",
    toastCheckoutSuccess: "Factura emitida N°",
    toastCheckoutError: "No se pudo completar el cobro.",
    toastReturnSuccess: "Productos devueltos al inventario.",
    toastReturnError: "No se pudo devolver al inventario.",
    toastReprint: "Ticket reimpreso.",
    checkoutSuccessTitle: "¡Factura emitida!",
    toastClientCreated: "Cliente creado y seleccionado.",
    errorRequired: "Escriba el nombre del cliente.",
    printOrderNo: "Factura N°:",
    printDate: "Fecha:",
    printClient: "Cliente:",
    printOperator: "Cajero:",
    printItemsTitle: "Producto",
    printQtyTitle: "Cant.",
    cartUnit: "Unidad",
    printSubtotalTitle: "Subtotal",
    printPaymentTitle: "Pagos:",
    printThanks: "¡Gracias por su compra!",
    rifFormatError: "RIF inválido.",
    phoneFormatError: "Formato de teléfono inválido",
  });
});

const props = defineProps({
  mode: { type: String, default: "detal" },
  partsList: Array,
  clientsList: Array,
  cartItems: Array,
  quoteClientId: { type: [Number, String], default: null },
  quoteClientName: { type: String, default: "" },
  bcvRate: { type: Number, default: 0 },
  bcvRateMeta: { type: Object, default: () => ({}) },
  currentDateTime: String,
  currentUser: Object,
  fiscalCheckout: { type: Boolean, default: false },
  // 税控开票由 Facturación 壳层注入；共享 POS 不认识税控接口。
  requestFiscalInvoice: { type: Function, default: null },
  canViewSalesHistory: { type: Boolean, default: true },
  canCloseCash: { type: Boolean, default: true },
  canViewCashClose: { type: Boolean, default: true },
});

const emit = defineEmits([
  "add-to-cart",
  "generate-quote",
  "exit-pos",
  "clear-cart",
  "refresh-clients",
  "switch-sale-mode",
  "open-fiscal-queue",
]);

const deskSearchQuery = ref("");
const quoteClientName = ref("");
// 税控正单不允许客户默认兜底：只有User显式点了「Cliente general」才算散客。
const walkInChosen = ref(false);
const quoteClientId = ref(null);
const quoteClientRif = ref("");
const paymentReference = ref("");
const searchInputRef = ref(null);
const scanBuffer = ref("");
let scanLastKeyAt = 0;
let scanBufferTimer = null;
const lastScan = ref(null);
const posTopBarRef = ref(null);
const selectedIndex = ref(0);
const selectedCartIndex = ref(0);
const cartTableRef = ref(null);
const scanBarRef = ref(null);
const selectedCartItem = computed(() => props.cartItems?.[selectedCartIndex.value] || null);
const cartUnitCount = computed(() =>
  (props.cartItems || []).reduce(
    (sum, item) =>
      sum +
      (Number(item.base_quantity) || Number(item.quantity) || 0),
    0,
  ),
);

// 原地更新父组件购物车，避免每次改数量/价格都清空再重建，
// 否则表格会丢失当前单元格焦点，键盘流会断。
const updateCart = (newCart) => {
  if (!props.cartItems) return;
  props.cartItems.splice(
    0,
    props.cartItems.length,
    ...(newCart || []).map((item) => ({ ...item })),
  );
};
const activeItemRef = ref(null);
const exitConfirmVisible = ref(false);
let lastModalCloseAt = 0;
let modalOpenAtEsc = false;
const markModalClosed = () => {
  lastModalCloseAt = Date.now();
};
// 捕获阶段先记下"按下 ESC 的那一刻是否有弹窗"，避免 Radix 先卸载弹窗导致误判
// 任何自建遮罩弹窗（含收款面板）打开时，全局快捷键都必须让位，
// 只保留弹窗内部的按键与 ESC 关闭。
const anyOverlayOpen = () =>
  Boolean(
    document.querySelector(
      ".erp-modal-content, .erp-modal-overlay, [data-erp-overlay='1']",
    ),
  );

const captureEscState = (e) => {
  if (e.key === "Escape") {
    modalOpenAtEsc = hasBlockingPosModal() || anyOverlayOpen();
  }
};

const itemInputQuantities = ref([]);

watch(
  () => props.cartItems,
  (newItems) => {
    itemInputQuantities.value = newItems.map((i) => String(i.quantity));
  },
  { deep: true, immediate: true },
);

const applyMultiplierQuantity = (index) => {
  const raw = String(itemInputQuantities.value[index] || "").trim();
  const item = props.cartItems[index];
  if (!item) return;
  let targetQty = item.quantity;
  if (raw.includes("*")) {
    const parts = raw.split("*");
    const multiplier = parseInt(parts[0]);
    if (!isNaN(multiplier) && multiplier > 0) targetQty = multiplier;
  } else {
    const allowDecimal =
      (item.unit_code || "base") === "base" &&
      Boolean(item.base_unit_allows_decimal);
    const parsed = allowDecimal ? parseFloat(raw) : parseInt(raw);
    if (!isNaN(parsed) && parsed > 0) targetQty = parsed;
  }
  const allowDecimal =
    (item.unit_code || "base") === "base" &&
    Boolean(item.base_unit_allows_decimal);
  item.quantity = normalizeQty(targetQty, {
    allowDecimal,
    min: allowDecimal ? 0.001 : 1,
  });
  itemInputQuantities.value[index] = String(item.quantity);
};

// 收款面板默认用玻利瓦尔展示（委内瑞拉现场主币种）。
const primaryCurrency = ref("BS");
const toggleMainCurrency = () => {
  primaryCurrency.value = primaryCurrency.value === "USD" ? "BS" : "USD";
};

const cardPosInputRef = ref(null);
const biopagoInputRef = ref(null);
const pagoMovilInputRef = ref(null);
const cashBsInputRef = ref(null);
const cashUsdInputRef = ref(null);
const referenceInputRef = ref(null);

const paymentSplit = ref({
  cardPos: 0,
  biopago: 0,
  pagoMovil: 0,
  cashBs: 0,
  cashUsd: 0,
});
const checkoutModalVisible = ref(false);
const checkoutDialogRef = ref(null);
const lastFocusBeforeCheckout = ref(null);

const localClientsList = ref([]);
const selectedClientDetails = computed(() => {
  if (!quoteClientId.value) return null;
  const list =
    localClientsList.value.length > 0
      ? localClientsList.value
      : props.clientsList;
  return (
    list?.find((c) => String(c.id) === String(quoteClientId.value)) || null
  );
});
// Detal / Facturación = Normal：价格和 Tarifa 都锁死，客户档位不参与。
// 只有 Mayor（WholesaleOrderView）才按客户档位取价。
const isRetailSale = computed(() => true);

const canEditDiscount = computed(() => hasPermission("pos:discount"));
const canEditClients = computed(
  () => hasPermission("clients:manage") || hasPermission("clients:edit"),
);
const catalogUnitPrice = (item) => {
  if (!item) return 0;
  if ((item.unit_code || "base") === "base") return Number(item.base_price) || 0;
  return Number(item.packaging_price) || 0;
};
const manualPriceLines = computed(() =>
  (props.cartItems || [])
    .map((item) => {
      const catalogPrice = catalogUnitPrice(item);
      const submittedPrice = Number(item.price) || 0;
      if (catalogPrice <= 0 || Math.abs(catalogPrice - submittedPrice) <= 0.01) {
        return null;
      }
      return {
        oem: item.oem,
        name: item.name,
        brand: item.brand,
        unit_code: item.unit_code || "base",
        catalog_price: catalogPrice,
        submitted_price: submittedPrice,
        difference: submittedPrice - catalogPrice,
      };
    })
    .filter(Boolean),
);
const discountOverride = ref(null);
// Detal / Facturación 默认 0 折扣；只有授权岗位可以手动加临时折扣。
// 客户档案里的 discount_percent 不再自动带入这两个收银台。
const clientDiscountPercent = computed(() => 0);
const effectiveDiscountPercent = computed(() =>
  discountOverride.value == null
    ? clientDiscountPercent.value
    : Math.min(100, Math.max(0, Number(discountOverride.value) || 0)),
);

const goodsTotalUsd = computed(() =>
  calcGoodsTotal(props.cartItems, effectiveDiscountPercent.value),
);
const grossGoodsUsd = computed(() => calcGrossGoodsTotal(props.cartItems));
const discountAmountUsd = computed(() =>
  Math.max(0, Math.round((grossGoodsUsd.value - goodsTotalUsd.value) * 100) / 100),
);
const totalBaseUsd = computed(() =>
  calcBaseTotal(props.cartItems, effectiveDiscountPercent.value),
);
const totalTaxUsd = computed(() =>
  calcTaxTotal(goodsTotalUsd.value, totalBaseUsd.value),
);
const systemConfig = ref({
  company_name: "TOSTIYK (TK) - VENEZUELA",
  rif: "J-00000000-0",
  address: "Valencia, Carabobo",
});

const igtfAmountUsd = ref(0);
const igtfRate = computed(() => {
  const rate = Number(systemConfig.value?.igtf_rate);
  // 审计批次5 W10：设置拉取失败时不得猜 0.03 ——
  // 与服务端配置不一致会让税控正单被 400 拒收且毫无提示。
  return Number.isFinite(rate) && rate >= 0 && rate <= 0.2 ? rate : null;
});
const maxIgtfUsd = computed(() => {
  // 全部货款都以现金 USD 支付时的 IGTF 上限，供收款面板空格补全使用。
  if (!props.fiscalCheckout || igtfRate.value == null) return 0;
  return toMoney(goodsTotalUsd.value * Number(igtfRate.value));
});

const autoIgtfUsd = computed(() => {
  // IGTF 只在税控财政发票（Facturación）计征；内部销售/送货单为 0。
  if (!props.fiscalCheckout) return 0;
  if (igtfRate.value == null) return 0;
  const cashUsd = Number(paymentSplit.value?.cashUsd) || 0;
  const taxable = Math.min(Math.max(0, cashUsd), goodsTotalUsd.value);
  return toMoney(taxable * igtfRate.value);
});
watch(
  [goodsTotalUsd, () => paymentSplit.value?.cashUsd, igtfRate, () => props.fiscalCheckout],
  () => {
    igtfAmountUsd.value = autoIgtfUsd.value;
  },
  { immediate: true },
);
const totalUsd = computed(() => {
  const totalCents =
    Math.round(goodsTotalUsd.value * 100) +
    Math.round(igtfAmountUsd.value * 100);
  return totalCents / 100;
});
const totalPaidUsd = computed(() =>
  calcPaidTotal(paymentSplit.value, props.bcvRate),
);
const rateReady = computed(
  () => Number(props.bcvRate) > 0 && props.bcvRateMeta?.stale !== true,
);
const balanceRemaining = computed(() =>
  calcBalance(totalUsd.value, totalPaidUsd.value),
);
const amountOwedUsd = computed(
  () =>
    Math.max(
      0,
      Math.round(totalUsd.value * 100) - Math.round(totalPaidUsd.value * 100),
    ) / 100,
);
const hasInvalidPaymentAmounts = computed(() =>
  Object.values(paymentSplit.value).some((amount) => {
    const value = Number(amount);
    return !Number.isFinite(value) || value < 0;
  }),
);
const isFullyPaid = computed(
  () => totalUsd.value > 0 && amountOwedUsd.value === 0,
);

const handlePaymentPanelKeydown = (e) => {
  if (e.key !== "Enter") return;
  const channel = e.target?.dataset?.channel;
  if (channel) {
    handlePaymentKeydown(e, channel);
    return;
  }
  // 回单号输入框直接 Enter = 快速结账
  if (
    e.target?.tagName === "INPUT" &&
    isFullyPaid.value &&
    !isSubmitting.value
  ) {
    e.preventDefault();
    handleCheckout();
  }
};

const handlePaymentKeydown = (e, channelKey) => {
  const orderSequence = [
    "cardPos",
    "biopago",
    "pagoMovil",
    "cashBs",
    "cashUsd",
    "reference",
  ];
  const currentIndex = orderSequence.indexOf(channelKey);

  if (e.ctrlKey && e.key === "Enter") {
    e.preventDefault();
    e.stopPropagation();
    if (props.cartItems.length > 0 && !isSubmitting.value) {
      handleCheckout();
    }
    return;
  }

  if (e.key === "ArrowUp") {
    e.preventDefault();
    if (currentIndex > 0) {
      const prevKey = orderSequence[currentIndex - 1];
      focusPaymentChannel(prevKey);
    }
    return;
  }

  if (e.key === "ArrowDown") {
    e.preventDefault();
    if (currentIndex !== -1 && currentIndex < orderSequence.length - 1) {
      const nextKey = orderSequence[currentIndex + 1];
      focusPaymentChannel(nextKey);
    }
    return;
  }

  if (channelKey === "reference") return;

  if (e.key === " " || e.key === "=") {
    e.preventDefault();
    const rate = Number(props.bcvRate) || 0;
    if (rate <= 0) return;
    // 空格补其他渠道时先丢掉“默认刷卡占位”，否则会同时记两笔。
    if (channelKey !== "cardPos" && cardPosIsDefaultPlaceholder.value) {
      paymentSplit.value.cardPos = 0;
    }
    let otherPaidInUsd = 0;
    for (const k in paymentSplit.value) {
      if (k !== channelKey) {
        const val = Number(paymentSplit.value[k]) || 0;
        if (k === "cashUsd" || k === "zelle" || k === "usdt") {
          otherPaidInUsd += val;
        } else {
          otherPaidInUsd += val / rate;
        }
      }
    }

    if (channelKey === "cashUsd") {
      // 空格补全必须把现金 USD 的 IGTF 一起补进来；否则第一下只补货款，
      // total 因 IGTF 上涨后仍差 3%，收银员会以为补全失效。
      const cashAmount =
        props.fiscalCheckout && igtfRate.value != null
          ? cashUsdToSettle(goodsTotalUsd.value, otherPaidInUsd, igtfRate.value)
          : Math.max(0, goodsTotalUsd.value - otherPaidInUsd);
      paymentSplit.value.cashUsd = toMoney(cashAmount);
    } else {
      // 非现金渠道不产生 IGTF，补的是含已计 IGTF 的剩余总额。
      const neededUsd = Math.max(0, totalUsd.value - otherPaidInUsd);
      paymentSplit.value[channelKey] = toMoney(neededUsd * rate);
    }
    return;
  }

  if (e.key === "Enter") {
    e.preventDefault();
    if (isFullyPaid.value && !isSubmitting.value) {
      handleCheckout();
      return;
    }
    if (currentIndex !== -1 && currentIndex < orderSequence.length - 1) {
      const nextKey = orderSequence[currentIndex + 1];
      focusPaymentChannel(nextKey);
    }
  }
};

const focusPaymentChannel = (channel) => {
  // F1~F4 在支付面板未打开时先打开面板，再聚焦对应渠道
  if (!checkoutModalVisible.value) {
    checkoutModalVisible.value = true;
    nextTick(() => focusPaymentChannel(channel));
    return;
  }
  if (!paymentPanelRef.value) return;
  const refMap = {
    cardPos: 'cardPosInputRef',
    biopago: 'biopagoInputRef',
    pagoMovil: 'pagoMovilInputRef',
    cashBs: 'cashBsInputRef',
    cashUsd: 'cashUsdInputRef',
    reference: 'referenceInputRef',
  };
  const target = paymentPanelRef.value[refMap[channel]];
  if (target) {
    if (typeof target.focus === 'function') {
      target.focus();
    } else if (target.$el && typeof target.$el.focus === 'function') {
      target.$el.focus();
    }
  }
};

const blankPaymentSplit = () => ({
  cardPos: 0,
  biopago: 0,
  pagoMovil: 0,
  cashBs: 0,
  cashUsd: 0,
});

const allPaymentSplitsZero = computed(() =>
  ["cardPos", "biopago", "pagoMovil", "cashBs", "cashUsd"].every(
    (key) => Math.round((Number(paymentSplit.value[key]) || 0) * 100) === 0,
  ),
);

const onlyCardSplitHasValue = computed(
  () =>
    Math.round((Number(paymentSplit.value.cardPos) || 0) * 100) !== 0 &&
    ["biopago", "pagoMovil", "cashBs", "cashUsd"].every(
      (key) => Math.round((Number(paymentSplit.value[key]) || 0) * 100) === 0,
    ),
);

// 打开收款面板时刷卡框会预填“含 IGTF 的应收总额”，这只是占位。
// 空格补其他渠道时必须忽略它，否则会把占位当成已收款，补出 0。
const cardPosIsDefaultPlaceholder = computed(() => {
  const rate = Number(props.bcvRate) || 0;
  const total = Number(totalUsd.value) || 0;
  return (
    rate > 0 &&
    total > 0 &&
    onlyCardSplitHasValue.value &&
    Math.abs((Number(paymentSplit.value.cardPos) || 0) - total * rate) <= 0.02
  );
});

/** 默认刷卡金额 = 含 IGTF 的应收总额（不是商品小计） */
const applyDefaultCardSplit = () => {
  const rate = Number(props.bcvRate) || 0;
  const total = Number(totalUsd.value) || 0;
  if (rate > 0 && total > 0) {
    paymentSplit.value = {
      ...blankPaymentSplit(),
      cardPos: toMoney(total * rate),
    };
  } else {
    paymentSplit.value = blankPaymentSplit();
  }
};

watch(
  totalUsd,
  (newVal, oldVal) => {
    const rate = Number(props.bcvRate) || 0;
    const oldTotal = Number(oldVal) || 0;
    const newTotal = Number(newVal) || 0;
    if (checkoutModalVisible.value) {
      // 面板已打开：只有“刷卡金额仍等于旧应收”的初始状态才跟随 IGTF/折扣更新；
      // 收银员一旦手工改过刷卡金额或拆了渠道，就不覆盖。
      const cardPos = Number(paymentSplit.value.cardPos) || 0;
      const untouchedDefault =
        onlyCardSplitHasValue.value &&
        Math.abs(cardPos - oldTotal * rate) <= 0.02;
      if (untouchedDefault && rate > 0 && newTotal > 0) {
        paymentSplit.value.cardPos = toMoney(newTotal * rate);
      }
      return;
    }
    applyDefaultCardSplit();
  },
  { immediate: true },
);

// 汇率在后台自动更新时，未动过的“默认刷卡”也跟着换，避免用旧价开单。
watch(
  () => props.bcvRate,
  (newRate, oldRate) => {
    if (checkoutModalVisible.value) return;
    const rate = Number(newRate) || 0;
    const previousRate = Number(oldRate) || 0;
    const total = Number(totalUsd.value) || 0;
    const cardPos = Number(paymentSplit.value.cardPos) || 0;
    if (
      onlyCardSplitHasValue.value &&
      total > 0 &&
      rate > 0 &&
      previousRate > 0 &&
      Math.abs(cardPos - total * previousRate) <= 0.02
    ) {
      paymentSplit.value.cardPos = toMoney(total * rate);
    }
  },
);

watch(
  () => props.cartItems.length,
  (newLen) => {
    if (newLen === 0) {
      selectedCartIndex.value = 0;
    } else if (selectedCartIndex.value >= newLen) {
      selectedCartIndex.value = newLen - 1;
    }
  },
);

const fetchSystemSettings = async () => {
  try {
    const res = await apiFetch("/api/settings");
    if (res.ok) {
      const data = await res.json();
      
      systemConfig.value = { ...systemConfig.value, ...data };
    } else {
      console.error("【POS】拉取配置失败，状态码:", res.status); // 新增这行
    }
  } catch (e) {
    console.error("【POS】拉取配置异常:", e);
  }
};

const heldOrders = ref([]);
const recallModalVisible = ref(false);
const fetchHeldOrders = async () => {
  if (!canHoldOrders.value) {
    heldOrders.value = [];
    return;
  }
  try {
    // Detal / Mayor 各自独立挂单池，避免把另一模式的挂单取回后按错价格结算。
    const mode = props.mode === "mayor" ? "mayor" : "detal";
    const res = await apiFetch(`/api/held-orders?sale_mode=${mode}`);
    if (res.ok) heldOrders.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};

const completedOrders = ref([]);
const historyModalVisible = ref(false);
const quotationHistoryModalVisible = ref(false);
const shiftReportModalVisible = ref(false);
const wholesaleViewRef = ref(null);
const shiftPendingFloat = ref(false);

const pendingRequestId = ref(null);
const pendingRequestIdSignature = ref(null);
const refundRequestId = ref(null);
// 审计批次5 W9：退款幂等键与「订单」绑定，重开弹窗不再换新键；
// 同一订单的退款重试复用同一 request_id，后端不会双退。
const refundRequestKey = ref(null);
const makeRequestId = () => {
  try {
    return crypto.randomUUID();
  } catch (e) {
    return `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }
};
const isPreviewReady = ref(false);
const helpModalVisible = ref(false);
const toastMessage = ref("");
const toastType = ref("success");
const checkoutSuccessVisible = ref(false);

let toastTimer = null;

const showToast = (msg, type = "error") => {
  toastMessage.value = msg;
  toastType.value = type;
  if (toastTimer) clearTimeout(toastTimer);
  resetScanBuffer();
  toastTimer = setTimeout(() => {
    toastMessage.value = "";
  }, 3000);
};

const {
  isConnected,
  printerReady,
  pdfPrinterReady,
  printPdfViaAgent,
  receiptPreviewVisible,
  previewIframe,
  autoPrintReceipt,
  printFromPreview,
  previewOrderTicket,
  reprintOrderTicket,
  openCashDrawer,
} = usePosPrint(showToast, systemConfig);


const clientModalVisible = ref(false);

const searchClientsForPicker = async (query) => {
  try {
    const res = await apiFetch(
      `/api/clients/lookup?q=${encodeURIComponent(query)}&limit=50`,
    );
    if (!res.ok) return [];
    const data = await res.json();
    return data.items || [];
  } catch (e) {
    console.error("搜索客户失败", e);
    return [];
  }
};

const openClientSearchModal = async () => {
  // 立即用 props 兜底打开弹窗，避免网络阻塞 UI
  localClientsList.value = props.clientsList || [];
  clientModalVisible.value = true;

  // 后台异步补充最新客户列表
  try {
    const res = await apiFetch("/api/clients");
    if (res.ok) localClientsList.value = await res.json();
  } catch (e) {
    console.error("拉取客户列表失败", e);
  }
};

const repriceCartForClient = () => {
  (props.cartItems || []).forEach((item) => {
    // 先锁定 Normal：即使商品已归档、partsList 里找不到，也不能把旧 Mayor 档位带进 Detal。
    item.price_tier = "Normal";
    item.tier_manual = false;
    const part = props.partsList?.find(
      (candidate) =>
        candidate.oem === item.oem &&
        (candidate.brand || "GENERAL") === (item.brand || "GENERAL"),
    );
    if (!part) {
      item.base_price = Number(item.base_price) || 0;
      return;
    }
    // Detal / Facturación 始终用 Normal；客户档位只在 Mayor 生效。
    const basePrice = pickPrice(part, "Normal");
    const packagingQty = packagingQtyFor(part);
    item.base_price = basePrice;
    item.packaging_qty = packagingQty;
    item.packaging_price = basePrice * packagingQty;
    item.price =
      (item.unit_code || "base") === "base" ? basePrice : item.packaging_price;
  });
};

const upsertLocalClient = (client) => {
  if (!client?.id) return;
  const existingIndex = localClientsList.value.findIndex(
    (c) => String(c.id) === String(client.id),
  );
  if (existingIndex >= 0) {
    localClientsList.value.splice(existingIndex, 1, {
      ...localClientsList.value[existingIndex],
      ...client,
    });
  } else {
    localClientsList.value = [...localClientsList.value, client];
  }
};

const selectClient = (client) => {
  walkInChosen.value = !client;
  if (!client) {
    quoteClientName.value = "Consumidor final";
    quoteClientId.value = null;
    quoteClientRif.value = "";
  } else {
    quoteClientName.value = client?.name || "";
    quoteClientId.value = client?.id ?? null;
    quoteClientRif.value = client?.rif_or_cedula || client?.rif || "";
  }
  repriceCartForClient(client?.client_type || "Normal");
  clientModalVisible.value = false;
};

// clients:view 不再返回 RIF；POS 只按当前选中的客户拉取开票最小资料。
let invoiceProfileRequest = 0;
const loadInvoiceProfile = async (clientId) => {
  if (!clientId) return;
  const requestId = ++invoiceProfileRequest;
  try {
    const res = await apiFetch(`/api/clients/${clientId}/invoice-profile`);
    if (!res.ok) return;
    const data = await res.json();
    if (requestId === invoiceProfileRequest && String(quoteClientId.value) === String(clientId)) {
      quoteClientRif.value = data.rif_or_cedula || "";
    }
  } catch (e) {
    console.error("拉取客户开票资料失败", e);
  }
};

watch(
  () => quoteClientId.value,
  (clientId) => {
    if (clientId) loadInvoiceProfile(clientId);
  },
  { immediate: true },
);

// 移除了原本会覆盖用户当前选择的 watch（props 仅作初始化兜底）
// POS 页面以收银员当前选择为准


const setDiscountPercent = (value) => {
  const next = Math.min(100, Math.max(0, Math.round((Number(value) || 0) * 100) / 100));
  discountOverride.value = next === clientDiscountPercent.value ? null : next;
};
const resetClientDiscount = () => {
  discountOverride.value = null;
};
watch(
  selectedClientDetails,
  () => {
    discountOverride.value = null;
  },
  { flush: "post" },
);

// 报价页会通过共享购物车状态回填客户；父层传入后同步到本页，
// 让客户类型价和折扣立即生效。
watch(
  () => props.quoteClientId,
  (id) => {
    if (String(id ?? "") !== String(quoteClientId.value ?? "")) {
      quoteClientId.value = id ?? null;
      discountOverride.value = null;
    }
  },
  { immediate: true },
);
watch(
  () => props.quoteClientName,
  (name) => {
    if (name && name !== quoteClientName.value) quoteClientName.value = name;
  },
  { immediate: true },
);

const clearClient = () => {
  quoteClientName.value = "";
  quoteClientId.value = null;
  quoteClientRif.value = "";
  walkInChosen.value = false;
};

const newClientModalVisible = ref(false);
const isSavingClient = ref(false);
const editClientModalVisible = ref(false);
const editingClient = ref({});
const isSavingEditedClient = ref(false);

const openEditClient = async (client) => {
  if (!client?.id) return;
  try {
    // 选客列表是脱敏/精简数据，直接回写会清空地址、备注和信用额度。
    // 编辑前取一次完整档案，保证弹窗里看到的就是库里的值。
    const res = await apiFetch(`/api/clients/${client.id}/edit-profile`);
    if (!res.ok) {
      showToast(formatApiError(await res.json(), res.status), "error");
      return;
    }
    editingClient.value = await res.json();
    clientModalVisible.value = false;
    editClientModalVisible.value = true;
  } catch (e) {
    showToast(tExt.value.error || "No se pudo abrir el cliente", "error");
  }
};

const saveEditedClient = async (form) => {
  const clientId = editingClient.value?.id;
  if (!clientId) return;
  const payload = {
    ...editingClient.value,
    ...form,
    name: String(form.name || "").trim(),
    client_code: String(form.client_code || "").trim(),
    store_name: String(form.store_name || "").trim(),
    address: String(form.address || "").trim(),
    phone: String(form.phone || "").trim(),
    rif_or_cedula: String(form.rif_or_cedula || "").trim().toUpperCase(),
    notes: String(form.notes || "").trim(),
    credit_limit: Math.max(0, Number(form.credit_limit) || 0),
    discount_percent: Math.min(100, Math.max(0, Number(form.discount_percent) || 0)),
    payment_terms: Math.max(0, Math.trunc(Number(form.payment_terms) || 0)),
  };
  if (!payload.name) {
    showToast(tExt.value.errorRequired, "error");
    return;
  }
  isSavingEditedClient.value = true;
  try {
    const res = await apiFetch(`/api/clients/${clientId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let message = "Error";
      try {
        message = formatApiError(await res.json(), res.status);
      } catch (e) {}
      showToast(message, "error");
      return;
    }
    const data = await res.json();
    upsertLocalClient(data);
    if (String(quoteClientId.value) === String(clientId)) {
      quoteClientName.value = data.name || quoteClientName.value;
      quoteClientRif.value = data.rif_or_cedula || data.rif || "";
      repriceCartForClient(data.client_type || "Normal");
    }
    editClientModalVisible.value = false;
    clientModalVisible.value = true;
    showToast(tExt.value.toastClientUpdated || "Cliente actualizado", "success");
    emit("refresh-clients");
  } catch (e) {
    showToast("" + tExt.value.error, "error");
  } finally {
    isSavingEditedClient.value = false;
  }
};

const closeNewClientModal = () => {
  // 保存中禁止关闭，避免请求回来时弹窗状态错乱
  if (isSavingClient.value) return;
  newClientModalVisible.value = false;
};
const newClientForm = ref({
  name: "",
  client_code: "",
  store_name: "",
  phone: "",
  rif_type: "V",
  rif_number: "",
  address: "",
  credit_limit: 500,
  discount_percent: 0,
  payment_terms: 30,
  client_type: "Normal",
  notes: "",
  tax_agent_type: "NONE",
  spe_valid_until: "",
});

const formatPhoneNumber = (e) => {
  let val = e.target.value.replace(/\D/g, "");
  if (val.length > 10) val = val.slice(0, 10);
  newClientForm.value.phone = val;
};

const formatRifNumber = (e) => {
  let val = e.target.value.replace(/\D/g, "");
  if (val.length > 9) val = val.slice(0, 9);
  newClientForm.value.rif_number = val;
};

const prepareCreateClient = (nameToCreate, clientType = "Normal") => {
  newClientForm.value = {
    name: nameToCreate || "",
    client_code: "",
    store_name: "",
    phone: "",
    rif_type: "V",
    rif_number: "",
    address: "",
    credit_limit: 500,
    discount_percent: 0,
    payment_terms: 30,
    client_type: clientType,
    notes: "",
    tax_agent_type: "NONE",
    spe_valid_until: "",
  };
  clientModalVisible.value = false;
  newClientModalVisible.value = true;
};

const saveNewClient = async () => {
  if (!newClientForm.value.name.trim()) {
    showToast(tExt.value.errorRequired, "error");
    return;
  }
  if (
    newClientForm.value.rif_number &&
    !/^\d{8,9}$/.test(newClientForm.value.rif_number)
  ) {
    showToast(tExt.value.rifFormatError, "error");
    return;
  }
  if (newClientForm.value.phone && newClientForm.value.phone.length !== 10) {
    showToast(tExt.value.phoneFormatError, "error");
    return;
  }
  if (
    isFiscalCheckout.value &&
    newClientForm.value.tax_agent_type !== "NONE" &&
    !newClientForm.value.rif_number
  ) {
    showToast(localize("Indique el RIF del cliente para facturación fiscal."), "error");
    return;
  }

  const finalRif = newClientForm.value.rif_number
    ? `${newClientForm.value.rif_type}-${newClientForm.value.rif_number}`
    : "";
  const finalPhone = newClientForm.value.phone
    ? `+58${newClientForm.value.phone}`
    : "";

  const payload = {
    name: newClientForm.value.name.trim(),
    client_code: (newClientForm.value.client_code || "").trim(),
    store_name: (newClientForm.value.store_name || "").trim(),
    rif_or_cedula: finalRif,
    phone: finalPhone,
    address: (newClientForm.value.address || "").trim(),
    credit_limit: Math.max(0, Number(newClientForm.value.credit_limit) || 0),
    discount_percent: Math.min(100, Math.max(0, Number(newClientForm.value.discount_percent) || 0)),
    payment_terms: Math.max(
      0,
      Math.trunc(Number(newClientForm.value.payment_terms) || 0),
    ),
    client_type: newClientForm.value.client_type,
    notes: newClientForm.value.notes,
    tax_agent_type: newClientForm.value.tax_agent_type,
    spe_valid_until:
      newClientForm.value.tax_agent_type === "SPE"
        ? newClientForm.value.spe_valid_until || null
        : null,
    is_special_taxpayer: newClientForm.value.tax_agent_type !== "NONE",
  };

  isSavingClient.value = true;
  try {
    const res = await apiFetch("/api/clients", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      const data = await res.json();
      newClientModalVisible.value = false;
      upsertLocalClient(data);
      quoteClientName.value = data.name;
      quoteClientId.value = data.id ?? null;
      quoteClientRif.value = data.rif_or_cedula || data.rif || "";
      repriceCartForClient(data.client_type || "Normal");
      if (isMayor.value) wholesaleViewRef.value?.addNewClient?.(data);
      clientModalVisible.value = false;
      showToast("" + tExt.value.toastClientCreated, "success");
      emit("refresh-clients");
    } else {
      let errorMsg = "Unknown Error";
      try {
        const err = await res.json();
        errorMsg = formatApiError(err, res.status);
      } catch (e) {}
      showToast(`${errorMsg}`, "error");
    }
  } catch (e) {
    showToast("" + t.common.error, "error");
  } finally {
    isSavingClient.value = false;
  }
};

const filteredParts = computed(() => {
  return filterBySmartSearch(
    props.partsList,
    deskSearchQuery.value,
    PRODUCT_SEARCH_FIELDS,
    10,
  );
});

const normalizeScanCode = (value) =>
  String(value || "").trim().toUpperCase();

// Local exact-match index. A scan never waits for the network: OEM codes are
// resolved against the catalog already loaded by the POS.
const scanIndex = computed(() => {
  const index = new Map();
  for (const part of props.partsList || []) {
    const normalized = normalizeScanCode(part?.oem);
    if (normalized && !index.has(normalized)) index.set(normalized, part);
  }
  return index;
});

const findPartByScan = (code) => scanIndex.value.get(normalizeScanCode(code)) || null;

const showScanSuccess = (part, code, quantity) => {
  const allowDecimal =
    (part?.unit_code || "base") === "base" &&
    Boolean(part?.base_unit_allows_decimal);
  lastScan.value = {
    status: "ok",
    code: normalizeScanCode(code || part?.oem),
    name: part?.name || "",
    quantity: normalizeQty(quantity, {
      allowDecimal,
      min: allowDecimal ? 0.001 : 1,
    }),
  };
  playScanFeedback("ok");
};

const showScanError = (code, message) => {
  lastScan.value = {
    status: "error",
    code: normalizeScanCode(code),
    message: message || localize("Código no encontrado"),
  };
  playScanFeedback("error");
};

const handleLineAdded = ({ part, code, quantity } = {}) => {
  if (!part) return;
  showScanSuccess(part, code || part.oem, quantity);
};

const handleScanNotFound = (code) => {
  const message = `${localize("Código no encontrado")}: ${normalizeScanCode(code)}`;
  showScanError(code, message);
  showToast(message, "error");
};

const handleDuplicateError = (name) => {
  const message = localizeTemplate("El producto {name} ya está en el carrito", { name });
  lastScan.value = { status: "error", code: String(name || ""), message };
  playScanFeedback("duplicate");
  showToast(message, "error");
};

const packagingQtyFor = (part) => {
  const boxUnit = Array.isArray(part?.units)
    ? part.units.find((unit) => !unit.is_base)
    : null;
  return Math.max(
    1,
    Math.trunc(Number(boxUnit?.qty_per_base ?? part?.packaging_qty) || 1),
  );
};

const fmcgUnitName = (item, isBase) => {
  const unit = Array.isArray(item?.units)
    ? item.units.find((candidate) => Boolean(candidate.is_base) === isBase)
    : null;
  return String(
    unit?.name || (isBase ? item?.base_unit : item?.packaging_unit) || "",
  ).trim();
};

const displayUnitLabel = (item) => {
  const isPackaging = (item?.unit_code || "base") !== "base";
  const base = fmcgUnitName(item, true);
  const packaging = fmcgUnitName(item, false);
  if (isPackaging) return packaging || "Caja";
  // base_unit 与 packaging_unit 同名时，基础单位显示 Unidad，避免小票也出现两个 Caja
  if (!base || base === "↑" || base === packaging) return "Unidad";
  return base;
};

const selectAndAddToCart = (part, options = {}) => {
  if (part.stock <= 0) {
    showScanError(part.oem, tExt.value.toastStockError);
    showToast(`${tExt.value.toastStockError}: ${part.oem}`, "error");
    return;
  }
  const existingIndex = props.cartItems.findIndex(
    (i) =>
      (i.id != null &&
        part.id != null &&
        String(i.id) === String(part.id)) ||
      (i.oem === part.oem &&
        (i.brand || "GENERAL") === (part.brand || "GENERAL")),
  );
  const existing = existingIndex >= 0 ? props.cartItems[existingIndex] : null;
  if (existing) {
    existing.quantity = normalizeQty(Number(existing.quantity || 0) + 1, {
      allowDecimal:
        (existing.unit_code || "base") === "base" &&
        Boolean(existing.base_unit_allows_decimal),
      min:
        (existing.unit_code || "base") === "base" &&
        Boolean(existing.base_unit_allows_decimal)
          ? 0.001
          : 1,
    });
    const unitsPerLine =
      existing.unit_code === "base"
        ? 1
        : Math.max(1, Number(existing.packaging_qty) || 1);
    existing.base_quantity = existing.quantity * unitsPerLine;
  } else {
    const basePrice = pickPrice(part, "Normal");
    const packagingQty = packagingQtyFor(part);
    props.cartItems.push({
      id: part.id,
      oem: part.oem,
      name: part.name,
      brand: part.brand || "GENERAL",
      price: basePrice,
      base_price: basePrice,
      // Detal / Facturación 固定 Normal，不跟随客户档位。
      price_tier: "Normal",
      tier_manual: false,
      // 整箱价 = 当前客户等级的基础单价 × 换算率；mayorista_price 是单价，不能直接当箱价
      packaging_price: basePrice * packagingQty,
      cost_price: part.cost_price || 0, // 核心修复：把进货价带入购物车，供红线与拦截使用
      image_url: part.image_url || "",
      stock: part.stock,
      tax_rate: part.tax_rate ?? 0.16,
      quantity: 1,
      base_unit_allows_decimal: Boolean(part.base_unit_allows_decimal),
      unit_code: "base",
      base_quantity: 1,
      base_unit: part.base_unit || "个",
      packaging_unit: part.packaging_unit || "箱",
      packaging_qty: packagingQty,
      units: Array.isArray(part.units) ? part.units : [],
      has_any_units:
        (Array.isArray(part.units) && part.units.length > 0) ||
        Boolean(part.has_any_units),
    });
  }
  deskSearchQuery.value = "";
  selectedIndex.value = 0;
  selectedCartIndex.value = existingIndex >= 0 ? existingIndex : props.cartItems.length - 1;
  const addedItem = props.cartItems[selectedCartIndex.value];
  showScanSuccess(part, options.scanCode || part.oem, addedItem?.quantity || 1);
  // 扫码/搜索加购后，焦点固定回独立扫码条，下一枪不会打进数量框。
  nextTick(() => scanBarRef.value?.focus?.());
};

const handleScanBarAdd = ({ part, code } = {}) => {
  if (part) selectAndAddToCart(part, { scanCode: code });
};

const moveCartSelection = (delta) => {
  const length = props.cartItems.length;
  if (!length) return;
  const current =
    selectedCartIndex.value < 0
      ? (delta > 0 ? 0 : length - 1)
      : selectedCartIndex.value;
  selectedCartIndex.value = Math.min(
    length - 1,
    Math.max(0, current + (selectedCartIndex.value < 0 ? 0 : delta)),
  );
  nextTick(() => cartTableRef.value?.scrollToCartIndex?.(selectedCartIndex.value));
};

const adjustSelectedQty = (delta) => {
  const index = selectedCartIndex.value;
  const item = props.cartItems[index];
  if (!item) return;
  cartTableRef.value?.adjustQty(index, delta);
  const allowDecimal =
    (item.unit_code || "base") === "base" &&
    Boolean(item.base_unit_allows_decimal);
  lastScan.value = {
    status: "ok",
    code: item.oem || "",
    name: item.name || "",
    quantity: normalizeQty(Number(item.quantity || 1) + delta, {
      allowDecimal,
      min: allowDecimal ? 0.001 : 1,
    }),
  };
  nextTick(() => cartTableRef.value?.scrollToCartIndex?.(index));
};

const handleStockError = (part) => {
  showScanError(part?.oem || "", tExt.value.toastStockError);
  showToast(`${tExt.value.toastStockError}: ${part?.oem || ""}`, "error");
};

const updateCartUnit = (index, unitCode) => {
  const item = props.cartItems[index];
  if (!item) return;
  const part = props.partsList?.find(
    (candidate) =>
      candidate.oem === item.oem &&
      (candidate.brand || "GENERAL") === (item.brand || "GENERAL"),
  );

  if (part) {
    // Detal / Facturación 固定 Normal，切单位也只用零售价。
    item.price_tier = "Normal";
    item.base_price = pickPrice(part, "Normal");
    item.packaging_qty = packagingQtyFor(part);
    item.base_unit = part.base_unit || "个";
    item.packaging_unit = part.packaging_unit || "箱";
    item.units = Array.isArray(part.units) ? part.units : [];
    item.has_any_units =
      (Array.isArray(part.units) && part.units.length > 0) ||
      Boolean(part.has_any_units);
    item.packaging_price = item.base_price * item.packaging_qty;
  } else {
    if (item.base_price == null) item.base_price = Number(item.price) || 0;
    const packagingQty = Math.max(1, Number(item.packaging_qty) || 1);
    item.packaging_price = item.base_price * packagingQty;
  }

  item.unit_code = unitCode;
  // 非 base 都视为包装单位（FMCG code 可能是 "box"/"caja" 等）
  item.price =
    item.unit_code === "base" ? item.base_price : item.packaging_price;
};

const handleSearchKeydown = (e) => {
  const results = filteredParts.value;
  const hasSearchQuery = deskSearchQuery.value.trim().length > 0;

  

  if (hasSearchQuery && results.length > 0) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      e.stopPropagation();
      selectedIndex.value = (selectedIndex.value + 1) % results.length;
      return;
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      e.stopPropagation();
      selectedIndex.value =
        (selectedIndex.value - 1 + results.length) % results.length;
      return;
    } else if (e.key === "Enter") {
      e.preventDefault();
      e.stopPropagation();
      selectAndAddToCart(results[selectedIndex.value] || results[0]);
      return;
    }
  }

  if (
    e.key === "Tab" &&
    !e.shiftKey &&
    !hasSearchQuery &&
    props.cartItems.length > 0
  ) {
    e.preventDefault();
    e.stopPropagation();
    selectedCartIndex.value = props.cartItems.length - 1;
    nextTick(() => cartTableRef.value?.focusLastQty());
    return;
  }

  if (
    e.key === "ArrowDown" &&
    (!hasSearchQuery || results.length === 0) &&
    props.cartItems.length > 0
  ) {
    e.preventDefault();
    e.stopPropagation();
    if (searchInputRef.value) searchInputRef.value.blur();
    selectedCartIndex.value = 0;
    nextTick(() => cartTableRef.value?.focusFirstQty());
    return;
  }

  if (e.key === "Enter" && results.length > 0) {
    e.preventDefault();
    e.stopPropagation();
    selectAndAddToCart(results[0]);
  }
};

const focusSearch = () => {
  nextTick(() => scanBarRef.value?.focus?.());
};
const deleteLastItem = () => {
  if (props.cartItems.length > 0) props.cartItems.pop();
};

const isHoldingOrder = ref(false);

const holdCurrentOrder = async () => {
  if (props.cartItems.length === 0) {
    showToast(tExt.value.toastHoldEmpty, "error");
    return;
  }
  // 长按/连按 F8 时，第一次请求还没回来购物车仍是有货状态，
  // 这里挡住并发的第二次提交，避免生成两张一模一样的挂单。
  if (isHoldingOrder.value) return;
  isHoldingOrder.value = true;
  try {
    const res = await apiFetch("/api/held-orders", {
      method: "POST",
      body: JSON.stringify({
        client_name: selectedClientDetails.value?.name || "Cliente general",
        payment_method: "Pago_Mixto",
        sale_mode: props.mode,
        sales_channel: isFiscalCheckout.value ? "fiscal" : props.mode,
        items: props.cartItems,
        total_amount: totalUsd.value,
      }),
    });
    if (res.ok) {
      props.cartItems.splice(0, props.cartItems.length);
      quoteClientName.value = "";
      quoteClientId.value = null;
      showToast(tExt.value.toastHoldSuccess, "success");
      fetchHeldOrders();
    } else {
      showToast(tExt.value.toastHoldError, "error");
    }
  } catch (e) {
    showToast(tExt.value.toastHoldError, "error");
  } finally {
    isHoldingOrder.value = false;
  }
};

const openRecallModal = async () => {
  await fetchHeldOrders();
  // 空池也打开窗口：组件内部有 PackageX 空态，比只弹 toast 更容易理解，
  // 也避免提示关掉后按 Esc 被当成“退出收银台”。
  recallModalVisible.value = true;
};

const recallConfirmVisible = ref(false);
const pendingRecallOrder = ref(null);

const recallOrder = (order) => {
  if (props.cartItems.length > 0) {
    pendingRecallOrder.value = order;
    recallConfirmVisible.value = true;
    return;
  }
  executeRecallOrder(order);
};

const executeRecallOrder = (order) => {
  if (!order) return;
  try {
    // 审计批次5 W3：挂单行补回单位/换算/税率快照，箱装线不再按主单位少扣库存。
    const parsedItems = JSON.parse(order.items_json).map((row) => {
      const part = (props.partsList || []).find(
        (p) => p.oem === row.oem && (p.brand || "GENERAL") === (row.brand || "GENERAL"),
      );
      return {
        ...row,
        tax_rate: row.tax_rate ?? part?.tax_rate ?? 0.16,
        unit_code: row.unit_code || null,
        base_quantity: row.base_quantity || null,
        base_unit_allows_decimal:
          row.base_unit_allows_decimal ??
          part?.base_unit_allows_decimal ??
          false,
        units: Array.isArray(part?.units) ? part.units : row.units || [],
      };
    });
    props.cartItems.splice(0, props.cartItems.length, ...parsedItems);
    // 旧挂单可能保存了 Mayor 档位的 price_tier；Detal / Facturación 取回后必须按 Normal 重算，
    // 否则前端显示旧价、后端按零售价，结算时会莫名触发价格审批。
    repriceCartForClient();
    const matchedClient = props.clientsList?.find(
      (c) => c.name === order.client_name,
    );
    quoteClientName.value = order.client_name || "Cliente general";
    quoteClientId.value = matchedClient?.id ?? null;
    apiFetch(`/api/held-orders/${order.id}`, { method: "DELETE" }).then(() =>
      fetchHeldOrders(),
    );
    recallModalVisible.value = false;
    recallConfirmVisible.value = false;
    pendingRecallOrder.value = null;
    showToast("" + tExt.value.toastRecallSuccess, "success");
  } catch (e) {
    showToast("" + tExt.value.toastRecallError, "error");
  }
};

const confirmRecallOrder = () => {
  const order = pendingRecallOrder.value;
  recallConfirmVisible.value = false;
  pendingRecallOrder.value = null;
  executeRecallOrder(order);
};

const cancelRecallOrder = () => {
  recallConfirmVisible.value = false;
  pendingRecallOrder.value = null;
};

const deleteHeldOrder = async (id) => {
  await apiFetch(`/api/held-orders/${id}`, { method: "DELETE" });
  fetchHeldOrders();
};

// 历史小票分页：以前硬顶 200 条，第 201 单之后就永远翻不到。
const ORDERS_PAGE_SIZE = 50;
const ordersTotal = ref(0);
const ordersLoadingMore = ref(false);

// ─────────────── 客显（第二块屏）───────────────
// 广播通道跟副屏窗口共享同一浏览器进程；副屏只是同一个 URL 加 ?display=1。
const DISPLAY_CHANNEL = "nova-pos-display";
const displayChannel =
  typeof BroadcastChannel !== "undefined" ? new BroadcastChannel(DISPLAY_CHANNEL) : null;
let displayTimer = null;
// 道谢期间（3.2s）不接受购物车推送，否则清空购物车会立刻把「谢谢」盖掉。
let displayThanksUntil = 0;

function displayPayload() {
  const items = (props.cartItems || []).map((item) => ({
    name: item.name || "",
    quantity: Number(item.quantity || 0),
    lineTotalUsd: lineAmountCents(item, effectiveDiscountPercent.value) / 100,
  }));
  return {
    mode: "cart",
    items,
    totalUsd: totalUsd.value,
    totalBs: Math.round(totalUsd.value * Number(props.bcvRate || 0) * 100) / 100,
    bcvRate: Number(props.bcvRate || 0),
    // 散客不占副屏一行：只有真的挑了客户才显示名字
    customerName: (() => {
      const name = selectedClientDetails.value?.name || quoteClientName.value || "";
      return ["Cliente general", "Cliente General", "Consumidor final"].includes(name) ? "" : name;
    })(),
  };
}

function pushDisplay(payload) {
  if (!displayChannel) return;
  try {
    displayChannel.postMessage(payload);
  } catch (e) {
    // 副屏关掉了不影响收银
  }
}

/** 购物车变动 → 250ms 防抖后推一次，避免连扫时每件都刷屏 */
function publishCartToDisplay() {
  if (!displayChannel) return;
  if (Date.now() < displayThanksUntil) return;
  if (displayTimer) window.clearTimeout(displayTimer);
  displayTimer = window.setTimeout(() => pushDisplay(displayPayload()), 250);
}

watch(
  () => [
    (props.cartItems || []).length,
    (props.cartItems || []).map((item) => `${item.name}:${item.quantity}:${item.price}`).join("|"),
    totalUsd.value,
    Number(props.bcvRate || 0),
    selectedClientDetails.value?.name || "",
  ],
  publishCartToDisplay,
);

// 副屏刚打开会喊一声 hello：主屏把当前这一单直接回过去，不用等下一件商品
if (displayChannel) {
  displayChannel.onmessage = (event) => {
    if (event.data?.type === "display:hello") {
      pushDisplay(Date.now() < displayThanksUntil ? { mode: "thanks" } : displayPayload());
    }
  };
}

function openCustomerDisplay() {
  pushDisplay(displayPayload());

  // 桌面壳（pywebview）：window.open 会被 WebView2 拦，交给桌面桥开第二块屏。
  const bridge = window.pywebview?.api;
  if (bridge?.open_customer_display) {
    Promise.resolve(bridge.open_customer_display()).then((ok) => {
      if (!ok) {
        showToast(localize("No se pudo abrir la pantalla del cliente"), "error");
      }
    });
    return;
  }

  // 浏览器 / Edge 快捷方式：开一个同级窗口，收银员拖到扩展屏。
  const win = window.open(
    `${window.location.origin}${window.location.pathname}?display=1`,
    "nova-customer-display",
    "popup=yes,width=1024,height=768",
  );
  if (!win) {
    showToast(localize("Permite las ventanas emergentes para abrir la pantalla del cliente"), "error");
    return;
  }
  win.focus();
}

/** 结账成功后整屏道谢，3 秒后回到欢迎页 */
function celebrateOnDisplay({ changeUsd = 0, changeBs = 0 } = {}) {
  if (!displayChannel) return;
  displayThanksUntil = Date.now() + 3200;
  pushDisplay({
    mode: "thanks",
    totalUsd: totalUsd.value,
    totalBs: Math.round(totalUsd.value * Number(props.bcvRate || 0) * 100) / 100,
    bcvRate: Number(props.bcvRate || 0),
    changeUsd,
    changeBs,
  });
  window.setTimeout(() => {
    displayThanksUntil = 0;
    pushDisplay(displayPayload());
  }, 3200);
}

const fetchCompletedOrders = async ({ append = false } = {}) => {
  if (!props.canViewSalesHistory) return;
  if (append) {
    if (ordersLoadingMore.value) return;
    if (completedOrders.value.length >= ordersTotal.value) return;
    ordersLoadingMore.value = true;
  }
  try {
    const channel = isFiscalCheckout.value ? "fiscal" : props.mode;
    const offset = append ? completedOrders.value.length : 0;
    const params = new URLSearchParams({
      sales_channel: channel,
      limit: String(ORDERS_PAGE_SIZE),
      offset: String(offset),
    });
    if (channel !== "fiscal") params.set("include_fiscal", "true");
    const res = await apiFetch(`/api/pos/orders?${params.toString()}`);
    if (!res.ok) return;
    const totalHeader = Number(res.headers.get("X-Total-Count") || 0);
    ordersTotal.value = Number.isFinite(totalHeader) ? totalHeader : 0;
    const ordersData = await res.json();
    completedOrders.value = append
      ? [...completedOrders.value, ...ordersData]
      : ordersData;

  } catch (e) {
    console.error(e);
  } finally {
    ordersLoadingMore.value = false;
  }
};

const fiscalPendingCount = ref(0);
const fetchFiscalPendingCount = async () => {
  if (!isFiscalCheckout.value) return;
  try {
    const res = await apiFetch("/api/fiscal/pending-invoices?limit=1");
    if (res.ok) {
      const data = await res.json();
      fiscalPendingCount.value = data.total || 0;
    }
  } catch (e) {
    // 徽标只是提示，取不到就保持原值
  }
};

// 税控收银下「Facturas」统一进开票台（含待开票与已开票两个 tab），不再另开历史弹窗。
const handleHistoryClick = async () => {
  if (isFiscalCheckout.value) {
    emit("open-fiscal-queue");
    return;
  }
  await openHistoryModal();
};

const openHistoryModal = async () => {
  if (!props.canViewSalesHistory) {
    showToast(localize("Historial de ventas requiere permiso"), "error");
    return;
  }
  await fetchCompletedOrders();
  // 历史小票补打要带税控发票号/控制号；只映射真正 ISSUED/MANUAL_ENTERED 的凭证。
  try {
    const res = await apiFetch("/api/fiscal/documents?limit=500");
    if (res.ok) {
      const data = await res.json();
      const byOrder = new Map(
        (data.items || [])
          .filter((doc) => doc.order_id && ["ISSUED", "MANUAL_ENTERED"].includes(doc.status))
          .map((doc) => [doc.order_id, doc]),
      );
      completedOrders.value = completedOrders.value.map((order) => {
        const doc = byOrder.get(order.dbId);
        return doc
          ? {
              ...order,
              fiscal_invoice_no: doc.fiscal_invoice_no,
              fiscal_control_no: doc.fiscal_control_no,
              fiscal_serial: doc.fiscal_serial,
              client_rif: doc.client_rif || order.client_rif,
            }
          : order;
      });
    }
  } catch {
    /* 税控服务不可用时仍允许查看普通历史 */
  }
  historyModalVisible.value = true;
};

// ── 逾期应收看板 ──────────────────────────────────────────────
const overdueModalVisible = ref(false);
const overdueLoading = ref(false);
const overdueSummary = ref({
  as_of: "",
  clients: [],
  clients_count: 0,
  orders_count: 0,
  total_overdue_usd: 0,
});

const fetchOverdue = async ({ silent = false } = {}) => {
  overdueLoading.value = true;
  try {
    const res = await apiFetch("/api/pos/receivables/overdue");
    if (!res.ok) throw new Error("No se pudo cargar cuentas vencidas");
    overdueSummary.value = await res.json();
  } catch (e) {
    // Detal 也会拉这份数据；权限不足或接口暂时异常时不打扰收银员。
    if (!silent) showToast(e.message || tExt.value.toastCheckoutError, "error");
  } finally {
    overdueLoading.value = false;
  }
};

// 入口由 App 的 activeTab 决定；PosView 只负责按模式渲染，不再在内部切换
const isMayor = computed(() => props.mode === "mayor");
const isFiscalCheckout = computed(() => Boolean(props.fiscalCheckout));
const isFiscalMode = computed(() => Boolean(systemConfig.value.fiscal_mode_enabled));
const checkoutButtonLabel = computed(() => localize("Facturar"));
const checkoutSuccessLabel = computed(() =>
  isFiscalCheckout.value
    ? localize("Factura fiscal emitida")
    : isFiscalMode.value
      ? localize("Venta registrada")
      : tExt.value.checkoutSuccessTitle,
);
const checkoutSuccessToast = computed(() =>
  isFiscalCheckout.value
    ? localize("Factura fiscal N°")
    : isFiscalMode.value
      ? localize("Venta registrada N°")
      : tExt.value.toastCheckoutSuccess,
);
const historyLabel = computed(() =>
  isFiscalCheckout.value
    ? localize("Facturas")
    : isFiscalMode.value
      ? localize("Historias")
      : localize("Facturas"),
);
const footerCheckoutLabel = computed(() => localize("Facturar"));
const footerPriceLabel = computed(() =>
  isFiscalCheckout.value ? localize("Precio fiscal") : localize("Precio al detal"),
);
const wholesaleVisible = computed(() => isMayor.value);
const historyPrintMode = computed(() =>
  wholesaleVisible.value ? "wholesale" : "detal",
);

// 批发单落库后刷新收银台数据（库存/客户欠款/历史）
const refreshAfterWholesale = async () => {
  try {
    await fetchOverdue();
  } catch (e) {
    /* 刷新失败不影响已成功的单据 */
  }
};

const openOverdueModal = () => {
  // Detal 也能 Fiar，逾期看板两个模式共用一份数据
  overdueModalVisible.value = true;
  fetchOverdue();
};

const isPrintingA4 = ref(false);

const openA4Pdf = async (record, { previewOnly = false } = {}) => {
  const rawId = record?.dbId ?? record?.order_id ?? record?.id;
  const id = Number(rawId);
  if (!Number.isInteger(id) || id <= 0) {
    showToast(localize("No se pudo identificar el documento."), "error");
    return;
  }
  if (isPrintingA4.value) return;

  // 历史订单用 order；历史报价单没有 dbId/orderId，用 quotation 避免同 ID 撞车
  const isQuotation =
    Boolean(record?.quotation_no) &&
    record?.dbId == null &&
    record?.orderId == null;
  const source = isQuotation ? "quotation" : "order";
  const label = record?.order_no || record?.quotation_no || id;

  isPrintingA4.value = true;
  try {
    await printOrPreviewOrderA4(id, {
      source,
      filename: `${source === "quotation" ? "Cotizacion" : "Pedido"}_${label}.pdf`,
      printViaAgent:
        !previewOnly && pdfPrinterReady.value ? printPdfViaAgent : null,
      previewOnly,
    });
  } catch (e) {
    showToast(
      e?.message || localize("No se pudo generar el PDF."),
      "error",
    );
  } finally {
    isPrintingA4.value = false;
  }
};

const printA4Pdf = (record) => openA4Pdf(record);
const previewA4Pdf = (record) => openA4Pdf(record, { previewOnly: true });

const openQuotationHistoryModal = () => {
  quotationHistoryModalVisible.value = true;
};
const openShiftReportModal = () => {
  shiftReportModalVisible.value = true;
};
const refreshShiftStatus = async () => {
  try {
    const res = await apiFetch("/api/pos/shifts/current");
    if (!res.ok) {
      shiftPendingFloat.value = false;
      return;
    }
    const data = await res.json();
    shiftPendingFloat.value = Boolean(data?.shift?.opening_float_pending);
  } catch {
    shiftPendingFloat.value = false;
  }
};
const defaultRefundMethod = (order = {}) => {
  const method = String(order.paymentMethod || "").toUpperCase();
  const splits = order.paymentSplits || {};
  const splitKeys = Object.keys(splits).filter((key) => Number(splits[key] || 0) > 0);
  if (splitKeys.length === 1) {
    const key = splitKeys[0].toLowerCase();
    if (key === "cashbs") return "Cash_BS";
    if (key === "cardpos") return "Card_POS";
    if (key === "pagomovil") return "Pago_Movil";
    if (key === "cascusd") return "Cash_USD";
  }
  // 挂账/赊账退款若没有明确后续回款渠道，默认现金 USD，避免误扣电子渠道。
  if (method.includes("FIADO") || method.includes("CREDIT") || method.includes("ABONO")) {
    return "Cash_USD";
  }
  if (method.includes("CASH_BS") || method.includes("EFECTIVO_BS")) return "Cash_BS";
  if (method.includes("CARD") || method.includes("POS")) return "Card_POS";
  if (method.includes("PAGO_MOVIL") || method.includes("PAGO MOVIL")) return "Pago_Movil";
  return "Cash_USD";
};

const confirmReturnOrder = (order) => {
  const orderData = order && typeof order === "object" ? order : null;
  pendingReturnId.value = orderData?.dbId ?? order;
  if (!pendingReturnId.value) return;
  const source = orderData || completedOrders.value.find((item) => item.dbId === pendingReturnId.value) || {};
  refundLines.value = (source.items || [])
    .map((item) => {
      const maxQty = Math.max(0, Number(item.refundable_quantity ?? item.quantity ?? 0));
      const refundable = Number(item.refundable_amount_usd ?? 0);
      return {
        itemId: item.item_id ?? item.id,
        name: item.name,
        unitLabel: item.unit_label || "",
        maxQty,
        qty: maxQty,
        selected: maxQty > 0,
        unitAmount: maxQty > 0 ? refundable / maxQty : 0,
        allowDecimal:
          (item.unit_code || "base") === "base" &&
          Boolean(item.base_unit_allows_decimal),
      };
    })
    .filter((line) => line.itemId && line.maxQty > 0);
  refundMethod.value = defaultRefundMethod(source);
  refundReference.value = "";
  refundApprovalError.value = "";
  if (refundRequestKey.value !== pendingReturnId.value) {
    refundRequestId.value = makeRequestId();
    refundRequestKey.value = pendingReturnId.value;
  }
  refundApprovalVisible.value = true;
};

const normalizeRefundLine = (line) => {
  const max = Math.max(0.001, Number(line.maxQty) || 0.001);
  const min = line.allowDecimal ? 0.001 : 1;
  let qty = normalizeQty(line.qty, {
    allowDecimal: Boolean(line.allowDecimal),
    min,
  });
  if (qty > max) qty = max;
  line.qty = qty;
};

const toggleAllRefundLines = () => {
  const next = !allRefundLinesSelected.value;
  refundLines.value.forEach((line) => {
    line.selected = next;
    if (next && (!line.qty || Number(line.qty) <= 0)) line.qty = line.maxQty;
  });
};

const closeRefundApproval = () => {
  if (refundLoading.value) return;
  refundApprovalVisible.value = false;
  refundApprovalError.value = "";
};

const processReturnOrder = async (approvalPin = null) => {
  const dbId = pendingReturnId.value;
  if (!dbId) return;

  const selectedLines = refundLines.value.filter(
    (line) => line.selected && Number(line.qty) > 0,
  );
  if (refundLines.value.length > 0 && selectedLines.length === 0) {
    refundApprovalError.value = localize("Seleccione al menos una línea o cantidad para devolver.");
    refundApprovalVisible.value = true;
    return;
  }

  refundLoading.value = true;
  refundApprovalError.value = "";
  try {
    if (!refundRequestId.value) refundRequestId.value = makeRequestId();
    const res = await apiFetch(`/api/pos/orders/${dbId}/refund`, {
      method: "POST",
      body: JSON.stringify({
        request_id: refundRequestId.value,
        ...(approvalPin ? { approval_pin: approvalPin } : {}),
        refund_method: refundMethod.value,
        ...(refundReference.value.trim() ? { refund_reference: refundReference.value.trim() } : {}),
        ...(refundLines.value.length > 0
          ? {
              items: selectedLines.map((line) => ({
                order_item_id: line.itemId,
                quantity: roundQty(Number(line.qty), 4),
              })),
            }
          : {}),
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const message = formatApiError(err, res.status);
      // 403 是退款管理员授权线，不是普通失败。
      if (res.status === 403) {
        refundApprovalError.value = message;
        refundApprovalVisible.value = true;
      } else if (res.status === 409) {
        showToast(message || localize("No se puede descargar: el producto ya no existe o la orden ya fue procesada."), "error");
      } else {
        showToast(message, "error");
      }
      return; // 失败时保留弹窗，不关闭
    }
    refundApprovalVisible.value = false;
    refundApprovalError.value = "";
    refundRequestId.value = null;
    refundLines.value = [];
    showToast("" + tExt.value.toastReturnSuccess, "success");
    fetchCompletedOrders();
  } catch (e) {
    showToast("" + tExt.value.toastReturnError, "error");
  } finally {
    refundLoading.value = false;
  }
};

const openCheckoutPanel = async () => {
  if (props.cartItems.length === 0) {
    showToast(localize("El carrito está vacío. Agregue productos para cobrar."), "error");
    return;
  }
  // 打开收款前先拉一次权威汇率：机器常整天不关，props 里的 rate 可能是昨天的。
  try {
    await fetchBcvRate();
    await nextTick();
  } catch (e) {
    // 拉取失败不阻断，沿用现有快照，下面 rateReady 会拦住不可用汇率。
  }
  if (!rateReady.value) {
    showToast(
      localize("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar."),
      "error",
    );
    return;
  }
  lastFocusBeforeCheckout.value =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;
  if (allPaymentSplitsZero.value) applyDefaultCardSplit();
  checkoutError.value = "";
  checkoutModalVisible.value = true;
};

const closeCheckoutPanel = () => {
  if (isProcessingCheckout.value || isSubmitting.value) return;
  checkoutModalVisible.value = false;
  checkoutError.value = "";
  const target = lastFocusBeforeCheckout.value;
  lastFocusBeforeCheckout.value = null;
  if (target && typeof target.focus === "function") {
    requestAnimationFrame(() => target.focus());
  }
};


const confirmExitPos = () => {
  exitConfirmVisible.value = true;
};
const executeExitPos = () => {
  exitConfirmVisible.value = false;
  emit("exit-pos");
};

// 模式切换（Ctrl+M）：空车直切；车里有货先询问，确认后清空再切，客户保留。
const modeSwitchConfirmVisible = ref(false);
const pendingSaleMode = ref(null);
const modeSwitchConfirmMessage = computed(() =>
  localize(
    pendingSaleMode.value === "mayor"
      ? "¿Vaciar el carrito y cambiar a Mayor? Si desea conservar la venta, pausarla con F8."
      : "¿Vaciar el carrito y cambiar a Detal? Si desea conservar la venta, pausarla con F8.",
  ),
);
const requestSwitchSaleMode = (target) => {
  if (!target) return;
  const alreadyThere = target === "mayor" ? isMayor.value : !isMayor.value;
  if (alreadyThere) return;
  if (props.cartItems.length === 0) {
    emit("switch-sale-mode", target);
    return;
  }
  pendingSaleMode.value = target;
  modeSwitchConfirmVisible.value = true;
};
const executeSwitchSaleMode = () => {
  const target = pendingSaleMode.value;
  modeSwitchConfirmVisible.value = false;
  pendingSaleMode.value = null;
  if (!target) return;
  // 只清商品行，客户与折扣保留
  props.cartItems.splice(0, props.cartItems.length);
  selectedCartIndex.value = 0;
  emit("switch-sale-mode", target);
};

const handleCheckout = async () => {
  // 超收现在合法（现金找零），但卡/移动支付不能覆盖找零
  if (props.cartItems.length === 0 || hasInvalidPaymentAmounts.value) {
    return;
  }
  if (isFiscalCheckout.value && igtfRate.value == null) {
    showToast(
      localize("Tasa IGTF no disponible. Reintente en un momento."),
      "error",
    );
    return;
  }
  if (!rateReady.value) {
    showToast(
      localize("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar."),
      "error",
    );
    return;
  }
  const rate = Number(props.bcvRate) || 0;
  const changeUsd = Math.max(0, Math.round((totalPaidUsd.value - totalUsd.value) * 100) / 100);
  const cashCoverUsd =
    (Number(paymentSplit.value.cashUsd) || 0) +
    (rate > 0 ? (Number(paymentSplit.value.cashBs) || 0) / rate : 0);
  if (changeUsd > cashCoverUsd + 0.009) {
    showToast(
      localize("El vuelto solo puede salir de efectivo (USD o Bs)."),
      "error",
    );
    return;
  }
  if (amountOwedUsd.value > 0.009) {
    showToast(
      localize("Para facturar, complete el pago. Las ventas a crédito se registran en Mayor."),
      "error",
    );
    return;
  }
  if (
    totalUsd.value > 0 &&
    !isSubmitting.value &&
    !isProcessingCheckout.value
  ) {
    // 真正的提交遮罩由 confirmAndPrint 在全部前置校验通过后再打开，
    // 避免“客户/RIF 不合法也先闪一层处理中”的误导。
    try {
      await confirmAndPrint();
    } catch (error) {
      console.error("Checkout error:", error);
    }
  }
};

const isSubmitting = ref(false)
const isProcessingCheckout = ref(false);
const checkoutError = ref("");

// 客户/RIF 变化后，旧的校验提示应立即失效，避免用户改完还看到红字。
watch([quoteClientId, quoteClientRif], () => {
  checkoutError.value = "";
});
const printData = ref(null);
const belowCostModalVisible = ref(false); // 低于成本价授权弹窗
const belowCostApprovalError = ref("");
const priceApprovalVisible = ref(false);
const priceApprovalError = ref("");
const priceApprovalItems = ref([]);
const pendingReturnId = ref(null);
const refundApprovalVisible = ref(false);
const refundApprovalError = ref("");
const refundLoading = ref(false);
const refundMethod = ref("Cash_USD");
const refundReference = ref("");
const refundLines = ref([]);
const refundSelectedCount = computed(
  () => refundLines.value.filter((line) => line.selected && Number(line.qty) > 0).length,
);
const allRefundLinesSelected = computed(
  () => refundLines.value.length > 0 && refundSelectedCount.value === refundLines.value.length,
);
const refundOrderTotal = computed(() =>
  refundLines.value
    .filter((line) => line.selected && Number(line.qty) > 0)
    .reduce((sum, line) => sum + Number(line.unitAmount || 0) * Number(line.qty || 0), 0),
);
const canRefundWithoutPin = computed(() =>
  ["admin", "super_admin"].includes(String(props.currentUser?.role || "").toLowerCase()),
);
const refundNeedsReference = computed(() => ["Card_POS", "Pago_Movil"].includes(refundMethod.value));

const closeBelowCostModal = () => {
  if (isSubmitting.value) return;
  belowCostModalVisible.value = false;
  belowCostApprovalError.value = "";
};

const handleBelowCostApproval = (approvalPin) => {
  belowCostModalVisible.value = false;
  belowCostApprovalError.value = "";
  confirmAndPrint(approvalPin || null, true);
};

const closePriceApproval = () => {
  if (isSubmitting.value) return;
  priceApprovalVisible.value = false;
  priceApprovalError.value = "";
};

const handlePriceApproval = ({ pin, reason }) => {
  priceApprovalVisible.value = false;
  priceApprovalError.value = "";
  confirmAndPrint(pin || null, true, reason || "");
};

const getFiscalCheckoutError = () => {
  if (!isFiscalCheckout.value) return "";
  // 税控正单必须选建档客户，散客不能开票。
  if (!quoteClientId.value) {
    return localize("Seleccione un cliente registrado para emitir la factura fiscal.");
  }
  const rif = (quoteClientRif.value || selectedClientDetails.value?.rif_or_cedula || "").trim();
  if (!rif) {
    return localize("La factura fiscal requiere RIF del cliente.");
  }
  if (!/^[JGVEP]-?\d{8,9}(-\d)?$/i.test(rif)) {
    return localize("RIF inválido para factura fiscal.");
  }
  return "";
};

const confirmAndPrint = async (overridePin = null, skipPriceCheck = false, priceReason = "") => {
  if (isSubmitting.value || isProcessingCheckout.value) return;
  checkoutError.value = "";

  // 手工改价：整单一次管理员确认。落后端由服务端目录价再次强制校验。
  if (!skipPriceCheck && manualPriceLines.value.length > 0) {
    priceApprovalItems.value = manualPriceLines.value;
    priceApprovalError.value = "";
    priceApprovalVisible.value = true;
    return;
  }

  // 拦截：检查是否有商品售价低于成本价。授权岗位确认一次即可；
  // 非授权岗位必须把店长/管理员密码交给后端验证，不能由前端伪造 bypass。
  if (!skipPriceCheck) {
    const factor = 1 - effectiveDiscountPercent.value / 100;
    const belowCostItems = props.cartItems.filter(
      (i) =>
        Number(i.price) * factor <
        (i.cost_price || 0) *
          ((i.unit_code || "base") !== "base" ? i.packaging_qty : 1),
    );
    if (belowCostItems.length > 0) {
      belowCostModalVisible.value = true;
      return; // 中断提交，等待授权弹窗确认
    }
  }

  // 前置校验：空数量 / 0 或空价格会直接触发 Pydantic 422，这里先给出可读提示
  const invalidCartItem = props.cartItems.find((i) => {
    const qty = Number(i.quantity);
    const price = Number(i.price);
    const allowDecimal =
      (i.unit_code || "base") === "base" &&
      Boolean(i.base_unit_allows_decimal);
    return (
      !Number.isFinite(qty) ||
      (!allowDecimal && !Number.isInteger(qty)) ||
      qty <= 0 ||
      !Number.isFinite(price) ||
      price <= 0
    );
  });
  if (props.cartItems.length === 0 || invalidCartItem) {
    showToast(localize("Revise cantidad y precio de los productos."), "error");
    return;
  }

  // 统一成后端 schema 能接受的整数数量/4 位小数价格；
  // base_quantity 不再由前端计算，交给后端按 FMCG 单位表或 packaging_qty 权威换算。
  const normalizedItems = props.cartItems.map((i) => {
    const allowDecimal =
      (i.unit_code || "base") === "base" &&
      Boolean(i.base_unit_allows_decimal);
    const quantity = normalizeQty(i.quantity, {
      allowDecimal,
      min: allowDecimal ? 0.001 : 1,
    });
    return {
      oem: i.oem,
      name: i.name,
      brand: i.brand || "GENERAL",
      quantity,
      price: Math.round(Number(i.price) * 10000) / 10000,
      unit_code: i.unit_code || "base",
      price_tier: i.price_tier || null,
    };
  });

  const fiscalError = getFiscalCheckoutError();
  if (fiscalError) {
    // 留在付款弹层就地报错；不打开处理中遮罩，也不发请求。
    checkoutError.value = fiscalError;
    return;
  }

  // 所有前置校验通过后，才进入“处理中”。遮罩用中性色，
  // 绿色只留给后端成功后的成功对勾。
  isProcessingCheckout.value = true;
  isSubmitting.value = true;

  try {
    const split = paymentSplit.value;
    const activeChannels = Object.entries(split).filter(
      ([, amount]) => Number(amount) > 0,
    );
    const channelMethods = {
      cardPos: "Card_POS",
      biopago: "Biopago",
      pagoMovil: "Pago_Movil",
      cashBs: "Cash_Bs",
      cashUsd: "Cash_USD",
    };
    const dominantMethod =
      activeChannels.length !== 1
        ? "Pago_Mixto"
        : channelMethods[activeChannels[0][0]];

    const payload = {
      client_name: quoteClientName.value || "Cliente general",
      client_id: quoteClientId.value || null,
      consumidor_final: false,
      payment_method: dominantMethod,
      sale_mode: props.mode,
      sales_channel: isFiscalCheckout.value ? "fiscal" : props.mode,
      document_kind: isFiscalCheckout.value ? "FISCAL_INVOICE" : "INTERNAL_SALE",
      client_rif:
        (quoteClientRif.value || selectedClientDetails.value?.rif_or_cedula || "").trim() || null,
      payment_reference: paymentReference.value,
      payment_splits: { ...split },
      igtf_amount: toMoney(igtfAmountUsd.value),
      items: normalizedItems,
    };

    if (discountOverride.value != null) {
      payload.discount_override_percent = toMoney(discountOverride.value);
    }
    if (overridePin) {
      payload.force_override_pin = overridePin;
      payload.price_override_pin = overridePin;
    }
    if (priceReason) {
      payload.price_override_reason = priceReason;
    }

    // 购物车/金额/支付方式变化时换新幂等键；同一失败请求重试复用旧键。
    const payloadSignature = JSON.stringify(payload);
    if (!pendingRequestId.value || pendingRequestIdSignature.value !== payloadSignature) {
      pendingRequestId.value = makeRequestId();
      pendingRequestIdSignature.value = payloadSignature;
    }
    payload.request_id = pendingRequestId.value;

    const res = await apiFetch("/api/pos/orders", {
      method: "POST",
      body: JSON.stringify(payload),
      // 税控正单不能离线排队：没有机器回传就不能算已开票。
      ...(isFiscalCheckout.value ? {} : { offline: { queueOnFail: true } }),
    });

    if (res.status === 202) {
      const offlineData = await res.json();
      const offlineMsg = localize("En cola offline, se sincronizará al reconectar");

      // 审计批次5 W11：现金已收的离线单必须有凭证。
      // 用本地购物车快照出一张「待同步」小票，标注 LOCAL 号。
      const offlineSnapshot = props.cartItems.map((item) => {
        const netCents = lineAmountCents(item, effectiveDiscountPercent.value);
        return {
          name: item.name,
          oem: item.oem,
          quantity: Number(item.quantity) || 1,
          price: Number(item.price) || 0,
          taxRate: item.tax_rate ?? 0.16,
          subtotal: netCents / 100,
        };
      });
      const offlinePrint = {
        order_no: offlineData.order_no || null,
        document_title: localize("RECIBO INTERNO"),
        non_fiscal: true,
        is_mock: false,
        is_test: false,
        fiscal_invoice_no: "",
        fiscal_control_no: "",
        fiscal_serial: "",
        date: localeDateTime(new Date()),
        print_time: localeDateTime(new Date()),
        client_name: quoteClientName.value || "Cliente general",
        client_rif: quoteClientRif.value || "",
        cashier: props.currentUser?.username || "Admin",
        exchange_rate: Number(props.bcvRate || 0),
        change: 0,
        due_date: "",
        payment_terms: 0,
        client_debt_after: 0,
        paid_amount_usd: Number(totalPaidUsd.value || 0),
        total_usd: Number(totalUsd.value || 0),
        total_bs: Number(totalUsd.value || 0) * Number(props.bcvRate || 0),
        base_usd: Number(totalBaseUsd.value || 0),
        tax_usd: Number(totalTaxUsd.value || 0),
        igtf_usd: 0,
        payment_method: "OFFLINE",
        payment_splits: { ...paymentSplit.value },
        items: offlineSnapshot,
        offline_pending: true,
        offline_note: `PENDIENTE DE SINCRONIZAR · ${offlineData.order_no || ""}`,
      };
      autoPrintReceipt(offlinePrint).catch((err) => {
        console.warn("离线小票打印失败:", err);
      });

      props.cartItems.splice(0, props.cartItems.length);
      emit("clear-cart");
      igtfAmountUsd.value = 0;
        paymentReference.value = "";
      quoteClientName.value = "";
      quoteClientId.value = null;
      quoteClientRif.value = "";
      discountOverride.value = null;
      priceApprovalVisible.value = false;
      priceApprovalItems.value = [];
      priceApprovalError.value = "";
      emit("generate-quote");
      checkoutSuccessVisible.value = true;
      setTimeout(() => {
        checkoutSuccessVisible.value = false;
      }, 900);
      showToast(`${offlineMsg} ${offlineData.order_no || ""}`, "success");
      return;
    }

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      const detail = errorData?.detail;
      // 服务端发现手工改价（例如旧报价带入的成交价）：直接打开管理员授权弹窗。
      if (
        res.status === 403 &&
        detail &&
        typeof detail === "object" &&
        detail.code === "PRICE_APPROVAL_REQUIRED"
      ) {
        priceApprovalItems.value =
          Array.isArray(detail.overrides) && detail.overrides.length
            ? detail.overrides
            : manualPriceLines.value;
        priceApprovalError.value =
          detail.message || localize("Cambio de precio requiere autorización.");
        priceApprovalVisible.value = true;
        return;
      }
      // 用 formatApiError 保证 errMsg 一定是字符串：
      // 422 时 errorData.detail 是数组，直接当 errMsg 会导致下面的 .toLowerCase() 崩溃。
      const errMsg = (errorData && errorData.detail)
        ? formatApiError(errorData, res.status)
        : tExt.value.toastCheckoutError;

      // 没开班：不能卖。直接把“开箱点钞”弹窗推出来，收银员填完期初再点一次。
      if (res.status === 409 && /abrir la caja/i.test(errMsg)) {
        shiftReportModalVisible.value = true;
        showToast(localize("Abra la caja y cuente el fondo inicial antes de vender"), "warning");
        return;
      }

      // 低于成本价授权失败时保留/重开授权弹窗，避免收银员看不到失败原因。
      if (
        res.status === 403 &&
        /(costo|autoriz|contrase[aá]|gerente|administrador)/i.test(errMsg)
      ) {
        belowCostApprovalError.value = errMsg;
        belowCostModalVisible.value = true;
      }

      throw new Error(errMsg);
    }

    const data = await res.json();

    // 税控正单的开票请求由 Facturación 壳层注入；POS 只负责下单。
    // 开票失败/超时保留订单 PENDING，由 Facturación 队列重试或人工回填。
    let fiscalDoc = null;
    let fiscalIssueFailed = false;
    let fiscalIssueError = "";
    if (isFiscalCheckout.value && typeof props.requestFiscalInvoice === "function") {
      try {
        const invoiceResult = await props.requestFiscalInvoice({
          orderId: data.order_id,
          order: data,
          consumidorFinal: false,
        });
        fiscalDoc = invoiceResult?.document || null;
        if (invoiceResult?.error) {
          fiscalIssueFailed = true;
          fiscalIssueError = invoiceResult.error;
        }
      } catch (err) {
        fiscalIssueFailed = true;
        fiscalIssueError =
          err?.message || localize("No se pudo emitir la factura fiscal. Revise Facturación.");
      }
    } else if (isFiscalCheckout.value) {
      // 正单入口必须由 Facturación 壳层注入开票函数；缺失时宁可报错也不静默留在 PENDING。
      fiscalIssueFailed = true;
      fiscalIssueError = localize("No se pudo emitir la factura fiscal. Revise Facturación.");
    }

    const fiscalRate = Number(fiscalDoc?.bcv_rate || data.bcv_rate || props.bcvRate || 0);
    printData.value = {
      company_name: systemConfig.value?.company_name || "TOSTIYK (TK)",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: fiscalDoc?.fiscal_invoice_no || data.order_no,
      document_kind: fiscalDoc ? "FISCAL_INVOICE" : data.document_kind || "INTERNAL_SALE",
      document_title:
        fiscalDoc
          ? fiscalDoc.status === "TEST_ISSUED"
            ? localize("FACTURA DE PRUEBA")
            : localize("FACTURA")
          : data.document_kind === "FISCAL_INVOICE"
            ? localize("FACTURA")
            : isFiscalMode.value
              ? localize("RECIBO INTERNO")
              : "",
      non_fiscal: Boolean(
        !fiscalDoc &&
          isFiscalMode.value &&
          (data.document_kind || "INTERNAL_SALE") === "INTERNAL_SALE"
      ),
      // Mock 税控只用于演练；小票必须明确标注，不能看起来像真发票。
      is_mock: Boolean(fiscalDoc?.mock),
      is_test: fiscalDoc?.status === "TEST_ISSUED",
      fiscal_invoice_no: fiscalDoc?.fiscal_invoice_no || "",
      fiscal_control_no: fiscalDoc?.fiscal_control_no || "",
      fiscal_serial: fiscalDoc?.fiscal_serial || "",
      date: localeDateTime(new Date()),
      print_time: localeDateTime(new Date()),
      client_name: fiscalDoc?.client_name || quoteClientName.value || "Cliente general",
      client_rif: fiscalDoc?.client_rif || data.client_rif || quoteClientRif.value || "",
      cashier: props.currentUser?.username || "Admin",
      // 一律使用后端返回的权威汇率/总额/找零，避免前端汇率与服务端缓存汇率不一致
      exchange_rate: Number(fiscalDoc?.bcv_rate ?? data.bcv_rate ?? props.bcvRate ?? 0),
      change: Number(data.change_usd || 0),
      // 赊账三件套：到期日 / 账期 / 挂账后的累计欠款
      due_date: data.due_date || "",
      payment_terms: Number(data.payment_terms || 0),
      client_debt_after: Number(data.client_debt_after || 0),
      paid_amount_usd: Number(data.paid_amount_usd || 0),

      items: props.cartItems.map((item) => {
        const netCents = lineAmountCents(item, effectiveDiscountPercent.value);
        const qty = Number(item.quantity) || 1;
        return {
          name: item.name,
          oem: item.oem || "",
          quantity: item.quantity,
          unit_label: displayUnitLabel(item),
          price: netCents / 100 / qty,
          list_price: item.price,
          discount_percent: effectiveDiscountPercent.value,
          tax_rate: item.tax_rate ?? 0.16,
        };
      }),

      gross_amount_usd: Number(data.gross_amount_usd ?? grossGoodsUsd.value),
      discount_amount_usd: Number(data.discount_amount_usd ?? discountAmountUsd.value),
      client_discount_percent: Number(
        data.client_discount_percent ?? effectiveDiscountPercent.value,
      ),
      base_usd: Number(
        fiscalDoc?.base_total_bs != null
          ? Number(fiscalDoc.base_total_bs) / fiscalRate
          : (data.base_amount_usd ?? totalBaseUsd.value),
      ),
      tax_usd: Number(
        fiscalDoc?.tax_total_bs != null
          ? Number(fiscalDoc.tax_total_bs) / fiscalRate
          : (data.tax_amount_usd ?? totalTaxUsd.value),
      ),
      igtf_amount_usd: Number(
        fiscalDoc?.igtf_total_bs != null
          ? Number(fiscalDoc.igtf_total_bs) / fiscalRate
          : (data.igtf_amount_usd ?? igtfAmountUsd.value),
      ),
      total_usd: Number(fiscalDoc?.total_usd_reference ?? data.total_usd ?? totalUsd.value),
      total_bs: Number(
        fiscalDoc?.total_bs ?? data.total_bs ?? totalUsd.value * (props.bcvRate || 0),
      ),
      payment: { ...paymentSplit.value },
      reference: paymentReference.value,
    };

    if (!fiscalIssueFailed) {
      checkoutSuccessVisible.value = true;
      setTimeout(() => {
        checkoutSuccessVisible.value = false;
      }, 900);
    }
    refreshShiftStatus();

    const changeUsd = Number(data.change_usd || 0);
    const documentNo = fiscalDoc?.fiscal_invoice_no || data.order_no;
    if (fiscalIssueFailed) {
      showToast(fiscalIssueError, "error");
    } else {
      showToast(
        changeUsd > 0
          ? `${checkoutSuccessToast.value} ${documentNo} · ${localize("Vuelto")}: ${formatMoney(changeUsd)}`
          : `${checkoutSuccessToast.value} ${documentNo}`,
        "success",
      );
    }

    // 客显：先亮「谢谢 + 找零」，再清空购物车（清空会触发一次空购物车推送）
    if (!fiscalIssueFailed) {
      celebrateOnDisplay({
        changeUsd,
        changeBs: Math.round(changeUsd * Number(props.bcvRate || 0) * 100) / 100,
      });
    }

    // ============ 核心：结账成功后的终极清空逻辑 ============
    props.cartItems.splice(0, props.cartItems.length); // 清空表格数据
    emit("clear-cart"); // 通知父组件清空状态
    
    // 重置所有支付和客户状态
    paymentSplit.value = { cardPos: 0, biopago: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 };
    igtfAmountUsd.value = 0;
    paymentReference.value = "";
    quoteClientName.value = "Cliente general";
    quoteClientId.value = null;
    quoteClientRif.value = "";
    discountOverride.value = null;
    priceApprovalVisible.value = false;
    priceApprovalItems.value = [];
    priceApprovalError.value = "";
    selectedCartIndex.value = 0;
    pendingRequestId.value = null;
    pendingRequestIdSignature.value = null;
    checkoutModalVisible.value = false; // 关闭右侧支付面板
    
    emit("generate-quote"); // 刷新系统数据

    // 税控开票：法律凭证由税控机自己打印，本地热敏不再重复出。
    // Presupuestos Detal 默认只出 80mm；A4 由历史手动触发。
    if (!fiscalIssueFailed && !fiscalDoc) {
      autoPrintReceipt(printData.value).catch((err) => {
        console.warn("打印失败（不影响订单完成）:", err);
      });
    }

    const pendingQid = localStorage.getItem("pending_quotation_id");
    if (pendingQid && data.order_id) {
      apiFetch(`/api/quotations/${pendingQid}/mark-converted`, {
        method: "POST",
        body: JSON.stringify({ order_id: data.order_id }),
      })
        .catch(() => {})
        .finally(() => {
          localStorage.removeItem("pending_quotation_id");
        });
    }
    fetchCompletedOrders().catch(() => {});
  } catch (err) {
    showToast(err.message || tExt.value.toastCheckoutError, "error");
  } finally {
    // 先撤处理中遮罩，避免它盖住后面的绿色成功对勾。
    isProcessingCheckout.value = false;
    setTimeout(() => {
      isSubmitting.value = false;
    }, 300);
  }
};

const resetScanBuffer = () => {
  scanBuffer.value = "";
  scanLastKeyAt = 0;
  if (scanBufferTimer) {
    clearTimeout(scanBufferTimer);
    scanBufferTimer = null;
  }
};

const hasBlockingPosModal = () =>
  Boolean(
    checkoutModalVisible.value ||
      historyModalVisible.value ||
      shiftReportModalVisible.value ||
      helpModalVisible.value ||
      clientModalVisible.value ||
      newClientModalVisible.value ||
      recallModalVisible.value ||
      recallConfirmVisible.value ||
      refundApprovalVisible.value ||
      belowCostModalVisible.value ||
      priceApprovalVisible.value ||
      exitConfirmVisible.value ||
      checkoutSuccessVisible.value ||
      isProcessingCheckout.value,
  );

/**
 * Keyboard-wedge scanner capture when focus is NOT in a text field.
 * The empty cart row remains the primary scan target; this listener only
 * rescues scans fired while focus sits on a button/blank area, so a cashier
 * never has to click back into the code column.
 */
const handleScannerKeydown = (e) => {
  if (isMayor.value || e.defaultPrevented || e.isComposing) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (hasBlockingPosModal()) {
    resetScanBuffer();
    return;
  }
  const target = e.target;
  const tag = String(target?.tagName || "").toUpperCase();
  if (
    tag === "INPUT" ||
    tag === "TEXTAREA" ||
    tag === "SELECT" ||
    target?.isContentEditable
  ) {
    resetScanBuffer();
    return;
  }

  if (e.key.length === 1) {
    if (!/^[0-9A-Za-z._-]$/.test(e.key)) return;
    const now = Date.now();
    if (now - scanLastKeyAt > 200) scanBuffer.value = "";
    scanLastKeyAt = now;
    scanBuffer.value = `${scanBuffer.value}${e.key}`.slice(0, 64);
    e.preventDefault();
    e.stopPropagation();
    if (scanBufferTimer) clearTimeout(scanBufferTimer);
    scanBufferTimer = setTimeout(resetScanBuffer, 350);
    return;
  }

  if (e.key !== "Enter" || !scanBuffer.value) return;
  const code = scanBuffer.value;
  resetScanBuffer();
  // Short buffers are ordinary keyboard activity, not a scanner code.
  if (code.length < 4) return;

  e.preventDefault();
  e.stopPropagation();
  const part = findPartByScan(code);
  if (!part) {
    const message = `${localize("Código no encontrado")}: ${code}`;
    showScanError(code, message);
    showToast(message, "error");
    return;
  }
  selectAndAddToCart(part, { scanCode: code });
};

const handleGlobalKeydown = (e) => {
  // 绿色对勾遮罩期间，任意键只负责关掉遮罩，不再往下触发任何动作。
  if (checkoutSuccessVisible.value) {
    e.preventDefault();
    e.stopPropagation();
    checkoutSuccessVisible.value = false;
    return;
  }

  // 长按功能键会触发系统的自动重复事件：F8 在第一次按下时就已经把购物车清空，
  // 后面的重复事件会误判成「空车取单」直接弹出挂单池，看起来就像挂单没成功。
  // 功能键的重复事件一律丢弃，只认第一次按下。
  if (e.repeat && /^F\d{1,2}$/.test(e.key)) {
    e.preventDefault();
    return;
  }

  // Ctrl+M：Detal / Mayor 双向切换，两个模式都要生效，所以放在 isMayor 早退之前。
  if (e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey && (e.key === "m" || e.key === "M")) {
    e.preventDefault();
    // 税控开票只有一个口径，不开 Detal / Mayor 切换
    if (isFiscalCheckout.value) return;
    requestSwitchSaleMode(isMayor.value ? "detal" : "mayor");
    return;
  }

  // Alt+C：Cierre de caja。放在 Mayor 早退之前，Detal / Mayor 共用同一个入口。
  if (
    e.altKey &&
    !e.ctrlKey &&
    !e.metaKey &&
    !e.shiftKey &&
    (e.key === "c" || e.key === "C") &&
    props.canViewCashClose &&
    !hasBlockingPosModal()
  ) {
    e.preventDefault();
    openShiftReportModal();
    return;
  }

  // Mayor 由 WholesaleOrderView 自己接管键盘，避免 Detal 的 F2/F3/F9 误触。
  if (isMayor.value) return;

  const isInput = ["INPUT", "TEXTAREA", "SELECT"].includes(
    document.activeElement.tagName,
  );

  // 新增：处理收银台各类弹窗的 ESC 关闭逻辑
  if (e.key === "Escape") {
    let handled = false;
    if (shiftReportModalVisible.value) {
      shiftReportModalVisible.value = false;
      handled = true;
    } else if (historyModalVisible.value) {
      historyModalVisible.value = false;
      handled = true;
    } // Historial
    else if (quotationHistoryModalVisible.value) {
      quotationHistoryModalVisible.value = false;
      handled = true;
    } else if (recallModalVisible.value) {
      recallModalVisible.value = false;
      handled = true;
    } else if (recallConfirmVisible.value) {
      cancelRecallOrder();
      handled = true;
    } else if (refundApprovalVisible.value) {
      closeRefundApproval();
      handled = true;
    } else if (exitConfirmVisible.value) {
      exitConfirmVisible.value = false;
      handled = true;
    } else if (belowCostModalVisible.value) {
      closeBelowCostModal();
      handled = true;
    } else if (priceApprovalVisible.value) {
      closePriceApproval();
      handled = true;
    } else if (helpModalVisible.value) {
      helpModalVisible.value = false;
      handled = true;
    } // Atajos
    else if (clientModalVisible.value) {
      clientModalVisible.value = false;
      handled = true;
    } else if (newClientModalVisible.value) {
      newClientModalVisible.value = false;
      handled = true;
    } else if (checkoutModalVisible.value) {
      closeCheckoutPanel();
      handled = true;
    } else if (deskSearchQuery.value.trim()) {
      deskSearchQuery.value = "";
      handled = true;
    } else if (
      !anyOverlayOpen() &&
      !modalOpenAtEsc &&
      !wholesaleVisible.value &&
      Date.now() - lastModalCloseAt > 300
    ) {
      // 没有弹窗时：ESC 询问是否退出收银台（商品搜索框有内容时让位于下拉/清空逻辑）
      const active = document.activeElement;
      const editingCartSearch =
        active &&
        active.tagName === "INPUT" &&
        active.value.trim() &&
        String(active.placeholder || "").toUpperCase().includes("BUSCAR");
      if (!editingCartSearch) {
        exitConfirmVisible.value = true;
        handled = true;
      }
    }

    if (handled) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
  }

  // 收款面板打开时按键作用域隔离：F1~F8 只服务面板，外层快捷键一律让位。
  if (checkoutModalVisible.value) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      e.stopPropagation();
      if (
        props.cartItems.length > 0 &&
        !isSubmitting.value &&
        !isProcessingCheckout.value
      ) {
        handleCheckout();
      }
      return;
    }
    // Shift+F2：直接跳到 Biopago。F1~F8 已被单键占用，Biopago 用组合键。
    if (
      e.shiftKey &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.altKey &&
      e.key === "F2"
    ) {
      e.preventDefault();
      e.stopPropagation();
      focusPaymentChannel("biopago");
      return;
    }
    if (!e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
      const channelMap = {
        F1: "cardPos",
        F2: "pagoMovil",
        F3: "cashBs",
        F4: "cashUsd",
      };
      if (channelMap[e.key]) {
        e.preventDefault();
        e.stopPropagation();
        focusPaymentChannel(channelMap[e.key]);
        return;
      }
      if (e.key === "F5") {
        e.preventDefault();
        e.stopPropagation();
        paymentPanelRef.value?.toggleCurrency();
        return;
      }
      if (e.key === "F6") {
        e.preventDefault();
        e.stopPropagation();
        paymentPanelRef.value?.focusDiscount();
        return;
      }
      if (e.key === "F7") {
        e.preventDefault();
        e.stopPropagation();
        resetClientDiscount();
        return;
      }
      if (e.key === "F8") {
        e.preventDefault();
        e.stopPropagation();
        focusPaymentChannel("reference");
        return;
      }
    }
  }

  // F5 是浏览器刷新键，收银台里必须拦住，避免误按丢失当前销售。
  if (e.key === "F5") {
    e.preventDefault();
    return;
  }

  // 弹窗打开时只响应 ESC，弹窗内的其它按键由弹窗自己处理，
  // 避免在收款/选客户/历史等弹窗里误触后台快捷键。
  if ((hasBlockingPosModal() || anyOverlayOpen()) && e.key !== "Escape") {
    return;
  }
  // 在输入框里只放行 ESC 和 F 功能键，其余按普通字符输入（含 "/"），避免打字被快捷键吞掉。
  if (
    isInput &&
    e.key !== "Escape" &&
    !/^F\d{1,2}$/.test(e.key)
  ) {
    return;
  }

  if (e.key === "F1") {
    e.preventDefault();
    helpModalVisible.value = true;
    return;
  }

  if (e.key === "F2") {
    e.preventDefault();
    focusSearch();
    return;
  }

  if (e.key === "F3") {
    e.preventDefault();
    openClientSearchModal();
    return;
  }

  // F4：改价。Detal 价格只读，不进入改价焦点；Mayor/批发保留审批链路。
  if (e.key === "F4") {
    if (isRetailSale.value) return;
    e.preventDefault();
    if (!props.cartItems.length) return;
    const index = Math.min(
      Math.max(selectedCartIndex.value, 0),
      props.cartItems.length - 1,
    );
    cartTableRef.value?.focusPrice?.(index);
    return;
  }

  if (e.key === "F6") {
    e.preventDefault();
    // 与顶栏按钮走同一入口：税控页开票队列，POS 开销售历史
    if (!props.canViewSalesHistory) return;
    handleHistoryClick();
    return;
  }

  // F7 在 Detal 已下线：逾期应收只在 Mayor（WholesaleOrderView）里保留，
  // 这里不再响应，避免按了没入口的键。

  // F8：挂单 / 取单双向键。车里有货就挂起，空车就打开挂单池。
  if (e.key === "F8") {
    e.preventDefault();
    // 税控开票不挂单、不取单，按键静默
    if (isFiscalCheckout.value) return;
    if (props.cartItems.length > 0) {
      if (!canHoldOrders.value) return;
      holdCurrentOrder();
    } else if (!isHoldingOrder.value) {
      openRecallModal();
    }
    return;
  }

  if (e.key === "F9") {
    e.preventDefault();
    openCheckoutPanel();
    return;
  }

  // F10：重打最后一张票。历史没加载过时先拉一次再打。
  if (e.key === "F10") {
    e.preventDefault();
    if (!props.canViewSalesHistory) return;
    const reprintLast = (list) => {
      const last = list?.[0];
      if (!last) {
        showToast(localize("No hay tickets para reimprimir"), "error");
        return;
      }
      reprintOrderTicket(last);
    };
    if (completedOrders.value.length) reprintLast(completedOrders.value);
    else fetchCompletedOrders().then(() => reprintLast(completedOrders.value));
    return;
  }

  // F11：开钱箱。走打印代理的 ESC/POS 脉冲，不打印任何内容。
  if (e.key === "F11") {
    e.preventDefault();
    openCashDrawer();
    return;
  }

  // F12：现金快结。只处理「刚好收齐」：全额现金美元，不出找零，直接出票。
  if (e.key === "F12") {
    e.preventDefault();
    // 税控开票不走一键快结，避免误出一张税控发票
    if (isFiscalCheckout.value) return;
    if (!props.cartItems.length || isSubmitting.value || isProcessingCheckout.value) {
      return;
    }
    if (!rateReady.value) {
      showToast(
        localize("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar."),
        "error",
      );
      return;
    }
    const goods = Number(goodsTotalUsd.value) || 0;
    if (goods <= 0) return;
    // 先按系统口径算 IGTF（美元现金部分计征），实收 = 货款 + IGTF，
    // 保证 totalUsd 与实收分毫不差，不产生找零。
    const igtfPct = props.fiscalCheckout ? Number(igtfRate.value) || 0 : 0;
    const igtf = toMoney(goods * igtfPct);
    igtfAmountUsd.value = igtf;
    const cashUsd = toMoney(goods + igtf);
    paymentSplit.value.cardPos = 0;
    paymentSplit.value.biopago = 0;
    paymentSplit.value.pagoMovil = 0;
    paymentSplit.value.cashBs = 0;
    paymentSplit.value.cashUsd = cashUsd;
    handleCheckout();
    return;
  }

  if (e.ctrlKey && e.key === "Enter") {
    e.preventDefault();
    if (
      props.cartItems.length > 0 &&
      isFullyPaid.value &&
      !isSubmitting.value &&
      !isProcessingCheckout.value
    ) {
      handleCheckout();
    }
    return;
  }

  if (e.key === "Delete") {
    if (e.altKey) {
      e.preventDefault();
      if (props.cartItems.length > 0) {
        cartTableRef.value?.clearRows();
      }
    } else if (!isInput && props.cartItems.length > 0) {
      e.preventDefault();
      const index = Math.min(
        Math.max(selectedCartIndex.value, 0),
        props.cartItems.length - 1,
      );
      cartTableRef.value?.removeRow(index);
      selectedCartIndex.value = Math.max(0, Math.min(index, props.cartItems.length - 1));
    }
    return;
  }

  if (!isInput && (e.key === "+" || e.key === "-") && props.cartItems.length > 0) {
    e.preventDefault();
    const index = Math.min(
      Math.max(selectedCartIndex.value, 0),
      props.cartItems.length - 1,
    );
    cartTableRef.value?.adjustQty(index, e.key === "+" ? 1 : -1);
    return;
  }
};

onMounted(() => {
  // 登录进来就探测一次打印代理，换账号后状态灯也能反映真实连接。
  startPrintAgentMonitor();
  window.addEventListener("keydown", handleScannerKeydown, true);
  window.addEventListener("erp:fiscal-pending-changed", fetchFiscalPendingCount);
  window.addEventListener("keydown", handleGlobalKeydown);
  document.addEventListener("erp:modal-closed", markModalClosed);
  document.addEventListener("keydown", captureEscState, true);

  nextTick(() => scanBarRef.value?.focus?.());
  fetchCompletedOrders();
  fetchSystemSettings();
  fetchHeldOrders();
  fetchFiscalPendingCount();
  refreshShiftStatus();
  // Detal 也要在顶栏显示逾期角标，进收银台就静默拉一次
  fetchOverdue({ silent: true });
});

watch(isMayor, (mayor) => {
  historyModalVisible.value = false;
  overdueModalVisible.value = false;
  fetchCompletedOrders();
  fetchHeldOrders();
  if (mayor) fetchOverdue();
});

onUnmounted(() => {
  stopPrintAgentMonitor();
  window.removeEventListener("keydown", handleScannerKeydown, true);
  window.removeEventListener("erp:fiscal-pending-changed", fetchFiscalPendingCount);
  window.removeEventListener("keydown", handleGlobalKeydown);
  document.removeEventListener("erp:modal-closed", markModalClosed);
  document.removeEventListener("keydown", captureEscState, true);
  if (toastTimer) clearTimeout(toastTimer);

  // 额外清理，防止异步请求回调到已销毁的组件上
  if (window._posFetchTimer) clearTimeout(window._posFetchTimer);
});

</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

input.no-spinner::-webkit-outer-spin-button,
input.no-spinner::-webkit-inner-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
input[type="number"].no-spinner {
  -moz-appearance: textfield;
}

@keyframes popIn {
  0% {
    transform: scale(0.5);
    opacity: 0;
  }
  70% {
    transform: scale(1.1);
    opacity: 1;
  }
  100% {
    transform: scale(1);
    opacity: 1;
  }
}
.animate-pop-in {
  animation: popIn 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards;
}

</style>
