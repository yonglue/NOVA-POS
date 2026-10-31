<!-- src/App.vue -->
<template>
  <!-- 优先级 1：只要未登录，无论 PC 还是移动端，一律显示登录页 -->
  <LoginView v-if="!isLoggedIn" />

  <!-- 优先级 2：已登录 且 是移动端 -->
  <MobileLayout v-else-if="isMobile" />

  <!-- 优先级 3：已登录 且 是 PC 端 -->
  <div v-else class="h-screen w-screen overflow-hidden bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 transition-colors duration-300">
    
    <div class="flex flex-col md:flex-row h-full w-full overflow-hidden bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100">
      
      <Sidebar 
        v-model:is-collapsed="isSidebarCollapsed"
        v-if="activeTab !== 'pos'"
        :activeTab="activeTab" 
        :mobileMenuOpen="mobileMenuOpen"
        :currentDateTime="currentDateTime"
        @update:isCollapsed="isSidebarCollapsed = $event"
        @update:is-collapsed="isSidebarCollapsed = $event"
        @update:activeTab="activeTab = $event"
        @update:mobileMenuOpen="mobileMenuOpen = $event"
        @menu-click="handleMenuClick"
      />

      <!-- 右侧主工作区 -->
      <div class="flex-1 flex flex-col min-w-0 overflow-hidden">
        
        <header v-if="activeTab !== 'pos'" class="h-16 bg-white/30 dark:bg-slate-900/30 backdrop-blur-md border-b border-slate-200/20 dark:border-slate-800/20 px-6 flex items-center justify-between shrink-0 z-10 transition-all">
          <div class="flex items-center space-x-4">
            <button @click="mobileMenuOpen = !mobileMenuOpen" class="md:hidden p-2 text-slate-600 hover:bg-accent/10 rounded-2xl transition-colors cursor-pointer">
              <svg xmlns="http://www.w3.org/2000/svg" class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/></svg>
            </button>
          </div>

          <!-- 右上角模块与图标 (顺序：BCV -> 语言 -> 主题 -> 用户 -> 退出 -> 离线指示) -->
          <div class="flex items-center gap-3 h-full">
            
            <!-- 1. BCV 汇率 -->
            <div class="hidden sm:flex items-center gap-1.5 px-2">
              <span class="text-slate-400 text-[11px] font-bold tracking-wider uppercase">BCV</span>
              <span class="text-slate-700 dark:text-slate-200 font-bold font-mono text-sm">{{ bcvRate }}</span>
            </div>

            <div class="h-4 w-[1px] bg-slate-200/40 dark:bg-slate-700/40"></div>

            <div class="flex items-center gap-2">
              <!-- 2. 语言切换 -->
              <!-- 3. 主题切换 -->
              <div class="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-white/50 dark:hover:bg-slate-800/50 transition-colors cursor-pointer text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200 [&>button]:!w-full [&>button]:!h-full [&>button]:!p-0 [&>button]:!bg-transparent [&>button]:!border-0 [&>button]:!shadow-none [&>button>svg]:!w-4 [&>button>svg]:!h-4" title="Theme">
                <ThemeSwitcher />
              </div>
            </div>

            <!-- 4. 用户头像与名称 -->
            <div class="flex items-center gap-2 pl-3 border-l border-slate-200/40 dark:border-slate-700/40 h-5">
              <div class="relative flex items-center justify-center w-7 h-7 rounded-full bg-accent text-white font-bold text-xs uppercase shadow-sm cursor-default" title="User">
                {{ currentUserObj.username ? currentUserObj.username.charAt(0) : 'U' }}
                <span class="absolute bottom-0 right-0 w-2 h-2 bg-emerald-500 ring-2 ring-white dark:ring-slate-900 rounded-full"></span>
              </div>
              <span class="text-xs font-bold text-slate-700 dark:text-slate-200 cursor-default">{{ currentUserObj.username }}</span>
            </div>

            <!-- 5. 退出登录按钮 -->
            <button @click="handleLogout" class="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-rose-500/10 text-slate-500 dark:text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 transition-colors cursor-pointer" title="Logout">
              <svg xmlns="http://www.w3.org/2000/svg" class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
              </svg>
            </button>

            <!-- 6. 离线状态指示器 -->
            <OfflineIndicator />
          </div>
        </header>

        <GlobalSearchModal 
          :visible="isGlobalSearchVisible"
          :partsList="partsList"
          :clientsList="clientsList"
          @close="isGlobalSearchVisible = false"
          @select="handleGlobalSelect"
        />

        <main ref="mainScrollRef" class="flex-1 overflow-y-auto p-4 md:p-8 space-y-6" @scroll="handleScroll">
          <DashboardView v-if="activeTab === 'dashboard'" :stats="stats" :bcvRate="bcvRate" @navigate="(tab) => checkAndSwitchTab(tab)" />
          <FinancialView v-else-if="activeTab === 'financial' && hasPermission('financial:view')" />
          <GastosView v-else-if="activeTab === 'expenses' && hasPermission('financial:view')" />
          <StaffManagementView v-else-if="activeTab === 'staff' && hasPermission('users:manage')" />
          <AuditLogsView v-else-if="activeTab === 'audit_logs' && hasPermission('users:manage')" />
          <CashRegisterView v-else-if="activeTab === 'cash_register' && hasPermission('shift:report')" />
          
          <PartsView 
            @create-po-from-suggestions="handleCreatePoFromSuggestions"
            v-else-if="activeTab === 'parts' && isPluginEnabled('auto_parts') && hasPermission('parts:view')"
            :partsList="partsList"
            v-model:searchQuery="searchQuery"
            v-model:selectedBrand="selectedBrand"
            :brandsList="brandsList"
            :bcvRate="bcvRate"
            @open-add-modal="dialogVisible = true"
            @open-gallery="openGallery"
            @delete-part="openDeletePartModal"
            @refresh-data="fetchParts"
            @open-audit="activeTab = 'inventory_audit'"
          />
          
          <ClientsView 
            v-else-if="activeTab === 'clients' && hasPermission('clients:view')"
            :clientsList="clientsList"
            v-model:clientSearchQuery="clientSearchQuery"
            @export-clients="exportClientsExcel"
            @open-add-client="clientDialogVisible = true"
            @delete-client="openDeleteClientModal"
            @refresh-data="fetchClients"
          />
          
          <PurchaseOrdersView v-else-if="activeTab === 'procurement' && hasPermission('procurement:view')" 
            :prefill-items="pendingPoItems"
            @clear-prefill="pendingPoItems = null"
            @navigate="checkAndSwitchTab" />          
          
          <TransactionsView 
            v-else-if="activeTab === 'transactions' && hasPermission('transactions:history')"
            :transactionsList="transactionsList"
            :meta="transactionsMeta"
            @export-transactions="exportTransactionsExcel"
            @open-tx-modal="txDialogVisible = true"
            @delete-tx="openDeleteTxModal"
            @change-tab="onTransactionsChangeTab"
            @change-page="onTransactionsChangePage"
            @search-change="onTransactionsSearchChange"
          />
          
          <InventoryAuditView v-else-if="activeTab === 'inventory_audit' && isPluginEnabled('auto_parts') && hasPermission('parts:manage')" />
          
          <QuotationListView v-else-if="activeTab === 'quotations' && hasPermission('pos:access')" @convert-to-pos="handleConvertToPos" @delete-quote="openDeleteModal" @show-toast="(msg, type) => showSuccessModal(msg)" />

          <PosView 
            v-else-if="activeTab === 'pos' && hasPermission('pos:access')"
            :partsList="partsList"
            :clientsList="clientsList"
            :cartItems="cartItems"
            :quoteClientId="quoteClientId"
            :quoteClientName="quoteClientName"
            :bcvRate="bcvRate"
            :currentDateTime="currentDateTime"
            :currentUser="currentUserObj"
            @add-to-cart="addToCart"
            @generate-quote="fetchTransactions(); fetchParts(); fetchDashboardStats(); fetchClients()"
            @exit-pos="handleExitPos" 
            @clear-cart="cartItems = []"
            @refresh-clients="fetchClients"
            @go-to-quote="activeTab = 'quotation'"
          />

          <QuotationView 
            v-else-if="activeTab === 'quotation' && hasPermission('pos:access')"
            :partsList="partsList"
            :clientsList="clientsList"
            :cartItems="cartItems"
            :bcvRate="bcvRate"
            :currentDateTime="currentDateTime"
            :currentUser="currentUserObj"
            @add-to-cart="addToCart"
            @generate-quote="fetchTransactions(); fetchParts(); fetchDashboardStats(); fetchClients()"
            @exit-pos="handleExitPos" 
            @clear-cart="cartItems = []"
            @refresh-clients="fetchClients"
            @go-to-pos="activeTab = 'pos'"
            @convert-to-pos="handleConvertToPos"
            @show-toast="(msg) => showSuccessModal(msg)"
          />

          <BackupView 
            v-else-if="activeTab === 'backup' && hasPermission('settings:manage')"
            @export-parts="exportPartsExcel"
            @import-parts="handleImportParts"
            @export-clients="exportClientsExcel"
            @download-db="downloadDatabaseBackup"
          />

          <FmcgWalletView v-else-if="activeTab === 'fmcg_wallet' && isPluginEnabled('fmcg') && hasPermission('financial:view')" />
        </main>

        <Transition name="fade">
          <button v-if="showFab" @click="scrollToTop" class="fixed bottom-10 right-8 z-40 bg-accent hover:bg-accent-hover text-white shadow-sm flex items-center justify-center overflow-hidden transition-all duration-300 ease-in-out cursor-pointer active:scale-95 group" :class="isFabExpanded ? 'w-32 h-12 rounded-2xl px-4' : 'w-12 h-12 rounded-full'">
            <svg xmlns="http://www.w3.org/2000/svg" class="w-5 h-5 shrink-0 transition-transform duration-300 group-hover:-translate-y-1" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 10l7-7m0 0l7 7m-7-7v18" /></svg>
            <span class="whitespace-nowrap font-bold text-sm ml-2 transition-all duration-300" :class="isFabExpanded ? 'opacity-100 translate-x-0 w-auto' : 'opacity-0 translate-x-4 w-0'">{{ 'Volver arriba' }}</span>
          </button>
        </Transition>

      </div>
    </div>

    <!-- 手工录入进销存单据弹窗 -->
    <div v-if="txDialogVisible" @click.self="txDialogVisible = false" class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-4 transition-all">
      <div class="erp-modal-content bg-white dark:bg-slate-800 rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden border border-slate-200/60 dark:border-slate-700/60 p-0 flex flex-col">
        <div class="flex items-center justify-between border-b border-slate-100 dark:border-slate-700/60 px-6 py-4 bg-slate-50/50 dark:bg-slate-900/20">
          <div class="flex items-center gap-2">
            <span class="text-xl"></span>
            <h3 class="font-bold text-slate-800 text-base">{{ tExt.dialogAddTxTitle }}</h3>
          </div>
          <button @click="txDialogVisible = false" class="text-slate-400 hover:text-slate-700 text-lg font-bold cursor-pointer">✕</button>
        </div>

        <form @submit.prevent="handleAddTx" class="space-y-4 px-6 py-5 overflow-y-auto max-h-[70vh]">
          <BaseInput v-model="newTx.part_oem" :label="tExt.labelOemNo" :placeholder="tExt.placeholderOem" />
          <BaseInput v-model="newTx.part_name" :label="tExt.labelPartName" :placeholder="tExt.placeholderPartName" />
          <BaseInput v-model.number="newTx.quantity" type="number" min="1" :label="tExt.labelQuantity" />
          <BaseInput v-model.number="newTx.unit_price" type="number" step="0.01" min="0" :label="tExt.labelUnitPrice" />
          <BaseInput v-model="newTx.customer_or_supplier" :label="tExt.labelCustomerSupplier" :placeholder="tExt.placeholderCustomerSupplier" />

          <div class="flex items-center justify-end gap-3 px-6 py-4 border-t border-slate-100 dark:border-slate-700/60 bg-slate-50/50 dark:bg-slate-900/20">
            <button type="button" @click="txDialogVisible = false" class="px-5 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-600 rounded-xl text-xs font-bold transition-colors cursor-pointer">
              {{ t.common.cancel }}
            </button>
            <button type="submit" :disabled="isSubmittingTx" class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer disabled:opacity-50">
              {{ isSubmittingTx ? '...' : t.common.save }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- 弹窗组件：录入新汽配 -->
    <div v-if="dialogVisible" @click.self="dialogVisible = false" class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-4 transition-all">
      <div class="erp-modal-content bg-white dark:bg-slate-800 rounded-2xl shadow-2xl w-full md:w-[70vw] md:max-w-[70vw] overflow-hidden border border-slate-200/60 dark:border-slate-700/60 p-0 flex flex-col">
        <div class="flex items-center justify-between border-b border-slate-100 dark:border-slate-700/60 px-6 py-4 bg-slate-50/50 dark:bg-slate-900/20">
          <div class="flex items-center gap-2">
            <span class="text-xl"></span>
            <h3 class="font-bold text-slate-800 text-base">{{ tExt.dialogAddPartTitle }}</h3>
          </div>
          <button @click="dialogVisible = false" class="text-slate-400 hover:text-slate-700 text-lg font-bold cursor-pointer">✕</button>
        </div>

        <form @submit.prevent="handleAddPart(tExt, t)" class="space-y-5 max-h-[70vh] overflow-y-auto px-6 py-5">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
            <BaseInput v-model="newPart.oem" :label="t.inventory.colOem" :placeholder="tExt.placeholderOem" />
            <BaseInput v-model="newPart.name" :label="t.inventory.colName" :placeholder="tExt.placeholderName" />
          </div>

          <div class="grid grid-cols-1 md:grid-cols-4 gap-5">
            <BaseInput v-model="newPart.category" :label="t.inventory.colCategory" :placeholder="tExt.placeholderCategory" />
            <BaseInput v-model="newPart.brand" :label="t.inventory.colBrand" :placeholder="tExt.placeholderBrand" />
            <BaseSelect 
              v-model.number="newPart.tax_rate" 
              :label="t.inventory.taxRate"
              :options="[
                { label: t.inventory.tax16, value: 0.16 },
                { label: t.inventory.tax8, value: 0.08 },
                { label: t.inventory.tax0, value: 0 }
              ]" 
            />
            <BaseInput v-model="newPart.bin_location" :label="t.inventory.colBin" :placeholder="t.inventory.binPlaceholder" />
          </div>

          <div class="grid grid-cols-1 md:grid-cols-4 gap-5">
            <BaseInput v-model.number="newPart.stock" type="number" min="0" :allow-calc="true" :label="t.inventory.colStock" />
            <BaseInput v-model.number="newPart.cost_price" type="number" step="0.5" min="0" :allow-calc="true" :label="t.inventory.costPrice" />
            <BaseInput :model-value="newPartMargin ?? ''" @update:model-value="onNewPartMarginInput"
                       type="number" :label="t.inventory.profitMargin"
                       :hint="'Ej: 30 → auto-calcula'" />
            <BaseInput v-model.number="newPart.price" type="number" step="0.5" min="0" :allow-calc="true" :label="t.inventory.colPriceUsd" />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 mb-1">{{ tExt.labelCrossRef }}</label>
            <textarea 
              v-model="newPart.cross_references" 
              rows="2" 
              :placeholder="tExt.placeholderCrossRef" 
              class="w-full bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs outline-none focus:border-accent font-mono leading-relaxed resize-none"
            ></textarea>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 mb-1">{{ tExt.labelImages }}</label>
            <input type="file" @change="handleFileChange" accept="image/*" multiple class="w-full text-xs text-slate-500 file:mr-4 file:py-2 file:px-3 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-accent/10 file:text-accent hover:file:bg-blue-100 cursor-pointer border border-slate-200 rounded-xl p-1.5" />
          </div>

          <div class="flex items-center justify-end gap-3 px-6 py-4 border-t border-slate-100 dark:border-slate-700/60 bg-slate-50/50 dark:bg-slate-900/20">
            <button type="button" @click="dialogVisible = false" class="px-5 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-600 rounded-xl text-xs font-bold transition-colors cursor-pointer">
              {{ t.common.cancel }} (ESC)
            </button>
            <button type="submit" class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer">
              {{ t.common.save }} (Enter)
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- 新增客户弹窗 -->
    <div v-if="clientDialogVisible" class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-4">
      <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden border border-slate-100 dark:border-slate-700">
        <div class="px-6 py-5 border-b border-slate-100 dark:border-slate-700">
          <h3 class="font-bold text-base text-slate-800 dark:text-slate-200">{{ t.clients.addBtn }}</h3>
        </div>
        <div class="p-6 space-y-4">
          <div class="grid grid-cols-2 gap-4">
            <BaseInput v-model="newClient.name" :label="'Nombre (Contacto)'" placeholder="Ej: Juan Pérez" />
            <BaseInput v-model="newClient.store_name" :label="'Tienda'" placeholder="Ej: Auto Taller Valencia" />
          </div>

          <div class="grid grid-cols-2 gap-4">
            <BaseSelect 
              v-model="newClient.client_type" 
              :label="t.clients.colType"
              :options="[
                { label: tExt.optRegular, value: 'Regular' },
                { label: tExt.optTaller, value: 'Taller' },
                { label: tExt.optMayorista, value: 'Mayorista' }
              ]" 
            />
            <BaseInput v-model="newClient.phone" :label="t.clients.colPhone" placeholder="+58 412..." />
          </div>

          <div class="grid grid-cols-2 gap-4">
            <BaseInput v-model="newClient.address" :label="t.clients.colAddress" placeholder="Caracas / Valencia" />
            <BaseInput v-model="newClient.rif_or_cedula" :label="t.clients.colRif" placeholder="J-31234567-8" />
          </div>
          
          <div class="grid grid-cols-2 gap-4">
            <BaseInput v-model.number="newClient.credit_limit" type="number" :label="'Límite de Crédito (USD)'" placeholder="500.00" />
            <BaseInput v-model.number="newClient.payment_terms" type="number" :label="'Plazo (Días)'" placeholder="30" />
          </div>
        </div>
        
        <div class="px-6 py-4 bg-slate-50 dark:bg-slate-900 border-t border-slate-100 dark:border-slate-700 flex justify-end gap-3">
          <button @click="clientDialogVisible = false" class="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-200/60 dark:hover:bg-slate-700 transition-colors">{{ t.common.cancel }}</button>
          <button @click="handleAddClient(tExt)" class="px-5 py-2 rounded-xl text-sm font-medium bg-accent text-white hover:bg-accent-hover shadow-md">{{ t.common.save }}</button>
        </div>
      </div>
    </div>

    <!-- 安全密钥验证弹窗 -->
    <div v-if="resetModalVisible" class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-4">
      <div class="erp-modal-content bg-white dark:bg-slate-800 rounded-2xl shadow-2xl max-w-sm w-full overflow-hidden border border-slate-200/60 dark:border-slate-700/60 p-6 flex flex-col gap-4">
        <div class="text-center space-y-1.5">
          <div class="w-12 h-12 rounded-xl bg-amber-500 mx-auto flex items-center justify-center text-white shadow-sm">
            </div>
          <h3 class="font-bold text-base text-slate-900">{{ tExt.resetPinTitle }}</h3>
          <p class="text-xs text-slate-400">{{ tExt.resetPinDesc }}</p>
        </div>

        <BaseInput 
          v-model="resetPinInput" 
          type="password" 
          :placeholder="tExt.resetPinPlace" 
          @keyup.enter="submitResetPassword" 
        />

        <div class="flex gap-3 pt-1">
          <button @click="resetModalVisible = false" class="flex-1 px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors">
            {{ t.common.cancel }}
          </button>
          <button @click="submitResetPassword" class="flex-1 px-4 py-2.5 rounded-xl text-xs font-semibold bg-amber-600 text-white hover:bg-amber-700 shadow-md transition-colors">
            {{ tExt.btnConfirmReset }}
          </button>
        </div>
      </div>
    </div>

    <ImageGalleryModal
      :visible="galleryModalVisible"
      :images="currentGalleryImages.map(apiUrl)"
      :index="currentGalleryIndex"
      @close="galleryModalVisible = false"
      @prev="prevGalleryImage"
      @next="nextGalleryImage"
    />

    <ConfirmDialog
      :visible="deleteModalVisible"
      overlay-class="bg-slate-900/40"
      :title="tExt.confirmDeleteQuote"
      :message="tExt.confirmDeleteQuoteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteModalVisible = false"
      @confirm="confirmDeleteQuotation"
    />

    <ConfirmDialog
      :visible="deletePartModalVisible"
      overlay-class="bg-slate-900/40"
      :title="tExt.confirmDeletePart"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deletePartModalVisible = false"
      @confirm="confirmDeletePart"
    />

    <ConfirmDialog
      :visible="deleteClientModalVisible"
      overlay-class="bg-slate-900/40"
      :title="tExt.confirmDeleteClient"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteClientModalVisible = false"
      @confirm="confirmDeleteClient"
    />

    <ConfirmDialog
      :visible="deleteTxModalVisible"
      overlay-class="bg-slate-900/40"
      :title="tExt.confirmDeleteTxTitle"
      :message="tExt.confirmDeleteTxMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteTxModalVisible = false"
      @confirm="confirmDeleteTx"
    />

    <GlobalNoticeModal
      :visible="successModalVisible"
      :message="successModalMessage"
      :is-error="isErrorMessage"
      @close="closeSuccessModal"
    />

  </div>
  <UpdateBanner :visible="isLoggedIn" />
