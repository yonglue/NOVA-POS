<!-- src/App.vue -->
<template>
  <!-- 优先级 1：只要未登录，无论 PC 还是移动端，一律显示登录页 -->
  <LoginView v-if="!isLoggedIn" />

  <!-- 优先级 2：已登录 且 是移动端 -->
  <MobileLayout v-else-if="isMobile" />

  <!-- 优先级 3：已登录 且 是 PC 端 -->
  <div
    v-else
    class="h-screen w-screen overflow-hidden bg-surface-raised text-primary transition-colors duration-300 flex flex-col"
  >
    <LicenseStatusBar />
    <div
      class="flex flex-col md:flex-row flex-1 min-h-0 w-full overflow-hidden bg-surface-raised text-primary"
    >
      <Sidebar
        v-model:is-collapsed="isSidebarCollapsed"
        v-if="!isPosTab"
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
          v-if="!isPosTab"
          class="h-16 bg-surface/30 backdrop-blur-md border-b border-line/20 px-4 md:px-6 xl:px-8 flex items-center justify-between shrink-0 z-40 transition-all"
        >
          <div class="flex min-w-0 flex-1 items-center gap-4">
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
            <div class="flex min-w-0 flex-col justify-center">
              <h1 class="erp-page-title truncate">
                {{ currentPageMeta.title }}
              </h1>
            </div>
          </div>

          <!-- 右上角模块与图标 -->
          <div class="flex shrink-0 items-center gap-2.5 h-full">
            <!-- 1. BCV 汇率：银行图标 + 数值 -->
            <div
              class="hidden xl:flex h-10 shrink-0 items-center gap-2 rounded-lg border border-line bg-surface px-3 shadow-sm"
              :title="$tv('Tasa BCV')"
            >
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent">
                <Landmark :size="15" :stroke-width="2" />
              </span>
              <span class="text-[10px] font-bold uppercase tracking-[0.1em] text-muted">BCV</span>
              <span class="font-mono text-[13px] font-bold text-primary tabular-nums">{{ formattedBcvRate }}</span>
              <span class="text-[9px] font-bold uppercase tracking-[0.08em] text-muted">Bs/USD</span>
            </div>

            <div class="hidden xl:block h-6 w-px bg-line/60"></div>

            <div class="flex shrink-0 items-center gap-2">
              <!-- 2. 语言切换 -->
              <LanguageSwitcher />
              <!-- 3. 主题切换（三段式） -->
              <ThemeSwitcher />
            </div>

            <div class="hidden sm:block h-6 w-px bg-line/60"></div>

            <!-- 4. 用户头像与名称 -->
            <div
              class="hidden min-[1180px]:flex h-10 shrink-0 items-center gap-2 rounded-lg border border-line bg-surface px-2 shadow-sm cursor-default"
              :title="$tv('Nombre de usuario')"
            >
              <div
                class="relative flex items-center justify-center w-7 h-7 rounded-md bg-accent text-white font-black text-[11px] uppercase shrink-0"
              >
                {{
                  currentUserObj?.username
                    ? currentUserObj?.username.charAt(0)
                    : "U"
                }}
                <span
                  class="absolute -bottom-0.5 -right-0.5 w-1.5 h-1.5 bg-success ring-2 ring-surface rounded-full"
                ></span>
              </div>
              <div class="w-[110px] shrink-0 leading-tight">
                <span class="block truncate text-[9px] font-extrabold uppercase tracking-wider text-muted">
                  {{ currentRoleLabel }}
                </span>
                <span class="mt-0.5 block truncate text-xs font-bold text-primary">
                  {{ currentUserObj?.username }}
                </span>
              </div>
            </div>

            <!-- 5. 右上角菜单：退出登录 / 退出软件（桌面版） -->
            <div class="relative">
              <AppButton
                variant="secondary"
                size="sm"
                icon-only
                class="!h-10 !w-10"
                :icon="MoreVertical"
                :tooltip="$tv('Menú')"
                @click.stop="appMenuOpen = !appMenuOpen"
              />
              <div
                v-if="appMenuOpen"
                class="absolute right-0 top-12 z-50 w-52 overflow-hidden rounded-xl border border-line bg-surface py-1 shadow-lg"
              >
                <button
                  type="button"
                  class="flex w-full items-center gap-2.5 px-3.5 py-2.5 text-left text-[13px] font-semibold text-secondary transition-colors hover:bg-surface-raised"
                  @click="onMenuLogout"
                >
                  <LogOut :size="15" />
                  {{ $tv('Cerrar Sesión') }}
                </button>
                <button
                  v-if="canQuitApp"
                  type="button"
                  class="flex w-full items-center gap-2.5 border-t border-line px-3.5 py-2.5 text-left text-[13px] font-semibold text-danger transition-colors hover:bg-danger/10"
                  @click="onMenuQuit"
                >
                  <Power :size="15" />
                  {{ $tv('Salir de la aplicación') }}
                </button>
              </div>
            </div>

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
          class="flex-1 overflow-y-auto [scrollbar-gutter:stable]"
          @scroll="handleScroll"
        >
          <div class="w-full p-4 md:p-5 xl:p-6 pb-24 space-y-5">
          <DashboardView
            v-if="activeTab === 'dashboard' && hasPermission('financial:view')"
            :stats="stats"
            :bcvRate="bcvRate"
            @navigate="(tab) => checkAndSwitchTab(tab)"
          />
          <div
            v-else-if="activeTab === 'dashboard'"
            data-testid="dashboard-no-access"
            class="rounded-2xl border border-line bg-surface p-8 shadow-sm"
          >
            <div class="mx-auto flex max-w-xl flex-col items-center text-center">
              <div class="flex h-14 w-14 items-center justify-center rounded-2xl bg-accent/10 text-accent">
                <FileText :size="26" />
              </div>
              <h2 class="mt-4 text-lg font-black text-primary">
                {{ $tv("Resumen no disponible para esta cuenta") }}
              </h2>
              <p class="mt-2 text-sm leading-relaxed text-muted">
                {{ $tv("Tu cuenta no tiene acceso a los indicadores financieros. Usa una de las entradas permitidas para seguir trabajando.") }}
              </p>
              <div class="mt-5 flex flex-wrap justify-center gap-2">
                <AppButton
                  v-if="canAccessTab('pos')"
                  variant="secondary"
                  size="md"
                  @click="checkAndSwitchTab('pos')"
                >
                  {{ fiscalModeEnabled ? $tv("Presupuestos") : $tv("Detal") }}
                </AppButton>
                <AppButton
                  v-if="canAccessTab('fiscal')"
                  variant="secondary"
                  size="md"
                  @click="checkAndSwitchTab('fiscal')"
                >
                  {{ $tv("Facturación") }}
                </AppButton>
                <AppButton
                  v-if="canAccessTab('parts')"
                  variant="secondary"
                  size="md"
                  @click="checkAndSwitchTab('parts')"
                >
                  {{ $tv("Inventario") }}
                </AppButton>
                <AppButton
                  v-if="canAccessTab('clients')"
                  variant="secondary"
                  size="md"
                  @click="checkAndSwitchTab('clients')"
                >
                  {{ $tv("Clientes") }}
                </AppButton>
              </div>
            </div>
          </div>
          <FinancialView
            v-else-if="
              activeTab === 'financial' &&
              hasPermission('financial:view') &&
              hasPermission('data:cost_view') &&
              hasPermission('data:profit_view')
            "
          />
          <ReportsView
            v-else-if="activeTab === 'reports' && canAccessReports"
          />
          <ContabilidadView
            v-else-if="
              activeTab === 'accounting' && hasPermission('accounting:view')
            "
          />
          <GastosView
            v-else-if="
              activeTab === 'expenses' && hasPermission('financial:view')
            "
          />
          <AuditLogsView
            v-else-if="
              activeTab === 'audit_logs' && canAccessAudit
            "
          />
          <CashRegisterView
            v-else-if="
              activeTab === 'cash_register' && canAccessCashRegister
            "
            :can-close-cash="canCloseCash"
            :fiscal-mode-enabled="fiscalModeEnabled"
          />

          <ProductInventoryView
            @update:dirty="partsIsDirty = $event"
            v-else-if="
              activeTab === 'parts' &&
              isPluginEnabled('products') &&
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

          <QuotationListView
            v-if="activeTab === 'quotations' && hasPermission('quotations:export')"
            @change-tab="handleTabChange"
          />
        <ClientsView
            v-else-if="activeTab === 'clients' && hasPermission('clients:view')"
            :clientsList="clientsList"
            v-model:clientSearchQuery="clientSearchQuery"
            @export-clients="exportClientsExcel"
            @delete-client="openDeleteClientModal"
            @refresh-data="fetchClients"
          />

          <PurchaseOrdersView
            v-else-if="
              activeTab === 'procurement' && hasPermission('procurement:view')
            "
            @navigate="checkAndSwitchTab"
          />

          

          <FiscalCashierView
            v-else-if="activeTab === 'fiscal' && canAccessTab('fiscal')"
            :partsList="partsList"
            :clientsList="clientsList"
            :bcvRate="bcvRate"
            :bcvRateMeta="bcvRateMeta"
            :currentDateTime="currentDateTime"
            :currentUser="currentUserObj"
            :can-view-sales-history="canOpenSalesHistory"
            :can-close-cash="canCloseCash"
            :can-view-cash-close="canOpenCashClose"
            @exit-pos="handleExitPos"
            @refresh-clients="fetchClients"
            @refresh="
              fetchTransactions();
              fetchParts();
              fetchDashboardStats();
              fetchClients();
            "
          />

          <PosView
            v-else-if="isPosTab && hasPermission('pos:access')"
            :mode="activeTab === 'pos_mayor' ? 'mayor' : 'detal'"
            :partsList="partsList"
            :clientsList="clientsList"
            :cartItems="cartItems"
            :quoteClientId="quoteClientId"
            :quoteClientName="quoteClientName"
            :bcvRate="bcvRate"
            :bcvRateMeta="bcvRateMeta"
            :currentDateTime="currentDateTime"
            :currentUser="currentUserObj"
            :can-view-sales-history="canOpenSalesHistory"
            :can-close-cash="canCloseCash"
            :can-view-cash-close="canOpenCashClose"
            @switch-sale-mode="switchSaleMode"
            @replace-cart="replaceCartItems"
            @push-cart-item="pushCartItem"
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
            @device-ready="handleDeviceReady"
          />


          <PayrollView
            v-else-if="activeTab === 'payroll' && hasPermission('payroll:view')"
            :initial-tab="payrollInitialTab"
            @navigate="handlePayrollNavigate"
          />

          <BackupView
            v-else-if="
              activeTab === 'backup' &&
              (hasPermission('settings:manage') ||
                hasPermission('db:maintenance') ||
                hasPermission('users:manage'))
            "
            :initial-tab="backupInitialTab"
            @initial-tab-consumed="backupInitialTab = ''"
            @navigate="handlePayrollNavigate"
            @export-parts="exportPartsExcel"
            @import-parts="handleImportParts"
            @export-clients="exportClientsExcel"
            @download-db="downloadDatabaseBackup"
          />
          </div>
        </main>

        <Transition name="fade">
          <button
            v-if="showFab"
            type="button"
            :aria-label="$tv('Volver arriba')"
            :title="$tv('Volver arriba')"
            @click="scrollToTop"
            class="fixed bottom-6 right-6 z-40 flex h-11 w-11 cursor-pointer items-center justify-center rounded-full bg-accent text-white shadow-lg shadow-black/15 ring-1 ring-white/10 transition-all duration-200 ease-out hover:-translate-y-0.5 hover:bg-accent-hover hover:shadow-xl active:scale-95"
          >
            <ArrowUp :size="18" :stroke-width="2.2" />
          </button>
        </Transition>
      </div>
    </div>

    <!-- 手工录入进销存单据 -->
    <BaseModal
      :visible="txDialogVisible"
      :title="$tv('Registrar Movimiento')"
      size="xl"
      body-class="p-6"
      panel-class="max-h-[92vh]"
      @close="txDialogVisible = false"
    >
      <form id="manual-movement-form" @submit.prevent="handleAddTx" class="grid gap-4 sm:grid-cols-2">
        <BaseSelect
          v-model="newTx.type"
          :label="$tv('Tipo')"
          :options="[
            { value: 'OUT', label: $tv('Salida de mercancía') },
            { value: 'IN', label: $tv('Entrada de mercancía') },
          ]"
        />
        <BaseInput
          v-model="newTx.part_code"
          :label="tExt.labelCodeNo"
          :placeholder="tExt.placeholderTxCode"
        />
        <BaseInput
          v-model="newTx.part_name"
          :label="tExt.labelPartName"
          :placeholder="tExt.placeholderPartName"
          class="sm:col-span-2"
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
          class="sm:col-span-2"
        />
      </form>

      <template #footer>
        <AppButton variant="secondary" size="md" @click="txDialogVisible = false">{{ t.common.cancel }}</AppButton>
        <AppButton variant="primary" size="md" :loading="isSubmittingTx" write-action @click="handleAddTx">{{ t.common.save }}</AppButton>
      </template>
    </BaseModal>

    <!-- 安全密钥验证弹窗 -->
    <BaseModal
      :visible="resetModalVisible"
      :title="tExt.resetPinTitle"
      size="sm"
      body-class="p-6 space-y-4"
      @update:visible="resetModalVisible = $event"
    >
      <div class="text-center space-y-1.5">
        <div class="w-10 h-10 rounded-lg bg-warning/10 text-warning mx-auto flex items-center justify-center">
          <ShieldAlert :size="20" />
        </div>
        <p class="text-xs text-muted">{{ tExt.resetPinDesc }}</p>
      </div>

        <BaseInput
          v-model="resetPinInput"
          type="password"
          :placeholder="tExt.resetPinPlace"
          @keyup.enter="submitResetPassword"
        />

      <template #footer>
        <div class="flex justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="resetModalVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton variant="danger" size="md" @click="submitResetPassword">{{ tExt.btnConfirmReset }}</AppButton>
        </div>
      </template>
    </BaseModal>

    <ImageGalleryModal
      :visible="galleryModalVisible"
      :images="currentGalleryImages.map(apiUrl)"
      :index="currentGalleryIndex"
      @close="galleryModalVisible = false"
      @prev="prevGalleryImage"
      @next="nextGalleryImage"
    />

    <ConfirmDialog
      write-action
      :visible="deleteModalVisible"
      :title="tExt.confirmDeleteQuote"
      :message="tExt.confirmDeleteQuoteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteModalVisible = false"
      @confirm="confirmDeleteQuotation"
    />

    <ConfirmDialog
      write-action
      :visible="deletePartModalVisible"
      :title="tExt.confirmDeletePart"
      :message="$tv('¿Eliminar este producto? Esta acción no se puede deshacer.')"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deletePartModalVisible = false"
      @confirm="confirmDeletePart"
    />

    <ConfirmDialog
      write-action
      :visible="deleteClientModalVisible"
      :title="tExt.confirmDeleteClient"
      :message="$tv('¿Eliminar este cliente? Esta acción no se puede deshacer.')"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteClientModalVisible = false"
      @confirm="confirmDeleteClient"
    />

    <ConfirmDialog
      write-action
      :visible="deleteTxModalVisible"
      :title="tExt.confirmDeleteTxTitle"
      :message="tExt.confirmDeleteTxMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteTxModalVisible = false"
      @confirm="confirmDeleteTx"
    />

  </div>
  <UpdateBanner :visible="isLoggedIn" />

  <!-- 全局轻提示 -->
  <GlobalToast v-if="toastMessage" :message="toastMessage" :type="toastType" />
