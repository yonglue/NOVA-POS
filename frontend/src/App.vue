<!-- src/App.vue -->
<template>
  <!-- 优先级 1：只要未登录，无论 PC 还是移动端，一律显示登录页 -->
  <LoginView v-if="!isLoggedIn" />

  <!-- 优先级 2：已登录 且 是移动端 -->
  <MobileLayout v-else-if="isMobile" />

  <!-- 优先级 3：已登录 且 是 PC 端 -->
  <div
    v-else
    class="h-screen w-screen overflow-hidden bg-surface-raised text-primary transition-colors duration-300"
  >
    <div
      class="flex flex-col md:flex-row h-full w-full overflow-hidden bg-surface-raised text-primary"
    >
      <Sidebar
        v-model:is-collapsed="isSidebarCollapsed"
        v-if="activeTab !== 'pos'"
        :activeTab="activeTab"
        :mobileMenuOpen="mobileMenuOpen"
        :currentDateTime="currentDateTime"
        @update:isCollapsed="isSidebarCollapsed = $event"
        @update:is-collapsed="isSidebarCollapsed = $event"
        @update:activeTab="handleTabChange"
        @update:mobileMenuOpen="mobileMenuOpen = $event"
        @menu-click="handleMenuClick"
       />

      <!-- 右侧主工作区 -->
      <div class="flex-1 flex flex-col min-w-0 overflow-hidden">
        <header
          v-if="activeTab !== 'pos'"
          class="h-16 bg-surface/30 /30 backdrop-blur-md border-b border-line/20 /20 px-6 flex items-center justify-between shrink-0 z-10 transition-all"
        >
          <div class="flex items-center space-x-4">
            <button
              @click="mobileMenuOpen = !mobileMenuOpen"
              class="md:hidden p-2 text-secondary hover:bg-accent/10 dark:bg-accent/20 rounded-xl transition-colors cursor-pointer"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                class="w-5 h-5"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M4 6h16M4 12h16M4 18h16"
                />
              </svg>
            </button>
            <!-- 🚨 全局页面动态标题 -->
            <div class="flex flex-col justify-center">
              <h1 class="text-xl font-black text-primary leading-tight">
                {{ currentPageMeta.title }}
              </h1>
              <p class="text-[11px] text-muted mt-0.5 hidden sm:block">
                {{ currentPageMeta.desc }}
              </p>
            </div>
          </div>

          <!-- 右上角模块与图标 (顺序：BCV -> 语言 -> 主题 -> 用户 -> 退出 -> 离线指示) -->
          <div class="flex items-center gap-3 h-full">
            <!-- 1. BCV 汇率 -->
            <div class="hidden sm:flex items-center gap-1.5 px-2">
              <span
                class="text-muted text-[11px] font-bold tracking-wider uppercase"
                >BCV</span
              >
              <span class="text-primary font-bold font-mono text-sm">{{
                bcvRate
              }}</span>
            </div>

            <div class="h-4 w-[1px] bg-slate-200/40 /40"></div>

            <div class="flex items-center gap-2">
              <!-- 2. 语言切换（国旗 + 语言全称） -->
              <div
                class="relative flex items-center h-8 rounded-lg hover:bg-surface-raised transition-colors text-muted hover:text-primary"
                title="Language"
              >
                <!-- 显示层：国旗 + 文字 -->
                <div class="flex items-center gap-2 pl-2 pr-6 pointer-events-none">
                  <span class="text-[15px] leading-none">{{ langFlags[currentLang] }}</span>
                  <span class="text-[11px] font-bold uppercase tracking-wider">{{ langLabels[currentLang] }}</span>
                </div>

                <!-- 交互层：全透明的 select 盖在最上面 -->
                <select
                  :value="currentLang"
                  @change="setLanguage($event.target.value)"
                  class="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                >
                  <option value="es">🇪🇸 Español</option>
                  <option value="zh">🇨🇳 中文</option>
                  <option value="en">🇺🇸 English</option>
                </select>

                <!-- 下拉箭头 -->
                <svg
                  class="pointer-events-none absolute right-1.5 w-3 h-3 opacity-60"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  stroke-width="2.5"
                >
                  <path
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    d="M19 9l-7 7-7-7"
                  />
                </svg>
              </div>
              <!-- 3. 主题切换 -->
              <div
                class="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-surface/50 hover:bg-surface-raised/50 transition-colors cursor-pointer text-muted hover:text-primary dark:hover:text-slate-200 [&>button]:!w-full [&>button]:!h-full [&>button]:!p-0 [&>button]:!bg-transparent [&>button]:!border-0 [&>button]:!shadow-none [&>button>svg]:!w-4 [&>button>svg]:!h-4"
                title="Theme"
              >
                <ThemeSwitcher />
              </div>
            </div>

            <!-- 4. 用户头像与名称 -->
            <div
              class="flex items-center gap-2 pl-3 border-l border-line/40 /40 h-5"
            >
              <div
                class="relative flex items-center justify-center w-7 h-7 rounded-full bg-accent text-white font-bold text-xs uppercase shadow-sm cursor-default"
                title="User"
              >
                {{
                  currentUserObj?.username
                    ? currentUserObj?.username.charAt(0)
                    : "U"
                }}
                <span
                  class="absolute bottom-0 right-0 w-2 h-2 bg-emerald-500 ring-2 ring-white dark:ring-slate-900 rounded-full"
                ></span>
              </div>
              <span class="text-xs font-bold text-primary cursor-default">{{
                currentUserObj?.username
              }}</span>
            </div>

            <!-- 修改密码按钮 -->
            <button
              @click="showChangePwd = true"
              class="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-amber-500/10 text-muted hover:text-amber-600 dark:text-amber-500 dark:text-amber-500 dark:hover:text-amber-400 transition-colors cursor-pointer"
              :title="t.app_extra.changePasswordTitle"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                class="w-4 h-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                stroke-width="2"
              >
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z"
                />
              </svg>
            </button>

            <!-- 5. 退出登录按钮 -->
            <button
              @click="handleLogout"
              class="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-rose-500/10 text-muted hover:text-rose-600 dark:text-rose-400 dark:text-rose-400 dark:hover:text-rose-400 dark:text-rose-500 transition-colors cursor-pointer"
              :title="$tv('Cerrar Sesión')"
            >
              <svg
                xmlns="http://www.w3.org/2000/svg"
                class="w-4 h-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                stroke-width="2"
              >
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"
                />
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

        <main
          ref="mainScrollRef"
          class="flex-1 overflow-y-auto p-4 md:p-8 space-y-6"
          @scroll="handleScroll"
        >
          <DashboardView
            v-if="activeTab === 'dashboard'"
            :stats="stats"
            :bcvRate="bcvRate"
            @navigate="(tab) => checkAndSwitchTab(tab)"
          />
          <FinancialView
            v-else-if="
              activeTab === 'financial' && hasPermission('financial:view')
            "
          />
          <GastosView
            v-else-if="
              activeTab === 'expenses' && hasPermission('financial:view')
            "
          />
          <StaffManagementView
            v-else-if="activeTab === 'staff' && hasPermission('users:manage')"
          />
          <AuditLogsView
            v-else-if="
              activeTab === 'audit_logs' && hasPermission('users:manage')
            "
          />
          <CashRegisterView
            v-else-if="
              activeTab === 'cash_register' && hasPermission('shift:report')
            "
          />

          <ProductInventoryView
            @update:dirty="partsIsDirty = $event"
            v-else-if="
              activeTab === 'parts' &&
              isPluginEnabled('auto_parts') &&
              (hasPermission('parts:view') ||
                hasPermission('transactions:history'))
            "
            :partsList="partsList"
            v-model:searchQuery="searchQuery"
            v-model:selectedBrand="selectedBrand"
            :brandsList="brandsList"
            :bcvRate="bcvRate"
            @open-add-modal="dialogVisible = true"
            @open-gallery="openGallery"
            @delete-part="openDeletePartModal"
            @refresh-data="fetchParts"
            :transactionsList="transactionsList"
            :transactionsMeta="transactionsMeta"
            @export-transactions="handleExportTransactions"
            @open-tx-modal="txDialogVisible = true"
            @delete-tx="openDeleteTxModal"
            @change-tab="onTransactionsChangeTab"
            @change-page="onTransactionsChangePage"
            @search-change="onTransactionsSearchChange"
            @load-transactions="loadInventoryTransactions"
          />

          <QuotationListView v-if="activeTab === 'quotations'" @change-tab="handleTabChange" />
        <ClientsView
            v-else-if="activeTab === 'clients' && hasPermission('clients:view')"
            :clientsList="clientsList"
            v-model:clientSearchQuery="clientSearchQuery"
            @export-clients="exportClientsExcel"
            @open-add-client="clientDialogVisible = true"
            @delete-client="openDeleteClientModal"
            @refresh-data="fetchClients"
          />

          <PurchaseOrdersView
            v-else-if="
              activeTab === 'procurement' && hasPermission('procurement:view')
            "
            @navigate="checkAndSwitchTab"
          />

          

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
            @generate-quote="
              fetchTransactions();
              fetchParts();
              fetchDashboardStats();
              fetchClients();
            "
            @exit-pos="handleExitPos"
            @clear-cart="cartItems = []"
            @refresh-clients="fetchClients"
          />

          <BackupView
            v-else-if="
              activeTab === 'backup' && hasPermission('settings:manage')
            "
            @export-parts="exportPartsExcel"
            @import-parts="handleImportParts"
            @export-clients="exportClientsExcel"
            @download-db="downloadDatabaseBackup"
          />

          <!-- FmcgWalletView 已停用 -->
          <!-- 
          <FmcgWalletView
            v-else-if="
              activeTab === 'fmcg_wallet' &&
              isPluginEnabled('fmcg') &&
              hasPermission('financial:view')
            "
          /> 
          -->
        </main>

        <Transition name="fade">
          <button
            v-if="showFab"
            @click="scrollToTop"
            class="fixed bottom-10 right-8 z-40 bg-accent hover:bg-accent-hover text-white shadow-sm flex items-center justify-center overflow-hidden transition-all duration-300 ease-in-out cursor-pointer active:scale-95 group"
            :class="
              isFabExpanded
                ? 'w-32 h-12 rounded-xl px-4'
                : 'w-12 h-12 rounded-full'
            "
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              class="w-5 h-5 shrink-0 transition-transform duration-300 group-hover:-translate-y-1"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="3"
                d="M5 10l7-7m0 0l7 7m-7-7v18"
              />
            </svg>
            <span
              class="whitespace-nowrap font-bold text-sm ml-2 transition-all duration-300"
              :class="
                isFabExpanded
                  ? 'opacity-100 translate-x-0 w-auto'
                  : 'opacity-0 translate-x-4 w-0'
              "
              >{{ "Volver arriba" }}</span
            >
          </button>
        </Transition>
      </div>
    </div>

    <!-- 手工录入进销存单据抽屉 -->
    <SideDrawer
      :overlay="false"
      :visible="txDialogVisible"
      title="Registrar Movimiento"
      icon="Nota"
      @close="txDialogVisible = false"
    >
      <template #header-actions>
        <div class="flex items-center gap-2 mr-2">
          <button
            @click.stop="txDialogVisible = false"
            class="px-4 py-1.5 bg-surface-muted hover:bg-slate-200 text-secondary rounded-lg text-xs font-bold transition-colors cursor-pointer"
          >
            {{ t.common.cancel }}
          </button>
          <button
            @click.stop="handleAddTx"
            :disabled="isSubmittingTx"
            class="px-4 py-1.5 bg-accent hover:bg-accent-hover text-white rounded-lg text-xs font-bold shadow-sm transition-all cursor-pointer disabled:opacity-50"
          >
            {{ isSubmittingTx ? "..." : t.common.save }}
          </button>
        </div>
      </template>

      <div class="p-6">
        <form @submit.prevent="handleAddTx" class="space-y-4">
          <BaseInput
            v-model="newTx.part_oem"
            :label="tExt.labelOemNo"
            :placeholder="tExt.placeholderOem"
          />
          <BaseInput
            v-model="newTx.part_name"
            :label="tExt.labelPartName"
            :placeholder="tExt.placeholderPartName"
          />
          <BaseInput
            v-model.number="newTx.quantity"
            type="number"
            min="1"
            :label="tExt.labelQuantity"
          />
          <BaseInput
            v-model.number="newTx.unit_price"
            type="number"
            step="0.01"
            min="0"
            :label="tExt.labelUnitPrice"
          />
          <BaseInput
            v-model="newTx.customer_or_supplier"
            :label="tExt.labelCustomerSupplier"
            :placeholder="tExt.placeholderCustomerSupplier"
          />
        </form>
      </div>
    </SideDrawer>

    <!-- 新增客户弹窗 -->
    <div
      v-if="clientDialogVisible"
      class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-4"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-lg w-full overflow-hidden border border-line"
      >
        <div class="px-6 py-5 border-b border-line">
          <h3 class="font-bold text-base text-primary">
            {{ t.clients.addBtn }}
          </h3>
        </div>
        <div class="p-6 space-y-4">
          <div class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model="newClient.name"
              :label="$tv('Nombre (Contacto)')"
              :placeholder="$tv('Ej: Juan Pérez')"
            />
            <BaseInput
              v-model="newClient.store_name"
              :label="'Tienda'"
              :placeholder="$tv('Ej: Empresa Ejemplo C.A.')"
            />
          </div>

          <div class="grid grid-cols-2 gap-4">
            <BaseSelect
              v-model="newClient.client_type"
              :label="t.clients.colType"
              :options="[
                { label: tExt.optRegular, value: 'Regular' },
                { label: tExt.optMayorista, value: 'Mayorista' },
              ]"
            />
            <BaseInput
              v-model="newClient.phone"
              :label="t.clients.colPhone"
              placeholder="+58 412..."
            />
          </div>

          <div class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model="newClient.address"
              :label="t.clients.colAddress"
              placeholder="Caracas / Valencia"
            />
            <BaseInput
              v-model="newClient.rif_or_cedula"
              :label="t.clients.colRif"
              placeholder="J-31234567-8"
            />
          </div>

          <div class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model.number="newClient.credit_limit"
              type="number"
              :label="$tv('Límite de Crédito (USD)')"
              placeholder="500.00"
            />
            <BaseInput
              v-model.number="newClient.payment_terms"
              type="number"
              :label="$tv('Plazo (Días)')"
              placeholder="30"
            />
          </div>
        </div>

        <div
          class="px-6 py-4 bg-surface-raised border-t border-line flex justify-end gap-3"
        >
          <button
            @click="clientDialogVisible = false"
            class="px-4 py-2 rounded-xl text-sm font-medium text-secondary hover:bg-slate-200/60 hover:bg-surface-raised transition-colors"
          >
            {{ t.common.cancel }}
          </button>
          <button
            @click="handleAddClient(tExt)"
            class="px-5 py-2 rounded-xl text-sm font-medium bg-accent text-white hover:bg-accent-hover shadow-md"
          >
            {{ t.common.save }}
          </button>
        </div>
      </div>
    </div>

    <!-- 安全密钥验证弹窗 -->
    <div
      v-if="resetModalVisible"
      class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-4"
    >
      <div
        class="erp-modal-content bg-surface rounded-xl shadow-2xl max-w-sm w-full overflow-hidden border border-line/60 /60 p-6 flex flex-col gap-4"
      >
        <div class="text-center space-y-1.5">
          <div
            class="w-12 h-12 rounded-xl bg-amber-500 mx-auto flex items-center justify-center text-white shadow-sm"
          ></div>
          <h3 class="font-bold text-base text-primary">
            {{ tExt.resetPinTitle }}
          </h3>
          <p class="text-xs text-muted">{{ tExt.resetPinDesc }}</p>
        </div>

        <BaseInput
          v-model="resetPinInput"
          type="password"
          :placeholder="tExt.resetPinPlace"
          @keyup.enter="submitResetPassword"
        />

        <div class="flex gap-3 pt-1">
          <button
            @click="resetModalVisible = false"
            class="flex-1 px-4 py-2.5 rounded-xl text-xs font-semibold bg-surface-muted text-secondary hover:bg-slate-200 transition-colors"
          >
            {{ t.common.cancel }}
          </button>
          <button
            @click="submitResetPassword"
            class="flex-1 px-4 py-2.5 rounded-xl text-xs font-semibold bg-amber-600 text-white hover:bg-amber-700 shadow-md transition-colors"
          >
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

  </div>
  <UpdateBanner :visible="isLoggedIn" />
  <ChangePasswordModal v-model="showChangePwd" />

  <!-- 全局轻提示 -->
  <GlobalToast v-if="toastMessage" :message="toastMessage" :type="toastType" />