</template>

<script setup>

const handleCreatePoFromSuggestions = (items) => {
  pendingPoItems.value = items
  activeTab.value = 'procurement'
}

import { FileText, Lock, Plus, XCircle } from 'lucide-vue-next';

import BaseInput from './components/ui/BaseInput.vue'
import BaseSelect from './components/ui/BaseSelect.vue'
import { ref, computed, defineAsyncComponent, onMounted, onUnmounted, watch } from 'vue'
import { useTheme } from './composables/useTheme'

useTheme()

const isMobile = ref(window.innerWidth < 768)
window.addEventListener('resize', () => {
  isMobile.value = window.innerWidth < 768
})

import StaffManagementView from './components/StaffManagementView.vue'
import CashRegisterView from './components/CashRegisterView.vue'
import FmcgWalletView from './components/FmcgWalletView.vue'
import OfflineIndicator from './components/OfflineIndicator.vue'
import { setOfflineEnqueue } from './utils/api'
import { enqueueToOffline } from './composables/useOfflineQueue'

setOfflineEnqueue(enqueueToOffline)
import { useI18n } from './composables/useI18n'

import Sidebar from './components/Sidebar.vue'
import ThemeSwitcher from './components/ThemeSwitcher.vue'
import LoginView from './components/LoginView.vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import ImageGalleryModal from './components/ImageGalleryModal.vue'
import GlobalNoticeModal from './components/GlobalNoticeModal.vue'
import GlobalSearchModal from './components/GlobalSearchModal.vue'
import MobileLayout from './mobile/MobileLayout.vue'

