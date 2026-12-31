<template>
  <!-- 修复：把 h-screen 换成 h-[100dvh]，解决地址栏伸缩导致的溢出 -->
  <div
    class="h-[100dvh] w-screen flex flex-col bg-surface-raised text-primary overflow-hidden pt-[env(safe-area-inset-top)]"
  >
    <!-- License 状态：移动端与桌面端共用同一个顶部提示条 -->
    <LicenseStatusBar />

    <!-- 离线/待同步状态条：仅异常或存在待补传收款时出现 -->
    <button
      v-if="showOfflineBar"
      type="button"
      data-testid="mobile-offline-bar"
      class="flex shrink-0 items-center justify-between gap-2 border-b px-4 py-2 text-left text-[11px] font-bold"
      :class="isMobileDataStale
        ? 'border-warning/25 bg-warning/10 text-warning'
        : 'border-accent/20 bg-accent/10 text-accent'"
      @click="offlineSheetOpen = true"
    >
      <span class="flex min-w-0 items-center gap-1.5">
        <RefreshCw v-if="mobileOfflineState.syncing" :size="14" class="shrink-0 animate-spin" />
        <CloudOff v-else-if="!isMobileOnline" :size="14" class="shrink-0" />
        <CloudUpload v-else :size="14" class="shrink-0" />
        <span class="min-w-0 truncate">{{ offlineBarLabel }}</span>
      </span>
      <ChevronRight :size="14" class="shrink-0" />
    </button>

    <!-- 固定顶栏槽位：各页面用 Teleport 把 header 放进来，顶栏不参与滚动 -->
    <div
      id="mobile-header-slot"
      class="relative z-30 shrink-0 bg-surface-raised empty:hidden"
    ></div>

    <!-- 核心内容区 -->
    <main class="flex-1 relative overflow-hidden">
      <!-- 数据由页面进入/回到前台时自动加载，不提供手动刷新按钮 -->
      <div
        ref="scrollContainer"
        data-mobile-scroll
        class="absolute inset-0 overflow-y-auto pb-[calc(68px+env(safe-area-inset-bottom))]"
        @scroll.passive="handleScroll"
      >
        <!-- 全部门店模式只读：库存页放开全司低库存与跨仓调拨，其余模块需先选具体门店 -->
        <div v-if="allStoresMode && !['home', 'products'].includes(activeTab)" class="px-4 py-10 text-center" data-testid="mobile-all-stores-gate">
          <div class="mx-auto max-w-xs rounded-xl border border-line bg-surface p-5 shadow-sm">
            <p class="text-sm font-bold text-primary">{{ $tv("Vista consolidada de casa matriz") }}</p>
            <p class="mt-1 text-xs leading-relaxed text-muted">{{ $tv("Selecciona una tienda en Inicio para operar esta sección") }}</p>
            <MobileButton variant="primary" size="md" class="mt-3" block @click="goHomeToPickStore">
              {{ $tv("Ir a Inicio") }}
            </MobileButton>
          </div>
        </div>
        <!-- 页面容器必须是单根元素；子页面可能含 Teleport 多根节点，因此加一层壳 -->
        <div v-else-if="currentView" class="min-h-full">
          <KeepAlive :max="6">
            <component
              :is="currentView"
              :key="`${activeTab}:${storeEpoch}`"
              ref="currentViewRef"
              v-bind="currentViewBindings"
            />
          </KeepAlive>
        </div>
      </div>
    </main>

    <!-- 底部导航 (4 个业务 Tab；Mi Perfil 移入右上角头像入口) -->
    <!-- 修复：给底部加上 pb-safe，避免被 iOS 的底部横条遮挡 -->
    <nav
      class="fixed bottom-0 left-0 right-0 bg-surface border-t border-line flex items-center justify-around z-[var(--mobile-z-nav)] shrink-0 pb-[env(safe-area-inset-bottom)] h-[calc(68px+env(safe-area-inset-bottom))] transition-transform duration-200"
      :class="isKeyboardOpen ? 'translate-y-full opacity-0 pointer-events-none' : ''"
    >
      <button
        v-for="tab in tabs"
        :key="tab.key"
        @click="handleTabChange(tab.key)"
        :data-testid="'mobile-tab-' + tab.key"
        :aria-label="tab.label"
        :aria-current="activeTab === tab.key ? 'page' : undefined"
        class="relative flex flex-col items-center justify-center w-full h-[68px] gap-0.5 transition-colors"
        :class="activeTab === tab.key ? 'text-accent' : 'text-muted'"
      >
        <span
          v-if="activeTab === tab.key"
          class="absolute top-0 h-0.5 w-7 rounded-full bg-accent"
          aria-hidden="true"
        ></span>
        <span class="flex h-7 w-10 items-center justify-center">
          <component
            :is="tab.icon"
            :size="20"
            :stroke-width="activeTab === tab.key ? 2.4 : 1.8"
          />
        </span>
        <span class="text-[10px] font-semibold truncate max-w-full px-1">{{ tab.label }}</span>
      </button>
    </nav>

    <!-- 离线同步详情 -->
    <MobileOfflineSheet :open="offlineSheetOpen" @close="offlineSheetOpen = false" />

    <!-- 全局轻提示 -->
    <GlobalToast v-if="toastMessage" :message="toastMessage" :type="toastType" />
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onUnmounted, defineAsyncComponent } from "vue";
import GlobalToast from '../components/ui/GlobalToast.vue';
import LicenseStatusBar from '../components/LicenseStatusBar.vue';
import { useNotifications } from '../composables/useNotifications';

