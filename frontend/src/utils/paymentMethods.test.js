import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { primePhrasebook, setLanguage } from "../composables/useI18n";
import { paymentMethodLabel } from "./paymentMethods";

describe("payment method display localization", () => {
  beforeAll(() => {
    const zh = JSON.parse(
      readFileSync(resolve(process.cwd(), "public/locales/phrasebook-zh.json"), "utf8"),
    );
    primePhrasebook("zh", zh);
  });

  it("maps mobile and legacy payment codes in Chinese", () => {
    setLanguage("zh");
    expect(paymentMethodLabel("EFECTIVO_USD")).toBe("现金 (USD)");
    expect(paymentMethodLabel("EFECTIVO_BS")).toBe("现金 Bs");
    expect(paymentMethodLabel("Cash_USD")).toBe("现金 (USD)");
    expect(paymentMethodLabel("Pago_Movil")).toBe("移动支付（Pago Móvil）");
    expect(paymentMethodLabel("Pago Móvil")).toBe("移动支付（Pago Móvil）");
    expect(paymentMethodLabel("Pago_Mixto")).toBe("混合支付");
    expect(paymentMethodLabel("Tarjeta Bs")).toBe("银行卡 Bs");
  });

  it("keeps Spanish output in Spanish and falls back to unknown names", () => {
    setLanguage("es");
    expect(paymentMethodLabel("EFECTIVO_USD")).toBe("Efectivo USD");
    expect(paymentMethodLabel("Pago Movil")).toBe("Pago Móvil");
    expect(paymentMethodLabel("Otra_Cosa")).toBe("Otra_Cosa");
    expect(paymentMethodLabel("")).toBe("");
    setLanguage("zh");
  });
});