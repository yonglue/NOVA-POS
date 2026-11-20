<!-- src/components/PosView.vue -->
<template>
  <div
    class="fixed inset-0 bg-surface z-40 flex flex-col overflow-hidden text-primary font-sans transition-all"
  >
    <!-- 正在出单的进度条遮罩层 -->
    <Teleport to="body">
      <div
        v-if="isProcessingCheckout"
        class="fixed inset-0 z-[999] erp-modal-overlay flex items-center justify-center"
      >
        <div
          class="bg-surface p-8 rounded-xl shadow-2xl flex flex-col items-center gap-4 border border-line animate-in zoom-in-95 duration-200"
        >
          <div
            class="w-12 h-12 border-4 border-success border-t-transparent rounded-full animate-spin"
          ></div>
          <div class="text-primary font-black text-lg">
            {{ "Emitiendo factura..." }}
          </div>
          <div
            class="w-56 h-2.5 bg-surface-muted rounded-full overflow-hidden mt-2"
          >
            <div
              class="h-full bg-success rounded-full animate-progress"
            ></div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 结账成功的全屏绿色对勾遮罩 -->
    <div
      v-if="checkoutSuccessVisible"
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
        {{ tExt.checkoutSuccessTitle }}
      </h2>
    </div>

    <!-- 右上角提示条 -->
    <transition name="fade">
      <div
        v-if="toastMessage"
        :class="
          toastType === 'success'
            ? 'bg-success/90 border-success'
            : 'bg-danger/90 border-danger'
        "
        class="fixed top-2 right-4 z-[100] text-white px-4 py-3 rounded-xl shadow-xl backdrop-blur-md border flex items-center gap-2 text-sm font-bold animate-bounce"
      >
        <span>{{ toastMessage }}</span>
      </div>
    </transition>

    <!-- 顶部状态栏 -->
    <PosHeader
      :clientName="quoteClientName"
      @open-client-modal="openClientSearchModal"
      :t="t"
      :currentUser="currentUser"
      :heldOrders="heldOrders"
      :isConnected="isConnected"
      :currentDateTime="currentDateTime"
      :bcvRate="bcvRate"
      @open-recall="openRecallModal"
      @open-history="openHistoryModal"
      @open-quotations="openQuotationHistoryModal"
      @open-shift="openShiftReportModal"
      @open-help="helpModalVisible = true"
      @confirm-exit="confirmExitPos"
      @checkout="checkoutModalVisible = true"
    />

    <!-- 中间主工作区 -->
    <div class="flex-1 flex overflow-hidden p-2 gap-2">
      <!-- 左侧：商品搜索与购物车 -->
      <div
        class="flex-1 flex flex-col bg-surface/75 backdrop-blur-xl rounded-xl border border-white/60 overflow-hidden shadow-lg"
      >
        <PosCartTable
        @select-item="(index) => (selectedCartIndex = index)"
        ref="cartTableRef"
        :cartItems="cartItems"
        :partsList="partsList"
        :clientType="selectedClientDetails?.client_type || 'Regular'"
        :selectedCartIndex="selectedCartIndex"
        @update-cart="updateCart"
        @duplicate-error="(name) => showToast(`El producto ${name} ya está en el carrito`, 'error')"
      />
      </div>

      <!-- 右侧大图与支付面板切换区 -->
      <div class="w-[25%] flex flex-col shrink-0 relative h-full overflow-hidden">
        <PosItemPreview
          v-if="!checkoutModalVisible"
          :activeItem="selectedCartIndex >= 0 ? cartItems[selectedCartIndex] : null"
          :totalBase="totalBaseUsd"
          :totalTax="totalTaxUsd"
          :totalUsd="totalUsd"
          :hasItems="cartItems.length > 0"
          @checkout="openCheckoutPanel"
        />
        
        <!-- 支付面板代替大图显示 -->
        <div v-else class="h-full w-full bg-surface border border-line rounded-xl overflow-hidden shadow-lg animate-in slide-in-from-right-2">
          <PosPaymentPanel
            ref="paymentPanelRef"
            :cartItems="cartItems"
            :bcvRate="bcvRate"
            :paymentSplit="paymentSplit"
            :primaryCurrency="primaryCurrency"
            :totalBaseUsd="totalBaseUsd"
            :totalTaxUsd="totalTaxUsd"
            :totalUsd="totalUsd"
            :totalPaidUsd="totalPaidUsd"
            :balanceRemaining="balanceRemaining"
            :isSubmitting="isSubmitting"
            :isProcessingCheckout="isProcessingCheckout"
            :isGeneratingQuote="isGeneratingQuote"
            :isOverCreditLimit="isOverCreditLimit"
            :client="selectedClientDetails"
            :t="t"
            :paymentReference="paymentReference"
            @update:primaryCurrency="primaryCurrency = $event"
            @checkout="confirmAndPrint"
            @generate-quote="generatePosQuotation"
            @update:reference="paymentReference = $event"
            @focus-channel="focusPaymentChannel"
            @keydown="handlePaymentPanelKeydown"
            @close="checkoutModalVisible = false"
          />
        </div>
      </div>
    </div> <!-- 关闭主工作区 -->

    <!-- 销售历史弹窗 -->
    <PosHistoryModal
      :visible="historyModalVisible"
      :orders="completedOrders"
      @close="historyModalVisible = false"
      @preview="printA4Pdf"
      @reprint="printA4Pdf"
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

    <!-- 交接班 Modal -->
    <!-- 移除了 Cierre Z 弹窗，请去侧边栏交班对账 -->

    <!-- 小票预览 Modal -->
    <div
      v-if="previewModalVisible"
      @click.self="previewModalVisible = false"
      class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-6 cursor-pointer"
    >
      <div
        class="bg-surface/90 backdrop-blur-2xl rounded-xl shadow-2xl max-w-4xl w-full h-[88vh] max-h-[900px] overflow-hidden border border-line/80 flex flex-col cursor-default"
      >
        <div
          class="px-6 py-4 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <h3
            class="font-extrabold text-base text-primary flex items-center gap-2"
          >
            <span>{{ tExt.ticketTitle }}</span>
          </h3>
          <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="previewModalVisible = false" />
        </div>
        <div
          id="receipt-preview-content"
          class="flex-1 overflow-y-auto p-4 sm:p-6 bg-surface-raised/50"
        >
          <div
            class="w-[300px] mx-auto bg-surface text-primary font-mono text-[11px] leading-tight pb-6 pt-4 px-2 shadow-md border border-line"
          >
            <div class="text-center mb-2">
              <div class="text-[15px] font-black uppercase tracking-tight">
                {{ printData.company_name }}
              </div>
              <div class="text-[10px] mt-0.5">
                RIF: {{ printData.rif || "J-00000000-0" }}
              </div>
              <div class="text-[10px]">
                {{ printData.address || "Valencia, Carabobo" }}
              </div>
              <div class="text-[10px]">Tel: {{ printData.phone || "N/A" }}</div>
            </div>

            <div class="border-t border-black border-dashed my-1"></div>

            <div class="flex flex-col space-y-0.5 text-[10px]">
              <div>{{ $tv("Factura") }}: {{ printData.order_no }}</div>
              <div>{{ $tv("Fecha") }}: {{ printData.date }}</div>
              <div>{{ $tv("Impreso") }}: {{ printData.print_time }}</div>
              <div>{{ $tv("Cliente") }}: {{ printData.client_name }}</div>
              <div v-if="printData.client_rif">
                {{ $tv("RIF") }}: {{ printData.client_rif }}
              </div>
              <div>{{ $tv("Cajero") }}: {{ printData.cashier }}</div>
            </div>

            <div class="border-t border-black border-dashed my-1"></div>

            <div class="space-y-1">
              <div
                v-for="(item, idx) in printData.items"
                :key="idx"
                class="flex flex-col"
              >
                <div class="uppercase truncate">
                  {{ item.name }} ({{ item.quantity }} {{ item.unit_label || "" }})
                </div>
                <div class="flex justify-between">
                  <span class="pl-2"
                    >x{{ item.quantity }} {{ item.unit_label || "" }} @ {{ item.price.toFixed(2) }}
                    <span v-if="item.oem">[{{ item.oem }}]</span></span
                  >
                  <span class="font-bold"
                    >{{ formatMoney(item.price * item.quantity) }}</span
                  >
                </div>
              </div>
            </div>

            <div class="border-t border-black border-dashed my-1"></div>

            <div class="flex flex-col space-y-0.5 text-[10px]">
              <div class="flex justify-between">
                <span>{{ $tv('Subtotal') }}:</span>
                <span>${{ printData.base_usd.toFixed(2) }}</span>
              </div>
              <div class="flex justify-between">
                <span>{{ $tv('IVA') }}:</span>
                <span>${{ printData.tax_usd.toFixed(2) }}</span>
              </div>
              <div class="flex justify-between font-bold">
                <span>{{ $tv("Total $:") }}</span>
                <span>${{ printData.total_usd.toFixed(2) }}</span>
              </div>
              <div class="flex justify-between">
                <span>{{ $tv("Total Bs:") }}</span>
                <span>Bs.{{ printData.total_bs.toFixed(2) }}</span>
              </div>
              <div class="flex justify-between">
                <span>Tasa:</span>
                <span>{{ printData.exchange_rate.toFixed(2) }} Bs/$</span>
              </div>
            </div>

            <div class="border-t border-black border-dashed my-1"></div>

            <div class="flex flex-col space-y-0.5 text-[10px]">
              <div>{{ $tv('Pagos:') }}</div>
              <div
                v-if="printData.payment.cardPos > 0"
                class="flex justify-between"
              >
                <span> - {{ $tv("Punto de Venta") }}</span>
                <span>Bs.{{ printData.payment.cardPos.toFixed(2) }}</span>
              </div>
              <div
                v-if="printData.payment.pagoMovil > 0"
                class="flex justify-between"
              >
                <span> - Pago Movil</span>
                <span>Bs.{{ printData.payment.pagoMovil.toFixed(2) }}</span>
              </div>
              <div
                v-if="printData.payment.cashBs > 0"
                class="flex justify-between"
              >
                <span> {{ $tv('- Efectivo Bs') }}</span>
                <span>Bs.{{ printData.payment.cashBs.toFixed(2) }}</span>
              </div>
              <div
                v-if="printData.payment.cashUsd > 0"
                class="flex justify-between"
              >
                <span> {{ $tv('- Efectivo USD') }}</span>
                <span>${{ printData.payment.cashUsd.toFixed(2) }}</span>
              </div>
              <div
                v-if="printData.payment.zelle > 0"
                class="flex justify-between"
              >
                <span> - Zelle</span>
                <span>${{ printData.payment.zelle.toFixed(2) }}</span>
              </div>
              <div
                v-if="printData.payment.usdt > 0"
                class="flex justify-between"
              >
                <span> - USDT</span>
                <span>${{ printData.payment.usdt.toFixed(2) }}</span>
              </div>
              <div
                v-if="printData.change > 0"
                class="flex justify-between font-bold mt-1"
              >
                <span>{{ $tv('Vuelto:') }}</span>
                <span>${{ printData.change.toFixed(2) }}</span>
              </div>
            </div>

            <div class="border-t border-black border-dashed my-1"></div>

            <div class="text-center text-[10px] space-y-0.5 mt-2">
              <div>{{ $tv('¡Gracias por su compra!') }}</div>
              <div>{{ "Cambios dentro de 7 dias con recibo" }}</div>
              <div>Tel: {{ printData.phone || "N/A" }}</div>
              <div class="font-bold">TOS ERP</div>
            </div>

            <div class="mt-4 flex flex-col items-center">
              <div
                class="h-8 w-4/5 bg-[repeating-linear-gradient(90deg,#000,#000_2px,transparent_2px,transparent_4px)]"
              ></div>
              <div class="text-[9px] mt-1">{{ printData.order_no }}</div>
            </div>
          </div>
        </div>

        <div
          class="px-6 py-4 border-t border-line bg-surface-raised/50 flex gap-4 shrink-0"
        >
          <AppButton
            variant="secondary"
            size="lg"
            block
            :disabled="isSubmitting"
            @click="previewModalVisible = false"
          >
            {{ t.pos.backToEdit }}
          </AppButton>
          <AppButton
            variant="success"
            size="lg"
            block
            :icon="Printer"
            :disabled="isSubmitting"
            @click="confirmAndPrint"
          >
            {{ isSubmitting ? tExt.ticketPrinting : t.pos.confirmAndPrint }}
          </AppButton>
        </div>
      </div>
    </div>

    <PosHelpModal
      :visible="helpModalVisible"
      @close="helpModalVisible = false"
    />

    <!-- 客户快速搜索 Modal -->
    <div
      v-if="clientModalVisible"
      @click.self="clientModalVisible = false"
      class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-[60] p-6 cursor-pointer"
    >
      <div
        class="bg-surface/90 backdrop-blur-2xl rounded-xl shadow-2xl max-w-5xl w-full max-h-[82vh] min-h-[360px] overflow-hidden border border-line/80 flex flex-col cursor-default"
      >
        <!-- 弹窗头部 -->
        <div
          class="px-6 py-4 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <div class="flex items-center gap-3">
            <h3
              class="font-extrabold text-base text-primary flex items-center gap-2"
            >
              <span>{{ tExt.clientModalTitle }}</span>
            </h3>
            <span
              class="text-[11px] bg-surface-muted text-muted px-2.5 py-0.5 rounded-full font-mono"
            >
              {{ $tv('↑↓ Navegar | Enter Seleccionar | Esc Cerrar') }}
            </span>
          </div>
          <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="clientModalVisible = false" />
        </div>

        <!-- 弹窗内容 -->
        <div
          class="flex-1 flex flex-col overflow-hidden min-h-0 bg-surface-raised/20 p-5"
        >
          <div class="space-y-4 shrink-0">
            <!-- 搜索框 -->
            <div class="relative">
              <div
                class="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none"
              >
                <Search class="h-5 w-5 text-muted" />
              </div>
              <input
                ref="clientModalInputRef"
                v-model="clientFilterQuery"
                @keydown="handleClientModalKeydown"
                type="text"
                :placeholder="tExt.clientModalSearch"
                class="w-full h-12 bg-surface border border-line rounded-xl pl-11 pr-4 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/20 shadow-sm font-bold text-primary transition-all"
              />
            </div>

            <!-- 散客一键直通快捷栏 -->
            <div class="flex items-center justify-between px-1">
              <AppButton
                variant="ghost"
                size="sm"
                class="text-success bg-success/10 ring-1 ring-success/25 hover:bg-success/15"
                @click="selectClient(null)"
              >
                {{ $tv('Cliente General / Contado') }}
              </AppButton>

              <div v-if="quoteClientId" class="flex items-center gap-2 text-sm">
                <span class="text-muted font-medium">
                  {{ $tv('Seleccionado:') }}
                  <strong class="text-primary">{{ $tv(quoteClientName) }}</strong>
                </span>
                <AppButton
                  variant="ghost"
                  size="xs"
                  class="text-danger hover:bg-danger/10"
                  :icon="XCircle"
                  @click="clearClient()"
                >
                  {{ "Limpiar" }}
                </AppButton>
              </div>
            </div>
          </div>

          <!-- 客户列表 -->
          <div class="flex-1 min-h-0 overflow-y-auto mt-4 space-y-3 pb-4">
            <div
              v-for="(c, idx) in filteredModalClients"
              :key="c.id"
              :data-testid="'pos-client-item-' + c.id"
              @click="selectClient(c)"
              @mouseenter="modalSelectedIndex = idx"
              :class="[
                modalSelectedIndex === idx
                  ? 'border-accent ring-2 ring-accent/20 bg-accent/5'
                  : 'border-line/80 bg-surface',
                isClientOverLimit(c) ? 'border-transparent bg-danger/10' : '',
                'p-4 rounded-xl border cursor-pointer hover:border-accent hover:shadow-md transition-all flex items-center justify-between gap-6',
              ]"
            >
              <div class="flex items-center gap-4 w-[35%] shrink-0">
                <div
                  class="w-12 h-12 rounded-full bg-surface-muted flex items-center justify-center shrink-0"
                >
                  <Building2 :size="20" class="text-muted" />
                </div>
                <div class="flex flex-col truncate">
                  <span class="font-bold text-base text-primary truncate">{{
                    c.store_name || c.name
                  }}</span>
                  <span
                    class="text-xs text-muted font-medium flex flex-wrap gap-2 mt-1"
                  >
                    <span v-if="c.store_name" class="truncate">{{
                      c.name
                    }}</span>
                    <span v-if="c.phone" class="truncate">{{ c.phone }}</span>
                    <span v-if="c.rif" class="truncate font-mono"
                      >ID: {{ c.rif }}</span
                    >
                  </span>
                </div>
              </div>

              <div
                class="flex-1 flex flex-col min-w-0 border-l border-line/50 pl-6"
              >
                <div class="flex flex-wrap gap-1.5 mb-1">
                  <span
                    class="px-2 py-0.5 bg-surface-muted text-secondary text-[10px] font-bold rounded"
                  >
                    {{ c.client_type || "Regular" }}
                  </span>
                  <span
                    v-if="c.is_special_taxpayer"
                    class="px-2 py-0.5 bg-warning/10 text-warning  text-[10px] font-bold rounded border"
                  >
                    {{ "Contribuyente Especial" }}
                  </span>
                  <span
                    v-if="isClientOverLimit(c)"
                    class="px-2 py-0.5 bg-danger/15 text-danger  text-[10px] font-black rounded border animate-pulse"
                  >
                    {{ $tv('Crédito Excedido') }}
                  </span>
                </div>
                <span class="text-xs text-muted truncate">{{
                  c.address || $tv('No hay dirección')
                }}</span>
              </div>

              <div
                class="w-[30%] shrink-0 flex items-center justify-end gap-4 border-l border-line/50 pl-6"
              >
                <div class="flex flex-col items-end gap-0.5">
                  <span
                    class="text-[10px] text-muted font-bold uppercase tracking-wider"
                    >{{ $tv('Deuda Actual') }}</span
                  >
                  <span
                    :class="Number(c.debt) > 0 ? 'text-danger ' : 'text-muted'"
                    class="font-black font-mono text-base"
                  >
                    {{ formatMoney(c.debt) }}
                  </span>
                  <span class="text-[9px] text-muted font-medium"
                    >{{ $tv('Límite') }}: {{ formatMoney(c.credit_limit || 500)
                    }}</span
                  >
                </div>
                <AppButton
                  variant="primary"
                  size="sm"
                  class="shrink-0"
                  @click.stop="selectClient(c)"
                >
                  {{
                    modalSelectedIndex === idx
                      ? "⏎ Elegir"
                      : tExt.clientSelectBtn
                  }}
                </AppButton>
              </div>
            </div>

            <div
              v-if="filteredModalClients.length === 0"
              class="min-h-[220px] flex flex-col items-center justify-center text-muted text-sm font-bold gap-3 py-8"
            >
              <div class="w-14 h-14 rounded-2xl bg-surface-muted flex items-center justify-center">
                <User :size="26" class="text-muted/60" />
              </div>
              <span v-if="clientFilterQuery.trim()">{{ tExt.clientNotFound }}</span>
              <div v-else class="text-center">
                <p class="text-primary">{{ $tv('No hay clientes registrados') }}</p>
                <p class="text-xs text-muted font-medium mt-1">{{ $tv('Use Cliente General o cree un cliente nuevo.') }}</p>
              </div>
              <AppButton
                v-if="clientFilterQuery.trim()"
                variant="primary"
                size="md"
                :icon="Plus"
                @click="prepareCreateClient(clientFilterQuery)"
              >
                {{ tExt.createThisClient }} (Enter)
              </AppButton>
            </div>
          </div>
        </div>

        <div
          class="px-6 py-4 border-t border-line bg-surface-raised/50 flex items-center justify-between shrink-0"
        >
          <span class="text-xs text-secondary font-mono font-bold">
            {{ $tv("Encontrados:") }}
            <strong class="text-primary">{{
              filteredModalClients.length
            }}</strong>
          </span>
          <AppButton variant="secondary" size="md" @click="clientModalVisible = false">
            {{ t.common.cancel }} (Esc)
          </AppButton>
        </div>
      </div>
    </div>

    <!-- 新建客户 Modal -->
    <div
      v-if="newClientModalVisible"
      @click.self="closeNewClientModal"
      class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-[60] p-6"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-lg w-full max-h-[90vh] overflow-hidden border border-line flex flex-col animate-in zoom-in-95 duration-150"
      >
        <div
          class="px-6 py-4 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <h3 class="font-extrabold text-base text-primary">
            {{ tExt.createClientTitle }}
          </h3>
          <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="closeNewClientModal" />
        </div>
        <div class="p-5 space-y-4 overflow-y-auto min-h-0">
          <div>
            <label class="block text-xs font-semibold text-muted mb-1"
              >{{ t.clients.colName }} *</label
            ><input
              v-model="newClientForm.name"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-bold text-primary"
              :placeholder="$tv('Ej: Empresa Ejemplo C.A.')"
            />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{
              $tv("Código Cliente")
            }}</label>
            <input
              v-model="newClientForm.client_code"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-mono text-primary"
              :placeholder="$tv('Ej: CLI-001')"
            />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{
              $tv("Tienda")
            }}</label>
            <input
              v-model="newClientForm.store_name"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent text-primary"
              :placeholder="$tv('Ej: Sucursal Centro')"
            />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{
              t.clients.colPhone
            }}</label>
            <div class="flex">
              <span
                class="inline-flex items-center px-3 rounded-l-xl border border-r-0 border-line bg-surface-muted text-muted text-sm font-mono font-bold"
                >+58</span
              >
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
            <label class="block text-xs font-semibold text-muted mb-1">{{
              t.clients.colRif
            }}</label>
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
            <label class="block text-xs font-semibold text-muted mb-1">{{
              t.clients.colAddress
            }}</label>
            <input
              v-model="newClientForm.address"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent text-primary"
              :placeholder="$tv('Ej: Av. Principal, Valencia')"
            />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{
              $tv("Límite de Crédito ($)")
            }}</label>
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
            <label class="block text-xs font-semibold text-muted mb-1">{{
              $tv("Plazo (Días)")
            }}</label>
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
            <label class="block text-xs font-semibold text-muted mb-1">{{
              t.clients.colType
            }}</label>
            <select
              v-model="newClientForm.client_type"
              class="w-full bg-surface-raised border border-line rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-accent font-semibold text-primary cursor-pointer"
            >
              <option value="Regular">{{ tExt.clientTypeRegular }}</option>
              <option value="Mayorista">{{ tExt.clientTypeMayorista }}</option>
              <option value="Especial">{{ tExt.clientTypeEspecial }}</option>
            </select>
          </div>
          <label
            for="specialTax"
            class="flex items-center gap-2.5 py-1 cursor-pointer select-none"
          >
            <input
              id="specialTax"
              type="checkbox"
              v-model="newClientForm.is_special_taxpayer"
              class="w-4 h-4 rounded border-line accent-[var(--color-accent)] cursor-pointer"
            />
            <span class="text-xs font-semibold text-secondary">{{
              tExt.isSpecialTaxpayer
            }}</span>
          </label>
        </div>
        <div
          class="p-5 border-t border-line flex justify-end gap-3 bg-surface-raised/50 shrink-0"
        >
          <AppButton variant="secondary" size="md" @click="closeNewClientModal">
            {{ t.common.cancel }}
          </AppButton>
          <AppButton
            variant="primary"
            size="md"
            :loading="isSavingClient"
            @click="saveNewClient"
          >
            {{ t.common.save }}
          </AppButton>
        </div>
      </div>
    </div>

    <ConfirmDialog
      :visible="exitConfirmVisible"
      icon="⚠"
      :title="tExt.exitTitle"
      :message="tExt.exitMsg"
      @cancel="exitConfirmVisible = false"
      @confirm="executeExitPos"
    />

    <!-- 打印区域 -->
    <div v-if="printData" class="print-only hidden" id="print-section">
      <div class="receipt-paper font-mono text-xs w-[80mm] text-primary mx-auto p-4 bg-surface">
        <div class="text-center mb-2">
          <h2 class="text-base font-black">
            {{ systemConfig.company_name || "TOSTIYK (TK)" }}
          </h2>
          <p class="text-[10px]">
            RIF: {{ systemConfig.rif || "J-00000000-0" }}
          </p>
          <p class="text-[10px]">
            {{ systemConfig.address || "Valencia, Carabobo" }}
          </p>
          <p class="text-[10px]">Tel: {{ systemConfig.phone || "N/A" }}</p>
        </div>
        <div class="border-t border-dashed border-black my-1"></div>
        <div class="text-[10px] leading-tight">
          <p>{{ tExt.printOrderNo }} {{ printData.order_no }}</p>
          <p>{{ tExt.printDate }} {{ printData.date }}</p>
          <p>{{ tExt.printClient }} {{ printData.client_name }}</p>
          <p>{{ tExt.printOperator }} {{ printData.operator }}</p>
        </div>
        <div class="border-t border-dashed border-black my-1"></div>
        <div class="text-[10px]">
          <div v-for="(item, idx) in printData.items" :key="idx" class="mb-1">
            <div class="font-bold">
              {{ item.name }} ({{ item.quantity }} {{ item.unit_label || "" }})
            </div>
            <div class="flex justify-between">
              <span
                >{{ item.oem }} x {{ item.quantity }} {{ item.unit_label || "" }} @ {{
                  formatMoney(item.price, { withSymbol: false })
                }}</span
              >
              <span class="font-bold"
                >{{ formatMoney(item.price * item.quantity) }}</span
              >
            </div>
          </div>
        </div>
        <div class="border-t border-dashed border-black my-1"></div>
        <div class="text-[10px] flex flex-col gap-0.5">
          <div class="flex justify-between">
            <span>{{ $tv('Base Imponible') }}:</span>
            <span>${{ printData.base_usd.toFixed(2) }}</span>
          </div>
          <div class="flex justify-between">
            <span>{{ $tv('IVA') }}:</span> <span>${{ printData.tax_usd.toFixed(2) }}</span>
          </div>
          <div class="flex justify-between font-black text-sm mt-1">
            <span>{{ $tv('TOTAL USD:') }}</span>
            <span>${{ printData.total_usd.toFixed(2) }}</span>
          </div>
          <div class="flex justify-between font-black text-sm">
            <span>{{ $tv('TOTAL VES:') }}</span>
            <span>Bs. {{ printData.total_bs.toFixed(2) }}</span>
          </div>
        </div>
        <div class="border-t border-dashed border-black my-1"></div>
        <div class="text-[10px]">
          <p class="font-bold">{{ tExt.printPaymentTitle }}</p>
          <div
            v-if="printData.payment.cardPos > 0"
            class="flex justify-between"
          >
            <span>- {{ $tv("Punto de Venta") }}:</span>
            <span>Bs. {{ printData.payment.cardPos.toFixed(2) }}</span>
          </div>
          <div
            v-if="printData.payment.pagoMovil > 0"
            class="flex justify-between"
          >
            <span>{{ $tv("- Pago Móvil:") }}</span>
            <span>Bs. {{ printData.payment.pagoMovil.toFixed(2) }}</span>
          </div>
          <div v-if="printData.payment.cashBs > 0" class="flex justify-between">
            <span>{{ $tv('- Efectivo Bs:') }}</span>
            <span>Bs. {{ printData.payment.cashBs.toFixed(2) }}</span>
          </div>
          <div
            v-if="printData.payment.cashUsd > 0"
            class="flex justify-between"
          >
            <span>{{ $tv('- Efectivo USD:') }}</span>
            <span>${{ printData.payment.cashUsd.toFixed(2) }}</span>
          </div>
          <p v-if="printData.reference" class="mt-1">
            Ref: {{ printData.reference }}
          </p>
        </div>
        <div class="border-t border-dashed border-black my-2"></div>
        <div class="text-center text-[10px]">
          <p>{{ tExt.printThanks }}</p>
          <p class="font-bold">TOS ERP</p>
        </div>
      </div>
    </div>

    <!-- 小票预览弹窗 (iframe) -->
    <!-- 小票预览 Modal (统一使用 BaseModal) -->
    <BaseModal
      :visible="receiptPreviewVisible"
      :title="$tv('Vista previa de recibo (80mm)')"
      size="md"
      @update:visible="receiptPreviewVisible = $event"
      @close="receiptPreviewVisible = false"
    >
      <div class="bg-surface-muted/50 flex justify-center h-[60vh] overflow-y-auto">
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
  <!-- 退货警告弹窗 (使用统一组件) -->
  <ConfirmDialog
    :visible="returnConfirmVisible"
    :title="$tv('Confirmar descarga de inventario')"
    :message="$tv('¿Está seguro de procesar la descarga de inventario?\nEl stock se revertirá y el reembolso se registrará como gasto.')"
    :cancel-text="$tv('Cancelar')"
    :confirm-text="$tv('Confirmar')"
    is-danger
    @cancel="returnConfirmVisible = false"
    @confirm="processReturnOrder"
  />

  <!-- 高额退款授权弹窗：仅管理员密码可通过 -->
  <ApprovalPasswordModal
    :visible="refundApprovalVisible"
    :title="$tv('Devolución de alto valor')"
    :message="refundApprovalError || $tv('Esta devolución supera el límite configurado. Ingrese la contraseña de administrador para continuar.')"
    :confirm-text="$tv('Autorizar devolución')"
    :cancel-text="$tv('Cancelar')"
    :loading="refundLoading"
    :error="refundApprovalError"
    @cancel="closeRefundApproval"
    @confirm="processReturnOrder"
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

  <!-- 结账成功提示动画 -->
