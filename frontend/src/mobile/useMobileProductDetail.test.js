import { describe, expect, it, vi, beforeEach } from "vitest";
import { ref } from "vue";
import { parseProductImages, useMobileProductDetail } from "./useMobileProductDetail";

const mockApiFetch = vi.fn();
const mockReadApiError = vi.fn();
const mockIsMobileOnline = ref(true);
const mockNotifyInventoryChanged = vi.fn();

vi.mock("../utils/api", () => ({
  apiFetch: (...args) => mockApiFetch(...args),
  apiUrl: (path) => `http://api${path}`,
  readApiError: (...args) => mockReadApiError(...args),
}));

vi.mock("./offline", () => ({
  get isMobileOnline() {
    return mockIsMobileOnline;
  },
}));

vi.mock("../composables/useI18n", () => ({
  getLanguage: () => "es",
  localize: (text) => text,
  localizeTemplate: (template, vars = {}) =>
    Object.entries(vars).reduce(
      (acc, [key, value]) => acc.replaceAll(`{${key}}`, String(value)),
      template,
    ),
}));

vi.mock("../composables/useInventorySync", () => ({
  notifyInventoryChanged: (...args) => mockNotifyInventoryChanged(...args),
}));

vi.mock("./ui/overlay", () => ({
  useMobileBack: vi.fn(),
}));

describe("useMobileProductDetail", () => {
  beforeEach(() => {
    mockApiFetch.mockReset();
    mockReadApiError.mockReset();
    mockNotifyInventoryChanged.mockReset();
    mockIsMobileOnline.value = true;
  });

  it("parses JSON arrays and raw upload paths safely", () => {
    expect(parseProductImages('["/uploads/a.jpg","/uploads/b.jpg"]')).toEqual([
      "/uploads/a.jpg",
      "/uploads/b.jpg",
    ]);
    expect(parseProductImages("/uploads/single.jpg")).toEqual(["/uploads/single.jpg"]);
    expect(parseProductImages("invalid")).toEqual([]);
  });

  it("computes total value, profit title, and gross margin according to permissions", () => {
    const perms = new Set(["data:cost_view", "data:profit_view"]);
    const detail = useMobileProductDetail({
      parts: ref([]),
      labels: { profitSection: "Costo y ganancia", profit: "Ganancia", cost: "Costo" },
      canManageProducts: ref(true),
      hasPermission: (key) => perms.has(key),
      showToast: vi.fn(),
    });

    detail.openDetail({
      id: 1,
      name: "Producto",
      stock: 4,
      price: 10,
      cost_price: 6,
      profit_usd: 4,
      profit_margin_pct: 66.7,
      image_url: '["/uploads/product.png"]',
    });

    expect(detail.selectedPartTotalValue.value).toBe(40);
    expect(detail.profitSectionTitle.value).toBe("Costo y ganancia");
    expect(detail.selectedPartProfit.value).toBe(4);
    expect(detail.selectedPartMarginPct.value).toBe(66.7);
    expect(detail.priceMargin(10)).toBe(40);
    expect(detail.firstImage.value).toBe("http://api/uploads/product.png");
  });

  it("blocks deleting stocked products and archives deleted product when backend returns archived", async () => {
    const parts = ref([
      { id: 1, name: "Con stock", stock: 2 },
      { id: 2, name: "Sin stock", stock: 0 },
    ]);
    const showToast = vi.fn();
    const onRefreshAfterDelete = vi.fn().mockResolvedValue(undefined);
    const detail = useMobileProductDetail({
      parts,
      labels: { profitSection: "Costo y ganancia", profit: "Ganancia", cost: "Costo" },
      canManageProducts: ref(true),
      hasPermission: () => true,
      showToast,
      onRefreshAfterDelete,
    });

    detail.openDetail(parts.value[0]);
    detail.askDeleteProduct();
    expect(detail.deleteTarget.value).toBeNull();
    expect(showToast).toHaveBeenCalledTimes(1);

    detail.openDetail(parts.value[1]);
    detail.askDeleteProduct();
    expect(detail.deleteTarget.value).toEqual(parts.value[1]);

    mockApiFetch.mockResolvedValueOnce({ ok: true, json: async () => ({ status: "archived" }) });
    await detail.confirmDeleteProduct();

    expect(detail.selectedPart.value).toBeNull();
    expect(parts.value.map((item) => item.id)).toEqual([1]);
    expect(onRefreshAfterDelete).toHaveBeenCalledTimes(1);
    expect(showToast).toHaveBeenLastCalledWith(
      "El producto tiene historial; se archivó y ocultó",
      "success",
    );
  });
});
