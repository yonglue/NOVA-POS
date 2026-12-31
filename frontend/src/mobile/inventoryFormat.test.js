import { afterEach, describe, expect, it } from "vitest";
import { primePhrasebook, useI18n } from "../composables/useI18n";
import { formatInventoryCounterparty, formatInventoryReason } from "./inventoryFormat";

afterEach(() => {
  useI18n().currentLang.value = "es";
});

describe("inventoryFormat 流水展示", () => {
  it("西语默认保持后端原因原文", () => {
    expect(formatInventoryReason("POS: 1 Unidad")).toBe("POS: 1 Unidad");
    expect(formatInventoryReason("Recepción PO-2026-0004")).toBe("Recepción PO-2026-0004");
  });

  it("中文按固定格式本地化 POS、收货、退货和撤销原因", () => {
    primePhrasebook("zh", {
      "POS: {qty} {unit}": "POS 销售：{qty} {unit}",
      "POS refund: {qty} {unit}": "POS 退款：{qty} {unit}",
      "Recepción {ref}": "采购收货 {ref}",
      "Devolución {ref}": "采购退货 {ref}",
      "Anulación de transacción #{id}": "流水撤销 #{id}",
      "Carga inicial": "初始库存",
      "Ajuste por importación": "导入调整",
    });
    useI18n().currentLang.value = "zh";
    expect(formatInventoryReason("POS: 1 Unidad")).toBe("POS 销售：1 个");
    expect(formatInventoryReason("POS refund: 1 Caja")).toBe("POS 退款：1 箱");
    expect(formatInventoryReason("Recepción PO-2026-0004")).toBe("采购收货 PO-2026-0004");
    expect(formatInventoryReason("Devolución PO 2026-0004")).toBe("采购退货 PO 2026-0004");
    expect(formatInventoryReason("Anulación de transacción #42")).toBe("流水撤销 #42");
    expect(formatInventoryReason("Ajuste por importación")).toBe("导入调整");
    expect(formatInventoryReason("Razón escrita por el usuario")).toBe("Razón escrita por el usuario");
  });

  it("通用客户名本地化，真实客户名保持原样", () => {
    primePhrasebook("zh", { "Cliente general": "散客（无 RIF）" });
    useI18n().currentLang.value = "zh";
    expect(formatInventoryCounterparty("Cliente general")).toBe("散客（无 RIF）");
    expect(formatInventoryCounterparty("COMERCIAL 2019 C.A")).toBe("COMERCIAL 2019 C.A");
  });
});