const DashboardView = defineAsyncComponent(() => import('./components/DashboardView.vue'))
const FinancialView = defineAsyncComponent(() => import('./components/FinancialView.vue'))
const PartsView = defineAsyncComponent(() => import('./components/PartsView.vue'))
const ClientsView = defineAsyncComponent(() => import('./components/ClientsView.vue'))
const TransactionsView = defineAsyncComponent(() => import('./components/TransactionsView.vue'))
const PosView = defineAsyncComponent(() => import('./components/PosView.vue'))
const QuotationView = defineAsyncComponent(() => import('./components/QuotationView.vue'))
const BackupView = defineAsyncComponent(() => import('./components/BackupView.vue'))
const AuditLogsView = defineAsyncComponent(() => import('./components/AuditLogsView.vue'))
const PurchaseOrdersView = defineAsyncComponent(() => import('./components/ProcurementCenterView.vue'))
const QuotationListView = defineAsyncComponent(() => import('./components/QuotationListView.vue'))
const GastosView = defineAsyncComponent(() => import('./components/GastosView.vue'))
const InventoryAuditView = defineAsyncComponent(() => import('./components/InventoryAuditView.vue'))

import { apiFetch, apiUrl } from './utils/api'
import { useExports } from './composables/useExports'
import { usePlugins } from './composables/usePlugins'
import { useTxActions } from './composables/useTxActions'
import { usePartActions } from './composables/usePartActions'
import { useClientActions } from './composables/useClientActions'
import { useAuth } from './composables/useAuth'
import { usePermissions } from './composables/usePermissions'
import { useNotifications } from './composables/useNotifications'
import { useInventory } from './composables/useInventory'
import { usePosCart } from './composables/usePosCart'
import { useClock } from './composables/useClock'
import { useGallery } from './composables/useGallery'
import UpdateBanner from './components/UpdateBanner.vue'