</template>

<script setup>
import { matchSmartSearch } from "../utils/searchUtils";
import { pickPrice } from "../utils/pricing";
import { formatMoney } from "../utils/money";
import AppButton from "./ui/AppButton.vue";
import PosHeader from "./pos/PosHeader.vue";
import PosTopBar from "./pos/PosTopBar.vue";
import PosItemPreview from "./pos/PosItemPreview.vue";
import PosPaymentPanel from "./pos/PosPaymentPanel.vue";
import PosRecallModal from "./pos/PosRecallModal.vue";
import PosShiftReportModal from "./pos/PosShiftReportModal.vue";
import { generateReceiptHtml } from "../utils/pos/receipt";
import {
  goodsTotalUsd as calcGoodsTotal,
  baseTotalUsd as calcBaseTotal,
  taxTotalUsd as calcTaxTotal,
  paidTotalUsd as calcPaidTotal,
  balanceUsd as calcBalance,
} from "../utils/pos/calc";
import { fmtPrimary, fmtBsChannel, fmtUsdChannel } from "../utils/pos/format";
import {
  Package,
  Lock,
  CreditCard,
  Search,
  Banknote,
  Minus,
  Receipt,
  XCircle,
  Trash2,
  Printer,
  Plus,
  ShoppingCart,
  Zap,
  CheckCircle2,
  RefreshCw,
  DollarSign,
  Wallet,
  User,
  ChevronDown,
  Building2,
  AlertTriangle,
  X,
} from "lucide-vue-next";

