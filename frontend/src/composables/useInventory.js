// src/composables/useInventory.js
//
// 库存/客户/流水/报价/看板数据与取数函数。

import { computed, ref } from "vue";
import { apiFetch, AUTH_CURRENT_USER_KEY, authStorage } from "../utils/api";
import { FEATURES } from "../config/features";
import { getAllParts, putParts, getOfflineScope } from "../offline/db";
import { loadOfflineCache, saveOfflineCache } from "../offline/cache";

const bcvRate = ref(0);
const bcvRateMeta = ref({
  source: "",
  updated_at: null,
  stale: true,
  locked: false,
  lock_date: null,
  reference_rate: null,
  reference_at: null,
});
const partsList = ref([]);
const clientsList = ref([]);
const transactionsList = ref([]);
const quotationsList = ref([]);

const stats = ref({
  total_inventory_usd: 0,
  total_inventory_bs: 0,
  total_sales_usd: 0,
  total_sales_bs: 0,
  total_skus: 0,
  low_stock_count: 0,
});

const transactionsMeta = ref({
  total: 0,
  page: 1,
  page_size: 20,
  summary: { in_total: 0, out_total: 0 },
});

/** 账号切换时清空内存缓存，避免下一位登录者短暂看到上一位的数据。 */
export function resetInventoryCaches() {
  partsList.value = [];
  clientsList.value = [];
  transactionsList.value = [];
  quotationsList.value = [];
  transactionsMeta.value = {
    total: 0,
    page: 1,
    page_size: 20,
    summary: { in_total: 0, out_total: 0 },
  };
  stats.value = {
    total_inventory_usd: 0,
    total_inventory_bs: 0,
    total_sales_usd: 0,
    total_sales_bs: 0,
    total_skus: 0,
    low_stock_count: 0,
  };
}

/** 安全取 JSON：失败时保持原值，避免一个接口挂掉导致整个页面空白 */
async function safeJson(url) {
  try {
    const res = await apiFetch(url);
    if (!res.ok) return null;
    return await res.json();
  } catch (e) {
    return null;
  }
}

// 🌟 辅助函数：从统一 authStorage（手机持久、桌面关窗即退）检查当前用户权限
const checkUserPermission = (permKey) => {
  try {
    const stored = authStorage.getItem(AUTH_CURRENT_USER_KEY);
    if (!stored) return false;
    const user = JSON.parse(stored);
    const role = user.role || "staff";
    const perms = user.permissions || [];
    if (role === "super_admin" || role === "admin" || perms.includes("*"))
      return true;
    return perms.includes(permKey);
  } catch (e) {
    return false;
  }
};