</template>

<script setup>
// 🚨 页面标题映射表
const pageTitles = {
  dashboard: { title: 'Resumen', desc: 'Visión general del negocio.' },
  financial: { title: 'Finanzas', desc: 'Gestión de ingresos y gastos.' },
  expenses: { title: 'Gastos', desc: 'Registro de gastos operativos.' },
  parts: { title: 'Inventario', desc: 'Gestiona los productos, existencias y movimientos.' },
  procurement: { title: 'Compras', desc: 'Gestión de proveedores y órdenes de compra.' },
  clients: { title: 'Clientes', desc: 'Directorio de clientes y cuentas por cobrar.' },
  pos: { title: 'Caja (POS)', desc: 'Punto de venta.' },
  cash_register: { title: 'Cierre de Caja', desc: 'Arqueo y cierre de turno.' },
  audit_logs: { title: 'Auditoría', desc: 'Registro de acciones del sistema.' },
  staff: { title: 'Personal', desc: 'Gestión de empleados y permisos.' },
  backup: { title: 'Respaldos', desc: 'Copia de seguridad de la base de datos.' },
  // fmcg_wallet: { title: 'Monedero FMCG', desc: 'Gestión de billetera o monedero.' },
  quotations: { title: 'Cotizaciones', desc: 'Gestión de cotizaciones y presupuestos.' }
}
const currentPageMeta = computed(() => localize(pageTitles[activeTab.value] || { title: 'TOS ERP', desc: '' }));

