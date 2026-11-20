<template>
  <!-- 修复：把 h-screen 换成 h-[100dvh]，解决地址栏伸缩导致的溢出 -->
  <div
    class="h-[100dvh] w-screen flex flex-col bg-surface-raised text-primary overflow-hidden"
  >
    <!-- License 状态：移动端与桌面端共用同一个顶部提示条 -->
    <LicenseStatusBar />

    <!-- 核心内容区 -->
    <main class="flex-1 relative overflow-hidden">
      <!-- 全局下拉刷新：所有移动端页面共用同一个手势和指示器 -->
      <div class="pointer-events-none absolute inset-x-0 top-[calc(env(safe-area-inset-top)+6px)] z-50 flex justify-center">
        <div
          class="flex items-center gap-2 rounded-full border border-line bg-surface/95 px-3 py-2 text-xs font-bold text-secondary shadow-lg backdrop-blur-md transition-opacity"
          :style="{
            transform: `translateY(${Math.min(pullDistance, 64)}px)`,
            opacity: pullDistance > 8 || isRefreshing ? 1 : 0,
          }"
        >
          <RefreshCw :size="14" :class="isRefreshing ? 'animate-spin text-accent' : 'text-accent/70'" />
          <span>{{ isRefreshing ? $tv('Actualizando...') : isReady ? $tv('Suelta para actualizar') : $tv('Desliza para actualizar') }}</span>
        </div>
      </div>

      <!-- 滚动容器保持稳定，只切换内部页面；否则切 Tab 后下拉刷新手势会绑在已移除的旧节点上 -->
      <div
        ref="scrollContainer"
        class="absolute inset-0 overflow-y-auto overscroll-y-contain pb-[calc(68px+env(safe-area-inset-bottom))] pt-[env(safe-area-inset-top)]"
      >
        <Transition name="fade-slide" mode="out-in">
          <!-- 过渡节点必须是单根元素；子页面可能含 Teleport 多根节点，因此加一层壳 -->
          <div v-if="currentView" :key="activeTab" class="min-h-full">
            <component
              :is="currentView"
              ref="currentViewRef"
              :initialOrderId="targetOrderId"
            />
          </div>
        </Transition>
      </div>
    </main>

    <!-- 底部导航 (5 个业务 Tab；Mi Perfil 移入右上角头像入口) -->
    <!-- 修复：给底部加上 pb-safe，避免被 iOS 的底部横条遮挡 -->
    <nav
      class="fixed bottom-0 left-0 right-0 bg-surface border-t border-line flex items-center justify-around z-40 shrink-0 pb-[env(safe-area-inset-bottom)] h-[calc(68px+env(safe-area-inset-bottom))]"
    >
      <button
        v-for="tab in tabs"
        :key="tab.key"
        @click="handleTabChange(tab.key)"
        class="flex flex-col items-center justify-center w-full h-[68px] gap-1 transition-colors"
        :class="
          activeTab === tab.key
            ? 'text-accent'
            : 'text-muted'
        "
      >
        <component
          :is="tab.icon"
          :size="20"
          :stroke-width="activeTab === tab.key ? 2.4 : 1.8"
        />
        <span class="text-[10px] font-semibold">{{ tab.label }}</span>
      </button>
    </nav>

    <!-- 全局轻提示 -->
    <GlobalToast v-if="toastMessage" :message="toastMessage" :type="toastType" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from "vue";
import GlobalToast from '../components/ui/GlobalToast.vue';
import LicenseStatusBar from '../components/LicenseStatusBar.vue';
import { useNotifications } from '../composables/useNotifications';

const { toastMessage, toastType } = useNotifications();
import {
  Home,
  Package,
  Truck,
  FileText,
  Users,
  Settings,
  RefreshCw,
} from "lucide-vue-next";
import { useTheme } from "../composables/useTheme";
import { usePlugins } from "../composables/usePlugins";