const { t } = useI18n()

const mobileMenuOpen = ref(false)
const isSidebarCollapsed = ref(false)
const searchQuery = ref('')
const clientSearchQuery = ref('')
const selectedBrand = ref('ALL')
const isGlobalSearchVisible = ref(false)
const deleteModalVisible = ref(false)
const targetQuote = ref(null)

const {
  bcvRate, partsList, clientsList, transactionsList, transactionsMeta, quotationsList,
  stats, brandsList,
  fetchParts, fetchClients, fetchTransactions, fetchQuotations,
  fetchDashboardStats, fetchBcvRate, updateBcvRate, refreshAll
} = useInventory()

const { cartItems, quoteClientName, quoteClientId, selectedPaymentMethod, paymentReference, addToCart } = usePosCart()

const { successModalVisible, successModalMessage, isErrorMessage, showSuccessModal, closeSuccessModal } = useNotifications()

const {
  isLoggedIn, currentAdminUser, currentUserObj,
  loginForm, loginError, resetMessage,
  resetModalVisible, resetPinInput,
  handleLogin, handleLogout, openResetModal, submitResetPassword, validateSession
} = useAuth()

const { hasPermission, getDefaultAllowedTab } = usePermissions()

const { isPluginEnabled } = usePlugins()
const pendingPoItems = ref(null)
const activeTab = ref(getDefaultAllowedTab())

