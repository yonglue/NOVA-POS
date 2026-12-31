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

    <!-- 未分配收银台时，先让现场登录的人给本机领一个 caja。 -->
    <DeviceSetupGate v-if="!isSimpleMode" @claimed="handleDeviceClaimed" />

    <template v-if="!isMayor">
    <!-- 顶部状态栏 -->
    <PosHeader
      :clientName="localQuoteClientName"
      :quoteClientName="localQuoteClientName"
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
      :showHoldActions="canHoldOrders"
      :showHistory="canViewSalesHistory"
      :showCashClose="canViewCashClose"
      :shiftPendingFloat="shiftPendingFloat"
      :showQuotations="false"
      :mode="isFiscalCheckout ? 'fiscal' : 'pos'"
      :allowModeSwitch="!isFiscalCheckout"
      @switch-mode="requestSwitchSaleMode"
      @open-history="handleHistoryClick"
      @open-display="openCustomerDisplay"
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
        <div class="relative flex flex-1 min-h-0 flex-col">
          <PosCartTable
            ref="cartTableRef"
            :cartItems="cartItems"
            :partsList="partsList"
            :clientType="'Normal'"
            :bcvRate="bcvRate"
            :bsRules="bsRules"
            :getCategory="categoryForRow"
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
            @unit-rounded="handleUnitRounded"
          />
          <PosEmptyBrand
            v-if="cartItems.length === 0"
            :logo-url="systemConfig.logo_url || ''"
            :company-name="systemConfig.company_name || ''"
            :rif="systemConfig.rif || ''"
            :address="systemConfig.address || ''"
          />
        </div>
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
          :bcvRate="effectiveRate"
          :hasItems="cartItems.length > 0"
              :checkoutLabel="footerCheckoutLabel"
          checkoutVariant="success"
          shortcutLabel="F9"
          @checkout="openCheckoutPanel"
        />
      </div>
    </div>

    <!-- 收款弹窗：居中、双栏，1111×843 下不出现内部滚动 -->
    <BaseModal
      :visible="checkoutModalVisible"
      :title="$tv('Facturar')"
      size="3xl"
      hide-header
      :auto-focus="false"
      body-class="p-0 overflow-hidden"
      panel-class="!w-[95vw] !max-w-[1280px] !max-h-[90vh]"
      @close="closeCheckoutPanel"
    >
      <div class="flex min-h-0 flex-col" @keydown="handlePaymentPanelKeydown">
        <PosPaymentPanel
          ref="paymentPanelRef"
          :cartItems="cartItems"
          :bcvRate="effectiveRate"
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
          :customChannels="customChannels"
          @update:primaryCurrency="primaryCurrency = $event"
          @update:paymentSplit="applyPaymentSplit"
          @checkout="confirmAndPrint"
          @update:reference="paymentReference = $event"
          @update:discountPercent="setDiscountPercent"
          @reset-discount="resetClientDiscount"
          @focus-channel="focusPaymentChannel"
          @close="closeCheckoutPanel"
        />
      </div>
    </BaseModal>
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
      :printingA4="isPrintingA4"
      @close="historyModalVisible = false"
      @load-more="fetchCompletedOrders({ append: true })"
      @preview="previewA4Pdf"
      @reprint="printA4Pdf"
      @thermal-preview="previewOrderTicket"
      @thermal="reprintOrderTicket"
      @return="confirmReturnOrder"
      @reorder="reorderHistoryOrder"
    />

    <!-- 历史报价单（A4） -->
    <QuotationHistoryModal
      :visible="quotationHistoryModalVisible"
      @close="quotationHistoryModalVisible = false"
      @print="printA4Pdf"
      @preview="previewA4Pdf"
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

    <ConfirmDialog
      :visible="reorderConfirmVisible"
      icon="⚠"
      :title="$tv('¿Reemplazar la venta actual?')"
      :message="$tv('Se cargarán los productos del pedido seleccionado y se reemplazará el carrito actual.')"
      :confirm-text="$tv('Sí, cargar')"
      :cancel-text="$tv('Cancelar')"
      @cancel="cancelReorderHistory"
      @confirm="applyReorderHistory"
    />

    <!-- 交接班 Modal -->
    <!-- 移除了 Cierre Z 弹窗，请去侧边栏交班对账 -->

    <PosHelpModal
      :visible="helpModalVisible"
      :showOverdue="false"
      :showModeSwitch="!isFiscalCheckout"
      :showQuickCash="!isFiscalCheckout"
      :showCashClose="canViewCashClose && !isMayor"
      :show-price-edit="!isRetailSale"
      @close="helpModalVisible = false"
    />

    <!-- 客户选择：与 Mayorista 共用同一组件 -->
    <PosClientPicker
      v-model:visible="clientModalVisible"
      :clients="localClientsList"
      :selected-client="selectedClientDetails"
      :selected-name="localQuoteClientName"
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

    <!-- 新建客户：与主页 Clientes 共用同一套完整表单 -->
    <ClientFormModal
      :visible="newClientModalVisible"
      mode="create"
      :initial="newClientForm"
      :saving="isSavingClient"
      :require-tax-identity="isFiscalCheckout"
      @close="closeNewClientModal"
      @request-close="closeNewClientModal"
      @save="saveNewClient"
    />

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
    <PosReceiptPreviewModal
      :visible="receiptPreviewVisible"
      @update:visible="receiptPreviewVisible = $event"
      @close="receiptPreviewVisible = false"
      @print="printFromPreview"
      @iframe-ref="previewIframe = $event"
    />

    <!-- A4 预览：浏览器内嵌展示；桌面壳显示说明并可下载，打印统一走本地静默代理 -->
    <PdfPreviewModal
      :visible="a4PreviewVisible"
      :src="a4PreviewUrl"
      :images="a4PreviewImages"
      :title="a4PreviewTitle"
      :filename="a4PreviewName"
      :print-handler="desktopShell || a4PreviewImages.length ? printPreviewA4 : null"
      :download-handler="a4PreviewImages.length ? downloadPreviewA4 : null"
      @update:visible="onA4PreviewVisible"
    />

  </div>
  <!-- 退款授权弹窗：选择实际出款渠道；非管理员必须管理员密码 -->
  <PosRefundApprovalModal
    :visible="refundApprovalVisible"
    :require-password="!canRefundWithoutPin"
    :loading="refundLoading"
    :error="refundApprovalError"
    :lines="refundLines"
    :selected-count="refundSelectedCount"
    :all-selected="allRefundLinesSelected"
    :total="refundOrderTotal"
    :method="refundMethod"
    :needs-reference="refundNeedsReference"
    :reference="refundReference"
    @cancel="closeRefundApproval"
    @confirm="processReturnOrder"
    @toggle-all="toggleAllRefundLines"
    @update-line="updateRefundLine"
    @update-method="refundMethod = $event"
    @update-reference="refundReference = $event"
  />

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

  <!-- Pago Móvil 人工核验确认：确认参考号/金额/付款人后提交 -->
  <PagoMovilVerifyModal
    :visible="pagoMovilVerifyVisible"
    :reference="paymentReference"
    :amount-bs="Number(paymentSplit.pagoMovil) || 0"
    :amount-usd="(Number(paymentSplit.pagoMovil) || 0) / (Number(bcvRate) || 1)"
    :loading="isSubmitting"
    :error="pagoMovilVerifyError"
    @cancel="closePagoMovilVerify"
    @confirm="confirmPagoMovilVerify"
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

    <PosDailyFlowModal
      v-if="!isFiscalCheckout"
      v-model:visible="dailyFlowModalVisible"
      @open-shift-close="openShiftCloseFromFlow"
      @toast="({ message, type }) => showToast(message, type)"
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
      :showHistory="canViewSalesHistory"
      :showCashClose="canViewCashClose"
      @close="executeExitPos"
      @switch-sale-mode="$emit('switch-sale-mode', $event)"
      @refresh="refreshAfterWholesale"
      @open-history="handleHistoryClick"
      @open-overdue="openOverdueModal"
      @open-quotations="openQuotationHistoryModal"
      @open-help="helpModalVisible = true"
      @open-shift="openShiftReportModal"
      @create-client="(name) => prepareCreateClient(name, 'Mayorista')"
      @open-display="openCustomerDisplay"
      @display-state="wholesaleDisplayPayload = $event"
      @open-control-interno-preview="openControlInternoPreview"
    />