import MobileDashboardView from "./MobileDashboardView.vue";
import MobileProductsView from "./MobileProductsView.vue";
import MobileProcurementView from "./MobileProcurementView.vue";
import MobileOrderHistoryView from "./MobileOrderHistoryView.vue";
import MobileClientsView from "./MobileClientsView.vue";
import MobileSettingsView from "./MobileSettingsView.vue";
import { useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { usePullToRefresh } from "../composables/usePullToRefresh";

useTheme();

const scrollContainer = ref(null);
const currentViewRef = ref(null);

const refreshCurrentView = async () => {
  const view = currentViewRef.value;
  if (view && typeof view.refresh === "function") {
    await view.refresh();
    return;
  }
  window.dispatchEvent(new Event("mobile-refresh"));
};

const { pullDistance, isRefreshing, isReady } = usePullToRefresh(scrollContainer, refreshCurrentView);

const scrollToTop = () => {
  const container = scrollContainer.value;
  if (!container || container.scrollTop <= 0) return;
  container.scrollTo({ top: 0, behavior: "smooth" });
};

// Tocar la franja superior de la pantalla (título/zona segura) vuelve arriba.
// Se usa un listener global en vez de un overlay para no bloquear avatar,
// botones de escaneo, filtros ni ningún control del encabezado.
const handleTopEdgeTap = (event) => {
  const container = scrollContainer.value;
  if (!container || container.scrollTop <= 0) return;
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (target.closest("button, a, input, textarea, select, label, [role='button'], [data-mobile-no-top]")) {
    return;
  }
  const safeTop = parseFloat(getComputedStyle(container).paddingTop) || 0;
  if (event.clientY > safeTop + 20) return;
  scrollToTop();
};

onMounted(() => {
  document.addEventListener("click", handleTopEdgeTap, true);
});
onUnmounted(() => {
  document.removeEventListener("click", handleTopEdgeTap, true);
});

const handleTabChange = (key) => {
  targetOrderId.value = null; // 🌟 手动点击底部导航时，清空接力单号
  activeTab.value = key;
};

const handleNavigateToOrder = (e) => {
  targetOrderId.value = e.detail;
  activeTab.value = 'transactions'; // 注意：底层 key 是 transactions (对应 Pedidos)
};


// 允许子页面通过触发事件来切换底部 Tab
const handleSwitchTab = (e) => {
  if (e.detail) activeTab.value = e.detail;
};
onMounted(() => {
  window.addEventListener('switch-mobile-tab', handleSwitchTab);
});
onUnmounted(() => {
  window.removeEventListener('switch-mobile-tab', handleSwitchTab);
});

onMounted(() => {
  window.addEventListener('navigate-to-order', handleNavigateToOrder);
});

onUnmounted(() => {
  window.removeEventListener('navigate-to-order', handleNavigateToOrder);
});

const { getMobileTabs } = usePlugins();
const activeTab = ref("home");
const targetOrderId = ref(null);

// icon 组件表（lucide 依赖保持在 MobileLayout 内，不进 registry）
const ICON_MAP = {
  Home,
  Package,
  Truck,
  FileText,
  Users,
  Settings,
};

// 视图组件表
const VIEW_MAP = {
  MobileDashboardView,
  MobileProductsView,
  MobileProcurementView,
  MobileOrderHistoryView,
  MobileClientsView,
  MobileSettingsView,
};

// label 多语言映射（与 Sidebar 的 ICON_MAP 同构：数据在 manifest，映射表在组件）
const MOBILE_LABELS = {
  home: { zh: "首页", es: "Inicio", en: "Home" },
  products: { zh: "产品", es: "Productos", en: "Products" },
  purchases: { zh: "采购", es: "Compras", en: "Purchases" },
  orders: { zh: "订单", es: "Pedidos", en: "Orders" },
  clients: { zh: "客户", es: "Clientes", en: "Clients" },
  mine: { zh: "我的", es: "Mi Perfil", en: "Me" },
};

const { currentLang } = useI18n();
const { hasPermission, hasAnyPermission } = usePermissions();

const canAccessTab = (tab) => {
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

watch(activeTab, () => {
  if (scrollContainer.value) scrollContainer.value.scrollTop = 0;
});
</script>

<style scoped>
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.25s cubic-bezier(0.25, 1, 0.5, 1);
}
.fade-slide-enter-from {
  opacity: 0;
  transform: translateX(10px);
}
.fade-slide-leave-to {
  opacity: 0;
  transform: translateX(-10px);
}
</style>