const { 
  txDialogVisible, isSubmittingTx, newTx, 
  deleteTxModalVisible, targetTxForDelete, 
  handleAddTx, openDeleteTxModal, confirmDeleteTx, handleConvertToPos 
} = useTxActions({ activeTab })

const { 
  dialogVisible, deletePartModalVisible, targetPartForDelete, newPart, newPartMargin, onNewPartMarginInput, selectedFiles,
  handleFileChange, handleAddPart, openDeletePartModal, confirmDeletePart
} = usePartActions()

const { 
  clientDialogVisible, deleteClientModalVisible, targetClient, newClient,
  handleAddClient, openDeleteClientModal, confirmDeleteClient
} = useClientActions()

const { galleryModalVisible, currentGalleryImages, currentGalleryIndex, openGallery, prevGalleryImage, nextGalleryImage } = useGallery()
const { exportTransactionsExcel, exportPartsExcel, exportClientsExcel, downloadDatabaseBackup, downloadPartsTemplate } = useExports()
const { currentDateTime } = useClock()

const tExt = computed(() => {
  return {
    welcomeUser: 'Bienvenido',
    noPermissionMsg1: 'La cuenta (',
    noPermissionMsg2: ') no tiene permiso de acceso. Redirigiendo a su área de trabajo.',
    goToWorkspace: 'Ir a mi área de trabajo',
    dialogAddPartTitle: 'Registrar Nuevo Producto',
    placeholderOem: 'Ej: 17801-74060',
    placeholderName: 'Ej: Filtro de aire',
    placeholderCategory: 'Filtros / Suspensión',
    placeholderBrand: 'Toyota / Mack / GENERAL',
    labelCrossRef: 'Referencias Cruzadas / Notas',
    placeholderCrossRef: 'Ej: WIX: 51348 / Donaldson: P550020...',
    labelImages: 'Fotos del producto (Máx. 5)',
    placeholderClientName: 'Ej: Auto Taller Valencia C.A.',
    optRegular: 'Regular (Minorista)',
    optTaller: 'Taller (Mecánico)',
    optMayorista: 'Mayorista (Distribuidor)',
    resetPinTitle: 'Verificación de PIN',
    resetPinDesc: 'Ingrese el PIN de seguridad para restablecer la contraseña del administrador',
    resetPinPlace: 'Ingresar PIN...',
    btnConfirmReset: 'Confirmar',
    confirmDeleteQuote: 'Confirmar eliminación de cotización',
    confirmDeleteQuoteMsg: '¿Eliminar permanentemente esta cotización?',
    confirmDeletePart: 'Confirmar eliminación de repuesto',
    confirmDeleteClient: 'Confirmar eliminación de cliente',
    confirmDeleteTxTitle: 'Confirmar eliminación de transacción',
    confirmDeleteTxMsg: 'Se restaurará automáticamente el inventario.',
    toastPosExit: 'Solo tiene permisos de caja. Cerrando sesión de forma segura.',
    toastClientDeleted: '¡Cliente eliminado con éxito!',
    toastPartAdded: '¡Producto registrado con éxito!',
    toastClientAdded: '¡Cliente creado con éxito!',
    toastErrorUnknown: 'Error desconocido',
    toastServerError: '¡Error de conexión al servidor!',
    dialogAddTxTitle: 'Registrar Movimiento',
    toastTxAdded: 'Registro guardado',    labelOemNo: 'Nro. OEM',
    placeholderOem: 'Ingrese OEM',
    labelPartName: 'Nombre Producto',
    placeholderPartName: 'Ingrese nombre',
    labelQuantity: 'Cantidad',
    labelUnitPrice: 'Precio Unitario',
    labelCustomerSupplier: 'Cliente/Proveedor',
    placeholderCustomerSupplier: 'Entidad vinculada',
    permissionDenied: 'Permiso denegado',
    serverUnknownError: 'Error desconocido del servidor',

  }
})