const paymentPanelRef = ref(null);

import { ref, computed, onMounted, onUnmounted, watch, nextTick } from "vue";
import { apiFetch, formatApiError, readApiError } from "../utils/api";
import { useI18n, localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { localeDateTime } from "../utils/date";
import PosCartTable from "./pos/PosCartTable.vue";
import { usePosPrint } from "../composables/usePosPrint";
import ConfirmDialog from "./ConfirmDialog.vue";
import ApprovalPasswordModal from "./ApprovalPasswordModal.vue";
import BaseModal from "./ui/BaseModal.vue";
import PosHelpModal from "./pos/PosHelpModal.vue";
import PosHistoryModal from "./pos/PosHistoryModal.vue";
import QuotationHistoryModal from "./pos/QuotationHistoryModal.vue";

const { t } = useI18n();
const { hasPermission } = usePermissions();
const canApproveBelowCost = computed(() => hasPermission("pos:discount"));

const tExt = computed(() => {
  return localize({
    clientSelected: "Cliente Seleccionado",
    noClientSelected: "Sin cliente",
    cartOem: "OEM",
    cartName: "Producto",
    cartPrice: "Precio ($ / Bs.)",
    cartQty: "Cantidad",
    cartSubtotal: "Subtotal ($ / Bs.)",
    cartAction: localize("Acción"),
    cartEmpty: "Agregue productos escaneando o presionando [/]",
    recallTitle: "Sala de Recuperación de Pedidos",
    recallBtn: "Recuperar",
    recallVoid: "Anular",
    recallTime: "Hora:",
    recallEmpty: "No hay pedidos en espera",
    recallFound: "pedidos",
    shiftTitle: "Cierre de Caja y Resumen",
    shiftSystemTitle: "1. Esperado por Sistema",
    shiftTodayOnly: "Solo hoy",
    shiftTotalRevenue: "Total Ventas",
    shiftActualTitle: "2. Conteo Real del Cajero",
    shiftActualDesc: "Ingrese el monto real contado",
    shiftDiff: "Diferencia",
    shiftTotalDiff: "Diferencia Total",
    shiftNotes: "Notas de Diferencia",
    shiftNotesPlace: "Ej: Error de cambio...",
    shiftConfirm: "Confirmar Cierre",
    ticketTitle: "Vista Previa de Recibo",
    ticketClient: "Cliente",
    ticketOperator: "Cajero",
    ticketPayment: "Desglose de Pago",
    ticketTotal: "Total",
    ticketPrinting: "Emitiendo...",
    clientModalTitle: "Selección Rápida de Cliente",
    clientModalSearch: "Buscar por nombre o teléfono...",
    clientNoPhone: "Sin teléfono",
    clientSelectBtn: "Seleccionar",
    clientNotFound: "Cliente no encontrado",
    createThisClient: "Crear nuevo cliente",
    typeToSearch: "Escriba el nombre para buscar...",
    createClientTitle: "Creación Rápida de Cliente",
    newClientBtn: "Nuevo Cliente",
    clientTypeRegular: "Regular (Minorista)",
    clientTypeMayorista: "Mayorista (Distribuidor)",
    clientTypeEspecial: "Especial",
    isSpecialTaxpayer: "Contribuyente Especial (Retención IVA)",
    exitTitle: "¿Salir de Caja?",
    exitMsg: "¿Seguro? El carrito actual se perderá.",
    toastStockError: "Stock insuficiente",
    toastHoldSuccess: "¡Pedido pausado exitosamente!",
    toastHoldEmpty: "Carrito vacío",
    toastRecallSuccess: "Pedido recuperado",
    toastRecallError: "Error al analizar",
    toastShiftSuccess: "¡Cierre de caja exitoso!",
    toastShiftError: "Error al cerrar caja",
    toastCheckoutSuccess: "¡Venta exitosa! Nro:",
    toastCheckoutError: "Error al cobrar",
    toastReturnSuccess: "Descarga de inventario exitosa",
    toastReturnError: "Error al descargar de inventario",
    toastReprint: "Reimprimir ticket",
    checkoutSuccessTitle: "¡Pago Exitoso!",
    toastClientCreated: "¡Cliente creado y seleccionado!",
    errorRequired: "Ingrese el nombre del cliente",
    printOrderNo: "Nro:",
    printDate: "Fecha:",
    printClient: "Cliente:",
    printOperator: "Cajero:",
    printItemsTitle: "Producto",
    printQtyTitle: "Cant.",
    cartUnit: "Unidad",
    printSubtotalTitle: "Subtotal",
    printPaymentTitle: "Pagos:",
    printThanks: "¡Gracias por su compra!",
    rifFormatError: "Formato de RIF inválido",
    phoneFormatError: "Formato de teléfono inválido",
  });
});

const props = defineProps({
  partsList: Array,
  clientsList: Array,
  cartItems: Array,
  quoteClientId: { type: [Number, String], default: null },
  quoteClientName: { type: String, default: "" },
  bcvRate: Number,
  currentDateTime: String,
  currentUser: Object,
});

const emit = defineEmits([
  "add-to-cart",
  "generate-quote",
  "exit-pos",
  "clear-cart",
  "refresh-clients",
]);

const deskSearchQuery = ref("");
const quoteClientName = ref("");
const quoteClientId = ref(null);
const quoteClientRif = ref("");
const paymentReference = ref("");
const searchInputRef = ref(null);
const posTopBarRef = ref(null);
const selectedIndex = ref(0);
const selectedCartIndex = ref(0);
const updateCart = (newCart) => {
  emit("clear-cart");
  newCart.forEach(item => emit("add-to-cart", item));
  // 这里通过触发 add-to-cart 让父组件更新，同时本地组件树响应
  // 由于这是受控组件，最好让 App.vue 接管，这里只需触发 emit 即可。
};
const activeItemRef = ref(null);
const exitConfirmVisible = ref(false);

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
    const parsed = parseInt(raw);
    if (!isNaN(parsed) && parsed > 0) targetQty = parsed;
  }
  item.quantity = Math.max(1, targetQty);
  itemInputQuantities.value[index] = String(item.quantity);
};