const { toastMessage, toastType } = useNotifications();
import {
  Home,
  Package,
  FileText,
  Users,
  Settings,
  CloudOff,
  CloudUpload,
  RefreshCw,
  ChevronRight,
} from "lucide-vue-next";
import { useTheme } from "../composables/useTheme";
import { useAuth } from "../composables/useAuth";
import { isPosOnlyOperator } from "../utils/operatorScope";
import { usePlugins } from "../composables/usePlugins";

import MobileDashboardView from "./MobileDashboardView.vue";
import MobileButton from "./ui/MobileButton.vue";
import { syncStoreSelection, useStoreContext } from "../composables/useStoreContext";

// 首屏默认进入 Inicio；其余 Tab 与离线详情弹层按需懒加载，减轻弱网首屏包体积
const MobileProductsView = defineAsyncComponent(() => import("./MobileProductsView.vue"));
const MobileOrderHistoryView = defineAsyncComponent(() => import("./MobileOrderHistoryView.vue"));
const MobileClientsView = defineAsyncComponent(() => import("./MobileClientsView.vue"));
const MobileSettingsView = defineAsyncComponent(() => import("./MobileSettingsView.vue"));
const MobileOfflineSheet = defineAsyncComponent(() => import("./MobileOfflineSheet.vue"));
import {
  mobileOfflineState,
  isMobileOnline,
  isMobileDataStale,
  initMobileOffline,
  stopMobileOffline,
  MOBILE_PAYMENT_SYNCED_EVENT,
} from "./offline";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { isTextEntryTarget, useMobileBack } from "./ui/overlay";
import { MOBILE_SCROLL_TO_TOP_EVENT } from "./ui/mobileScroll";

const offlineSheetOpen = ref(false);
const offlineBarLabel = computed(() => {
  const count = Number(mobileOfflineState.pendingCount || 0);
  if (mobileOfflineState.syncing) return localize("Sincronizando...");
  if (!isMobileOnline.value) {
    if (count > 0) {
      return count === 1
        ? localize("Sin conexión · 1 cobro por sincronizar")
        : localizeTemplate("Sin conexión · {n} cobros por sincronizar", { n: count });
    }
    return localize("Sin conexión · datos guardados");
  }
  if (count > 0) {
    return count === 1
      ? localize("1 cobro por sincronizar")
      : localizeTemplate("{n} cobros por sincronizar", { n: count });
  }
  if (isMobileDataStale.value) return localize("Mostrando datos guardados");
  return "";
});
const showOfflineBar = computed(
  () =>
    isMobileDataStale.value ||
    Number(mobileOfflineState.pendingCount || 0) > 0 ||
    mobileOfflineState.syncing,
);

