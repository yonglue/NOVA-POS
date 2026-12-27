// @ts-check
// 付款方式显示名统一入口：
// 后端/历史数据里同时存在英文代码（EFECTIVO_USD、Cash_USD）、带空格西语（Efectivo USD）
// 和带重音的西语（Pago Móvil），移动端列表、详情和待同步回款都走这里。
import { localize } from "../composables/useI18n";

const METHOD_LABELS = {
  CASH_USD: "Efectivo USD",
  EFECTIVO_USD: "Efectivo USD",
  CASH_BS: "Efectivo Bs",
  EFECTIVO_BS: "Efectivo Bs",
  CASH_OWNER_USD: "Efectivo USD · propietario",
  EFECTIVO_USD_PROPIETARIO: "Efectivo USD · propietario",
  CASH_OWNER_BS: "Efectivo Bs · propietario",
  EFECTIVO_BS_PROPIETARIO: "Efectivo Bs · propietario",
  PAGO_MIXTO: "Pago mixto",
  PAGO_MOVIL: "Pago Móvil",
  TRANSFER_BS: "Transferencia Bs",
  TRANSFERENCIA_BS: "Transferencia Bs",
  TRANSFER: "Transferencia",
  CARD_BS: "Tarjeta Bs",
  CARD_POS: "Tarjeta Bs",
  CARD_POS_BS: "Tarjeta Bs",
  TARJETA_BS: "Tarjeta Bs",
  PUNTO_DE_VENTA: "Tarjeta Bs",
  BIOPAGO: "Biopago",
  ZELLE: "Zelle",
  USDT: "USDT",
  CRIPTO: "Cripto",
  CRYPTO: "Cripto",
  FIADO: "Fiado",
  CREDITO: "Fiado",
  CREDIT: "Fiado",
};

function normalizeKey(raw) {
  return String(raw || "")
    .trim()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[·.\s-]+/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_|_$/g, "")
    .toUpperCase();
}

export function paymentMethodLabel(method) {
  const raw = String(method || "").trim();
  if (!raw) return "";
  const mapped = METHOD_LABELS[normalizeKey(raw)] || raw;
  return localize(mapped);
}