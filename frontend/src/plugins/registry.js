/**
 * 前端插件注册表。
 *
 * 说明：
 * - 本文件是前端唯一的"哪些行业插件可用"的事实来源。
 * - enabled=false 的插件：manifest 保留，但 UI 不渲染其 tab、路由不加载。
 * - 后续 4.1.x 会把 Sidebar / App.vue / MobileLayout 的 tab 定义迁移到这里。
 * - 当前里程碑只声明插件，不动任何现有 DOM。
 */

export const PLUGINS = Object.freeze({
  core: {
    code: "core",
    label: "核心",
    description:
      "通用 POS/ERP 核心：汇率、双币、多通道支付、SENAT 小票、Cierre",
    enabled: true,
  },
  products: {
    code: "products",
    label: "通用商品",
    description: "Búsqueda cruzada de códigos, compatibilidad de productos y crédito de clientes",
    enabled: true,
  },
  fmcg: {
    code: "fmcg",
    label: "超市/快消",
    description: "多包装单位、称重码、组合包、找零钱包",
    enabled: true,
  },
});

export function isPluginEnabled(code) {
  return PLUGINS[code]?.enabled === true;
}

export function listEnabledPlugins() {
  return Object.values(PLUGINS).filter((p) => p.enabled);
}

/**
 * 桌面端侧边栏 tab 分组清单。
 *
 * 约束：
 * - 顺序、item key、labelKey、requiredPerm 必须与 Sidebar.vue 原来的硬编码完全一致。
 * - icon 用 iconName 字符串（lucide-vue-next 的具名导出），Sidebar 侧维护 ICON_MAP。
 * - plugin 字段决定该 group 是否需要插件启用：未启用的插件对应 group 会被过滤。
 */
export const DESKTOP_TAB_GROUPS = Object.freeze([
  {
    plugin: "core",
    titleKey: "groupCore",
    items: [
      { key: "dashboard", iconName: "LayoutDashboard", requiredPerm: "financial:view" },
      {
        key: "financial",
        iconName: "TrendingUp",
        requiredPerm: "financial:view",
        requiredPermsAll: ["data:cost_view", "data:profit_view"],
      },
      {
        key: "expenses",
        iconName: "TrendingDown",
        requiredPerm: "financial:view",
      },
      {
        key: "payroll",
        iconName: "Wallet",
        requiredPerm: "payroll:view",
      },
      {
        key: "reports",
        iconName: "BarChart3",
        backOffice: true,
        requiredPermsAny: [
          "financial:view",
          "procurement:view",
          "parts:view",
          "clients:view",
          "shift:report",
          "users:manage",
        ],
      },
      {
        key: "accounting",
        iconName: "BookOpenCheck",
        backOffice: true,
        requiredPerm: "accounting:view",
      },
    ],
  },
  {
    plugin: "products",
    titleKey: "groupWarehouse",
    items: [
      {
        key: "parts",
        labelKey: "parts",
        iconName: "Package",
        backOffice: true,
        requiredPermsAny: ["parts:view", "transactions:history"],
      },
      {
        key: "procurement",
        iconName: "ShoppingCart",
        requiredPerm: "procurement:view",
      }, // 从销售移入仓储
    ],
  },
  {
    plugin: "core",
    titleKey: "groupSales",
    items: [
      { key: "pos", iconName: "Calculator", requiredPerm: "pos:access" }, // Detal / Mayor 共用入口
      { key: "fiscal", labelKey: "fiscal", iconName: "Receipt", requiredPerm: "pos:access" }, // 正单入口（税控模式开启时显示）
      { key: "clients", iconName: "Users", requiredPerm: "clients:view", backOffice: true },
      { key: "quotations", iconName: "FileText", requiredPerm: "quotations:export" },
      {
        key: "cash_register",
        labelKey: "cashRegister",
        iconName: "FileText",
        // 收银结算要绑本机收银台，而设备分配接口要 pos:access；
        // 只给 shift:report 的纯记账账号进来只会吃 403，干脆不给入口。
        requiredPerm: "pos:access",
        requiredPermsAny: ["shift:report", "shift:manage"],
      },
    ],
  },
  {
    plugin: "core",
    titleKey: "groupSystem",
    items: [
      {
        key: "audit_logs",
        labelKey: "auditLogs",
        iconName: "ShieldAlert",
        // 审计只给 super_admin，由 Sidebar 的角色判断控制，不走员工权限。
      },
      {
        key: "backup",
        iconName: "Database",
        requiredPermsAny: ["settings:manage", "db:maintenance", "users:manage"],
      },
    ],
  },
]);

/**
 * 返回经过插件开关过滤后的 tab 分组。
 * @param {(code: string) => boolean} isPluginEnabled
 */
export function getDesktopTabGroups(isPluginEnabled) {
  return DESKTOP_TAB_GROUPS.filter((g) => isPluginEnabled(g.plugin)).map(
    (g) => ({ titleKey: g.titleKey, items: g.items }),
  );
}

/**
 * 移动端底部 tab 清单。
 *
 * 约束：
 * - 顺序、key、labelKey 必须与 MobileLayout.vue 原硬编码完全一致
 * - iconName / componentKey 由 MobileLayout.vue 侧维护映射表
 *   （icon / View 依赖不进 registry，避免 lucide 与 View 耦合到 manifest）
 * - plugin 字段决定该 tab 是否需要插件启用
 */
export const MOBILE_TAB_GROUPS = Object.freeze([
  {
    plugin: "core",
    key: "home",
    labelKey: "home",
    iconName: "Home",
    componentKey: "MobileDashboardView",
  },
  {
    plugin: "products",
    key: "products",
    labelKey: "products",
    iconName: "Package",
    componentKey: "MobileProductsView",
    requiredPerm: "parts:view",
    backOffice: true,
  },
  {
    plugin: "core",
    key: "transactions",
    labelKey: "orders",
    iconName: "FileText",
    componentKey: "MobileOrderHistoryView",
    requiredPermsAny: ["pos:access", "transactions:history"],
  },
  {
    plugin: "core",
    key: "clients",
    labelKey: "clients",
    iconName: "Users",
    componentKey: "MobileClientsView",
    requiredPerm: "clients:view",
    backOffice: true,
  },
  {
    plugin: "core",
    key: "mine",
    labelKey: "mine",
    iconName: "Settings",
    componentKey: "MobileSettingsView",
  },
]);

export function getMobileTabs(isPluginEnabled) {
  return MOBILE_TAB_GROUPS.filter((t) => isPluginEnabled(t.plugin));
}