</template>

<script setup>
// 🚨 页面标题映射表
const pageTitles = {
  dashboard: { title: 'Resumen' },
  financial: { title: 'Finanzas' },
  expenses: { title: 'Gastos' },
  reports: { title: 'Reportes' },
  accounting: { title: 'Contabilidad' },
  parts: { title: 'Inventario' },
  procurement: { title: 'Compras' },
  clients: { title: 'Clientes' },
  receivables: { title: 'Cobros' },
  pos: { title: 'Ventas' },
  pos_mayor: { title: 'Mayor' },
  fiscal: { title: 'Facturación fiscal' },
  cash_register: { title: 'Cierre de caja' },
  audit_logs: { title: 'Auditoría' },
  backup: { title: 'Sistema' },
  payroll: { title: 'Nómina' },
  quotations: { title: 'Historial' }
}
const currentPageMeta = computed(() => {
  if (activeTab.value === "fiscal") {
    return localize({ title: "Facturación fiscal" });
  }
  if ((activeTab.value === "pos" || activeTab.value === "pos_mayor") && fiscalModeEnabled.value) {
    return localize({ title: "Presupuestos" });
  }
  return localize(pageTitles[activeTab.value] || { title: "NOVA POS" });
});

import GlobalToast from "./components/ui/GlobalToast.vue";
import LicenseStatusBar from "./components/LicenseStatusBar.vue";