import GlobalToast from "./components/ui/GlobalToast.vue";

const ChangePasswordModal = defineAsyncComponent(() => import("./components/ChangePasswordModal.vue"));
const showChangePwd = ref(false);

import { FileText, Lock, Plus, XCircle } from "lucide-vue-next";

import BaseInput from "./components/ui/BaseInput.vue";
import BaseSelect from "./components/ui/BaseSelect.vue";
import {
  ref,
  computed,
  defineAsyncComponent,
  onMounted,
  onUnmounted,
  watch,
} from "vue";
import { useTheme } from "./composables/useTheme";

useTheme();

const isMobile = ref(window.innerWidth < 768);
const updateIsMobile = () => {
  isMobile.value = window.innerWidth < 768;
};
onMounted(() => window.addEventListener("resize", updateIsMobile));
onUnmounted(() => window.removeEventListener("resize", updateIsMobile));

const StaffManagementView = defineAsyncComponent(
  () => import("./components/StaffManagementView.vue"),
);
const CashRegisterView = defineAsyncComponent(
  () => import("./components/CashRegisterView.vue"),
);
const FmcgWalletView = defineAsyncComponent(
  () => import("./components/FmcgWalletView.vue"),
);
import OfflineIndicator from "./components/OfflineIndicator.vue";
import { setOfflineEnqueue } from "./utils/api";
import { enqueueToOffline } from "./composables/useOfflineQueue";