const handleExitPos = () => {
  const role = currentUserObj.value?.role || 'staff'
  const hasBackendAccess = hasPermission('parts:view') || 
                           hasPermission('clients:view') || 
                           hasPermission('financial:view') || 
                           hasPermission('settings:manage') || 
                           hasPermission('users:manage') ||
                           role === 'admin' || 
                           role === 'super_admin'

  if (!hasBackendAccess) {
    showSuccessModal(tExt.value.toastPosExit)
    setTimeout(() => { handleLogout() }, 1500)
  } else {
    activeTab.value = getDefaultAllowedTab()
  }
}

const checkAndSwitchTab = (tab) => {
  activeTab.value = tab
}

const handleMenuClick = (key) => {
  if (key === 'dashboard') fetchDashboardStats()
  if (key === 'clients' || key === 'pos') fetchClients()
  if (key === 'quotations') fetchQuotations()
  if (key === 'transactions') {
    txCurrentTab.value = 'ALL'
    fetchTransactions({ page: 1, type: '' })
  }
}

const txCurrentTab = ref('ALL')

const txSearchQuery = ref('')
const txStartDate = ref('')
const txEndDate = ref('')

const onTransactionsChangeTab = (tab) => {
  txCurrentTab.value = tab
  fetchTransactions({ 
    page: 1, 
    type: tab === 'ALL' ? '' : tab,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value
  })
}