import { ArrowUp, FileText, Landmark, LogOut, MoreVertical, Plus, Power, ShieldAlert, XCircle } from "lucide-vue-next";

import BaseInput from "./components/ui/BaseInput.vue";
import AppButton from "./components/ui/AppButton.vue";
import BaseModal from "./components/ui/BaseModal.vue";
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
import { installKeyboardFlow } from "./composables/useKeyboardFlow";
import { isMobileLayout } from "./utils/layout";

useTheme();

let stopKeyboardFlow = null;
onMounted(() => {
  stopKeyboardFlow = installKeyboardFlow();
});
onUnmounted(() => stopKeyboardFlow?.());

const isMobile = ref(isMobileLayout());
const updateIsMobile = () => {
  isMobile.value = isMobileLayout();
};
onMounted(() => {
  window.addEventListener("resize", updateIsMobile);
  // 桌面桥可能比首帧晚注入：注入后再算一次，避免桌面壳被误判成移动端
  window.addEventListener("pywebviewready", updateIsMobile);
});
onUnmounted(() => {
  window.removeEventListener("resize", updateIsMobile);
  window.removeEventListener("pywebviewready", updateIsMobile);
});

/* 右上角菜单：退出软件只在桌面窗口（pywebview 注入 window.pywebview）时出现 */
const appMenuOpen = ref(false);
const canQuitApp = ref(false);
const closeAppMenu = () => {
  appMenuOpen.value = false;
};
const onMenuLogout = () => {
  closeAppMenu();
  handleLogout();
};
const onMenuQuit = async () => {
  closeAppMenu();
  try {
    await window.pywebview?.api?.quit_app();
  } catch (e) {
    window.close();
  }
};
onMounted(() => {
  // pywebview 的桥可能比首帧晚注入，探测三次足够覆盖
  const probe = () => {
    canQuitApp.value = Boolean(window.pywebview?.api?.quit_app);
  };
  probe();
  setTimeout(probe, 800);
  setTimeout(probe, 2500);
  document.addEventListener("click", closeAppMenu);
});
onUnmounted(() => document.removeEventListener("click", closeAppMenu));