useTheme();

const scrollContainer = ref(null);
const currentViewRef = ref(null);
const tabScrollPositions = new Map();
let restoringScroll = false;
let scrollRestoreFrame = null;
const isKeyboardOpen = ref(false);
let blurTimer = null;

const handleScroll = () => {
  if (restoringScroll || !scrollContainer.value) return;
  tabScrollPositions.set(activeTab.value, scrollContainer.value.scrollTop);
};

const syncKeyboardState = () => {
  isKeyboardOpen.value = isTextEntryTarget(document.activeElement);
};

const handleFocusIn = (event) => {
  if (!isTextEntryTarget(event.target)) return;
  if (blurTimer) clearTimeout(blurTimer);
  isKeyboardOpen.value = true;
};

const handleFocusOut = (event) => {
  if (!isTextEntryTarget(event.target)) return;
  if (blurTimer) clearTimeout(blurTimer);
  blurTimer = setTimeout(syncKeyboardState, 80);
};

const viewport = typeof window !== "undefined" ? window.visualViewport : null;
let keyboardResizeFrame = null;

const scheduleKeyboardSync = () => {
  if (keyboardResizeFrame !== null) return;
  if (typeof requestAnimationFrame === "function") {
    keyboardResizeFrame = requestAnimationFrame(() => {
      keyboardResizeFrame = null;
      syncKeyboardState();
    });
    return;
  }
  syncKeyboardState();
};

onMounted(() => {
  document.documentElement.classList.add("mobile-client");
  document.addEventListener("focusin", handleFocusIn, true);
  document.addEventListener("focusout", handleFocusOut, true);
  viewport?.addEventListener("resize", scheduleKeyboardSync);
});
onUnmounted(() => {
  document.documentElement.classList.remove("mobile-client");
  document.removeEventListener("focusin", handleFocusIn, true);
  document.removeEventListener("focusout", handleFocusOut, true);
  viewport?.removeEventListener("resize", scheduleKeyboardSync);
  if (keyboardResizeFrame !== null && typeof cancelAnimationFrame === "function") {
    cancelAnimationFrame(keyboardResizeFrame);
    keyboardResizeFrame = null;
  }
  if (blurTimer) clearTimeout(blurTimer);
  if (scrollRestoreFrame) cancelAnimationFrame(scrollRestoreFrame);
});

const refreshCurrentView = async () => {
  try {
    const view = currentViewRef.value;
    if (view && typeof view.refresh === "function") {
      await view.refresh();
      return;
    }
    window.dispatchEvent(new Event("mobile-refresh"));
  } catch {
    /* 同源刷新事件失败时保持当前页面数据 */
  }
};

const scrollToTop = () => {
  const container = scrollContainer.value;
  if (!container || container.scrollTop <= 0) return;
  container.scrollTo({ top: 0, behavior: "smooth" });
};

// 筛选/搜索/状态/周期变化属于新上下文：立即归零并清除该 Tab 记住的位置；
// 切换 Tab 仍由 tabScrollPositions 恢复各自位置。
const resetScrollToTop = (behavior = "auto") => {
  const container = scrollContainer.value;
  if (!container) return;
  tabScrollPositions.set(activeTab.value, 0);
  if (behavior === "smooth") {
    scrollToTop();
    return;
  }
  container.scrollTop = 0;
};

const handleScrollToTopRequest = (event) => {
  resetScrollToTop(event?.detail?.behavior === "smooth" ? "smooth" : "auto");
};

