import { describe, it, expect, vi, beforeEach } from "vitest";
import { ref } from "vue";

vi.mock("./useI18n", () => ({
  localize: (s) => s,
  localizeTemplate: (s, params = {}) =>
    String(s).replace(/\{(\w+)\}/g, (_, key) => params[key] ?? ""),
}));

vi.mock("../utils/api", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "../utils/api";
import { usePosCheckoutConfirm } from "./usePosCheckoutConfirm";

function createCheckout(overrides = {}) {
  const emit = vi.fn();
  const autoPrintReceipt = vi.fn().mockResolvedValue();
  const showToast = vi.fn();
  const state = {
    checkoutError: ref(""),
    checkoutModalVisible: ref(true),
    checkoutSuccessVisible: ref(false),
    discountOverride: ref(null),
    igtfAmountUsd: ref(0),
    localQuoteClientId: ref("client-1"),
    localQuoteClientName: ref("Cliente prueba"),
    paymentReference: ref("ref-1"),
    paymentSplit: ref({ cardPos: 0, biopago: 0, pagoMovil: 0, cashBs: 0, cashUsd: 10 }),
    pendingHeldOrderId: ref(null),
    pendingRequestId: ref(null),
    pendingRequestIdSignature: ref(null),
    quoteClientRif: ref("J-12345678-9"),
    selectedCartIndex: ref(2),
  };

  const composable = usePosCheckoutConfirm({
    props: {
      cartItems: [
        { code: "A1", name: "Producto", quantity: 1, price: 10, cost_price: 5, tax_rate: 0.16 },
      ],
      mode: "detal",
      currentUser: { username: "admin" },
      bcvRate: 36,
      ...overrides.props,
    },
    emit,
    checkoutSuccessToast: ref("Venta registrada N°"),
    autoPrintReceipt,
    celebrateOnDisplay: vi.fn(),
    checkoutError: state.checkoutError,
    checkoutModalVisible: state.checkoutModalVisible,
    checkoutSuccessVisible: state.checkoutSuccessVisible,
    discountAmountUsd: ref(0),
    discountOverride: state.discountOverride,
    displayUnitLabel: () => "",
    effectiveDiscountPercent: ref(0),
    fetchCompletedOrders: vi.fn().mockResolvedValue(),
    fetchHeldOrders: vi.fn().mockResolvedValue(),
    grossGoodsUsd: ref(10),
    igtfAmountUsd: state.igtfAmountUsd,
    isFiscalCheckout: ref(false),
    isProcessingCheckout: ref(false),
    isSubmitting: ref(false),
    localQuoteClientId: state.localQuoteClientId,
    localQuoteClientName: state.localQuoteClientName,
    makeRequestId: () => "req-1",
    manualPriceLines: ref([]),
    paymentReference: state.paymentReference,
    paymentSplit: state.paymentSplit,
    pendingHeldOrderId: state.pendingHeldOrderId,
    pendingRequestId: state.pendingRequestId,
    pendingRequestIdSignature: state.pendingRequestIdSignature,
    quoteClientRif: state.quoteClientRif,
    refreshShiftStatus: vi.fn(),
    selectedCartIndex: state.selectedCartIndex,
    selectedClientDetails: ref(null),
    shiftReportModalVisible: ref(false),
    showToast,
    systemConfig: ref({ company_name: "Tienda", rif: "J-1", address: "" }),
    tExt: ref({ toastCheckoutError: "Error" }),
    totalBaseUsd: ref(8.62),
    totalPaidUsd: ref(10),
    totalTaxUsd: ref(1.38),
    totalUsd: ref(10),
    ...overrides,
  });

  return { composable, state, emit, autoPrintReceipt, showToast };
}

function pagoMovilCheckout(overrides = {}) {
  const { props: propOverrides, ...rest } = overrides;
  const ctx = createCheckout({
    props: {
      cartItems: [
        { code: "A1", name: "Producto", quantity: 1, price: 10, cost_price: 5, tax_rate: 0.16 },
      ],
      mode: "detal",
      currentUser: { username: "admin" },
      bcvRate: 40,
      ...(propOverrides || {}),
    },
    totalPaidUsd: ref(10),
    ...rest,
  });
  ctx.state.paymentReference.value = "pm-1234 5678";
  ctx.state.paymentSplit.value = { cardPos: 0, biopago: 0, pagoMovil: 400, cashBs: 0, cashUsd: 0 };
  return ctx;
}

function mockPagoMovilApi({ duplicate = false } = {}) {
  apiFetch.mockImplementation(async (url) => {
    if (String(url).includes("/api/pos/pago-movil/check-reference")) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          valid: true,
          normalized: "PM12345678",
          duplicate,
          order: duplicate ? { order_no: "D-0001" } : null,
        }),
      };
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({
        status: "success",
        order_id: 99,
        order_no: "D-0099",
        document_kind: "INTERNAL_SALE",
        bcv_rate: 40,
        change_usd: 0,
        due_date: null,
        payment_terms: 0,
        client_debt_after: 0,
        paid_amount_usd: 10,
        gross_amount_usd: 10,
        discount_amount_usd: 0,
        client_discount_percent: 0,
        base_amount_usd: 10,
        tax_amount_usd: 0,
        igtf_amount_usd: 0,
        total_usd: 10,
        total_bs: 400,
      }),
    };
  });
}

