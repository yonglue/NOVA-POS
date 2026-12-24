import { describe, it, expect } from "vitest";
import { normalizeMessageText } from "./api";

describe("normalizeMessageText", () => {
  it("去掉提示前缀符号", () => {
    expect(normalizeMessageText("⚠️ ¡Alerta! Deuda")).toBe("¡Alerta! Deuda");
  });

  it("把后端美式金额改成本地格式（es-VE）", () => {
    expect(
      normalizeMessageText("Deuda actual $1234.50, este pedido $600.00"),
    ).toBe("Deuda actual $1.234,50, este pedido $600,00");
  });

  it("没有金额时保持原文", () => {
    expect(normalizeMessageText("Stock insuficiente de Producto")).toBe(
      "Stock insuficiente de Producto",
    );
  });
});