// Tocar la franja superior de la pantalla (título/zona segura) vuelve arriba.
// Se usa un listener global en vez de un overlay para no bloquear avatar,
// botones de escaneo, filtros ni ningún control del encabezado.
const handleTopEdgeTap = (event) => {
  const container = scrollContainer.value;
  if (!container || container.scrollTop <= 0) return;
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (target.closest("button, a, input, textarea, select, label, [role='button'], [role='dialog'], [data-mobile-no-top]")) {
    return;
  }
  const headerSlot = document.getElementById("mobile-header-slot");
  const headerBottom = headerSlot ? headerSlot.getBoundingClientRect().bottom : 0;
  const scrollTopEdge = container.getBoundingClientRect().top;
  const topBoundary = Math.max(headerBottom, scrollTopEdge, 20);
  if (event.clientY > topBoundary) return;
  scrollToTop();
};

onMounted(() => {
  document.addEventListener("click", handleTopEdgeTap, true);
  window.addEventListener(MOBILE_SCROLL_TO_TOP_EVENT, handleScrollToTopRequest);
});
onUnmounted(() => {
  document.removeEventListener("click", handleTopEdgeTap, true);
  window.removeEventListener(MOBILE_SCROLL_TO_TOP_EVENT, handleScrollToTopRequest);
});

// 从后台回到前台时静默刷新当前页；短暂切换不触发，避免打断输入和详情操作
let hiddenAt = 0;
const handleVisibilityChange = () => {
  if (document.visibilityState === "hidden") {
    hiddenAt = Date.now();
    return;
  }
  if (!hiddenAt || Date.now() - hiddenAt < 5000) return;
  hiddenAt = 0;
  if (isKeyboardOpen.value || isTextEntryTarget(document.activeElement)) return;
  refreshCurrentView();
};

onMounted(() => {
  document.addEventListener("visibilitychange", handleVisibilityChange);
});
onUnmounted(() => {
  document.removeEventListener("visibilitychange", handleVisibilityChange);
});

const handleOfflinePaymentSynced = () => {
  refreshCurrentView();
};

onMounted(() => {
  initMobileOffline();
  window.addEventListener(MOBILE_PAYMENT_SYNCED_EVENT, handleOfflinePaymentSynced);
});

onUnmounted(() => {
  window.removeEventListener(MOBILE_PAYMENT_SYNCED_EVENT, handleOfflinePaymentSynced);
  stopMobileOffline();
});

const handleTabChange = (key) => {
  targetStockFilter.value = null;
  if (activeTab.value === key) {
    resetScrollToTop("smooth");
    return;
  }
  activeTab.value = key;
};

// 允许子页面通过触发事件来切换底部 Tab
const handleSwitchTab = (e) => {
  const detail = e.detail;
  if (!detail) return;
  const tabKey = typeof detail === "string" ? detail : detail.tab;
  if (!tabKey || !allTabs.value.some((tab) => tab.key === tabKey)) return;
  targetStockFilter.value =
    typeof detail === "object" && tabKey === "products" ? detail.stockFilter || null : null;
  if (targetStockFilter.value) tabScrollPositions.set(tabKey, 0);
  activeTab.value = tabKey;
};
onMounted(() => {
  window.addEventListener('switch-mobile-tab', handleSwitchTab);
});
onUnmounted(() => {
  window.removeEventListener('switch-mobile-tab', handleSwitchTab);
});

onMounted(() => {
  window.addEventListener('mobile-store-changed', handleStoreChanged);
});

onUnmounted(() => {
  window.removeEventListener('mobile-store-changed', handleStoreChanged);
});

const { getMobileTabs } = usePlugins();
const TAB_ALIASES = {
  orders: "transactions",
  inventory: "products",
  settings: "mine",
  profile: "mine",
};
const readInitialTabFromUrl = () => {
  if (typeof window === "undefined") return "home";
  const raw = new URLSearchParams(window.location.search).get("tab") || "home";
  return TAB_ALIASES[raw] || raw;
};
const activeTab = ref(readInitialTabFromUrl());
const targetStockFilter = ref(null);
const storeEpoch = ref(0);
const { allStoresMode } = useStoreContext();
const handleStoreChanged = () => {
  syncStoreSelection();
  if (allStoresMode.value && activeTab.value !== "home") activeTab.value = "home";
  storeEpoch.value += 1;
};
const goHomeToPickStore = () => {
  activeTab.value = "home";
};