export function useInventory() {
  const fetchParts = async () => {
    if (!checkUserPermission("parts:view")) return;
    const scope = getOfflineScope();
    // 🌟 缓存优先（6.1）：首次加载秒开缓存，网络刷新后覆盖
    if (partsList.value.length === 0) {
      try {
        const cached = await getAllParts();
        if (scope !== getOfflineScope()) return;
        if (cached.length > 0) partsList.value = cached;
      } catch (_) {}
    }
    // 网络刷新：成功 → 覆盖 + 写缓存；失败 → 保留缓存（离线可用）
    try {
      const res = await apiFetch("/api/products");
      if (!res.ok) return;
      const data = await res.json();
      // 请求期间账号已切换：不能把上一个账号的商品写进当前账号的列表/缓存。
      if (scope !== getOfflineScope()) return;
      if (Array.isArray(data)) {
        // 先秒出商品列表，FMCG 单位接口失败/慢也不能阻塞 POS 加购
        partsList.value = data;
        putParts(data).catch(() => {});

        // 再把 FMCG 多包装单位合并进商品对象，单位下拉框才能拿到 units 数组。
        // 老部署没有该接口时静默回退到 Product.base_unit / packaging_unit。
        try {
          const unitsRes = await apiFetch("/api/products/units");
          if (unitsRes.ok) {
            const units = await unitsRes.json();
            if (scope !== getOfflineScope()) return;
            if (Array.isArray(units)) {
              const byProduct = new Map();
              for (const unit of units) {
                const list = byProduct.get(unit.product_id) || [];
                list.push(unit);
                byProduct.set(unit.product_id, list);
              }
              const enriched = data.map((part) => {
                const productUnits = byProduct.get(part.id) || [];
                return {
                  ...part,
                  units: productUnits,
                  has_any_units: productUnits.length > 0,
                };
              });
              partsList.value = enriched;
              putParts(enriched).catch(() => {});
            }
          }
        } catch (_) {
          /* 没有 FMCG 接口时继续用 Product 上的基础/包装单位 */
        }
      }
    } catch (e) {
      // 网络错：如果 partsList 还空，再兜底一次缓存
      if (scope !== getOfflineScope()) return;
      if (partsList.value.length === 0) {
        const cached = await getAllParts().catch(() => []);
        if (scope !== getOfflineScope()) return;
        if (cached.length > 0) partsList.value = cached;
      }
    }
  };
  const fetchClients = async () => {
    if (!checkUserPermission("clients:view")) return;
    const scope = getOfflineScope();
    const data = await safeJson("/api/clients");
    // 请求期间账号已切换：不能把上一个账号的客户写进当前账号的缓存。
    if (scope !== getOfflineScope()) return;
    if (Array.isArray(data)) {
      clientsList.value = data;
      saveOfflineCache("clients", data);
      return;
    }
    // 离线/接口不可达：回退上次成功同步的客户快照，收银台仍可选客户挂账。
    if (clientsList.value.length === 0) {
      const cached = loadOfflineCache("clients");
      if (Array.isArray(cached)) clientsList.value = cached;
    }
  };

  const fetchTransactions = async (opts = {}) => {
    // 合并到库存历史后，旧流水列表不再取数；保留函数供回退开关使用。
    if (FEATURES.unifiedInventoryHistory) return;
    if (!checkUserPermission("transactions:history")) return;
    const page = opts.page ?? transactionsMeta.value.page ?? 1;
    const pageSize = opts.pageSize ?? transactionsMeta.value.page_size ?? 20;
    const type = opts.type ?? "";
    const q = opts.q ?? "";
    const startDate = opts.startDate ?? "";
    const endDate = opts.endDate ?? "";

    const params = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    });
    if (type) params.set("tx_type", type);
    if (q) params.set("q", q);
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    const data = await safeJson(`/api/transactions?${params.toString()}`);
    if (data && Array.isArray(data.items)) {
      transactionsList.value = data.items;
      transactionsMeta.value = {
        total: data.total ?? 0,
        page: data.page ?? page,
        page_size: data.page_size ?? pageSize,
        summary: data.summary ?? { in_total: 0, out_total: 0 },
      };
    } else if (Array.isArray(data)) {
      // 兼容兜底：万一后端还是老结构
      transactionsList.value = data;
      transactionsMeta.value = {
        total: data.length,
        page: 1,
        page_size: data.length || 20,
        summary: { in_total: 0, out_total: 0 },
      };
    }
  };
  const fetchQuotations = async () => {
    if (!checkUserPermission("quotations:export")) return;
    const data = await safeJson("/api/quotations");
    if (data) quotationsList.value = data;
  };

  const fetchDashboardStats = async () => {
    const data = await safeJson("/api/dashboard/stats");
    if (data) stats.value = data;
  };

  // 🌟 从后端取“实际用于计价”的权威汇率快照（含来源/时间/是否过期）
  const fetchBcvRate = async () => {
    const scope = getOfflineScope();
    const data = await safeJson("/api/settings/bcv-rate");
    if (scope !== getOfflineScope()) return;
    if (data) {
      bcvRate.value = Number(data.rate) || 0;
      bcvRateMeta.value = {
        source: data.source || "",
        updated_at: data.updated_at || null,
        stale: data.stale !== false,
        locked: data.locked === true,
        lock_date: data.lock_date || null,
        reference_rate: data.reference_rate ?? null,
        reference_at: data.reference_at || null,
        offline: false,
      };
      // 缓存最近一次成功汇率：断网/服务器不可达时离线收银仍可按上次汇率算 Bs。
      if (Number(bcvRate.value) > 0) {
        saveOfflineCache("bcv_rate", {
          rate: bcvRate.value,
          meta: bcvRateMeta.value,
        });
      }
      return;
    }
    const cached = loadOfflineCache("bcv_rate");
    if (cached && Number(cached.rate) > 0) {
      bcvRate.value = Number(cached.rate);
      bcvRateMeta.value = {
        source: cached.meta?.source || "offline_cache",
        updated_at: cached.meta?.updated_at || null,
        stale: false,
        locked: cached.meta?.locked === true,
        lock_date: cached.meta?.lock_date || null,
        reference_rate: cached.meta?.reference_rate ?? null,
        reference_at: cached.meta?.reference_at ?? null,
        offline: true,
      };
    }
  };

  // 🌟 新增：手动更新汇率并保存到本地（应急覆盖）
  const updateBcvRate = async (newRate) => {    try {
      const res = await apiFetch("/api/settings/bcv-rate", {
        method: "POST",
        body: JSON.stringify({ rate: Number(newRate) }),
      });
      if (res.ok) {
        const data = await res.json();
        bcvRate.value = Number(data.rate) || 0;
        bcvRateMeta.value = {
          source: data.source || "manual_override",
          updated_at: data.updated_at || null,
          stale: false,
          locked: true,
          lock_date: null,
          reference_rate: null,
          reference_at: null,
        };
        return true;
      }
    } catch (e) {
      console.error("更新汇率失败:", e);
    }
    return false;
  };

  /** 一次刷新全部列表（开单/删改后调用），内部自动做权限过滤 */
  const refreshAll = () => {
    const tasks = [fetchDashboardStats(), fetchBcvRate()];
    if (checkUserPermission("parts:view")) tasks.push(fetchParts());
    if (checkUserPermission("clients:view")) tasks.push(fetchClients());
    if (checkUserPermission("transactions:history"))
      tasks.push(fetchTransactions());
    if (checkUserPermission("quotations:export")) tasks.push(fetchQuotations());
    return Promise.all(tasks);
  };

  const brandsList = computed(() => [
    "ALL",
    ...Array.from(new Set(partsList.value.map((p) => p.brand))),
  ]);

  return {
    bcvRate,
    bcvRateMeta,
    partsList,
    clientsList,
    transactionsList,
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
    transactionsMeta,
  };
}
