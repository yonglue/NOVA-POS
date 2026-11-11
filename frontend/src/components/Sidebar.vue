<!-- src/components/Sidebar.vue -->
<template>
  <div
    v-if="mobileMenuOpen"
    @click="$emit('update:mobileMenuOpen', false)"
    class="fixed inset-0 bg-slate-950/45 backdrop-blur-md z-20 md:hidden transition-opacity"
  ></div>

  <aside
    :class="[
      'fixed md:static inset-y-0 left-0 z-30 bg-surface  border-r border-line  flex flex-col transition-all duration-300 shrink-0 relative group/sidebar',
      mobileMenuOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0',
      isCollapsed ? 'w-[64px]' : 'w-[200px]',
    ]"
  >
    <!-- Logo 区域 -->
    <div
      :class="[
        'h-16 border-b border-line/60  flex items-center shrink-0 bg-surface/40 /40 transition-all',
        isCollapsed ? 'justify-center px-0' : 'justify-between px-3',
      ]"
    >
      <!-- 展开状态：显示 Logo 和标题 -->
      <div
        v-show="!isCollapsed"
        @click.stop.prevent="handleMenuClick('dashboard')"
        class="flex items-center gap-3 overflow-hidden cursor-pointer hover:opacity-80 transition-opacity"
        :title="t.common.backToHome"
      >
        <div
          class="w-8 h-8 min-w-[32px] rounded bg-accent flex items-center justify-center text-white shadow-sm shrink-0"
        >
          <Cpu :size="20" />
        </div>
        <div class="whitespace-nowrap transition-opacity duration-300">
          <h1 class="font-bold text-sm tracking-tight text-primary">TOS ERP</h1>
          <p
            class="text-[10px] text-muted font-medium tracking-wide"
          >
            Gestión Comercial
          </p>
        </div>
      </div>

      <!-- 桌面端折叠/展开按钮 (常驻原位) -->
      <button
        type="button"
        @click.stop="toggleSidebar"
        class="hidden md:flex p-1.5 text-muted bg-transparent hover:bg-surface-raised hover:text-primary dark:text-muted rounded-lg cursor-pointer transition-colors"
        :title="isCollapsed ? t.common.expand : t.common.collapse"
      >
        <!-- 图标根据折叠状态切换 -->
        <svg
          v-if="isCollapsed"
          xmlns="http://www.w3.org/2000/svg"
          class="w-5 h-5 text-muted hover:text-accent dark:text-accent"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2.5"
            d="M13 5l7 7-7 7M5 5l7 7-7 7"
          />
        </svg>
        <svg
          v-else
          xmlns="http://www.w3.org/2000/svg"
          class="w-4 h-4"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M11 19l-7-7 7-7m8 14l-7-7 7-7"
          />
        </svg>
      </button>

      <!-- 移动端关闭按钮 -->
      <button
        type="button"
        @click="$emit('update:mobileMenuOpen', false)"
        class="md:hidden p-1.5 text-muted hover:text-primary dark:text-muted dark:hover:text-slate-300 rounded-lg cursor-pointer"
      >
        ×
      </button>
    </div>

    <!-- 导航菜单列表 -->
    <nav
      class="flex-1 px-3 py-4 space-y-3 overflow-y-auto overflow-x-hidden custom-scrollbar"
    >
      <div
        v-for="(group, groupIndex) in groupedMenuItems"
        :key="groupIndex"
        class="space-y-1"
      >
        <!-- 分组标题 -->
        <div
          v-show="!isCollapsed"
          @click.stop.prevent="toggleGroup(groupIndex)"
          class="flex items-center justify-between px-3 pb-1 text-[11px] font-black tracking-wider text-muted uppercase cursor-pointer hover:text-primary dark:hover:text-slate-300 transition-colors select-none"
        >
          <span>{{ group.title }}</span>
          <svg
            xmlns="http://www.w3.org/2000/svg"
            :class="[
              'w-3 h-3 transition-transform duration-300',
              collapsedGroups.includes(groupIndex) ? '-rotate-90' : '',
            ]"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M19 9l-7 7-7-7"
            />
          </svg>
        </div>

        <!-- 组内菜单项 -->
        <div
          v-show="isCollapsed || !collapsedGroups.includes(groupIndex)"
          class="space-y-0.5"
        >
          <button
            type="button"
            v-for="item in group.items"
            :key="item.key"
            :data-testid="`nav-${item.key}`"
            @click.stop.prevent="handleMenuClick(item.key)"
            :title="isCollapsed ? t.menu[item.labelKey || item.key] : ''"
            :class="[
              'w-full flex items-center rounded-md font-bold text-sm tracking-wide transition-all duration-200 cursor-pointer relative group',
              isCollapsed
                ? 'justify-center px-0 py-2.5 my-1'
                : 'px-2.5 py-2 my-0.5',
              activeTab === item.key
                ? 'bg-accent text-white shadow-sm dark:bg-accent '
                : item.highlight
                  ? 'bg-blue-500/10 text-accent dark:text-accent/20  hover:bg-blue-500/10 dark:hover:bg-blue-900/30'
                  : 'text-secondary  hover:bg-surface-raised hover:text-primary dark:hover:text-slate-200',
            ]"
          >
            <!-- 激活态左侧小竖条 -->
            <div
              v-if="activeTab === item.key"
              class="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-4 bg-surface dark:bg-accent rounded-r-full pointer-events-none hidden dark:block"
            ></div>

            <component
              :is="item.icon"
              :size="18"
              :class="[
                'shrink-0 transition-colors',
                activeTab === item.key
                  ? 'text-white dark:text-accent'
                  : 'text-muted group-hover:text-secondary dark:text-muted dark:group-hover:text-slate-300',
              ]"
            />
            <span
              v-show="!isCollapsed"
              class="truncate leading-tight text-left whitespace-nowrap ml-3"
            >
              {{ t.menu[item.labelKey || item.key] }}
            </span>
          </button>
        </div>

        <!-- 组间分隔线 -->
        <div
          v-if="groupIndex < groupedMenuItems.length - 1"
          class="pt-2.5 mx-3 border-b border-line/50 /50"
        ></div>
      </div>
    </nav>

    <!-- 底部实时时间胶囊 -->
    <div
      class="p-3 border-t border-line/60 shrink-0 bg-surface/40 /40 flex flex-col gap-2"
    >
      <div
        class="w-full h-10 bg-surface/80 /80 backdrop-blur-md rounded-xl flex items-center justify-center border border-white/80 shadow-sm text-xs font-mono font-semibold text-primary transition-all overflow-hidden"
        :class="isCollapsed ? 'px-0' : 'px-3 gap-2'"
      >
        <span
          v-show="!isCollapsed"
          class="truncate tabular-nums tracking-wide"
          >{{ currentDateTime }}</span
        >
        <span
          v-if="isCollapsed"
          class="text-[10px] text-center leading-tight text-muted tabular-nums"
        >
          {{ currentDateTime.split(" ")[1] || "⏱" }}
        </span>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref, computed } from "vue";