describe("usePosCheckoutConfirm", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("离线入队成功后关闭支付面板并清空支付分摊与客户状态", async () => {
    apiFetch.mockResolvedValue({
      status: 202,
      ok: true,
      json: async () => ({ local_id: "local-1", request_id: "req-1", order_no: "LOCAL-local-1" }),
    });
    const { composable, state, emit, autoPrintReceipt, showToast } = createCheckout();

    await composable.confirmAndPrint();

    expect(apiFetch).toHaveBeenCalledWith(
      "/api/pos/orders",
      expect.objectContaining({ offline: { queueOnFail: true } }),
    );
    expect(state.checkoutModalVisible.value).toBe(false);
    expect(state.paymentSplit.value).toEqual({
      cardPos: 0,
      biopago: 0,
      pagoMovil: 0,
      cashBs: 0,
      cashUsd: 0,
    });
    expect(state.localQuoteClientName.value).toBe("Cliente general");
    expect(state.localQuoteClientId.value).toBeNull();
    expect(state.quoteClientRif.value).toBe("");
    expect(state.paymentReference.value).toBe("");
    expect(state.discountOverride.value).toBeNull();
    expect(state.pendingRequestId.value).toBeNull();
    expect(state.pendingRequestIdSignature.value).toBeNull();
    expect(emit).toHaveBeenCalledWith("clear-cart");
    expect(emit).toHaveBeenCalledWith("generate-quote");
    expect(autoPrintReceipt).toHaveBeenCalledTimes(1);
    expect(showToast).toHaveBeenCalledWith(expect.stringContaining("LOCAL-local-1"), "success");
  });

  it("Pago Móvil 缺参考号时阻止提交且不调用后端", async () => {
    mockPagoMovilApi();
    const { composable, state } = pagoMovilCheckout();
    state.paymentReference.value = "";

    await composable.confirmAndPrint();

    expect(state.checkoutError.value).toContain("Indique el número de referencia");
    expect(composable.pagoMovilVerifyVisible.value).toBe(false);
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("Pago Móvil 参考号重复时直接报错，不打开核验弹窗、不发单", async () => {
    mockPagoMovilApi({ duplicate: true });
    const { composable, state } = pagoMovilCheckout();

    await composable.confirmAndPrint();

    expect(state.checkoutError.value).toContain("D-0001");
    expect(composable.pagoMovilVerifyVisible.value).toBe(false);
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(apiFetch.mock.calls[0][0]).toContain("/api/pos/pago-movil/check-reference");
  });

  it("Pago Móvil 先弹出人工核验，确认后才带 pago_movil_verified=true 提交并生成本机防重记录", async () => {
    mockPagoMovilApi();
    const { composable, state } = pagoMovilCheckout();

    await composable.confirmAndPrint();
    expect(composable.pagoMovilVerifyVisible.value).toBe(true);
    expect(state.checkoutError.value).toBe("");
    expect(apiFetch).toHaveBeenCalledTimes(1);

    await composable.confirmPagoMovilVerify();
    expect(composable.pagoMovilVerifyVisible.value).toBe(false);

    const orderCall = apiFetch.mock.calls.find(
      ([url]) => url === "/api/pos/orders",
    );
    expect(orderCall).toBeTruthy();
    const body = JSON.parse(orderCall[1].body);
    expect(body.pago_movil_verified).toBe(true);
    expect(body.payment_reference).toBe("pm-1234 5678");
    expect(body.payment_splits.pagoMovil).toBe(400);
    expect(state.checkoutModalVisible.value).toBe(false);
    expect(state.paymentReference.value).toBe("");
    expect(localStorage.getItem("novapos_pago_movil_refs_v1")).toContain("D-0099");
  });
});