setOfflineEnqueue(enqueueToOffline);
import { useI18n, localize } from "./composables/useI18n";

const Sidebar = defineAsyncComponent(() => import("./components/Sidebar.vue"));
const SideDrawer = defineAsyncComponent(() => import("./components/SideDrawer.vue"));
import ThemeSwitcher from "./components/ThemeSwitcher.vue";
const LoginView = defineAsyncComponent(() => import("./components/LoginView.vue"));
const ConfirmDialog = defineAsyncComponent(() => import("./components/ConfirmDialog.vue"));
const ImageGalleryModal = defineAsyncComponent(() => import("./components/ImageGalleryModal.vue"));
import GlobalSearchModal from "./components/GlobalSearchModal.vue";
const MobileLayout = defineAsyncComponent(() => import("./mobile/MobileLayout.vue"));

const DashboardView = defineAsyncComponent(
  () => import("./components/DashboardView.vue"),
);
const FinancialView = defineAsyncComponent(
  () => import("./components/FinancialView.vue"),
);
const ProductInventoryView = defineAsyncComponent(
  () => import("./components/ProductInventoryView.vue"),
);
const QuotationListView = defineAsyncComponent(
  () => import("./components/QuotationListView.vue"),
);

const ClientsView = defineAsyncComponent(
  () => import("./components/ClientsView.vue"),
);
const PosView = defineAsyncComponent(() => import("./components/PosView.vue"));
const BackupView = defineAsyncComponent(
  () => import("./components/BackupView.vue"),
);
const AuditLogsView = defineAsyncComponent(
  () => import("./components/AuditLogsView.vue"),
);
const PurchaseOrdersView = defineAsyncComponent(
  () => import("./components/ProcurementCenterView.vue"),
);