const CashRegisterView = defineAsyncComponent(
  () => import("./components/CashRegisterView.vue"),
);
import OfflineIndicator from "./components/OfflineIndicator.vue";
import { setOfflineEnqueue } from "./utils/api";
import { formatNumber } from "./utils/money";
import { enqueueToOffline } from "./composables/useOfflineQueue";

setOfflineEnqueue(enqueueToOffline);
import { useI18n, localize } from "./composables/useI18n";

const Sidebar = defineAsyncComponent(() => import("./components/Sidebar.vue"));
import ThemeSwitcher from "./components/ThemeSwitcher.vue";
import LanguageSwitcher from "./components/LanguageSwitcher.vue";
const LoginView = defineAsyncComponent(() => import("./components/LoginView.vue"));
import ConfirmDialog from "./components/ConfirmDialog.vue";
const ImageGalleryModal = defineAsyncComponent(() => import("./components/ImageGalleryModal.vue"));
import GlobalSearchModal from "./components/GlobalSearchModal.vue";
const MobileLayout = defineAsyncComponent(() => import("./mobile/MobileLayout.vue"));

const DashboardView = defineAsyncComponent(
  () => import("./components/DashboardView.vue"),
);
const FinancialView = defineAsyncComponent(
  () => import("./components/FinancialView.vue"),
);
const ReportsView = defineAsyncComponent(
  () => import("./components/ReportsView.vue"),
);
const ContabilidadView = defineAsyncComponent(
  () => import("./components/ContabilidadView.vue"),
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
const FiscalCashierView = defineAsyncComponent(
  () => import("./components/FiscalCashierView.vue"),
);
const BackupView = defineAsyncComponent(
  () => import("./components/BackupView.vue"),
);
const PayrollView = defineAsyncComponent(
  () => import("./components/PayrollView.vue"),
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
import { useDeviceIdentity } from "./composables/useDeviceIdentity";
import { usePermissions } from "./composables/usePermissions";
import { useFiscalMode } from "./composables/useFiscalMode";
import { useNotifications } from "./composables/useNotifications";
const { toastMessage, toastType , showToast} = useNotifications();
import { useInventory, resetInventoryCaches } from "./composables/useInventory";
import { usePosCart } from "./composables/usePosCart";
import { useClock } from "./composables/useClock";
import { useGallery } from "./composables/useGallery";
import UpdateBanner from "./components/UpdateBanner.vue";

import { useCapabilities } from "./composables/useCapabilities";

const { t, currentLang } = useI18n();
const { readonly: mirrorReadonly } = useCapabilities();

// 云端镜像只开放查看类页面；收银、采购、工资、备份等写入口直接不显示。
const READONLY_ALLOWED_TABS = new Set([
  "dashboard",
  "financial",
  "reports",
  "parts",
  "clients",
  "transactions",
  "receivables",
]);


const mobileMenuOpen = ref(false);
const isSidebarCollapsed = ref(false);
const searchQuery = ref("");
const clientSearchQuery = ref("");
const clientsInitialSection = ref("clients");
const selectedBrand = ref("ALL");
const isGlobalSearchVisible = ref(false);
const partsIsDirty = ref(false);
const pendingTab = ref(null);
const globalUnsavedModalVisible = ref(false);
const deleteModalVisible = ref(false);
const targetQuote = ref(null);

const {
  bcvRate,
  bcvRateMeta,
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
  updateBcvRate,
  fetchBcvRate,
  refreshAll,
} = useInventory();

const formattedBcvRate = computed(() => formatNumber(bcvRate.value || 0, 4));

const currentRoleLabel = computed(() => {
  const role = currentUserObj?.value?.role;
  const labels = {
    super_admin: localize("Superadministrador"),
    admin: localize("Administrador"),
    manager: localize("Manager"),
    cashier: localize("Cashier"),
    warehouse: localize("Warehouse"),
    accountant: localize("Contador"),
    staff: localize("Staff"),
  };
  return labels[role] || role || localize("Staff");
});

const {
  cartItems,
  quoteClientName,
  quoteClientId,
  selectedPaymentMethod,
  paymentReference,
  addToCart,
  setMayorQuoteDraft,
} = usePosCart();

// PosView 通过事件回传购物车变更；父级原地改写同一数组，保持行引用与输入焦点。
const replaceCartItems = (items = []) => {
  cartItems.value.splice(0, cartItems.value.length, ...items.map((item) => ({ ...item })));
};
const pushCartItem = (item) => {
  cartItems.value.push(item);
};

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

const { ensureDevice } = useDeviceIdentity();
watch(
  isLoggedIn,
  (loggedIn) => {
    // 移动端只读壳不注册成收银机设备；设备绑定只属于桌面收银台。
    if (loggedIn && !isMobile.value) ensureDevice();
  },
  { immediate: true },
);

const { hasPermission, getDefaultAllowedTab } = usePermissions();
const { fiscalModeEnabled, loadFiscalMode } = useFiscalMode();

const { isPluginEnabled } = usePlugins();
// 桌面壳/快捷方式直接打开 /pos?t=caja1 时，不能落在默认主页。
// 这里只认精确的 /pos 路径；其它深路径仍交给原来的默认落点逻辑。
const POS_DEEP_LINK = (() => {
  try {
    return /^\/pos\/?$/.test(window.location.pathname);
  } catch (e) {
    return false;
  }
})();
// 深链只在登录落点兑现；不能依赖 currentUserObj 的 watcher，
// 它与 isLoggedIn 的初始化落点会互相覆盖，导致登录后又掉回 Resumen。
const getLoginLandingTab = () =>
  POS_DEEP_LINK && hasPermission("pos:access")
    ? "pos"
    : getDefaultAllowedTab();
const activeTab = ref(getLoginLandingTab());
const isPosTab = computed(() => activeTab.value === "pos" || activeTab.value === "pos_mayor");
const switchSaleMode = (mode) => {
  if (mode === "mayor") activeTab.value = "pos_mayor";
  else if (mode === "detal") activeTab.value = "pos";
};
const backupInitialTab = ref("");
const payrollInitialTab = ref("");

const REPORT_PERMISSIONS = [
  "financial:view",
  "procurement:view",
  "parts:view",
  "clients:view",
  "shift:report",
];
const canAccessReports = computed(() =>
  REPORT_PERMISSIONS.some((permission) => hasPermission(permission)),
);
// Auditoría是超级管理员专属入口，不对 admin 及普通账号展示。
const canAccessAudit = computed(
  () => currentUserObj.value?.role === "super_admin",
);

// 代管钱箱也需要进入 Caja；不能要求账号同时拥有只读报表权限。
const canAccessCashRegister = computed(
  () =>
    hasPermission("pos:access") &&
    (hasPermission("shift:report") || hasPermission("shift:manage")),
);
// 收银台内的 Cierre 弹窗对收银员开放，但只能看/关自己的钱箱；关账仍需管理员授权。
const canOpenCashClose = computed(
  () => canAccessCashRegister.value || hasPermission("pos:checkout"),
);
// 查看 Cierre 与关账拆权：shift:report 只读，shift:manage 才能落账。
const canCloseCash = computed(() => hasPermission("shift:manage"));
// 历史入口只要求 pos:access；返回范围由后端按 sales:history_all 收口。
const canOpenSalesHistory = computed(() => hasPermission("pos:access"));

// 权限被管理员收紧后，当前页面若已无权访问，立即回落到默认允许页。
const canAccessTab = (tab) => {
  if (mirrorReadonly.value && !READONLY_ALLOWED_TABS.has(tab)) return false;
  switch (tab) {
    case "dashboard":
      return hasPermission("financial:view");
    case "financial":
      return (
        hasPermission("financial:view") &&
        hasPermission("data:cost_view") &&
        hasPermission("data:profit_view")
      );
    case "reports":
      return canAccessReports.value;
    case "accounting":
      return hasPermission("accounting:view");
    case "expenses":
      return hasPermission("financial:view");
    case "audit_logs":
      return canAccessAudit.value;
    case "cash_register":
      return canAccessCashRegister.value;
    case "parts":
      return (
        hasPermission("parts:view") || hasPermission("transactions:history")
      );
    case "clients":
      return hasPermission("clients:view");
    case "receivables":
      return hasPermission("clients:view");
    case "procurement":
      return hasPermission("procurement:view");
    case "pos":
    case "pos_mayor":
      return hasPermission("pos:access");
    case "fiscal":
      return fiscalModeEnabled.value && hasPermission("pos:access");
    case "quotations":
      return hasPermission("quotations:export");
    case "payroll":
      return hasPermission("payroll:view");
    case "backup":
      return (
        hasPermission("settings:manage") ||
        hasPermission("db:maintenance") ||
        hasPermission("users:manage")
      );
    default:
      return true;
  }
};

watch(
  currentUserObj,
  () => {
    if (!canAccessTab(activeTab.value)) {
      activeTab.value = getDefaultAllowedTab();
    }
  },
  { deep: true },
);

watch(mirrorReadonly, (isReadonly) => {
  if (isReadonly && !canAccessTab(activeTab.value)) {
    activeTab.value = getDefaultAllowedTab();
  }
});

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
  selectedFiles,
  handleFileChange,
  handleAddPart,
  openDeletePartModal,
  confirmDeletePart,
} = usePartActions();

const {
  deleteClientModalVisible,
  targetClient,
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
    dialogAddPartTitle: "Registrar Nuevo producto",
    placeholderCode: "Ej: ABC-12345",
    placeholderName: "Ej: Producto de ejemplo",
    placeholderCategory: "Categoría A / Categoría B",
    placeholderBrand: "Marca A / Marca B / Genérica",
    labelCrossRef: "Referencias Cruzadas / Notas",
    placeholderCrossRef: "Ej: REF-001 / REF-002...",
    labelImages: "Fotos del producto (Máx. 5)",
    placeholderClientName: "Ej: Empresa Ejemplo C.A.",
    optRegular: "Regular",
    optMayorista: "Mayorista",
    optEspecial: "Especial",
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
      "Esta cuenta solo opera Detal. Cerrando sesión de forma segura.",
    toastClientDeleted: "¡Cliente eliminado con éxito!",
    toastPartAdded: "¡Producto registrado con éxito!",
    toastClientAdded: "¡Cliente creado con éxito!",
    toastErrorUnknown: "Error desconocido",
    toastServerError: "¡Error de conexión al servidor!",
    dialogAddTxTitle: "Registrar Movimiento",
    toastTxAdded: "Registro guardado",
    labelCodeNo: "Código",
    placeholderTxCode: "Ingrese código",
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
  // POS 是独立全屏层；退出后回主页。没有财务报表权限的账号
  // 会看到 dashboard 的空态提示，而不是一块只有标题的空白页。
  activeTab.value = "dashboard";
  if (hasPermission("financial:view")) fetchDashboardStats();
};

const checkAndSwitchTab = (tab) => {
  if (!canAccessTab(tab)) return;
  if (tab === "pos" || tab === "pos_mayor") fetchClients();
  if (tab === "dashboard") fetchDashboardStats();
  activeTab.value = tab;
};

// 静默销售模块切换：Ctrl+Alt+P → Presupuestos，Ctrl+Alt+F → Facturación。
// 不在界面或 F1 中提示；只在已登录、税控模式开启、无弹窗/其他输入焦点时生效。
const lastPresupuestoTab = ref("pos");
watch(
  activeTab,
  (tab) => {
    if (tab === "pos" || tab === "pos_mayor") lastPresupuestoTab.value = tab;
  },
  { immediate: true },
);

const isShortcutTypingTarget = (target) => {
  if (!(target instanceof Element)) return false;
  // POS 扫码框默认自动聚焦；Ctrl+Alt 组合不会输入普通字符，不能因此让快捷键失效。
  if (target.closest('[data-testid="pos-scan-input"]')) return false;
  return Boolean(
    target.closest(
      'input, textarea, select, [contenteditable="true"], [contenteditable=""]',
    ),
  );
};

const hasOpenBlockingDialog = () =>
  Boolean(
    document.querySelector(
      '[role="dialog"][data-state="open"], [role="alertdialog"][data-state="open"], [aria-modal="true"]',
    ),
  );

const handleSalesSurfaceShortcut = (event) => {
  if (
    event.repeat ||
    event.isComposing ||
    !isLoggedIn.value ||
    !event.ctrlKey ||
    !event.altKey ||
    event.metaKey ||
    event.shiftKey
  ) {
    return;
  }

  const key =
    event.code === "KeyP" ? "p" : event.code === "KeyF" ? "f" : "";
  if (!key || !fiscalModeEnabled.value) return;
  if (isShortcutTypingTarget(event.target) || hasOpenBlockingDialog()) return;

  const targetTab = key === "p" ? lastPresupuestoTab.value : "fiscal";
  if (!canAccessTab(targetTab)) return;

  event.preventDefault();
  event.stopPropagation();
  if (activeTab.value === targetTab) return;
  checkAndSwitchTab(targetTab);
};

onMounted(() => {
  window.addEventListener("keydown", handleSalesSurfaceShortcut, true);
});
onUnmounted(() => {
  window.removeEventListener("keydown", handleSalesSurfaceShortcut, true);
});

const handlePayrollNavigate = ({ tab, sub } = {}) => {  if (!tab) return;
  backupInitialTab.value = tab === "backup" ? sub || "" : "";
  payrollInitialTab.value = tab === "payroll" ? sub || "" : "";
  checkAndSwitchTab(tab);
};

const handleTabChange = (newTab) => {
  if (!canAccessTab(newTab)) return;
  // 兼容旧入口：Cobros 不再有独立页面，统一落到 Clientes → Cobros 页签。
  if (newTab === "receivables") {
    clientsInitialSection.value = "movements";
    newTab = "clients";
  } else if (newTab === "clients") {
    clientsInitialSection.value = "clients";
  }
  if (newTab !== "payroll") payrollInitialTab.value = "";
  if (activeTab.value === "parts" && partsIsDirty.value && newTab !== "parts") {
    pendingTab.value = newTab;
    globalUnsavedModalVisible.value = true;
    return;
  }
  activeTab.value = newTab;
};

const handleMenuClick = (key) => {
  if (!canAccessTab(key)) return;
  if (activeTab.value === "parts" && partsIsDirty.value && key !== "parts") {
    pendingTab.value = key;
    globalUnsavedModalVisible.value = true;
    return;
  }
  if (key === "dashboard") fetchDashboardStats();
  if (key === "clients" || key === "pos" || key === "pos_mayor") fetchClients();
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

const handleDeviceReady = () => {
  // 首次领号前 /api/pos/* 被设备闸门挡住，领号成功后补拉整套现场数据。
  refreshAll();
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

// 桌面窗口：登录页只有一张卡片那么大，登录成功后再铺满屏幕。
// 桌面桥的 api 是 pywebview 注入完成后才有的；直接 ?. 调用会在注入前
// 静默失效（build.4 就是登录后没铺满）。这里按 100ms 轮询等它就绪。
const callDesktopApi = async (name) => {
  for (let i = 0; i < 40; i += 1) {
    const api = window.pywebview?.api;
    if (api && typeof api[name] === "function") {
      try {
        await api[name]();
      } catch (e) {
        // 忽略单次失败，窗口尺寸不是关键路径
      }
      return true;
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return false;
};

const maximizeDesktopWindow = () => callDesktopApi("maximize_window");

// 退出登录：桌面窗口收回登录卡片大小，否则登录页会摊在一整块大屏上
const restoreLoginWindow = () => callDesktopApi("restore_login_window");

// 刷新页面时可能已经是登录态，watch 不会触发，这里补一次
onMounted(() => {
  if (isLoggedIn.value) maximizeDesktopWindow();
});

watch(isLoggedIn, (newVal) => {
  if (newVal) {
    maximizeDesktopWindow();
    loadFiscalMode();
    // /pos 深链优先于账号默认落点；没有收银权限才回退默认页。
    activeTab.value = getLoginLandingTab();
    refreshAll();
  } else {
    activeTab.value = "dashboard";
    // 报价草稿带客户/商品快照，退出登录时必须清掉，不能泄给下一个账号。
    setMayorQuoteDraft(null);
    restoreLoginWindow();
  }
});

watch(fiscalModeEnabled, (enabled) => {
  if (!enabled && activeTab.value === "fiscal") {
    activeTab.value = "pos";
  }
});

watch(
  () => currentUserObj.value?.username,
  (newName, oldName) => {
    // 账号变化（退出或换号）时清空内存列表；IndexedDB 由 db.js 按账号隔离。
    if (oldName && newName !== oldName) resetInventoryCaches();
  },
);

// 会话刷新（/api/auth/me、窗口重新聚焦、权限热更新）只更新用户与权限，
// 不负责导航。当前页若仍可访问就保持不动；只有权限被收回时，
// 上面的 canAccessTab watcher 才回落到默认页。

const handleGlobalSelect = ({ type, item }) => {
  if (type === "part") {
    activeTab.value = "parts";
    searchQuery.value = item.code || item.name;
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
const showFab = ref(false);

const handleScroll = (e) => {
  showFab.value = e.target.scrollTop > 200;
};

const scrollToTop = () => {
  if (mainScrollRef.value)
    mainScrollRef.value.scrollTo({ top: 0, behavior: "smooth" });
};

onMounted(async () => {
  if (!isLoggedIn.value) return;
  if (await validateSession()) {
    await loadFiscalMode();
    refreshAll();
  }
});

// ================= 手工录入进销存 =================

// BCV 每天可能变动，收银机又常常整天不重开。登录后每 10 分钟拉一次
// 权威汇率，避免界面按昨天的 rate 算 Bs 应收、后端按新 rate 记账。
let bcvRefreshTimer = 0;
onMounted(() => {
  bcvRefreshTimer = window.setInterval(() => {
    if (document.visibilityState === "visible") fetchBcvRate();
  }, 10 * 60 * 1000);
});

onUnmounted(() => {
  window.clearInterval(bcvRefreshTimer);
});
// ====================================================================
</script>

<style>
@media print {
  @page {
    size: A4 landscape;
    margin: 10mm;
  }

  html,
  body {
    margin: 0 !important;
    padding: 0 !important;
    background: white !important;
    height: auto !important;
    overflow: visible !important;
  }

  body,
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

  /* 客户对账单：打印时只保留复制到 body 顶层的 #statement-print-root */
  body.statement-printing > *:not(#statement-print-root) {
    display: none !important;
  }

  #statement-print-root {
    display: block !important;
    position: static !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    background: #fff !important;
    color: #0f172a !important;
    font-family: "Helvetica Neue", Arial, "Noto Sans", sans-serif;
    font-size: 8.5pt;
    line-height: 1.35;
    visibility: visible !important;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }

  #statement-print-root * {
    box-sizing: border-box;
    visibility: visible !important;
  }

  #statement-print-root .sp-head {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    padding-bottom: 8px;
    margin-bottom: 10px;
    border-bottom: 1.2pt solid #0f172a;
  }

  #statement-print-root .sp-title {
    font-size: 18pt;
    font-weight: 800;
    letter-spacing: 0.02em;
    line-height: 1.15;
  }

  #statement-print-root .sp-client {
    margin-top: 3px;
    font-size: 11pt;
    font-weight: 700;
  }

  #statement-print-root .sp-meta {
    margin-top: 2px;
    font-size: 8pt;
    color: #475569;
  }

  #statement-print-root .sp-head-side {
    text-align: right;
    white-space: nowrap;
  }

  #statement-print-root .sp-table {
    width: 100%;
    border-collapse: collapse;
    table-layout: fixed;
  }

  #statement-print-root .sp-table thead {
    display: table-header-group;
  }

  #statement-print-root .sp-table th {
    padding: 6px 5px;
    background: #f8fafc;
    border-bottom: 0.75pt solid #94a3b8;
    color: #475569;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.02em;
    line-height: 1.2;
    text-align: left;
    text-transform: uppercase;
    vertical-align: bottom;
  }

  #statement-print-root .sp-table td {
    padding: 5px 5px;
    border-bottom: 0.35pt solid #e2e8f0;
    font-size: 8.8pt;
    vertical-align: top;
  }

  #statement-print-root .sp-table tr {
    break-inside: avoid;
  }

  #statement-print-root .sp-right {
    text-align: right;
  }

  #statement-print-root .sp-nowrap {
    white-space: nowrap;
  }

  #statement-print-root .sp-mono {
    font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
    font-variant-numeric: tabular-nums;
  }

  #statement-print-root .sp-strong {
    font-weight: 700;
  }

  #statement-print-root .sp-type-ORDER_CHARGE {
    color: #b91c1c;
    font-weight: 600;
  }

  #statement-print-root .sp-type-POS_PAYMENT,
  #statement-print-root .sp-type-CLIENT_REPAYMENT {
    color: #047857;
    font-weight: 600;
  }

  #statement-print-root .sp-type-ORDER_REFUND {
    color: #b45309;
    font-weight: 600;
  }

  #statement-print-root .sp-debt-up {
    color: #b91c1c;
    font-weight: 600;
  }

  #statement-print-root .sp-debt-down {
    color: #047857;
  }

  #statement-print-root .sp-empty {
    padding: 18px 4px;
    text-align: center;
    color: #64748b;
  }
}
</style>