// 非首页 Tab 占一条返回栈：系统返回键/浏览器返回先回首页，而不是直接退出应用。
// 覆盖我的页（Mi Perfil），由这里统一处理，其他 Tab 与弹层按顺序共用同一套标记。
useMobileBack(
  () => activeTab.value !== "home",
  () => {
    if (activeTab.value !== "home") {
      targetStockFilter.value = null;
      activeTab.value = "home";
    }
    return true;
  },
);

// icon 组件表（lucide 依赖保持在 MobileLayout 内，不进 registry）
const ICON_MAP = {
  Home,
  Package,
  FileText,
  Users,
  Settings,
};

// 视图组件表
const VIEW_MAP = {
  MobileDashboardView,
  MobileProductsView,
  MobileOrderHistoryView,
  MobileClientsView,
  MobileSettingsView,
};

// label 多语言映射（与 Sidebar 的 ICON_MAP 同构：数据在 manifest，映射表在组件）
const MOBILE_LABELS = {
  home: { zh: "首页", es: "Inicio", en: "Home" },
  products: { zh: "库存", es: "Inventario", en: "Inventory" },
  orders: { zh: "订单", es: "Pedidos", en: "Orders" },
  clients: { zh: "客户", es: "Clientes", en: "Customers" },
  mine: { zh: "我的", es: "Mi Perfil", en: "Me" },
};

const { currentLang } = useI18n();
const { hasPermission, hasAnyPermission } = usePermissions();

const { currentUserObj } = useAuth();
const posOnly = computed(() => isPosOnlyOperator(currentUserObj.value));

const canAccessTab = (tab) => {
  // 与桌面侧栏同一条规则：只做收银的账号看不到库存/客户这些后台入口
  if (tab.backOffice && posOnly.value) return false;
  if (tab.requiredPerm && !hasPermission(tab.requiredPerm)) return false;
  if (tab.requiredPermsAny?.length && !hasAnyPermission(tab.requiredPermsAny)) return false;
  return true;
};

const allTabs = computed(() => {
  return getMobileTabs()
    .filter(canAccessTab)
    .map((t) => ({
      key: t.key,
      label: MOBILE_LABELS[t.labelKey]?.[currentLang.value] || t.labelKey,
      icon: ICON_MAP[t.iconName],
      componentKey: t.componentKey,
    }));
});

// Mi Perfil 只作为头像入口，不占底部主 tab。
const tabs = computed(() => allTabs.value.filter((t) => t.key !== "mine"));

watch(allTabs, (availableTabs) => {
  if (!availableTabs.some((tab) => tab.key === activeTab.value)) {
    activeTab.value = availableTabs[0]?.key || "home";
  }
}, { immediate: true });

const currentView = computed(() => {
  const tab = allTabs.value.find((t) => t.key === activeTab.value);
  return tab ? VIEW_MAP[tab.componentKey] : null;
});

const currentViewBindings = computed(() => {
  if (activeTab.value === "products") {
    return { initialStockFilter: targetStockFilter.value };
  }
  return {};
});

watch(activeTab, (tab, oldTab) => {
  if (oldTab && oldTab !== tab && allTabs.value.some((t) => t.key === oldTab)) {
    tabScrollPositions.set(oldTab, scrollContainer.value?.scrollTop || 0);
  }
  if (tab && !allTabs.value.some((t) => t.key === tab)) {
    activeTab.value = allTabs.value[0]?.key || "home";
    return;
  }
  nextTick(() => {
    const container = scrollContainer.value;
    if (!container) return;
    restoringScroll = true;
    if (scrollRestoreFrame) cancelAnimationFrame(scrollRestoreFrame);
    container.scrollTop = tabScrollPositions.get(tab) || 0;
    scrollRestoreFrame = requestAnimationFrame(() => {
      restoringScroll = false;
      scrollRestoreFrame = null;
    });
  });
});
</script>
