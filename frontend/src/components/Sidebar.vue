<!-- src/components/Sidebar.vue -->
<template>
  <aside
    :class="[
      'fixed md:static inset-y-0 left-0 z-30 bg-surface border-r border-line flex flex-col transition-all duration-300 shrink-0 relative group/sidebar',
      mobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0',
      isCollapsed ? 'w-[64px]' : 'w-[240px]',
    ]"
  >
    <!-- Logo 区域 -->
    <div
      :class="[
        'h-16 border-b border-line/60 flex items-center shrink-0 bg-surface/40 transition-all overflow-hidden',
        isCollapsed ? 'justify-center px-0' : 'justify-between px-4',
      ]"
    >
      <!-- 展开状态：显示 Logo 和标题 -->
      <div
        v-show="!isCollapsed"
        @click.stop.prevent="handleMenuClick('dashboard')"
        class="flex items-center gap-3 cursor-pointer hover:opacity-80 transition-opacity"
      >
        <img
          src="/brand/nova-app-icon.svg"
          alt="NOVA POS"
          class="w-8 h-8 shrink-0 object-contain drop-shadow-sm"
        />
        <span class="text-lg font-black text-primary leading-tight tracking-wide whitespace-nowrap">NOVA POS</span>
      </div>

      <!-- 折叠/展开按钮 (通过 isCollapsed 控制居中或靠右) -->
      <button
        @click="$emit('update:isCollapsed', !isCollapsed)"
        class="text-muted hover:text-primary p-1.5 rounded-lg hover:bg-surface-raised border border-transparent hover:border-line transition-colors shrink-0 flex items-center justify-center"
        :title="isCollapsed ? $tv('Expandir') : $tv('Colapsar')"
      >
        <ChevronsLeft :size="20" v-if="!isCollapsed" />
        <ChevronsRight :size="20" v-else />
      </button>
    </div>

    <!-- 菜单列表区 -->
    <nav class="flex-1 overflow-y-auto py-4 px-2 space-y-6 custom-scrollbar">
      <div v-for="(group, gIdx) in groupedMenuItems" :key="gIdx" class="space-y-1">
        <!-- 分组标题 (折叠时隐藏) -->
        <div v-show="!isCollapsed" class="px-3 text-[11px] font-bold text-muted uppercase tracking-wider mb-2 mt-4 first:mt-0">
          {{ group.title }}
        </div>
        
        <!-- 菜单项 -->
        <button
          v-for="item in group.items"
          :key="item.key"
          :data-testid="'nav-' + item.key"
          @click="handleMenuClick(item.key)"
          :class="[
            'w-full flex items-center rounded-xl transition-all font-bold text-sm',
            isCollapsed ? 'justify-center px-0 py-3' : 'gap-3 px-3 py-2.5',
            activeTab === item.key
              ? 'bg-accent text-white shadow-md shadow-accent/20'
              : 'text-secondary hover:bg-surface-raised hover:text-primary'
          ]"
          :title="isCollapsed ? t.menu[item.labelKey || item.key] : ''"
        >
          <component :is="item.icon" :size="20" class="shrink-0" />
          <span v-show="!isCollapsed" class="truncate">{{ t.menu[item.labelKey || item.key] }}</span>
        </button>
      </div>
    </nav>

    <!-- 底部实时时间胶囊 -->
    <div
      class="p-3 border-t border-line/60 shrink-0 bg-surface/40 flex flex-col gap-2"
    >
      <div
        class="w-full h-10 bg-surface/80 backdrop-blur-md rounded-xl flex items-center justify-center border border-line/80 shadow-sm text-xs font-mono font-semibold text-primary transition-all overflow-hidden"
        :class="isCollapsed ? 'px-0' : 'px-3 gap-2'"
        :title="currentDateTime"
      >
        <span
          v-show="!isCollapsed"
          class="truncate tabular-nums tracking-wide"
          >{{ currentDateTime }}</span
        >
        <!-- 收起态内宽只有 40px：只放 HH:MM 并禁止换行，避免 HH:MM:SS 被裁切/挤成两行 -->
        <span
          v-if="isCollapsed"
          class="text-[11px] text-center leading-none whitespace-nowrap tabular-nums"
        >
          {{ collapsedTime }}
        </span>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ChevronsLeft, ChevronsRight,  BarChart3, BookOpenCheck, Calculator, ClipboardList, Database, FileText, History, LayoutDashboard, LibraryBig, Package, Receipt, ShieldAlert, ShieldCheck, ShoppingCart, TrendingDown, TrendingUp, Truck, Users, Wallet } from "lucide-vue-next";;

import { ref, computed, onMounted  } from "vue";;;
import { useI18n } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { usePlugins } from "../composables/usePlugins";
import { useFiscalMode } from "../composables/useFiscalMode";
import { useCashControlMode } from "../composables/useCashControlMode";
import { getDesktopTabGroups } from "../plugins/registry";
import { expandLegacyPermissions } from "../utils/staffPermissions";
import { isPosOnlyOperator } from "../utils/operatorScope";


const props = defineProps({
  activeTab: String,
  mobileMenuOpen: Boolean,
  currentDateTime: String,
  isCollapsed: { type: Boolean, default: false },
});

const emit = defineEmits([
  "update:activeTab",
  "update:mobileMenuOpen",
  "update:isCollapsed",
  "update:is-collapsed",
  "menu-click",
]);