const GastosView = defineAsyncComponent(
  () => import("./components/GastosView.vue"),
);

import { apiFetch, apiUrl } from "./utils/api";
import { useExports } from "./composables/useExports";
import { usePlugins } from "./composables/usePlugins";
import { useTxActions } from "./composables/useTxActions";
import { usePartActions } from "./composables/usePartActions";
import { useClientActions } from "./composables/useClientActions";
import { useAuth } from "./composables/useAuth";
import { usePermissions } from "./composables/usePermissions";
import { useNotifications } from "./composables/useNotifications";
const { toastMessage, toastType , showToast} = useNotifications();
import { useInventory } from "./composables/useInventory";
import { usePosCart } from "./composables/usePosCart";
import { useClock } from "./composables/useClock";
import { useGallery } from "./composables/useGallery";
import UpdateBanner from "./components/UpdateBanner.vue";

const { t, currentLang, setLanguage } = useI18n();

const langFlags = { es: "🇪🇸", zh: "🇨🇳", en: "🇺🇸" };
const langLabels = { es: "Español", zh: "中文", en: "English" };

const mobileMenuOpen = ref(false);
const isSidebarCollapsed = ref(false);
const searchQuery = ref("");
const clientSearchQuery = ref("");
const selectedBrand = ref("ALL");
const isGlobalSearchVisible = ref(false);
const partsIsDirty = ref(false);
const pendingTab = ref(null);
const globalUnsavedModalVisible = ref(false);
const deleteModalVisible = ref(false);
const targetQuote = ref(null);

