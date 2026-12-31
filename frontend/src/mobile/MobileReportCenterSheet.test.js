import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  showToast: vi.fn(),
  exportReportes: vi.fn(async () => true),
  access: {
    permissions: new Set([
      "financial:view",
      "procurement:view",
      "procurement:pay",
      "clients:view",
      "data:cost_view",
      "data:profit_view",
    ]),
  },
}));

vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return { isMobileOnline: ref(true), fetchMobileCached: mocks.fetchMobileCached };
});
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
vi.mock("./MobileClientStatementSheet.vue", async () => {
  const { h } = await import("vue");
  return {
    default: {
      name: "ClientStatementStub",
      props: { open: Boolean, client: Object },
      setup(props) {
        return () =>
          props.open
            ? h("div", {
                "data-testid": "statement-sheet-stub",
                "data-client-id": String(props.client?.id ?? ""),
              })
            : null;
      },
    },
  };
});
vi.mock("./MobileSupplierUnpaidDocsSheet.vue", async () => {
  const { h } = await import("vue");
  return {
    default: {
      name: "SupplierDocsStub",
      props: { open: Boolean, supplier: Object, asOf: String },
      setup(props) {
        return () =>
          props.open
            ? h("div", {
                "data-testid": "supplier-docs-stub",
                "data-supplier-id": String(props.supplier?.id ?? ""),
              })
            : null;
      },
    },
  };
});
vi.mock("./MobilePurchaseOrderSheet.vue", async () => {
  const { h } = await import("vue");
  return {
    default: {
      name: "PurchaseOrderStub",
      props: { open: Boolean, orderId: [Number, String] },
      setup(props) {
        return () =>
          props.open
            ? h("div", {
                "data-testid": "purchase-order-stub",
                "data-order-id": String(props.orderId ?? ""),
              })
            : null;
      },
    },
  };
});

import MobileReportCenterSheet from "./MobileReportCenterSheet.vue";

const globalConfig = { globalProperties: { $tv: (text) => text } };

const reportPage = (overrides = {}) => ({
  columns: [],
  rows: [],
  totals: {},
  summary: {},
  top_products: [],
  total: 0,
  scope_note: "",
  generated_at: "",
  ...overrides,
});

function ok(data) {
  return Promise.resolve({ ok: true, fromCache: false, data });
}

function makeFetch() {
  return async (url) => {
    const parsed = new URL(url, "http://localhost");
    const path = parsed.pathname;
    if (path.endsWith("/sales/reports")) {
      return ok({
        reports: [
          { key: "overview", title: { es: "Resumen remoto", zh: "远程概览", en: "Remote overview" } },
          { key: "sellers", title: { es: "Vendedores remoto", zh: "远程卖家", en: "Remote sellers" } },
          { key: "items", title: { es: "Productos remoto", zh: "远程商品", en: "Remote items" } },
        ],
      });
    }
    if (path.endsWith("/sales/filters")) {
      return ok({
        filters: [
          {
            key: "operator",
            label: { es: "Operador", zh: "卖家", en: "Operator" },
            all_label: { es: "Todos", zh: "全部", en: "All" },
            options: [{ value: "ana", label: "Ana" }],
          },
        ],
      });
    }
    if (path.endsWith("/purchases/reports")) {
      return ok({
        reports: [{ key: "orders", title: { es: "Órdenes", zh: "采购订单", en: "Orders" } }],
      });
    }
    if (path.endsWith("/cartera/filters") || path.endsWith("/purchases/filters") || path.endsWith("/clients/filters") || path.endsWith("/suppliers/filters")) {
      return ok({ filters: [] });
    }
    if (path.endsWith("/sales")) {
      const report = parsed.searchParams.get("report") || "overview";
      if (report === "sellers") {
        return ok(
          reportPage({
            columns: [
              { key: "operator", label: "Operador", kind: "text" },
              { key: "margin", label: "Margen", kind: "money" },
              { key: "total_usd", label: "Total", kind: "money" },
            ],
            rows: [{ operator: "ana", margin: null, total_usd: 12 }],
            total: 1,
          }),
        );
      }
      if (report === "items") {
        return ok(
          reportPage({
            columns: [
              { key: "name", label: "Producto", kind: "text" },
              { key: "total_usd", label: "Total", kind: "money" },
            ],
            rows: [{ name: "Item Filtrado", total_usd: 12 }],
            total: 1,
          }),
        );
      }
      return ok(reportPage({ summary: { cost_incomplete: true, cost_missing_count: 2 } }));
    }
    if (path.endsWith("/purchases")) {
      return ok(
        reportPage({
          columns: [
            { key: "po_no", label: "Orden", kind: "text" },
            { key: "total_amount_usd", label: "Total", kind: "money" },
          ],
          rows: [{ id: 77, po_no: "PO-77", total_amount_usd: 5 }],
          total: 1,
        }),
      );
    }
    if (path.endsWith("/clients")) {
      return ok(
        reportPage({
          columns: [
            { key: "client_name", label: "Cliente", kind: "text" },
            { key: "debt_usd", label: "Deuda", kind: "money" },
          ],
          rows: [{ id: 33, client_name: "Cliente Cartera", debt_usd: 8 }],
          total: 1,
        }),
      );
    }
    if (path.endsWith("/suppliers")) {
      return ok(
        reportPage({
          columns: [
            { key: "supplier_name", label: "Proveedor", kind: "text" },
            { key: "debt_usd", label: "Deuda", kind: "money" },
          ],
          rows: [{ id: 44, supplier_name: "Proveedor Cartera", debt_usd: 9 }],
          total: 1,
        }),
      );
    }
    return ok(reportPage());
  };
}