// 收起态只显示 HH:MM（完整日期时间在悬浮 title 里）。
const collapsedTime = computed(() => {
  const time = String(props.currentDateTime || "").split(" ")[1] || "";
  return time.slice(0, 5) || "--:--";
});

const { t } = useI18n();
const { currentUserObj } = useAuth();
const { isPluginEnabled } = usePlugins();
const { fiscalModeEnabled, loadFiscalMode } = useFiscalMode();
const { isSimpleMode, loadCashControlMode } = useCashControlMode();

onMounted(() => {
  loadFiscalMode();
  loadCashControlMode();
});

const handleMenuClick = (key) => {
  emit("update:activeTab", key);
  emit("update:mobileMenuOpen", false);
  emit("menu-click", key);
};

const toggleSidebar = () => {
  emit("update:isCollapsed", !props.isCollapsed);
  emit("update:is-collapsed", !props.isCollapsed);
};

const collapsedGroups = ref([]);
const toggleGroup = (index) => {
  if (collapsedGroups.value.includes(index)) {
    collapsedGroups.value = collapsedGroups.value.filter((i) => i !== index);
  } else {
    collapsedGroups.value.push(index);
  }
};

// 4.1.2：tab 分组从 manifest 读取（icons 保留在 Sidebar 侧，避免 lucide 耦合到 registry）
const ICON_MAP = {
  LayoutDashboard,
  TrendingUp,
  TrendingDown,
  Package,
  ClipboardList,
  Users,
  ShoppingCart,
  Truck,
  History,
  Calculator,
  FileText,
  ShieldCheck,
  ShieldAlert,
  Database,
  Wallet,
  BarChart3,
  BookOpenCheck,
  LibraryBig,
  Receipt,
};

const groupedMenuItems = computed(() => {
  const groups = getDesktopTabGroups(isPluginEnabled).map((g) => ({
    title: t.value.menu[g.titleKey],
    items: g.items.map((item) => {
      // 显式构造：输出对象结构与原硬编码完全一致（不含 iconName 残留）
      const mapped = { key: item.key, icon: ICON_MAP[item.iconName] };
      if (item.labelKey) mapped.labelKey = item.labelKey;
      if (item.plugin) mapped.plugin = item.plugin;
      if (item.requiredPerm) mapped.requiredPerm = item.requiredPerm;
      if (item.requiredPermsAny)
        mapped.requiredPermsAny = item.requiredPermsAny;
      if (item.requiredPermsAll)
        mapped.requiredPermsAll = item.requiredPermsAll;
      if (item.highlight) mapped.highlight = item.highlight;
      if (item.backOffice) mapped.backOffice = item.backOffice;
      return mapped;
    }),
  }));

  // 税控模式关闭时，销售组保持旧菜单：Detal / Mayor，且不出现 Facturación。
  // 开启后：pos 改名为 Presupuestos，并显示只做正单的 Facturación 入口。
  if (fiscalModeEnabled.value) {
    groups.forEach((group) => {
      group.items = group.items.map((item) => {
        if (item.key === "pos") return { ...item, labelKey: "presupuestos" };
        return item;
      });
    });
  } else {
    groups.forEach((group) => {
      group.items = group.items.filter((item) => item.key !== "fiscal");
    });
  }

  const role = currentUserObj.value?.role || "staff";
  const userPerms = expandLegacyPermissions(
    currentUserObj.value?.permissions || [],
  );

  // 收银员只能看到收银台：判定统一走 utils/operatorScope，
  // 移动端 tabs 共用同一套规则，避免窄窗里冒出桌面没有的后台入口。
  const posOnly = isPosOnlyOperator(currentUserObj.value);

  return groups
    .map((group) => {
      const filteredItems = group.items.filter((item) => {
        if (item.plugin && !isPluginEnabled(item.plugin)) return false;
        if (item.backOffice && posOnly) return false;
        // 极简模式不强制开班/关班：隐藏「Cierre de caja」，报表里仍有只读经营日报。
        if (item.key === "cash_register" && isSimpleMode.value) return false;
        // 审计仅超级管理员可见；不能走 permission 通配符把 admin 放进来。
        if (item.key === "audit_logs" && role !== "super_admin") return false;
        if (
          role === "super_admin" ||
          role === "admin" ||
          userPerms.includes("*")
        )
          return true;
        if (item.requiredPerm && !userPerms.includes(item.requiredPerm))
          return false;
        if (
          item.requiredPermsAny &&
          !item.requiredPermsAny.some((permission) =>
            userPerms.includes(permission),
          )
        )
          return false;
        if (
          item.requiredPermsAll &&
          !item.requiredPermsAll.every((permission) =>
            userPerms.includes(permission),
          )
        )
          return false;
        return true;
      });
      return { title: group.title, items: filteredItems };
    })
    .filter((group) => group.items.length > 0);
});
</script>

<style scoped>
.custom-scrollbar {
  scrollbar-width: thin;
  scrollbar-color: transparent transparent;
  transition: scrollbar-color 0.3s ease;
}
.custom-scrollbar:hover {
  scrollbar-color: rgba(255, 255, 255, 0.6) transparent;
}
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background-color: transparent;
  border-radius: 10px;
  transition: background-color 0.3s ease;
}
.custom-scrollbar:hover::-webkit-scrollbar-thumb {
  background-color: rgba(255, 255, 255, 0.6);
}
.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background-color: rgba(255, 255, 255, 0.95);
}
</style>