const {
  bcvRate,
  partsList,
  clientsList,
  transactionsList,
  transactionsMeta,
  quotationsList,
  stats,
  brandsList,
  fetchParts,
  fetchClients,
  fetchTransactions,
  fetchQuotations,
  fetchDashboardStats,
  fetchBcvRate,
  updateBcvRate,
  refreshAll,
} = useInventory();

const {
  cartItems,
  quoteClientName,
  quoteClientId,
  selectedPaymentMethod,
  paymentReference,
  addToCart,
} = usePosCart();

const {
  
  
  
  
  
} = useNotifications();

const {
  isLoggedIn,
  currentAdminUser,
  currentUserObj,
  loginForm,
  loginError,
  resetMessage,
  resetModalVisible,
  resetPinInput,
  handleLogin,
  handleLogout,
  openResetModal,
  submitResetPassword,
  validateSession,
} = useAuth();

const { hasPermission, getDefaultAllowedTab } = usePermissions();

const { isPluginEnabled } = usePlugins();
const activeTab = ref(getDefaultAllowedTab());

const {
  txDialogVisible,
  isSubmittingTx,
  newTx,
  deleteTxModalVisible,
  targetTxForDelete,
  handleAddTx,
  openDeleteTxModal,
  confirmDeleteTx,
  handleConvertToPos,
} = useTxActions({ activeTab });

const {
  dialogVisible,
  deletePartModalVisible,
  targetPartForDelete,
  newPart,
  newPartMargin,
  onNewPartMarginInput,
  selectedFiles,
  handleFileChange,
  handleAddPart,
  openDeletePartModal,
  confirmDeletePart,
} = usePartActions();

const {
  clientDialogVisible,
  deleteClientModalVisible,
  targetClient,
  newClient,
  handleAddClient,
  openDeleteClientModal,
  confirmDeleteClient,
} = useClientActions();

const {
  galleryModalVisible,
  currentGalleryImages,
  currentGalleryIndex,
  openGallery,
  prevGalleryImage,
  nextGalleryImage,
} = useGallery();
const {
  exportTransactionsExcel,
  exportPartsExcel,
  exportClientsExcel,
  downloadDatabaseBackup,
  downloadPartsTemplate,
} = useExports();

// 🌟 包装导出函数，自动带上当前流水页的搜索条件
const handleExportTransactions = (filters = {}) => {
  exportTransactionsExcel(filters);
};
const { currentDateTime } = useClock();