import { useI18n } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { usePlugins } from "../composables/usePlugins";
import { getDesktopTabGroups } from "../plugins/registry";
import {
  Cpu,
  LayoutDashboard,
  TrendingUp,
  TrendingDown,
  Package,
  ShieldCheck,
  Users,
  ShoppingCart,
  History,
  Calculator,
  FileText,
  Database,
  ShieldAlert,
  ClipboardList,
  Wallet,
} from "lucide-vue-next";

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

const { t } = useI18n();
const { currentUserObj } = useAuth();
const { isPluginEnabled } = usePlugins();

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
  History,
  Calculator,
  FileText,
  ShieldCheck,
  ShieldAlert,
  Database,
  Wallet,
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
      if (item.highlight) mapped.highlight = item.highlight;
      return mapped;
    }),
  }));

  const role = currentUserObj.value?.role || "staff";
  const userPerms = currentUserObj.value?.permissions || [];

  return groups
    .map((group) => {
      const filteredItems = group.items.filter((item) => {
        if (item.plugin && !isPluginEnabled(item.plugin)) return false;
        if (
          role === "super_admin" ||
          role === "admin" ||
          userPerms.includes("*")
        )
          return true;
        if (item.requiredPerm) return userPerms.includes(item.requiredPerm);
        if (item.requiredPermsAny)
          return item.requiredPermsAny.some((permission) =>
            userPerms.includes(permission),
          );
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
