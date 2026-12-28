import { describe, it, expect, vi, beforeEach } from "vitest";
import { ref } from "vue";

vi.mock("./useI18n", () => ({ localize: (s) => s }));
vi.mock("../utils/api", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "../utils/api";
import { usePayrollPayments } from "./usePayrollPayments";

function setup(overrides = {}) {
  const selectedId = ref(1);
  const selectedPeriod = ref({ id: 1, period_start: "2026-01-01", period_end: "2026-01-31" });
  const isLegalPeriod = ref(false);
  const fetchPeriods = vi.fn().mockResolvedValue();
  const loadDetail = vi.fn().mockResolvedValue();
  const showToast = vi.fn();
  const payments = usePayrollPayments({
    selectedPeriod,
    isLegalPeriod,
    fetchPeriods,
    loadDetail,
    selectedId,
    showToast,
    ...overrides,
  });
  return { payments, selectedPeriod, isLegalPeriod, fetchPeriods, loadDetail, showToast };
}

const row = {
  id: 5,
  net_salary: 100,
  paid_amount: 40,
  currency: "USD",
  payment_method: "TRANSFER",
};

describe("usePayrollPayments", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("普通期间剩余金额按净额减已付计算，法定期按币种分别计算", () => {
    const { payments, isLegalPeriod } = setup();
    expect(payments.remainingOf(row)).toBe(60);
    expect(payments.hasRemaining(row)).toBe(true);

    isLegalPeriod.value = true;
    const legalRow = { net_ves: 500, paid_ves: 200, net_usd: 10, paid_usd: 10 };
    expect(payments.remainingOf(legalRow, "VES")).toBe(300);
    expect(payments.remainingOf(legalRow, "USD")).toBe(0);
    expect(payments.hasRemaining(legalRow)).toBe(true);
  });

  it("支付方式会按币种归一化现金方式", () => {
    const { payments } = setup();
    expect(payments.normalizePaymentMethod("EFECTIVO", "USD")).toBe("CASH_USD");
    expect(payments.normalizePaymentMethod("EFECTIVO", "VES")).toBe("CASH_BS");
    expect(payments.normalizePaymentMethod("transferencia", "USD")).toBe("TRANSFER");
    expect(payments.normalizePaymentMethod("pago movil", "VES")).toBe("PAGO_MOVIL");
    expect(payments.normalizePaymentMethod("punto", "VES")).toBe("CARD");
  });

  it("打开付款弹窗会带出当前余额、币种与归一化支付方式", () => {
    const { payments } = setup();
    payments.openPayment(row);

    expect(payments.paymentVisible.value).toBe(true);
    expect(payments.paymentRow.value).toEqual(row);
    expect(payments.paymentCurrency.value).toBe("USD");
    expect(payments.paymentAmount.value).toBe(60);
    expect(payments.paymentMethod.value).toBe("TRANSFER");
  });

  it("付款金额非法时只提示，不发请求", async () => {
    const { payments, showToast } = setup();
    payments.openPayment(row);
    payments.paymentAmount.value = 0;
    await payments.submitPayment();
    expect(apiFetch).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith("El monto del pago debe ser mayor que cero", "error");

    payments.paymentAmount.value = 61;
    await payments.submitPayment();
    expect(apiFetch).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenLastCalledWith(expect.stringContaining("El monto supera el saldo pendiente"), "error");
  });

  it("付款成功后关闭弹窗并刷新期间与明细", async () => {
    apiFetch.mockResolvedValue({ ok: true, json: async () => ({}) });
    const { payments, fetchPeriods, loadDetail, showToast } = setup();
    payments.openPayment(row);
    payments.paymentReference.value = " REF-1 ";
    payments.paymentAmount.value = 60;
    payments.paymentMethod.value = "TRANSFER";
    await payments.submitPayment();

    expect(apiFetch).toHaveBeenCalledWith(
      "/api/payroll/periods/1/items/5/payment",
      expect.objectContaining({ method: "POST" }),
    );
    const body = JSON.parse(apiFetch.mock.calls[0][1].body);
    expect(body).toMatchObject({
      reference: "REF-1",
      amount: 60,
      currency: null,
      payment_method: "TRANSFER",
      request_id: expect.any(String),
    });
    expect(payments.paymentVisible.value).toBe(false);
    expect(fetchPeriods).toHaveBeenCalledTimes(1);
    expect(loadDetail).toHaveBeenCalledWith(1);
    expect(showToast).toHaveBeenCalledWith("Pago registrado", "success");
  });

  it("作废付款必须填写原因，成功后会请求作废接口并关闭弹窗", async () => {
    apiFetch.mockResolvedValue({ ok: true, json: async () => ({}) });
    const { payments, showToast, fetchPeriods, loadDetail } = setup();
    const payment = { id: 88, amount: 20, currency: "USD", payment_method: "CASH_USD" };
    payments.openPaymentHistory(row);
    payments.openPaymentReversal(payment);

    await payments.submitPaymentReversal();
    expect(apiFetch).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith("Indica el motivo de reversión", "error");

    payments.reverseReason.value = "Pago duplicado";
    await payments.submitPaymentReversal();

    expect(apiFetch).toHaveBeenCalledWith(
      "/api/payroll/periods/1/items/5/payments/88/reverse",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ reason: "Pago duplicado" }),
      }),
    );
    expect(payments.reverseVisible.value).toBe(false);
    expect(payments.historyVisible.value).toBe(false);
    expect(fetchPeriods).toHaveBeenCalled();
    expect(loadDetail).toHaveBeenCalledWith(1);
  });
});