</template>

<script setup>


import PosHeader from "./pos/PosHeader.vue";
const PosReceivablesModal = defineAsyncComponent(() => import("./pos/PosReceivablesModal.vue"));
const WholesaleOrderView = defineAsyncComponent(() => import("./pos/WholesaleOrderView.vue"));
import PosGridFooter from "./pos/PosGridFooter.vue";
import PosPaymentPanel from "./pos/PosPaymentPanel.vue";
import PosRecallModal from "./pos/PosRecallModal.vue";
import PosClientPicker from "./pos/PosClientPicker.vue";
const ClientFormModal = defineAsyncComponent(() => import("./clients/ClientFormModal.vue"));



const paymentPanelRef = ref(null);

import { ref, computed, watch, defineAsyncComponent } from "vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import PosCartTable from "./pos/PosCartTable.vue";
import PosEmptyBrand from "./pos/PosEmptyBrand.vue";
import PosScanBar from "./pos/PosScanBar.vue";
import { usePosPrint } from "../composables/usePosPrint";
import { usePosHoldRecall } from "../composables/usePosHoldRecall";
import { usePosHistory } from "../composables/usePosHistory";
import { usePosRefunds } from "../composables/usePosRefunds";
import { usePosClients } from "../composables/usePosClients";
import { usePosPayment } from "../composables/usePosPayment";
import { usePosCustomerDisplay } from "../composables/usePosCustomerDisplay";
import { usePosCheckoutConfirm } from "../composables/usePosCheckoutConfirm";
import { usePosCheckoutFlow } from "../composables/usePosCheckoutFlow";
import { usePosToast } from "../composables/usePosToast";
import { usePosLifecycle } from "../composables/usePosLifecycle";
import { usePosOverlays } from "../composables/usePosOverlays";
import { usePosCartActions } from "../composables/usePosCartActions";
import { usePosSystemConfig } from "../composables/usePosSystemConfig";
import { usePosCheckoutLabels } from "../composables/usePosCheckoutLabels";
import { usePosKeyboard } from "../composables/usePosKeyboard";
import { usePosScanAdd } from "../composables/usePosScanAdd";
import { usePosCartTotals } from "../composables/usePosCartTotals";
import { apiFetch } from "../utils/api";
import { lineAmountCents } from "../utils/pos/calc";
import { effectiveBsRate, totalBsFromLines } from "../utils/bsPricing";
import { fetchJsonWithCache } from "../offline/cache";
import { usePosModeSwitch } from "../composables/usePosModeSwitch";
import { useInventory } from "../composables/useInventory";
import {
  startPrintAgentMonitor,
  stopPrintAgentMonitor,
} from "../composables/usePrintAgent";
import ConfirmDialog from "./ConfirmDialog.vue";
import ApprovalPasswordModal from "./ApprovalPasswordModal.vue";
import PosPriceApprovalModal from "./pos/PosPriceApprovalModal.vue";
import PagoMovilVerifyModal from "./pos/PagoMovilVerifyModal.vue";
import { fetchPaymentChannels } from "../utils/paymentChannels";
import BaseModal from "./ui/BaseModal.vue";
import PosHelpModal from "./pos/PosHelpModal.vue";
const PosHistoryModal = defineAsyncComponent(() => import("./pos/PosHistoryModal.vue"));
const QuotationHistoryModal = defineAsyncComponent(() => import("./pos/QuotationHistoryModal.vue"));
const PosDailyFlowModal = defineAsyncComponent(() => import("./pos/PosDailyFlowModal.vue"));
const PosShiftModal = defineAsyncComponent(() => import("./pos/PosShiftModal.vue"));
import DeviceSetupGate from "./pos/DeviceSetupGate.vue";
import { useDeviceIdentity } from "../composables/useDeviceIdentity";
import { useCashControlMode } from "../composables/useCashControlMode";
import PosReceiptPreviewModal from "./pos/PosReceiptPreviewModal.vue";
import PosRefundApprovalModal from "./pos/PosRefundApprovalModal.vue";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";