const onTransactionsChangePage = (page) => {
  fetchTransactions({
    page,
    type: txCurrentTab.value === 'ALL' ? '' : txCurrentTab.value,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value
  })
}

const onTransactionsSearchChange = (params) => {
  txSearchQuery.value = params.q
  txStartDate.value = params.startDate
  txEndDate.value = params.endDate
  fetchTransactions({
    page: 1,
    type: txCurrentTab.value === 'ALL' ? '' : txCurrentTab.value,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value
  })
}

const handleImportParts = async (e) => {
  const file = e.target.files[0]
  if (!file) return
  const formData = new FormData()
  formData.append('file', file)
  const res = await apiFetch('/api/import/parts', { method: 'POST', body: formData })
  if (res.ok) { fetchParts(); fetchDashboardStats(); }
}

const openDeleteModal = (q) => { targetQuote.value = q; deleteModalVisible.value = true }
const confirmDeleteQuotation = async () => {
  if (!targetQuote.value) return
  if ((await apiFetch(`/api/quotations/${targetQuote.value.id}`, { method: 'DELETE' })).ok) {
    deleteModalVisible.value = false; targetQuote.value = null; fetchQuotations()
  }
}

watch(isLoggedIn, (newVal) => {
  if (newVal) {
    activeTab.value = getDefaultAllowedTab()
    refreshAll()
  } else {
    activeTab.value = 'dashboard' 
  }
})

