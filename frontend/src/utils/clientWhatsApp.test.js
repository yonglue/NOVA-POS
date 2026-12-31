import { afterEach, describe, expect, it } from "vitest";
import { buildClientDebtReminderMessage, buildClientWhatsAppUrl, normalizeWhatsAppPhone } from "./clientWhatsApp";
import { setLanguage } from "../composables/useI18n";

const client = {
  name: "Cliente Prueba",
  store_name: "Tienda Prueba",
  phone: "04141234567",
  debt: 150,
};

afterEach(() => {
  setLanguage("es");
});

describe("clientWhatsApp", () => {
  it("号码统一为 58 开头", () => {
    expect(normalizeWhatsAppPhone("0414-1234567")).toBe("584141234567");
    expect(normalizeWhatsAppPhone("+58 414 1234567")).toBe("584141234567");
    expect(normalizeWhatsAppPhone("")).toBe("");
  });

  it("西语文案与 PC 欠款提醒模板一致，并附加逾期/到期行", () => {
    setLanguage("es");
    const message = buildClientDebtReminderMessage(client, { overdueDays: 12 });
    expect(message).toContain("*Estimado(a) Cliente Prueba,*");
    expect(message).toContain("*NOVA POS*");
    expect(message).toContain("*Cliente:* Tienda Prueba");
    expect(message).toContain("*Saldo Pendiente:* $150,00");
    expect(message).toContain("Su saldo lleva 12 días vencido.");
    expect(message).toContain("¡Muchas gracias por su preferencia!");
  });

  it("中文/英文也有完整余额提醒，WhatsApp 链接带编码文案", () => {
    setLanguage("zh");
    const zh = buildClientDebtReminderMessage(client, { lang: "zh", dueDateLabel: "2027-01-17" });
    expect(zh).toContain("未结余额：$150.00");
    expect(zh).toContain("2027-01-17");

    setLanguage("en");
    const en = buildClientDebtReminderMessage(client, { lang: "en" });
    expect(en).toContain("Outstanding Balance: $150.00");

    setLanguage("es");
    const url = buildClientWhatsAppUrl(client, { overdueDays: 3 });
    expect(url).toContain("https://wa.me/584141234567?text=");
    expect(decodeURIComponent(url.split("text=")[1])).toContain("Su saldo lleva 3 días vencido.");
    expect(buildClientWhatsAppUrl({ ...client, phone: "" })).toBe("");
  });
});
