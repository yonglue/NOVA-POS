import { describe, it, expect, vi, beforeEach } from "vitest";
import { ref } from "vue";

vi.mock("./useI18n", () => ({ localize: (s) => s }));
vi.mock("../utils/api", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiFetch: vi.fn() };
});
vi.mock("../utils/print/orderA4", () => ({ printOrPreviewOrderA4: vi.fn() }));
vi.mock("../utils/print/pdf", () => ({ isDesktopShell: vi.fn(() => true) }));

import { apiFetch } from "../utils/api";
import { printOrPreviewOrderA4 } from "../utils/print/orderA4";
import { isDesktopShell } from "../utils/print/pdf";
import { useWholesaleQuotation } from "./useWholesaleQuotation";

function setup(overrides = {}) {
  const emit = vi.fn();
  const resetPayment = vi.fn();
  const deps = {
    canCreateQuotations: ref(true),
    cartItems: ref([
      {
        code: "A001",
        name: "Arroz",
        brand: "GENERAL",
        quantity: 2,
        price: 10,
        unit_code: "base",
        base_quantity: 2,
        base_price: 10,
        packaging_price: 0,
        packaging_qty: 1,
        price_tier: "Mayor 1",
        tier_manual: false,
      },
    ]),
    client: ref({ id: 9, name: "Cliente Mayor" }),
    clientPriceTier: ref("Mayor 1"),
    pendingQuoteId: ref(77),
    selectedIndex: ref(0),
    submitting: ref(false),
    toastNotify: vi.fn(),
    pdfPrinterReady: ref(true),
    printPdfViaAgent: vi.fn().mockResolvedValue(true),
    resetPayment,
    emit,
    ...overrides,
  };
  return { quote: useWholesaleQuotation(deps), deps, emit, resetPayment };
}

describe("useWholesaleQuotation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    isDesktopShell.mockReturnValue(true);
  });

  it("无权限时不请求接口并提示", async () => {
    const { quote, deps } = setup({ canCreateQuotations: ref(false) });

    await quote.generateQuotation();

    expect(apiFetch).not.toHaveBeenCalled();
    expect(deps.toastNotify).toHaveBeenCalledWith("No tiene permiso para crear cotizaciones.", "error");
  });

  it("空购物车时不生成报价", async () => {
    const { quote, deps } = setup({ cartItems: ref([]) });

    await quote.generateQuotation();

    expect(apiFetch).not.toHaveBeenCalled();
    expect(deps.toastNotify).toHaveBeenCalledWith("El pedido está vacío.", "error");
  });

  it("生成报价成功后清空购物车、重置支付并记录成功结果", async () => {
    apiFetch.mockResolvedValue({
      ok: true,
      json: async () => ({ quotation_id: 123, quotation_no: "COT-001" }),
    });
    printOrPreviewOrderA4.mockResolvedValue(true);
    const { quote, deps, emit, resetPayment } = setup();

    await quote.generateQuotation();

    expect(apiFetch).toHaveBeenCalledWith(
      "/api/quotations/generate",
      expect.objectContaining({
        method: "POST",
        body: expect.stringContaining('"sale_mode":"mayor"'),
      }),
    );
    const body = JSON.parse(apiFetch.mock.calls[0][1].body);
    expect(body.items[0]).toMatchObject({
      code: "A001",
      price: 10,
      price_tier: "Mayor 1",
      base_quantity: 2,
    });
    expect(deps.cartItems.value).toEqual([]);
    expect(deps.selectedIndex.value).toBe(-1);
    expect(deps.pendingQuoteId.value).toBeNull();
    expect(resetPayment).toHaveBeenCalledTimes(1);
    expect(emit).toHaveBeenCalledWith("refresh");
    expect(quote.quoteResultVisible.value).toBe(true);
    expect(quote.quoteResult.value).toMatchObject({
      id: 123,
      no: "COT-001",
      state: "ready",
      message: "PDF abierto o enviado a la impresora.",
    });
    expect(quote.isGeneratingQuote.value).toBe(false);
  });

  it("接口失败时保留购物车并提示错误", async () => {
    apiFetch.mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => ({ detail: "Falla servidor" }),
    });
    const { quote, deps, emit, resetPayment } = setup();

    await quote.generateQuotation();

    expect(deps.cartItems.value).toHaveLength(1);
    expect(resetPayment).not.toHaveBeenCalled();
    expect(emit).not.toHaveBeenCalled();
    expect(deps.toastNotify).toHaveBeenCalledWith("Falla servidor", "error");
    expect(quote.quoteResultVisible.value).toBe(false);
  });

  it("报价已落库但打印失败时清空购物车并展示错误态", async () => {
    apiFetch.mockResolvedValue({
      ok: true,
      json: async () => ({ quotation_id: 456, quotation_no: "COT-002" }),
    });
    printOrPreviewOrderA4.mockRejectedValue(new Error("Printer offline"));
    const { quote, deps } = setup();

    await quote.generateQuotation();

    expect(deps.cartItems.value).toEqual([]);
    expect(quote.quoteResultVisible.value).toBe(true);
    expect(quote.quoteResult.value.state).toBe("error");
    expect(quote.quoteResult.value.message).toContain("Printer offline");
  });

  it("重打报价时更新打印状态", async () => {
    printOrPreviewOrderA4.mockResolvedValue(false);
    const { quote } = setup();
    quote.quoteResult.value = { id: 9, no: "COT-009", state: "error", message: "old" };

    await quote.reprintQuote();

    expect(printOrPreviewOrderA4).toHaveBeenCalledWith(
      9,
      expect.objectContaining({ source: "quotation", filename: "Cotizacion_COT-009.pdf" }),
    );
    expect(quote.quoteResult.value).toMatchObject({
      state: "downloaded",
      message: "PDF descargado",
    });
    expect(quote.quoteReprinting.value).toBe(false);
  });
});