const tExt = computed(() => {
  return localize({
    welcomeUser: "Bienvenido",
    noPermissionMsg1: "La cuenta (",
    noPermissionMsg2:
      ") no tiene permiso de acceso. Redirigiendo a su área de trabajo.",
    goToWorkspace: "Ir a mi área de trabajo",
    dialogAddPartTitle: "Registrar Nuevo Producto",
    placeholderOem: "Ej: ABC-12345",
    placeholderName: "Ej: Producto de ejemplo",
    placeholderCategory: "Categoría A / Categoría B",
    placeholderBrand: "Marca A / Marca B / Genérica",
    labelCrossRef: "Referencias Cruzadas / Notas",
    placeholderCrossRef: "Ej: REF-001 / REF-002...",
    labelImages: "Fotos del producto (Máx. 5)",
    placeholderClientName: "Ej: Empresa Ejemplo C.A.",
    optRegular: "Regular (Minorista)",
    optMayorista: "Mayorista (Distribuidor)",
    resetPinTitle: "Verificación de PIN",
    resetPinDesc:
      "Ingrese el PIN de seguridad para restablecer la contraseña del administrador",
    resetPinPlace: "Ingresar PIN...",
    btnConfirmReset: "Confirmar",
    confirmDeleteQuote: "Confirmar eliminación de cotización",
    confirmDeleteQuoteMsg: "¿Eliminar permanentemente esta cotización?",
    confirmDeletePart: "Confirmar eliminación de producto",
    confirmDeleteClient: "Confirmar eliminación de cliente",
    confirmDeleteTxTitle: "Confirmar eliminación de transacción",
    confirmDeleteTxMsg: "Se restaurará automáticamente el inventario.",
    toastPosExit:
      "Solo tiene permisos de caja. Cerrando sesión de forma segura.",
    toastClientDeleted: "¡Cliente eliminado con éxito!",
    toastPartAdded: "¡Producto registrado con éxito!",
    toastClientAdded: "¡Cliente creado con éxito!",
    toastErrorUnknown: "Error desconocido",
    toastServerError: "¡Error de conexión al servidor!",
    dialogAddTxTitle: "Registrar Movimiento",
    toastTxAdded: "Registro guardado",
    labelOemNo: "Nro. OEM",
    placeholderOem: "Ingrese OEM",
    labelPartName: "Nombre Producto",
    placeholderPartName: "Ingrese nombre",
    labelQuantity: "Cantidad",
    labelUnitPrice: "Precio Unitario",
    labelCustomerSupplier: "Cliente/Proveedor",
    placeholderCustomerSupplier: "Entidad vinculada",
    permissionDenied: "Permiso denegado",
    serverUnknownError: "Error desconocido del servidor",
  });
});

const handleExitPos = () => {
  const role = currentUserObj.value?.role || "staff";
  const hasBackendAccess =
    hasPermission("parts:view") ||
    hasPermission("clients:view") ||
    hasPermission("financial:view") ||
    hasPermission("settings:manage") ||
    hasPermission("users:manage") ||
    role === "admin" ||
    role === "super_admin";

  if (!hasBackendAccess) {
    showToast(tExt.value.toastPosExit);
    setTimeout(() => {
      handleLogout();
    }, 1500);
  } else {
    activeTab.value = getDefaultAllowedTab();
  }
};

const checkAndSwitchTab = (tab) => {
  activeTab.value = tab;
};

const handleTabChange = (newTab) => {
  if (activeTab.value === "parts" && partsIsDirty.value && newTab !== "parts") {
    pendingTab.value = newTab;
    globalUnsavedModalVisible.value = true;
    return;
  }
  activeTab.value = newTab;
};

const handleMenuClick = (key) => {
  if (activeTab.value === "parts" && partsIsDirty.value && key !== "parts") {
    pendingTab.value = key;
    globalUnsavedModalVisible.value = true;
    return;
  }
  if (key === "dashboard") fetchDashboardStats();
  if (key === "clients" || key === "pos") fetchClients();
  if (key === "quotations") fetchQuotations();
  if (key === "transactions") {
    txCurrentTab.value = "ALL";
    fetchTransactions({ page: 1, type: "" });
  }
};

const txCurrentTab = ref("ALL");

const txSearchQuery = ref("");
const txStartDate = ref("");
const txMinAmount = ref("");
const txMaxAmount = ref("");
const txEndDate = ref("");

const onTransactionsChangeTab = (tab) => {
  txCurrentTab.value = tab;
  fetchTransactions({
    page: 1,
    type: tab === "ALL" ? "" : tab,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value,
  });
};

const onTransactionsChangePage = (page) => {
  fetchTransactions({
    page,
    type: txCurrentTab.value === "ALL" ? "" : txCurrentTab.value,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value,
  });
};

const onTransactionsSearchChange = (params) => {
  txSearchQuery.value = params.q;
  txStartDate.value = params.startDate;
  txEndDate.value = params.endDate;
  fetchTransactions({
    page: 1,
    type: txCurrentTab.value === "ALL" ? "" : txCurrentTab.value,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value,
  });
};

const loadInventoryTransactions = () => {
  txCurrentTab.value = "ALL";
  fetchTransactions({ page: 1, type: "" });
};

const handleImportParts = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const formData = new FormData();
  formData.append("file", file);
  const res = await apiFetch("/api/import/parts", {
    method: "POST",
    body: formData,
  });
  if (res.ok) {
    fetchParts();
    fetchDashboardStats();
  }
};