watch(currentUserObj, (newUser) => {
  if (isLoggedIn.value && newUser && newUser.username) {
    const defaultTab = getDefaultAllowedTab()
    if (defaultTab !== 'dashboard' || !newUser.permissions || newUser.permissions.length === 0) {
       activeTab.value = defaultTab
    }
  }
}, { deep: true })

const handleGlobalKeydown = (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    isGlobalSearchVisible.value = true
    return
  }

  if (galleryModalVisible.value) {
    if (e.key === 'Escape') { e.preventDefault(); galleryModalVisible.value = false; return; }
    if (e.key === 'ArrowLeft') { e.preventDefault(); prevGalleryImage(); return; }
    if (e.key === 'ArrowRight') { e.preventDefault(); nextGalleryImage(); return; }
  }

  if (e.key === 'Escape') {
    if (dialogVisible.value) { dialogVisible.value = false; return; }
    if (isGlobalSearchVisible.value) { isGlobalSearchVisible.value = false; return; }
  }

  if (e.key !== 'Enter') return

  if (successModalVisible.value) { e.preventDefault(); successModalVisible.value = false; return; }
  if (dialogVisible.value) {
      const tag = e.target.tagName;
      // 如果在输入框内按回车，不触发全局的保存操作（交给组件内部去计算）
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      e.preventDefault(); handleAddPart(tExt, t); return; 
    }
  if (clientDialogVisible.value) { e.preventDefault(); handleAddClient(tExt); return; }
  if (deletePartModalVisible.value) { e.preventDefault(); confirmDeletePart(); return; }
  if (deleteClientModalVisible.value) { e.preventDefault(); confirmDeleteClient(tExt); return; }
  if (deleteModalVisible.value) { e.preventDefault(); confirmDeleteQuotation(); return; }
  if (deleteTxModalVisible.value) { e.preventDefault(); confirmDeleteTx(); return; }
}

const handleGlobalSelect = ({ type, item }) => {
  if (type === 'part') {
    activeTab.value = 'parts'
    searchQuery.value = item.oem || item.name
    selectedBrand.value = 'ALL'
  } else if (type === 'client') {
    activeTab.value = 'clients'
    clientSearchQuery.value = item.name
  }
}

let _forbiddenDebounce = null
const _onForbidden = (e) => {
  clearTimeout(_forbiddenDebounce)
  _forbiddenDebounce = setTimeout(() => {
    showSuccessModal('' + (e.detail?.message || tExt.value.permissionDenied))
  }, 100)
}

const _onGlobalApiError = (e) => {
  const msg = e.detail?.message || tExt.value.serverUnknownError
  showSuccessModal('' + msg) 
}

onMounted(() => window.addEventListener('api:global-error', _onGlobalApiError))
onUnmounted(() => window.removeEventListener('api:global-error', _onGlobalApiError))

onMounted(() => window.addEventListener('auth:forbidden', _onForbidden))
onUnmounted(() => window.removeEventListener('auth:forbidden', _onForbidden))


const mainScrollRef = ref(null)
const isFabExpanded = ref(true)
const showFab = ref(false)
let lastScrollTop = 0

const handleScroll = (e) => {
  const scrollTop = e.target.scrollTop
  showFab.value = scrollTop > 200
  if (scrollTop > lastScrollTop) {
    isFabExpanded.value = false
  } else if (scrollTop < lastScrollTop) {
    isFabExpanded.value = true
  }
  lastScrollTop = scrollTop <= 0 ? 0 : scrollTop
}

const scrollToTop = () => {
  if (mainScrollRef.value) mainScrollRef.value.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(async () => {
  window.addEventListener('keydown', handleGlobalKeydown)
  if (!isLoggedIn.value) return
  if (await validateSession()) {
    refreshAll()
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
})
</script>

<style>
@media print {
  body, html, #app, .fixed, main, header, footer, nav {
    visibility: hidden !important;
    background: white !important;
    height: auto !important;
    overflow: visible !important;
  }
  
  #print-section, #print-section * {
    visibility: visible !important;
  }

  #print-section {
    position: absolute !important;
    left: 0 !important;
    top: 0 !important;
    width: 80mm !important;
    margin: 0 !important;
    padding: 2mm !important;
    display: block !important;
    font-family: 'Courier New', Courier, monospace !important;
    font-size: 12px !important;
    color: #000 !important;
  }

  @page {
    size: auto;
    margin: 0mm; 
  }
}
</style>