const { t } = useI18n();
const { fetchBcvRate } = useInventory();
const { deviceBound } = useDeviceIdentity();
const { isSimpleMode, loadCashControlMode } = useCashControlMode();
const { hasPermission } = usePermissions();
const canApproveBelowCost = computed(() => hasPermission("pos:discount"));
const canHoldOrders = computed(() => hasPermission("pos:hold"));
const canRefundOrders = computed(() => hasPermission("pos:refund"));
// 逾期看板只对能看应收/财务/全量销售历史的账号开放。
// 收银员没有这些权限时不要请求，否则会被后端 403 并在屏幕右上角弹“权限不足”。
const canViewOverdue = computed(
  () =>
    hasPermission("fiado:pay") ||
    hasPermission("financial:view") ||
    hasPermission("sales:history_all"),
);

const tExt = computed(() => {
  return localize({
    clientSelected: "Cliente Seleccionado",
    noClientSelected: "Sin cliente",
    cartCode: "Código",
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
  "device-ready",
  "replace-cart",
  "push-cart-item",
]);

const localQuoteClientName = ref("");
// 税控正单不允许客户默认兜底：只有User显式点了「Cliente general」才算散客。
const walkInChosen = ref(false);
const localQuoteClientId = ref(null);
const quoteClientRif = ref("");
const paymentReference = ref("");
const lastScan = ref(null);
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

// 通过事件让父级原地改写购物车（保持数组引用不变），
// 避免每次改数量/价格都清空再重建，否则表格会丢失当前单元格焦点、键盘流会断。
const updateCart = (newCart) => {
  if (!props.cartItems) return;
  emit("replace-cart", newCart || []);
};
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


// 收款面板默认用玻利瓦尔展示（委内瑞拉现场主币种）。
const primaryCurrency = ref("BS");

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

// 收银台动态支付渠道（Cashea 等），打开收款面板时刷新，后台配置后无需重载页面。
const customChannels = ref([]);
const loadCustomChannels = async () => {
  try {
    customChannels.value = await fetchPaymentChannels();
  } catch {
    // 配置接口暂时不可用不影响原有五种支付方式
  }
};

// PosPaymentPanel 通过 update:paymentSplit 回传新的分账金额；原地合并保持对象引用不变，
// 避免替换整个对象导致子组件内部依赖 props.paymentSplit 的输入/焦点状态被打断。
const applyPaymentSplit = (next) => {
  if (!next) return;
  Object.assign(paymentSplit.value, next);
};
const checkoutModalVisible = ref(false);
watch(checkoutModalVisible, (open) => {
  if (open) loadCustomChannels();
});
const lastFocusBeforeCheckout = ref(null);
const isSubmitting = ref(false);
const isProcessingCheckout = ref(false);
const checkoutError = ref("");

const localClientsList = ref([]);
const selectedClientDetails = computed(() => {
  if (!localQuoteClientId.value) return null;
  const list =
    localClientsList.value.length > 0
      ? localClientsList.value
      : props.clientsList;
  return (
    list?.find((c) => String(c.id) === String(localQuoteClientId.value)) || null
  );
});
// Detal / Facturación = Normal：价格和 Tarifa 都锁死，客户档位不参与。
// 只有 Mayor（WholesaleOrderView）才按客户档位取价。
const isRetailSale = computed(() => true);

// 分类级 Bs 汇率与取整：分类规则由后台维护，收银端取回后按行换算 Bs。
const paymentMethodsConfig = ref([]);
fetchJsonWithCache(apiFetch, "/api/payment-methods", "payment_methods")
  .then((data) => {
    paymentMethodsConfig.value = Array.isArray(data?.methods) ? data.methods : [];
  })
  .catch(() => {});
const cashUsdIgtfEnabled = computed(() => {
  const row = paymentMethodsConfig.value.find((m) => m.code === "CASH_USD");
  return row ? row.igtf_enabled !== false : true;
});

const bsRules = ref({});
fetchJsonWithCache(apiFetch, "/api/categories/bs-rules", "category_bs_rules")
  .then((data) => {
    if (data && data.categories) bsRules.value = data.categories;
  })
  .catch(() => {});

const findPartForRow = (row) => {
  if (!row) return null;
  const list = props.partsList || [];
  if (row.id != null) {
    const byId = list.find((p) => String(p.id) === String(row.id));
    if (byId) return byId;
  }
  return (
    list.find(
      (p) =>
        p.code === row.code &&
        String(p.brand || "GENERAL").toUpperCase() ===
          String(row.brand || "GENERAL").toUpperCase(),
    ) || null
  );
};
const categoryForRow = (row) => {
  if (!row) return "";
  return row.category || findPartForRow(row)?.category || "";
};

const canEditDiscount = computed(() => hasPermission("pos:discount"));
const canEditClients = computed(
  () => hasPermission("clients:manage") || hasPermission("clients:edit"),
);
const {
  manualPriceLines,
  discountOverride,
  clientDiscountPercent,
  effectiveDiscountPercent,
  goodsTotalUsd,
  grossGoodsUsd,
  discountAmountUsd,
  totalBaseUsd,
  totalTaxUsd,
} = usePosCartTotals({
  cartItems: computed(() => props.cartItems),
});

const { systemConfig, isFiscalMode, fetchSystemSettings } = usePosSystemConfig();

// 入口由 App 的 activeTab 决定；PosView 只负责按模式渲染，不再在内部切换
const isMayor = computed(() => props.mode === "mayor");
const isFiscalCheckout = computed(() => Boolean(props.fiscalCheckout));

// 分类规则下的 Bs 货品总额（按行换算取整求和）与本单有效 Bs 汇率：
// 非税控单的收款/找零/小票统一用有效汇率，保证按屏幕 Bs 总额付款恰好结清；
// 税控票保持 BCV 全局汇率（税务口径）。
const cartBsLines = computed(() =>
  (props.cartItems || []).map((row) => ({
    usd: lineAmountCents(row, effectiveDiscountPercent.value) / 100,
    category: categoryForRow(row),
  })),
);
const cartTotalBs = computed(() =>
  totalBsFromLines(cartBsLines.value, bsRules.value, props.bcvRate),
);
const effectiveRate = computed(() => {
  if (isFiscalCheckout.value) return props.bcvRate;
  return effectiveBsRate(goodsTotalUsd.value, cartTotalBs.value, props.bcvRate);
});

const {
  igtfAmountUsd,
  igtfRate,
  maxIgtfUsd,
  totalUsd,
  totalPaidUsd,
  rateReady,
  balanceRemaining,
  amountOwedUsd,
  hasInvalidPaymentAmounts,
  isFullyPaid,
  handlePaymentPanelKeydown,
  focusPaymentChannel,
  allPaymentSplitsZero,
  applyDefaultCardSplit,
} = usePosPayment({
  bcvRate: computed(() => effectiveRate.value),
  cartItems: computed(() => props.cartItems),
  fiscalCheckout: computed(() => Boolean(props.fiscalCheckout)),
  systemConfig,
  igtfEnabled: cashUsdIgtfEnabled,
  goodsTotalUsd,
  paymentSplit,
  primaryCurrency,
  checkoutModalVisible,
  paymentPanelRef,
  cardPosInputRef,
  biopagoInputRef,
  pagoMovilInputRef,
  cashBsInputRef,
  cashUsdInputRef,
  referenceInputRef,
  closeCheckoutPanel: () => closeCheckoutPanel(),
  isSubmitting: computed(() => isSubmitting.value),
  handleCheckout: () => handleCheckout(),
});

const {
  heldOrders,
  recallModalVisible,
  recallConfirmVisible,
  pendingHeldOrderId,
  isHoldingOrder,
  fetchHeldOrders,
  holdCurrentOrder,
  openRecallModal,
  recallOrder,
  confirmRecallOrder,
  cancelRecallOrder,
  deleteHeldOrder,
} = usePosHoldRecall({
  cartItems: computed(() => props.cartItems),
  productsList: computed(() => props.partsList),
  clientsList: computed(() => props.clientsList),
  saleMode: computed(() => props.mode),
  isFiscalCheckout: computed(() => Boolean(props.fiscalCheckout)),
  canHoldOrders,
  selectedClientDetails: computed(() => selectedClientDetails.value),
  quoteClientName: computed({
    get: () => localQuoteClientName.value,
    set: (v) => { localQuoteClientName.value = v; },
  }),
  quoteClientId: computed({
    get: () => localQuoteClientId.value,
    set: (v) => { localQuoteClientId.value = v; },
  }),
  totalUsd: computed(() => totalUsd.value),
  repriceCartForClient: () => repriceCartForClient(),
  showToast: (msg, type) => showToast(msg, type),
  tExt,
});

watch(
  () => props.cartItems.length,
  (newLen) => {
    if (newLen === 0) {
      selectedCartIndex.value = 0;
      pendingHeldOrderId.value = null;
    } else if (selectedCartIndex.value >= newLen) {
      selectedCartIndex.value = newLen - 1;
    }
  },
);

const {
  exitConfirmVisible,
  quotationHistoryModalVisible,
  dailyFlowModalVisible,
  shiftReportModalVisible,
  wholesaleViewRef,
  shiftPendingFloat,
  pendingRequestId,
  pendingRequestIdSignature,
  makeRequestId,
  helpModalVisible,
  checkoutSuccessVisible,
  openQuotationHistoryModal,
  openShiftReportModal,
  openShiftCloseFromFlow,
  refreshShiftStatus,
  confirmExitPos,
  executeExitPos,
} = usePosOverlays({ emit, isFiscalCheckout });

const { toastMessage, toastType, showToast, clearToastTimer } = usePosToast({
  resetScanBuffer: () => resetScanBuffer(),
});

const {
  isConnected,
  printerReady,
  printPdfViaAgent,
  receiptPreviewVisible,
  previewIframe,
  autoPrintReceipt,
  printFromPreview,
  previewOrderTicket,
  reprintOrderTicket,
  openCashDrawer,
} = usePosPrint(showToast, systemConfig);


const {
  clientModalVisible,
  searchClientsForPicker,
  openClientSearchModal,
  repriceCartForClient,
  selectClient,
  setDiscountPercent,
  resetClientDiscount,
  clearClient,
  newClientModalVisible,
  isSavingClient,
  editClientModalVisible,
  editingClient,
  isSavingEditedClient,
  openEditClient,
  saveEditedClient,
  closeNewClientModal,
  newClientForm,
  prepareCreateClient,
  saveNewClient,
} = usePosClients({
  clientsList: computed(() => props.clientsList),
  productsList: computed(() => props.partsList),
  cartItems: computed(() => props.cartItems),
  propQuoteClientId: computed(() => props.quoteClientId),
  propQuoteClientName: computed(() => props.quoteClientName),
  localClientsList,
  quoteClientName: localQuoteClientName,
  quoteClientId: localQuoteClientId,
  quoteClientRif,
  walkInChosen,
  selectedClientDetails,
  discountOverride,
  clientDiscountPercent,
  isMayor,
  packagingQtyFor: (product) => packagingQtyFor(product),
  wholesaleViewRef,
  emit,
  showToast: (msg, type) => showToast(msg, type),
  t: computed(() => t),
  tExt,
  localize,
});

const {
  findPartByScan,
  showScanError,
  handleLineAdded,
  handleScanNotFound,
  handleUnitRounded,
  handleDuplicateError,
  packagingQtyFor,
  displayUnitLabel,
  selectAndAddToCart,
  handleScanBarAdd,
} = usePosScanAdd({
  props,
  emit,
  lastScan,
  selectedIndex,
  selectedCartIndex,
  scanBarRef,
  tExt,
  localize,
  localizeTemplate,
  showToast,
});
const { moveCartSelection, adjustSelectedQty, handleStockError, focusSearch } =
  usePosCartActions({
    props,
    selectedCartIndex,
    cartTableRef,
    lastScan,
    showScanError,
    showToast,
    tExt,
    scanBarRef,
  });

const { wholesaleDisplayPayload, openCustomerDisplay, celebrateOnDisplay } =
  usePosCustomerDisplay({
    props,
    isMayor,
    totalUsd,
    effectiveDiscountPercent,
    selectedClientDetails,
    localQuoteClientName,
    showToast,
    getBcvRate: () => effectiveRate.value,
  });

const {
  completedOrders,
  historyModalVisible,
  ordersTotal,
  ordersLoadingMore,
  fetchCompletedOrders,
  handleHistoryClick,
  reorderConfirmVisible,
  reorderHistoryOrder,
  cancelReorderHistory,
  applyReorderHistory,
  overdueModalVisible,
  overdueLoading,
  overdueSummary,
  fetchOverdue,
  openOverdueModal,
  isPrintingA4,
  desktopShell,
  a4PreviewVisible,
  a4PreviewUrl,
  a4PreviewImages,
  a4PreviewTitle,
  a4PreviewName,
  clearA4Preview,
  onA4PreviewVisible,
  printPreviewA4,
  downloadPreviewA4,
  printA4Pdf,
  previewA4Pdf,
} = usePosHistory({
  canViewSalesHistory: computed(() => props.canViewSalesHistory),
  canViewOverdue,
  saleMode: computed(() => props.mode),
  isMayor,
  isFiscalCheckout,
  productsList: computed(() => props.partsList),
  cartItems: computed(() => props.cartItems),
  selectedCartIndex,
  wholesaleViewRef,
  emit,
  printPdfViaAgent: (...args) => printPdfViaAgent(...args),
  showToast: (msg, type) => showToast(msg, type),
  localize,
  localizeTemplate,
  tExt,
});

const openControlInternoPreview = (payload) => {
  const id = Number(payload?.id ?? payload?.order_id);
  if (!Number.isInteger(id) || id <= 0) return;
  previewA4Pdf({
    id,
    order_no: payload?.order_no || payload?.orderId || "",
    sale_mode: "mayor",
  });
};

const {
  checkoutButtonLabel,
  checkoutSuccessLabel,
  checkoutSuccessToast,
  historyLabel,
  footerCheckoutLabel,
  footerPriceLabel,
  wholesaleVisible,
  historyPrintMode,
} = usePosCheckoutLabels({
  localize,
  tExt,
  isFiscalCheckout,
  isFiscalMode,
  isMayor,
});

// 批发单落库后刷新收银台数据（库存/客户欠款/历史）
const refreshAfterWholesale = async () => {
  try {
    await fetchOverdue();
  } catch {
    /* 刷新失败不影响已成功的单据 */
  }
};

const {
  refundApprovalVisible,
  refundApprovalError,
  refundLoading,
  refundMethod,
  refundReference,
  refundLines,
  refundSelectedCount,
  allRefundLinesSelected,
  refundOrderTotal,
  canRefundWithoutPin,
  refundNeedsReference,
  confirmReturnOrder,
  toggleAllRefundLines,
  updateRefundLine,
  closeRefundApproval,
  processReturnOrder,
} = usePosRefunds({
  currentUser: computed(() => props.currentUser),
  completedOrders,
  fetchCompletedOrders,
  makeRequestId,
  showToast: (msg, type) => showToast(msg, type),
  localize,
  tExt,
});

const {
  modeSwitchConfirmVisible,
  modeSwitchConfirmMessage,
  requestSwitchSaleMode,
  executeSwitchSaleMode,
} = usePosModeSwitch({
  cartItems: computed(() => props.cartItems),
  isMayor,
  emit,
  selectedCartIndex,
  localize,
});

// 客户/RIF 变化后，旧的校验提示应立即失效，避免用户改完还看到红字。
watch([localQuoteClientId, quoteClientRif], () => {
  checkoutError.value = "";
});
const {
  belowCostModalVisible,
  belowCostApprovalError,
  priceApprovalVisible,
  priceApprovalError,
  pagoMovilVerifyVisible,
  pagoMovilVerifyError,
  closePagoMovilVerify,
  confirmPagoMovilVerify,
  closeBelowCostModal,
  handleBelowCostApproval,
  closePriceApproval,
  handlePriceApproval,
  confirmAndPrint,
} = usePosCheckoutConfirm({
  props,
  getBcvRate: () => effectiveRate.value,
  emit,
  checkoutSuccessToast,
  autoPrintReceipt,
  celebrateOnDisplay,
  checkoutError,
  checkoutModalVisible,
  checkoutSuccessVisible,
  discountAmountUsd,
  discountOverride,
  displayUnitLabel,
  effectiveDiscountPercent,
  fetchCompletedOrders,
  fetchHeldOrders,
  grossGoodsUsd,
  igtfAmountUsd,
  isFiscalCheckout,
  isProcessingCheckout,
  isSubmitting,
  localQuoteClientId,
  localQuoteClientName,
  makeRequestId,
  manualPriceLines,
  paymentReference,
  paymentSplit,
  pendingHeldOrderId,
  pendingRequestId,
  pendingRequestIdSignature,
  quoteClientRif,
  refreshShiftStatus,
  selectedCartIndex,
  selectedClientDetails,
  shiftReportModalVisible,
  showToast,
  systemConfig,
  tExt,
  totalBaseUsd,
  totalPaidUsd,
  totalTaxUsd,
  totalUsd,
  customChannels,
});

const { openCheckoutPanel, closeCheckoutPanel, handleCheckout } = usePosCheckoutFlow({
  props,
  getBcvRate: () => effectiveRate.value,
  localize,
  showToast,
  fetchBcvRate,
  rateReady,
  allPaymentSplitsZero,
  applyDefaultCardSplit,
  checkoutModalVisible,
  checkoutError,
  lastFocusBeforeCheckout,
  isProcessingCheckout,
  isSubmitting,
  hasInvalidPaymentAmounts,
  igtfRate,
  isFiscalCheckout,
  paymentSplit,
  totalPaidUsd,
  totalUsd,
  amountOwedUsd,
  confirmAndPrint: (...args) => confirmAndPrint(...args),
});

const { resetScanBuffer, hasBlockingPosModal, handleScannerKeydown, handleGlobalKeydown } =
  usePosKeyboard({
    a4PreviewVisible,
    anyOverlayOpen,
    belowCostModalVisible,
    canHoldOrders,
    cancelRecallOrder,
    cancelReorderHistory,
    cartTableRef,
    checkoutModalVisible,
    checkoutSuccessVisible,
    clientModalVisible,
    closeBelowCostModal,
    closeCheckoutPanel,
    closePriceApproval,
    closeRefundApproval,
    completedOrders,
    dailyFlowModalVisible,
    exitConfirmVisible,
    fetchCompletedOrders,
    findPartByScan,
    focusPaymentChannel,
    focusSearch,
    goodsTotalUsd,
    handleCheckout,
    handleHistoryClick,
    helpModalVisible,
    historyModalVisible,
    holdCurrentOrder,
    igtfAmountUsd,
    igtfRate,
    isFiscalCheckout,
    isFullyPaid,
    isHoldingOrder,
    isMayor,
    isProcessingCheckout,
    isRetailSale,
    isSubmitting,
    lastModalCloseAt,
    modalOpenAtEsc,
    newClientModalVisible,
    onA4PreviewVisible,
    openCashDrawer,
    openCheckoutPanel,
    openClientSearchModal,
    openRecallModal,
    openShiftReportModal,
    overdueModalVisible,
    paymentPanelRef,
    paymentSplit,
    priceApprovalVisible,
    props,
    quotationHistoryModalVisible,
    rateReady,
    recallConfirmVisible,
    recallModalVisible,
    refundApprovalVisible,
    reorderConfirmVisible,
    reprintOrderTicket,
    requestSwitchSaleMode,
    resetClientDiscount,
    selectAndAddToCart,
    selectedCartIndex,
    shiftReportModalVisible,
    showScanError,
    showToast,
    totalUsd,
    wholesaleVisible,
  });

const { handleDeviceClaimed } = usePosLifecycle({
  deviceBound,
  isSimpleMode,
  loadCashControlMode,
  startPrintAgentMonitor,
  stopPrintAgentMonitor,
  handleScannerKeydown,
  handleGlobalKeydown,
  markModalClosed,
  captureEscState,
  scanBarRef,
  fetchSystemSettings,
  fetchCompletedOrders,
  fetchHeldOrders,
  refreshShiftStatus,
  fetchOverdue,
  emit,
  historyModalVisible,
  overdueModalVisible,
  isMayor,
  clearA4Preview,
  clearToastTimer,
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
