import { describe, it, expect, vi, beforeEach } from "vitest";
import { ref } from "vue";

vi.mock("./useI18n", () => ({
  localize: (s) => s,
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

describe("usePosCheckoutConfirm", () => {
  beforeEach(() => {
    vi.clearAllMocks();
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
});
