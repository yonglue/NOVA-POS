import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./api", () => ({
  apiFetch: vi.fn(),
}));

import { apiFetch } from "./api";
import {
  checkPagoMovilReference,
  clearLocalPagoMovilReferences,
  hasLocalPagoMovilReference,
  normalizePagoMovilReference,
  rememberLocalPagoMovilReference,
  validatePagoMovilReference,
} from "./pagoMovil";

describe("pagoMovil utils", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    clearLocalPagoMovilReferences();
  });

  it("normalizes and validates Pago Móvil references", () => {
    expect(normalizePagoMovilReference("  pm-1234 5678 ")).toBe("PM12345678");
    expect(validatePagoMovilReference("").code).toBe("required");
    expect(validatePagoMovilReference("ab").code).toBe("format");
    expect(validatePagoMovilReference("pm-1234 5678")).toMatchObject({
      valid: true,
      code: "",
      normalized: "PM12345678",
    });
  });

  it("keeps a local dedup registry for offline entries", () => {
    expect(hasLocalPagoMovilReference("PM12345678")).toBeNull();
    rememberLocalPagoMovilReference("pm-1234 5678", "LOCAL-1");
    expect(hasLocalPagoMovilReference("PM12345678")?.order_no).toBe("LOCAL-1");
  });

  it("prechecks reference against the local POS server", async () => {
    apiFetch.mockResolvedValue({
      ok: true,
      json: async () => ({
        valid: true,
        normalized: "PM12345678",
        duplicate: true,
        order: { order_no: "D-100" },
      }),
    });
    const result = await checkPagoMovilReference("pm-1234 5678");
    expect(apiFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/pos/pago-movil/check-reference?reference="),
      { silent: true },
    );
    expect(result.duplicate).toBe(true);
    expect(result.order.order_no).toBe("D-100");
  });

  it("reports unavailable instead of throwing when the network is down", async () => {
    apiFetch.mockRejectedValue(new TypeError("network down"));
    const result = await checkPagoMovilReference("12345678");
    expect(result.valid).toBe(true);
    expect(result.duplicate).toBe(false);
    expect(result.unavailable).toBe(true);
  });
});