function mountSheet() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return mount(MobileReportCenterSheet, {
    props: { open: true, activePreset: "today", startDate: "2026-12-30", endDate: "2026-12-30" },
    attachTo: document.body,
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
      config: globalConfig,
    },
  });
}

beforeEach(() => {
  document.body.innerHTML = "";
  mocks.fetchMobileCached.mockReset();
  mocks.fetchMobileCached.mockImplementation(makeFetch());
  mocks.showToast.mockReset();
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileReportCenterSheet", () => {
  it("打开时加载远端目录、显示成本警告；卖家下钻保留 operator 筛选", async () => {
    const wrapper = mountSheet();
    await flushPromises();
    await flushPromises();

    expect(
      mocks.fetchMobileCached.mock.calls.some(([url]) => url.includes("/api/reports/center/sales/reports?lang=es")),
    ).toBe(true);
    expect(document.body.textContent).toContain("Resumen remoto");
    expect(document.querySelector('[data-testid="report-cost-incomplete"]')).not.toBeNull();

    document.querySelector('[data-testid="report-subreport-sellers"]').click();
    await flushPromises();
    await flushPromises();
    expect(document.querySelector('[data-testid="report-margin-missing"]')).not.toBeNull();

    const filter = document.querySelector('[data-testid="report-filter-operator"]');
    filter.value = "ana";
    filter.dispatchEvent(new Event("change", { bubbles: true }));
    await flushPromises();
    await flushPromises();
    expect(
      mocks.fetchMobileCached.mock.calls.some(
        ([url]) => url.includes("/sales?") && url.includes("report=sellers") && url.includes("operator=ana"),
      ),
    ).toBe(true);

    // 点击卖家行下钻到 items，必须保留 operator 筛选（旧逻辑会清空 activeFilters）
    document.querySelector('[data-testid="report-row-card"]').click();
    await flushPromises();
    await flushPromises();
    const itemCall = mocks.fetchMobileCached.mock.calls
      .map(([url]) => url)
      .filter((url) => url.includes("/api/reports/center/sales?"))
      .at(-1);
    expect(itemCall).toContain("report=items");
    expect(itemCall).toContain("operator=ana");
    expect(document.querySelector('[data-testid="report-filter-operator"]').value).toBe("ana");
    expect(document.body.textContent).toContain("Item Filtrado");
    wrapper.unmount();
  });

  it("采购订单/客户对账单/供应商未付单据点击行分别打开对应弹层", async () => {
    const wrapper = mountSheet();
    await flushPromises();
    await flushPromises();

    document.querySelector('[data-testid="report-section-purchases"]').click();
    await flushPromises();
    await flushPromises();
    document.querySelector('[data-testid="report-row-card"]').click();
    await nextTick();
    expect(document.querySelector('[data-testid="purchase-order-stub"]').dataset.orderId).toBe("77");

    document.querySelector('[data-testid="report-section-cartera"]').click();
    await flushPromises();
    await flushPromises();
    document.querySelector('[data-testid="report-row-card"]').click();
    await nextTick();
    expect(document.querySelector('[data-testid="statement-sheet-stub"]').dataset.clientId).toBe("33");

    document.querySelector('[data-testid="report-subreport-suppliers"]').click();
    await flushPromises();
    await flushPromises();
    document.querySelector('[data-testid="report-row-card"]').click();
    await nextTick();
    expect(document.querySelector('[data-testid="supplier-docs-stub"]').dataset.supplierId).toBe("44");
    wrapper.unmount();
  });
});