const primaryCurrency = ref("USD");
const toggleMainCurrency = () => {
  primaryCurrency.value = primaryCurrency.value === "USD" ? "BS" : "USD";
};

const cardPosInputRef = ref(null);
const pagoMovilInputRef = ref(null);
const cashBsInputRef = ref(null);
const cashUsdInputRef = ref(null);
const referenceInputRef = ref(null);

const paymentSplit = ref({
  cardPos: 0,
  pagoMovil: 0,
  cashBs: 0,
  cashUsd: 0,
});

const goodsTotalUsd = computed(() => calcGoodsTotal(props.cartItems));
const totalBaseUsd = computed(() => calcBaseTotal(props.cartItems));
const totalTaxUsd = computed(() =>
  calcTaxTotal(goodsTotalUsd.value, totalBaseUsd.value),
);
const igtfAmountUsd = computed(() => 0);
const totalUsd = computed(() => {
  const totalCents =
    Math.round(goodsTotalUsd.value * 100) +
    Math.round(igtfAmountUsd.value * 100);
  return totalCents / 100;
});
const totalPaidUsd = computed(() =>
  calcPaidTotal(paymentSplit.value, props.bcvRate),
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

const isOverCreditLimit = computed(() => {
  if (!quoteClientId.value || amountOwedUsd.value <= 0) return false;
  const list =
    localClientsList.value.length > 0
      ? localClientsList.value
      : props.clientsList;
  const client = list?.find(
    (c) => String(c.id) === String(quoteClientId.value),
  );
  if (!client) return false;
  const currentDebt = Number(client.debt) || 0;
  const limit = Number(client.credit_limit) || 500;
  const projectedDebt = currentDebt + amountOwedUsd.value;
  return projectedDebt > limit;
});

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
    const rate = props.bcvRate || 1;
    let otherPaidInUsd = 0;
    for (const k in paymentSplit.value) {
      if (k !== channelKey) {
        const val = Number(paymentSplit.value[k]) || 0;
        if (k === "cashUsd") {
          otherPaidInUsd += val;
        } else {
          otherPaidInUsd += val / rate;
        }
      }
    }

    if (channelKey === "cashUsd") {
      const goodsNeeded = Math.max(0, goodsTotalUsd.value - otherPaidInUsd);
      paymentSplit.value.cashUsd = Number(goodsNeeded.toFixed(2));
    } else {
      const neededUsd = Math.max(0, goodsTotalUsd.value - otherPaidInUsd);
      paymentSplit.value[channelKey] = Number((neededUsd * rate).toFixed(2));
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
  // F4~F7 在支付面板未打开时先打开面板，再聚焦对应渠道
  if (!checkoutModalVisible.value) {
    checkoutModalVisible.value = true;
    nextTick(() => focusPaymentChannel(channel));
    return;
  }
  if (!paymentPanelRef.value) return;
  const refMap = {
    cardPos: 'cardPosInputRef',
    pagoMovil: 'pagoMovilInputRef',
    cashBs: 'cashBsInputRef',
    cashUsd: 'cashUsdInputRef',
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

watch(
  goodsTotalUsd,
  (newVal) => {
    const rate = props.bcvRate || 1;
    if (newVal > 0) {
      paymentSplit.value = {
        cardPos: Number((newVal * rate).toFixed(2)),
        pagoMovil: 0,
        cashBs: 0,
        cashUsd: 0,
      };
    } else {
      paymentSplit.value = { cardPos: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 };
    }
  },
  { immediate: true },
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

const systemConfig = ref({
  company_name: "TOSTIYK (TK) - VENEZUELA",
  rif: "J-00000000-0",
  address: "Valencia, Carabobo",
});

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
  try {
    const res = await apiFetch("/api/held-orders");
    if (res.ok) heldOrders.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};

const completedOrders = ref([]);
const historyModalVisible = ref(false);
const quotationHistoryModalVisible = ref(false);
const shiftReportModalVisible = ref(false);
const shiftStats = ref({
  cardPos: { amount: 0, count: 0 },
  pagoMovil: { amount: 0, count: 0 },
  cashBs: { amount: 0, count: 0 },
  cashUsd: { amount: 0, count: 0 },
  baseUsd: 0,
  taxUsd: 0,
  igtfUsd: 0,
  totalUsd: 0,
  totalCount: 0,
});

const actualCounts = ref({
  cardPos: 0,
  pagoMovil: 0,
  cashBs: 0,
  cashUsd: 0,
});
const handoverNotes = ref("");

const cardPosDiff = computed(() =>
  Number(
    (
      (actualCounts.value.cardPos || 0) -
      shiftStats.value.cardPos.amount * (props.bcvRate || 1)
    ).toFixed(2),
  ),
);
const pagoMovilDiff = computed(() =>
  Number(
    (
      (actualCounts.value.pagoMovil || 0) -
      shiftStats.value.pagoMovil.amount * (props.bcvRate || 1)
    ).toFixed(2),
  ),
);
const cashBsDiff = computed(() =>
  Number(
    (
      (actualCounts.value.cashBs || 0) -
      shiftStats.value.cashBs.amount * (props.bcvRate || 1)
    ).toFixed(2),
  ),
);
const cashUsdDiff = computed(() =>
  Number(
    (
      (actualCounts.value.cashUsd || 0) - shiftStats.value.cashUsd.amount
    ).toFixed(2),
  ),
);

const totalUsdDiff = computed(() => {
  const rate = props.bcvRate || 1;
  const diffInUsd =
    cardPosDiff.value / rate +
    pagoMovilDiff.value / rate +
    cashBsDiff.value / rate +
    cashUsdDiff.value;
  return Number(diffInUsd.toFixed(2));
});

const submitShiftHandover = async (actualCounts, handoverNotes) => {
  try {
    const rate = Number(props.bcvRate) || 0;
    if (rate <= 0) {
      showToast(tExt.value.toastShiftError, "error");
      return;
    }
    const money = (n) => Number((Number(n) || 0).toFixed(2));
    const payload = {
      bcv_rate: rate,
      // 🌟 补齐理论金额（直接从 shiftStats 拿，此时已经是后端填好的了）
      system_base_amount_usd: money(shiftStats.value.baseUsd),
      system_tax_amount_usd: money(shiftStats.value.taxUsd),
      system_igtf_amount_usd: money(shiftStats.value.igtfUsd),
      system_card_pos_bs: money(shiftStats.value.cardPos.amount * rate),
      system_pago_movil_bs: money(shiftStats.value.pagoMovil.amount * rate),
      system_cash_bs: money(shiftStats.value.cashBs.amount * rate),
      system_cash_usd: money(shiftStats.value.cashUsd.amount),
      system_zelle_usd: 0,
      system_transfer_bs: 0,
      system_usdt_usd: 0,
      
      // 实盘金额
      actual_card_pos_bs: money(actualCounts.cardPos),
      actual_pago_movil_bs: money(actualCounts.pagoMovil),
      actual_cash_bs: money(actualCounts.cashBs),
      actual_cash_usd: money(actualCounts.cashUsd),
      actual_zelle_usd: 0,
      actual_transfer_bs: 0,
      actual_usdt_usd: 0,
      
      notes: handoverNotes || "",
    };
    const res = await apiFetch("/api/pos/shift-handover", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(tExt.value.toastShiftError);
    showToast("" + tExt.value.toastShiftSuccess, "success");
    shiftReportModalVisible.value = false;
  } catch (err) {
    showToast("" + err.message, "error");
  }
};

const previewModalVisible = ref(false);
const pendingRequestId = ref(null);
const makeRequestId = () => {
  try {
    return crypto.randomUUID();
  } catch (e) {
    return `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }
};
watch(previewModalVisible, (visible) => {
  if (!visible) pendingRequestId.value = null;
});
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
  toastTimer = setTimeout(() => {
    toastMessage.value = "";
  }, 1500);
};

const {
  isConnected,
  receiptPreviewVisible,
  previewIframe,
  autoPrintReceipt,
  printFromPreview,
} = usePosPrint(showToast, systemConfig);


const clientModalVisible = ref(false);
const clientFilterQuery = ref("");
const clientModalInputRef = ref(null);
const localClientsList = ref([]);

const openClientSearchModal = async () => {
  // 只在"已选真实客户"时预填搜索词（默认散客 "Cliente General" 不预填，否则过滤掉所有客户）
  const isDefaultWalkIn =
    !quoteClientId.value ||
    !quoteClientName.value ||
    quoteClientName.value === "Cliente General";
  clientFilterQuery.value = isDefaultWalkIn ? "" : quoteClientName.value;

  // 立即用 props 兜底打开弹窗，避免网络阻塞 UI
  localClientsList.value = props.clientsList || [];
  clientModalVisible.value = true;
  await nextTick();
  if (clientModalInputRef.value) {
    clientModalInputRef.value.focus();
    clientModalInputRef.value.select();
  }

  // 后台异步补充最新客户列表
  try {
    const res = await apiFetch("/api/clients");
    if (res.ok) localClientsList.value = await res.json();
  } catch (e) {
    console.error("拉取客户列表失败", e);
  }
};

const modalSelectedIndex = ref(0);

const selectClient = (client) => {
  if (!client) {
    quoteClientName.value = "";
    quoteClientId.value = null;
    quoteClientRif.value = "";
  } else {
    quoteClientName.value = client?.name || "";
    quoteClientId.value = client?.id ?? null;
    quoteClientRif.value = client?.rif || "";
  }
  clientModalVisible.value = false;
};

const isClientOverLimit = (client) => {
  const currentDebt = Number(client.debt) || 0;
  const limit = Number(client.credit_limit) || 500;
  return currentDebt + amountOwedUsd.value > limit;
};

const handleClientModalKeydown = (e) => {
  const list = filteredModalClients.value;
  if (e.key === "Escape") {
    e.preventDefault();
    clientModalVisible.value = false;
    return;
  }

  if (e.key === "ArrowDown") {
    e.preventDefault();
    if (list.length > 0) {
      modalSelectedIndex.value = (modalSelectedIndex.value + 1) % list.length;
    }
    return;
  }

  if (e.key === "ArrowUp") {
    e.preventDefault();
    if (list.length > 0) {
      modalSelectedIndex.value =
        (modalSelectedIndex.value - 1 + list.length) % list.length;
    }
    return;
  }

  if (e.key === "Enter") {
    e.preventDefault();
    if (list.length > 0) {
      const target = list[modalSelectedIndex.value] || list[0];
      selectClient(target);
    } else if (clientFilterQuery.value.trim()) {
      prepareCreateClient(clientFilterQuery.value);
    }
  }
};

watch(clientFilterQuery, () => {
  modalSelectedIndex.value = 0;
});

const filteredModalClients = computed(() => {
  if (!clientFilterQuery.value.trim()) return localClientsList.value;
  return localClientsList.value.filter((c) =>
    matchSmartSearch(c, clientFilterQuery.value, [
      "name",
      "phone",
      "rif_or_cedula",
    ]),
  );
});

// 移除了原本会覆盖用户当前选择的 watch（props 仅作初始化兜底）
// POS 页面以收银员当前选择为准

const selectedClientDetails = computed(() => {
  if (!quoteClientId.value) return null;
  const list =
    localClientsList.value.length > 0
      ? localClientsList.value
      : props.clientsList;
  // 修复：使用 String() 统一转为字符串比较，防止数字 1 和字符串 "1" 不相等
  return (
    list?.find((c) => String(c.id) === String(quoteClientId.value)) || null
  );
});

const clearClient = () => {
  quoteClientName.value = "";
  quoteClientId.value = null;
  quoteClientRif.value = "";
};

const newClientModalVisible = ref(false);
const isSavingClient = ref(false);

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
  payment_terms: 30,
  client_type: "Regular",
  notes: "",
  is_special_taxpayer: false,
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

const prepareCreateClient = (nameToCreate) => {
  newClientForm.value = {
    name: nameToCreate || "",
    client_code: "",
    store_name: "",
    phone: "",
    rif_type: "V",
    rif_number: "",
    address: "",
    credit_limit: 500,
    payment_terms: 30,
    client_type: "Regular",
    notes: "",
    is_special_taxpayer: false,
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
    payment_terms: Math.max(
      0,
      Math.trunc(Number(newClientForm.value.payment_terms) || 0),
    ),
    client_type: newClientForm.value.client_type,
    notes: newClientForm.value.notes,
    is_special_taxpayer: newClientForm.value.is_special_taxpayer,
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
      quoteClientName.value = data.name;
      quoteClientId.value = data.id ?? null;
      quoteClientRif.value = data.rif_or_cedula || data.rif || "";
      clientFilterQuery.value = "";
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
  if (!deskSearchQuery.value.trim()) return [];
  return props.partsList
    .filter((p) =>
      matchSmartSearch(p, deskSearchQuery.value, [
        "oem",
        "name",
        "brand",
        "cross_references",
        "barcode",
      ]),
    )
    .slice(0, 10);
});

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

const selectAndAddToCart = (part) => {
  if (part.stock <= 0) {
    showToast(`${tExt.value.toastStockError}: ${part.oem}`, "error");
    return;
  }
  const existing = props.cartItems.find(
    (i) => i.oem === part.oem && i.unit_code === "base",
  );
  if (existing) {
    existing.quantity += 1;
    existing.base_quantity = existing.quantity; // 该分支只命中 base 单位
  } else {
    const basePrice = pickPrice(part, selectedClientDetails.value?.client_type);
    const packagingQty = packagingQtyFor(part);
    props.cartItems.push({
      id: part.id,
      oem: part.oem,
      name: part.name,
      brand: part.brand || "GENERAL",
      price: basePrice,
      base_price: basePrice,
      // 整箱价 = 当前客户等级的基础单价 × 换算率；mayorista_price 是单价，不能直接当箱价
      packaging_price: basePrice * packagingQty,
      cost_price: part.cost_price || 0, // 核心修复：把进货价带入购物车，供红线与拦截使用
      tax_rate: part.tax_rate ?? 0.16,
      quantity: 1,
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
  focusSearch();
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
    // 切换单位时按当前客户等级重新取基础价，再乘换算率得到箱价
    item.base_price = pickPrice(part, selectedClientDetails.value?.client_type);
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
    e.key === "ArrowDown" &&
    (!hasSearchQuery || results.length === 0) &&
    props.cartItems.length > 0
  ) {
    e.preventDefault();
    e.stopPropagation();
    if (searchInputRef.value) searchInputRef.value.blur();
    selectedCartIndex.value = 0;
    return;
  }

  if (e.key === "Enter" && results.length > 0) {
    e.preventDefault();
    e.stopPropagation();
    selectAndAddToCart(results[0]);
  }
};

const focusSearch = () => {
  if (searchInputRef.value) posTopBarRef.value?.focusSearch();
};
const deleteLastItem = () => {
  if (props.cartItems.length > 0) props.cartItems.pop();
};

const holdCurrentOrder = async () => {
  if (props.cartItems.length === 0) {
    showToast(tExt.value.toastHoldEmpty, "error");
    return;
  }
  try {
    const res = await apiFetch("/api/held-orders", {
      method: "POST",
      body: JSON.stringify({
        client_name: selectedClientDetails.value?.name || "Cliente General",
        payment_method: "Pago_Mixto",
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
    }
  } catch (e) {
    showToast("" + tExt.value.toastHoldEmpty, "error");
  }
};

const openRecallModal = async () => {
  await fetchHeldOrders();
  if (heldOrders.value.length === 0) {
    showToast("" + tExt.value.recallEmpty, "error");
    return;
  }
  recallModalVisible.value = true;
};

const recallOrder = (order) => {
  try {
    const parsedItems = JSON.parse(order.items_json);
    props.cartItems.splice(0, props.cartItems.length, ...parsedItems);
    const matchedClient = props.clientsList?.find(
      (c) => c.name === order.client_name,
    );
    quoteClientName.value = order.client_name;
    quoteClientId.value = matchedClient?.id ?? null;
    apiFetch(`/api/held-orders/${order.id}`, { method: "DELETE" }).then(() =>
      fetchHeldOrders(),
    );
    recallModalVisible.value = false;
    showToast("" + tExt.value.toastRecallSuccess, "success");
  } catch (e) {
    showToast("" + tExt.value.toastRecallError, "error");
  }
};

const deleteHeldOrder = async (id) => {
  await apiFetch(`/api/held-orders/${id}`, { method: "DELETE" });
  fetchHeldOrders();
};

const fetchCompletedOrders = async () => {
  try {
    const res = await apiFetch("/api/pos/orders");
    if (!res.ok) return;
    const ordersData = await res.json();
    completedOrders.value = ordersData;

    const todayStr = new Date().toLocaleDateString("en-CA", {
      timeZone: "America/Caracas",
    });

    let cardAmtCents = 0,
      pUsdCents = 0,
      cBsCents = 0,
      cUsdCents = 0,
      tUsdCents = 0;
    let baseCents = 0,
      taxCents = 0,
      igtfCents = 0;
    let todayOrderCount = 0;

    ordersData.forEach((o) => {
      if (o.status === "REFUNDED") return;
      if (o.time && o.time.startsWith(todayStr)) {
        const amtCents = Math.round(o.totalUsd * 100);
        tUsdCents += amtCents;
        baseCents += Math.round((o.baseAmountUsd || 0) * 100);
        taxCents += Math.round((o.taxAmountUsd || 0) * 100);
        igtfCents += Math.round((o.igtfAmountUsd || 0) * 100);
        todayOrderCount++;
        if (o.paymentMethod === "Card_POS") cardAmtCents += amtCents;
        else if (o.paymentMethod === "Pago_Movil") pUsdCents += amtCents;
        else if (o.paymentMethod === "Cash_Bs") cBsCents += amtCents;
        else if (o.paymentMethod === "Cash_USD") cUsdCents += amtCents;
      }
    });

    shiftStats.value = {
      cardPos: { amount: cardAmtCents / 100, count: 0 },
      pagoMovil: { amount: pUsdCents / 100, count: 0 },
      cashBs: { amount: cBsCents / 100, count: 0 },
      cashUsd: { amount: cUsdCents / 100, count: todayOrderCount },
      baseUsd: baseCents / 100,
      taxUsd: taxCents / 100,
      igtfUsd: igtfCents / 100,
      totalUsd: tUsdCents / 100,
      totalCount: todayOrderCount,
    };

    actualCounts.value = {
      cardPos: Number(((cardAmtCents / 100) * (props.bcvRate || 1)).toFixed(2)),
      pagoMovil: Number(((pUsdCents / 100) * (props.bcvRate || 1)).toFixed(2)),
      cashBs: Number(((cBsCents / 100) * (props.bcvRate || 1)).toFixed(2)),
      cashUsd: cUsdCents / 100,
    };
  } catch (e) {
    console.error(e);
  }
};

const openHistoryModal = async () => {
  await fetchCompletedOrders();
  historyModalVisible.value = true;
};

const isPrintingA4 = ref(false);

const printA4Pdf = async (record) => {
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

  // 先同步打开空白页，保住用户手势，避免 await 后被浏览器拦弹窗
  const win = window.open("about:blank", "_blank");
  if (!win) {
    showToast(
      localize("Habilite las ventanas emergentes para imprimir."),
      "error",
    );
    return;
  }
  try {
    win.document.title = "Cargando PDF...";
    win.document.body.textContent = "Cargando PDF...";
  } catch (_) {
    /* about:blank 跨域限制时忽略 */
  }

  isPrintingA4.value = true;
  try {
    // 关键：用 apiFetch 带 Authorization 头，不能再 window.open 受保护 API
    const res = await apiFetch(
      `/api/quotations/download/${id}?source=${source}`,
    );
    if (!res.ok) {
      throw new Error(await readApiError(res));
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    if (win.closed) {
      URL.revokeObjectURL(url);
      return;
    }
    win.location.replace(url);
    // 给浏览器足够时间加载 PDF，再释放临时 URL
    setTimeout(() => URL.revokeObjectURL(url), 5 * 60_000);
  } catch (e) {
    if (win && !win.closed) win.close();
    showToast(
      e?.message || localize("No se pudo generar el PDF."),
      "error",
    );
  } finally {
    isPrintingA4.value = false;
  }
};

const openQuotationHistoryModal = () => {
  quotationHistoryModalVisible.value = true;
};
const openShiftReportModal = async () => {
  try {
    // 🌟 直接调用后端刚写好的日结接口
    // 用委内瑞拉时区算"今天"，与后端 Order.created_at 的时区一致。
    // toISOString() 是 UTC，当地 20:00 后会算成"明天"，查到错误的日结。
    const today = new Date().toLocaleDateString("en-CA", {
      timeZone: "America/Caracas",
    });
    const res = await apiFetch(`/api/reports/daily-close?date=${today}`);
    if (res.ok) {
      const data = await res.json();
      const rate = props.bcvRate || 36.5;
      
      // 用后端权威数据覆盖前端老的 shiftStats
      shiftStats.value = {
        cardPos: { amount: data.expected_cash_drawer.cardPos / rate, count: 0 }, // 后端给的是Bs，前端Stats期望USD?
        pagoMovil: { amount: data.expected_cash_drawer.pagoMovil / rate, count: 0 },
        cashBs: { amount: data.expected_cash_drawer.cashBs / rate, count: 0 },
        cashUsd: { amount: data.expected_cash_drawer.cashUsd, count: data.summary.total_sales_usd },
        baseUsd: data.summary.total_sales_usd,
        taxUsd: 0,
        igtfUsd: 0,
        totalUsd: data.summary.total_sales_usd,
        totalCount: 0,
      };

      // 自动填充实盘金额（默认就等于理论金额）
      actualCounts.value = {
        cardPos: data.expected_cash_drawer.cardPos,
        pagoMovil: data.expected_cash_drawer.pagoMovil,
        cashBs: data.expected_cash_drawer.cashBs,
        cashUsd: data.expected_cash_drawer.cashUsd,
      };
    }
  } catch (e) {
    console.error("Error fetching daily close", e);
  }
  // shiftReportModalVisible.value = true; // 已移至交班对账页面
};
const confirmReturnOrder = (dbId) => {
  pendingReturnId.value = dbId;
  returnConfirmVisible.value = true;
};

const closeRefundApproval = () => {
  if (refundLoading.value) return;
  refundApprovalVisible.value = false;
  refundApprovalError.value = "";
};

const processReturnOrder = async (approvalPin = null) => {
  const dbId = pendingReturnId.value;
  if (!dbId) return;

  refundLoading.value = true;
  refundApprovalError.value = "";
  try {
    const res = await apiFetch(`/api/pos/orders/${dbId}/refund`, {
      method: "POST",
      ...(approvalPin
        ? { body: JSON.stringify({ approval_pin: approvalPin }) }
        : {}),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const message = formatApiError(err, res.status);
      // 403 是后端的高额退款管理员授权线，不是普通失败。
      if (res.status === 403) {
        returnConfirmVisible.value = false;
        refundApprovalError.value = message;
        refundApprovalVisible.value = true;
      } else if (res.status === 409) {
        showToast("No se puede descargar: el producto ya no existe o la orden ya fue procesada.", "error");
      } else {
        showToast(message, "error");
      }
      return; // 失败时保留弹窗，不关闭
    }
    returnConfirmVisible.value = false;
    refundApprovalVisible.value = false;
    refundApprovalError.value = "";
    showToast("" + tExt.value.toastReturnSuccess, "success");
    fetchCompletedOrders();
  } catch (e) {
    showToast("" + tExt.value.toastReturnError, "error");
  } finally {
    refundLoading.value = false;
  }
};

const openCheckoutPanel = () => {
  if (props.cartItems.length === 0) {
    showToast("El carrito está vacío. Agregue productos para cobrar.", "error");
    return;
  }
  checkoutModalVisible.value = true;
};

const confirmExitPos = () => {
  exitConfirmVisible.value = true;
};
const executeExitPos = () => {
  exitConfirmVisible.value = false;
  emit("exit-pos");
};

const handleCheckout = async () => {
  // 超收现在合法（现金找零），只拦截负数/非法金额
  if (props.cartItems.length === 0 || hasInvalidPaymentAmounts.value) {
    return;
  }
  if (amountOwedUsd.value > 0 && !selectedClientDetails.value) {
    showToast(
      localize("Seleccione un cliente para registrar el saldo pendiente."),
      "error",
    );
    return;
  }
  if (amountOwedUsd.value > 0 && isOverCreditLimit.value) {
    showToast(
      localize("El saldo pendiente excede el límite de crédito del cliente."),
      "error",
    );
    return;
  }
  if (
    totalUsd.value > 0 &&
    !isSubmitting.value &&
    !isProcessingCheckout.value
  ) {
    isProcessingCheckout.value = true;
    if (!pendingRequestId.value) pendingRequestId.value = makeRequestId();

    const delay = new Promise((resolve) => setTimeout(resolve, 1400));
    try {
      await confirmAndPrint();
    } catch (error) {
      console.error("Checkout error:", error);
    } finally {
      await delay;
      isProcessingCheckout.value = false;
    }
  }
};

const isSubmitting = ref(false)
const checkoutModalVisible = ref(false);
const isProcessingCheckout = ref(false);
const isGeneratingQuote = ref(false);
const printData = ref(null);

const generatePosQuotation = async () => {
  if (props.cartItems.length === 0 || isGeneratingQuote.value) return;

  const printWindow = window.open("about:blank", "_blank");
  if (!printWindow) {
    showToast(
      localize("Habilite las ventanas emergentes para imprimir la cotización."),
      "error",
    );
    return;
  }

  printWindow.document.title = localize("Preparando cotización...");
  printWindow.document.body.textContent = localize("Preparando cotización...");
  isGeneratingQuote.value = true;

  let pdfObjectUrl = null;
  let waitingForPdfLoad = false;
  try {
    const response = await apiFetch("/api/quotations/generate", {
      method: "POST",
      body: JSON.stringify({
        client_name: selectedClientDetails.value?.name || "Cliente General",
        payment_method: "quotation",
        lang: "es",
        items: props.cartItems.map((item) => ({
          oem: item.oem,
          name: item.name,
          brand: item.brand || "GENERAL",
          quantity: item.quantity,
          price: item.price,
        })),
      }),
    });
    if (!response.ok) throw new Error(await readApiError(response));

    const quotation = await response.json();
    if (!quotation.pdf_url) throw new Error(localize("No se pudo generar la cotización."));
    const pdfResponse = await apiFetch(quotation.pdf_url);
    if (!pdfResponse.ok) throw new Error(await readApiError(pdfResponse));

    pdfObjectUrl = URL.createObjectURL(await pdfResponse.blob());
    const frame = printWindow.document.createElement("iframe");
    frame.title = localize("Cotización para imprimir");
    frame.style.cssText = "width:100%;height:100%;border:0";
    printWindow.document.body.style.margin = "0";
    printWindow.document.body.replaceChildren(frame);
    frame.addEventListener(
      "load",
      () => {
        waitingForPdfLoad = false;
        window.setTimeout(() => {
          if (printWindow.closed) {
            isGeneratingQuote.value = false;
            return;
          }
          printWindow.focus();
          frame.contentWindow.focus();
          frame.contentWindow.print();
          props.cartItems.splice(0, props.cartItems.length);
          emit("clear-cart");
          paymentReference.value = "";
          showToast(
            `${localize("Cotización generada")}: ${quotation.quotation_no}`,
            "success",
          );
          isGeneratingQuote.value = false;
        }, 300);
      },
      { once: true },
    );
    frame.addEventListener(
      "error",
      () => {
        waitingForPdfLoad = false;
        printWindow.close();
        showToast(localize("No se pudo generar la cotización."), "error");
        isGeneratingQuote.value = false;
      },
      { once: true },
    );
    frame.src = pdfObjectUrl;
    waitingForPdfLoad = true;
    printWindow.addEventListener(
      "afterprint",
      () => URL.revokeObjectURL(pdfObjectUrl),
      { once: true },
    );
    window.setTimeout(() => URL.revokeObjectURL(pdfObjectUrl), 60_000);
  } catch (error) {
    if (pdfObjectUrl) URL.revokeObjectURL(pdfObjectUrl);
    printWindow.close();
    isGeneratingQuote.value = false;
    showToast(
      error.message || localize("No se pudo generar la cotización."),
      "error",
    );
  } finally {
    if (!waitingForPdfLoad) isGeneratingQuote.value = false;
  }
};

const belowCostModalVisible = ref(false); // 低于成本价授权弹窗
const belowCostApprovalError = ref("");
const returnConfirmVisible = ref(false); // 新增：退货确认弹窗
const pendingReturnId = ref(null);
const refundApprovalVisible = ref(false);
const refundApprovalError = ref("");
const refundLoading = ref(false);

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

const confirmAndPrint = async (overridePin = null, skipPriceCheck = false) => {
  if (isSubmitting.value) return;

  // 拦截：检查是否有商品售价低于成本价。授权岗位确认一次即可；
  // 非授权岗位必须把店长/管理员密码交给后端验证，不能由前端伪造 bypass。
  if (!skipPriceCheck) {
    const belowCostItems = props.cartItems.filter(
      (i) =>
        i.price <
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
    return (
      !Number.isFinite(qty) ||
      !Number.isInteger(qty) ||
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
    const quantity = Math.max(1, Math.trunc(Number(i.quantity) || 0));
    return {
      oem: i.oem,
      name: i.name,
      brand: i.brand || "GENERAL",
      quantity,
      price: Number(Number(i.price).toFixed(4)),
      unit_code: i.unit_code || "base",
    };
  });

  isSubmitting.value = true;

  try {
    const split = paymentSplit.value;
    const activeChannels = Object.entries(split).filter(
      ([, amount]) => Number(amount) > 0,
    );
    const channelMethods = {
      cardPos: "Card_POS",
      pagoMovil: "Pago_Movil",
      cashBs: "Cash_Bs",
      cashUsd: "Cash_USD",
    };
    const dominantMethod =
      amountOwedUsd.value > 0 || activeChannels.length !== 1
        ? "Pago_Mixto"
        : channelMethods[activeChannels[0][0]];

    const payload = {
      client_name: quoteClientName.value || "Cliente General",
      client_id: quoteClientId.value || null,
      request_id: pendingRequestId.value || makeRequestId(),
      payment_method: dominantMethod,
      payment_reference: paymentReference.value,
      payment_splits: { ...split },
      igtf_amount: Number(Number(igtfAmountUsd.value).toFixed(2)),
      items: normalizedItems,
    };

    if (overridePin) {
      payload.force_override_pin = overridePin;
    }

    const res = await apiFetch("/api/pos/orders", {
      method: "POST",
      body: JSON.stringify(payload),
      offline: { queueOnFail: true },
    });

    if (res.status === 202) {
      const offlineData = await res.json();
      const offlineMsg = localize("En cola offline, se sincronizará al reconectar");

      props.cartItems.splice(0, props.cartItems.length);
      emit("clear-cart");
      paymentReference.value = "";
      quoteClientName.value = "";
      quoteClientId.value = null;
      quoteClientRif.value = "";
      emit("generate-quote");
      checkoutSuccessVisible.value = true;
      setTimeout(() => {
        checkoutSuccessVisible.value = false;
      }, 1500);
      showToast(`${offlineMsg} ${offlineData.order_no || ""}`, "success");
      return;
    }

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      // 用 formatApiError 保证 errMsg 一定是字符串：
      // 422 时 errorData.detail 是数组，直接当 errMsg 会导致下面的 .toLowerCase() 崩溃。
      const errMsg = (errorData && errorData.detail)
        ? formatApiError(errorData, res.status)
        : tExt.value.toastCheckoutError;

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

    printData.value = {
      company_name: systemConfig.value?.company_name || "TOSTIYK (TK)",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: data.order_no,
      date: localeDateTime(new Date()),
      print_time: localeDateTime(new Date()),
      client_name: quoteClientName.value || "Cliente General",
      client_rif: quoteClientRif.value || "",
      cashier: props.currentUser?.username || "Admin",
      // 一律使用后端返回的权威汇率/总额/找零，避免前端汇率与服务端缓存汇率不一致
      exchange_rate: Number(data.bcv_rate ?? props.bcvRate ?? 0),
      change: Number(data.change_usd || 0),

      items: props.cartItems.map((item) => ({
        name: item.name,
        oem: item.oem || "",
        quantity: item.quantity,
        unit_label: displayUnitLabel(item),
        price: item.price,
        tax_rate: item.tax_rate ?? 0.16,
      })),

      base_usd: Number(data.base_amount_usd ?? totalBaseUsd.value),
      tax_usd: Number(data.tax_amount_usd ?? totalTaxUsd.value),
      total_usd: Number(data.total_usd ?? totalUsd.value),
      total_bs: Number(
        data.total_bs ?? totalUsd.value * (props.bcvRate || 0),
      ),
      payment: { ...paymentSplit.value },
      reference: paymentReference.value,
    };

    checkoutSuccessVisible.value = true;
    setTimeout(() => {
      checkoutSuccessVisible.value = false;
    }, 1500);

    const changeUsd = Number(data.change_usd || 0);
    showToast(
      changeUsd > 0
        ? `${tExt.value.toastCheckoutSuccess} ${data.order_no} · ${localize("Vuelto")}: ${formatMoney(changeUsd)}`
        : `${tExt.value.toastCheckoutSuccess} ${data.order_no}`,
      "success",
    );

    // ============ 核心：结账成功后的终极清空逻辑 ============
    props.cartItems.splice(0, props.cartItems.length); // 清空表格数据
    emit("clear-cart"); // 通知父组件清空状态
    
    // 重置所有支付和客户状态
    paymentSplit.value = { cardPos: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 };
    paymentReference.value = "";
    quoteClientName.value = "Cliente General";
    quoteClientId.value = null;
    quoteClientRif.value = "";
    selectedCartIndex.value = 0;
    pendingRequestId.value = null;
    checkoutModalVisible.value = false; // 关闭右侧支付面板
    
    emit("generate-quote"); // 刷新系统数据

    autoPrintReceipt(printData.value).catch((err) => {
      console.warn("打印失败（不影响订单完成）:", err);
    });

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
    setTimeout(() => {
      isSubmitting.value = false;
    }, 1000);
  }
};

const handleGlobalKeydown = (e) => {
  const isInput = ["INPUT", "TEXTAREA", "SELECT"].includes(
    document.activeElement.tagName,
  );

  // 新增：处理收银台各类弹窗的 ESC 关闭逻辑
  if (e.key === "Escape") {
    let handled = false;
    if (previewModalVisible.value) {
      previewModalVisible.value = false;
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
    } else if (returnConfirmVisible.value) {
      returnConfirmVisible.value = false;
      handled = true;
    } else if (exitConfirmVisible.value) {
      exitConfirmVisible.value = false;
      handled = true;
    } else if (belowCostModalVisible.value) {
      closeBelowCostModal();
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
      checkoutModalVisible.value = false;
      handled = true;
    }

    if (handled) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
  }

  if (e.key === "/" && !isInput) {
    e.preventDefault();
    posTopBarRef.value?.focusSearch();
    return;
  }

  // F4~F7 必须在输入框里也生效，否则 F5 会触发浏览器刷新
  const isPaymentFunctionKey = ["F4", "F5", "F6", "F7"].includes(e.key);
  // 在输入框里时，除 ESC / "/" / F4~F7 外不触发全局快捷操作
  if (
    isInput &&
    !isPaymentFunctionKey &&
    e.key !== "Escape" &&
    e.key !== "/"
  ) {
    return;
  }

  // 修复：同时支持 F3 或 Ctrl + F 唤起客户选择弹窗
  if (e.key === "F3" || (e.ctrlKey && e.key.toLowerCase() === "f")) {
    e.preventDefault();
    clientModalVisible.value = true;
    setTimeout(() => {
      clientModalInputRef.value?.focus();
    }, 100);
    return;
  }

  if (e.key === "F4") {
    e.preventDefault();
    focusPaymentChannel("cardPos");
    return;
  }
  if (e.key === "F5") {
    e.preventDefault();
    focusPaymentChannel("pagoMovil");
    return;
  }
  if (e.key === "F6") {
    e.preventDefault();
    focusPaymentChannel("cashBs");
    return;
  }
  if (e.key === "F7") {
    e.preventDefault();
    focusPaymentChannel("cashUsd");
    return;
  }

  if (e.key === "F8") {
    e.preventDefault();
    checkoutModalVisible.value = true;
    return;
  }

  if (e.key === "F12" || (e.ctrlKey && e.key === "Enter")) {
    e.preventDefault();
    if (
      props.cartItems.length > 0 &&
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
        props.cartItems.splice(0, props.cartItems.length);
        emit("clear-cart");
      }
    } else if (!isInput && props.cartItems.length > 0) {
      e.preventDefault();
      props.cartItems.pop();
    }
    return;
  }
};

const handleKeydown = (e) => {
  if (e.key === "F9") {
    e.preventDefault();
  }
};
onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
  window.addEventListener("keydown", handleGlobalKeydown);

  focusSearch();
  fetchCompletedOrders();
  fetchSystemSettings();
  fetchHeldOrders();
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
  window.removeEventListener("keydown", handleGlobalKeydown);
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

@media print {
  body * {
    visibility: hidden;
  }
  #print-section,
  #print-section * {
    visibility: visible;
  }
  #print-section {
    position: absolute;
    left: 0;
    top: 0;
    width: 80mm;
    margin: 0;
    padding: 5px;
    font-family: "Courier New", Courier, monospace;
    font-size: 12px;
    color: #000;
    background: #fff;
    line-height: 1.2;
  }
  @page {
    size: auto;
    margin: 0mm;
  }
  .print-header,
  .print-footer {
    text-align: center;
  }
  .print-header h2 {
    font-size: 16px;
    margin: 0 0 4px 0;
  }
  .print-header p,
  .print-footer p {
    margin: 0;
    font-size: 10px;
  }
  .divider {
    text-align: center;
    margin: 4px 0;
    overflow: hidden;
    white-space: nowrap;
  }
  .print-meta p {
    margin: 2px 0;
    font-size: 11px;
  }
  .print-items table {
    width: 100%;
    border-collapse: collapse;
  }
  .print-items th,
  .print-items td {
    padding: 2px 0;
    font-size: 11px;
  }
  .print-items th {
    border-bottom: 1px dashed #000;
  }
  .print-totals p {
    display: flex;
    justify-content: space-between;
    margin: 2px 0;
    font-size: 11px;
  }
  .print-totals .bold {
    font-weight: bold;
    font-size: 13px;
  }
  .print-payments p {
    margin: 2px 0;
    font-size: 10px;
  }
  .print-footer {
    margin-top: 10px;
  }
}
</style>
