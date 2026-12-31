import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
  showToast: vi.fn(),
  exportReportes: vi.fn(async () => true),
  access: { role: "manager", permissions: new Set(["financial:view", "financial:manage"]) },
}));

vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return {
    isMobileOnline: ref(true),
    fetchMobileCached: mocks.fetchMobileCached,
  };
});
vi.mock("../utils/api", () => ({
  apiFetch: mocks.apiFetch,
  readApiError: mocks.readApiError,
}));
vi.mock("../composables/useI18n", async () => {
  const { ref } = await import("vue");
  return {
    localize: (value) => value,
    localizeReactive: (source) => source,
    localizeTemplate: (text, params = {}) =>
      String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
    getLanguage: () => "es",
    useI18n: () => ({ currentLang: ref("es"), setLanguage: vi.fn() }),
  };
});
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: (permission) => mocks.access.permissions.has(permission) }),
}));
vi.mock("../composables/useAuth", async () => {
  const { ref } = await import("vue");
  const user = ref({ role: mocks.access.role, username: "tester" });
  return { useAuth: () => ({ currentUserObj: user }) };
});
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("../composables/useExports", () => ({
  useExports: () => ({ exportReportes: mocks.exportReportes }),
}));
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  whenMobileBackSettled: vi.fn(async () => {}),
  isIOSStandalonePwa: () => false,
}));

import { isMobileOnline } from "./offline";
import { useAuth } from "../composables/useAuth";
import MobileExpensesSheet from "./MobileExpensesSheet.vue";

const globalConfig = { config: { globalProperties: { $tv: (text) => text } } };

const expense = (id, description) => ({
  id,
  description,
  category: "Servicios",
  amount: 10,
  currency: "USD",
  exchange_rate: 1,
  payment_method: "Cash_USD",
  expense_date: "2026-12-30",
  created_by: "Admin",
});

beforeEach(() => {
  document.body.innerHTML = "";
  localStorage.clear();
  mocks.fetchMobileCached.mockReset();
  mocks.apiFetch.mockReset();
  mocks.showToast.mockReset();
  mocks.access.role = "manager";
  mocks.access.permissions = new Set(["financial:view", "financial:manage"]);
  isMobileOnline.value = true;
  useAuth().currentUserObj.value.role = "manager";
});

afterEach(() => {
  document.body.innerHTML = "";
  localStorage.clear();
});

describe("MobileExpensesSheet", () => {
  it("切换周期时只采用最后一次请求的结果（避免旧请求覆盖新周期）", async () => {
    let resolveFirst;
    let resolveSecond;
    mocks.fetchMobileCached
      .mockImplementationOnce(() => new Promise((resolve) => { resolveFirst = resolve; }))
      .mockImplementationOnce(() => new Promise((resolve) => { resolveSecond = resolve; }));

    const wrapper = mount(MobileExpensesSheet, {
      props: { open: true },
      attachTo: document.body,
      global: globalConfig,
    });
    await nextTick();
    expect(mocks.fetchMobileCached).toHaveBeenCalledTimes(1);

    document.querySelector('[data-testid="period-preset-all"]').click();
    await nextTick();
    expect(mocks.fetchMobileCached).toHaveBeenCalledTimes(2);

    resolveSecond({ ok: true, data: [expense(2, "Gasto Nuevo")], fromCache: false });
    await flushPromises();
    expect(document.body.textContent).toContain("Gasto Nuevo");

    // 旧周期的请求晚到，不应覆盖当前列表
    resolveFirst({ ok: true, data: [expense(1, "Gasto Viejo")], fromCache: false });
    await flushPromises();
    expect(document.body.textContent).toContain("Gasto Nuevo");
    expect(document.body.textContent).not.toContain("Gasto Viejo");
    wrapper.unmount();
  });

  it("只读用户隐藏登记/编辑/作废入口；离线时禁止登记并显示提示", async () => {
    mocks.access.role = "vendedor";
    mocks.access.permissions = new Set(["financial:view"]);
    useAuth().currentUserObj.value.role = "vendedor";
    mocks.fetchMobileCached.mockResolvedValue({
      ok: true,
      data: [expense(1, "Alquiler")],
      fromCache: false,
    });
    const wrapper = mount(MobileExpensesSheet, {
      props: { open: true },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();

    expect(document.querySelector('[data-testid="btn-mobile-expense-new"]')).toBeNull();
    document.querySelector('[data-testid="expense-card"]').click();
    await nextTick();
    expect(document.querySelector('[data-testid="btn-mobile-expense-edit"]')).toBeNull();
    expect(document.querySelector('[data-testid="btn-mobile-expense-void"]')).toBeNull();
    wrapper.unmount();

    // 店长离线：显示只读提示，登记按钮禁用
    document.body.innerHTML = "";
    mocks.access.role = "manager";
    mocks.access.permissions = new Set(["financial:view", "financial:manage"]);
    useAuth().currentUserObj.value.role = "manager";
    isMobileOnline.value = false;
    const offlineWrapper = mount(MobileExpensesSheet, {
      props: { open: true },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();
    expect(document.querySelector('[data-testid="expense-offline-note"]')).not.toBeNull();
    expect(document.querySelector('[data-testid="btn-mobile-expense-new"]').disabled).toBe(true);
    offlineWrapper.unmount();
  });

  it("作废失败时显示专用错误文案而非加载失败", async () => {
    mocks.fetchMobileCached.mockResolvedValue({
      ok: true,
      data: [expense(5, "Internet")],
      fromCache: false,
    });
    mocks.apiFetch.mockRejectedValue(new Error("network down"));
    const wrapper = mount(MobileExpensesSheet, {
      props: { open: true },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();

    document.querySelector('[data-testid="expense-card"]').click();
    await nextTick();
    document.querySelector('[data-testid="btn-mobile-expense-void"]').click();
    await nextTick();
    const reason = document.querySelector('[data-testid="expense-void-reason"]');
    reason.value = "duplicado";
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    document.querySelector('[data-testid="expense-void-confirm"]').click();
    await flushPromises();

    expect(document.body.textContent).toContain("No se pudo anular el gasto.");
    expect(document.body.textContent).not.toContain("No se pudieron cargar los gastos.");
    wrapper.unmount();
  });
});