const openDeleteModal = (q) => {
  targetQuote.value = q;
  deleteModalVisible.value = true;
};
const confirmDeleteQuotation = async () => {
  if (!targetQuote.value) return;
  if (
    (
      await apiFetch(`/api/quotations/${targetQuote.value.id}`, {
        method: "DELETE",
      })
    ).ok
  ) {
    deleteModalVisible.value = false;
    targetQuote.value = null;
    fetchQuotations();
  }
};

watch(isLoggedIn, (newVal) => {
  if (newVal) {
    activeTab.value = getDefaultAllowedTab();
    refreshAll();
  } else {
    activeTab.value = "dashboard";
  }
});

watch(
  currentUserObj,
  (newUser) => {
    if (isLoggedIn.value && newUser && newUser.username) {
      const defaultTab = getDefaultAllowedTab();
      if (
        defaultTab !== "dashboard" ||
        !newUser.permissions ||
        newUser.permissions.length === 0
      ) {
        activeTab.value = defaultTab;
      }
    }
  },
  { deep: true },
);

const handleGlobalSelect = ({ type, item }) => {
  if (type === "part") {
    activeTab.value = "parts";
    searchQuery.value = item.oem || item.name;
    selectedBrand.value = "ALL";
  } else if (type === "client") {
    activeTab.value = "clients";
    clientSearchQuery.value = item.name;
  }
};

let _forbiddenDebounce = null;
const _onForbidden = (e) => {
  clearTimeout(_forbiddenDebounce);
  _forbiddenDebounce = setTimeout(() => {
    showToast("" + (e.detail?.message || tExt.value.permissionDenied));
  }, 100);
};

const _onGlobalApiError = (e) => {
  const msg = e.detail?.message || tExt.value.serverUnknownError;
  showToast("" + msg);
};

onMounted(() => window.addEventListener("api:global-error", _onGlobalApiError));
onUnmounted(() =>
  window.removeEventListener("api:global-error", _onGlobalApiError),
);

onMounted(() => window.addEventListener("auth:forbidden", _onForbidden));
onUnmounted(() => window.removeEventListener("auth:forbidden", _onForbidden));

const mainScrollRef = ref(null);
const isFabExpanded = ref(true);
const showFab = ref(false);
let lastScrollTop = 0;

const handleScroll = (e) => {
  const scrollTop = e.target.scrollTop;
  showFab.value = scrollTop > 200;
  if (scrollTop > lastScrollTop) {
    isFabExpanded.value = false;
  } else if (scrollTop < lastScrollTop) {
    isFabExpanded.value = true;
  }
  lastScrollTop = scrollTop <= 0 ? 0 : scrollTop;
};

const scrollToTop = () => {
  if (mainScrollRef.value)
    mainScrollRef.value.scrollTo({ top: 0, behavior: "smooth" });
};

onMounted(async () => {
  window.addEventListener("keydown", handleGlobalKeydown);
  if (!isLoggedIn.value) return;
  if (await validateSession()) {
    refreshAll();
  }
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleGlobalKeydown);
});

// ================= 全局抽屉监听 (针对手工录入进销存) =================
const handleGlobalClick = (e) => {
  if (!txDialogVisible.value) return;
  // 点击抽屉内部、按钮、输入框不关闭
  if (e.target.closest("#side-drawer-panel")) return;
  if (
    e.target.closest("button") ||
    e.target.closest("input") ||
    e.target.closest("select")
  )
    return;

  txDialogVisible.value = false;
};

const handleGlobalKeydown = (e) => {
  if (e.key === "Escape" && txDialogVisible.value) {
    txDialogVisible.value = false;
  }
};

onMounted(() => {
  document.addEventListener("mousedown", handleGlobalClick);
  window.addEventListener("keydown", handleGlobalKeydown);
});

onUnmounted(() => {
  document.removeEventListener("mousedown", handleGlobalClick);
  window.removeEventListener("keydown", handleGlobalKeydown);
});
// ====================================================================
</script>

<style>
@media print {
  body,
  html,
  #app,
  .fixed,
  main,
  header,
  footer,
  nav {
    visibility: hidden !important;
    background: white !important;
    height: auto !important;
    overflow: visible !important;
  }

  #print-section,
  #print-section * {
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
    font-family: "Courier New", Courier, monospace !important;
    font-size: 12px !important;
    color: #000 !important;
  }

  @page {
    size: auto;
    margin: 0mm;
  }
}
</style>
