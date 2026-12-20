import { localize } from "../composables/useI18n";

const KIND_META = {
  in: { tone: "success", label: "Entrada" },
  purchase: { tone: "success", label: "Compra" },
  mobile_in: { tone: "success", label: "Ingreso móvil" },
  out: { tone: "danger", label: "Salida" },
  sale: { tone: "danger", label: "Venta" },
  adjust: { tone: "warning", label: "Ajuste" },
  refund: { tone: "accent", label: "Devolución" },
  opening: { tone: "accent", label: "Inicial" },
  transfer_in: { tone: "success", label: "Transferencia entrada" },
  transfer_out: { tone: "danger", label: "Transferencia salida" },
};

export function inventoryKindLabel(kind) {
  const meta = KIND_META[kind] || { label: "Movimiento" };
  return localize(meta.label);
}

export function inventoryKindTone(kind) {
  return (KIND_META[kind] || {}).tone || "accent";
}

export function isInventoryEntry(row) {
  const type = String(row?.type || "").toUpperCase();
  return type === "IN" || type === "RETURN" || Number(row?.quantity) > 0 && !["OUT", "ADJUST", "REFUND"].includes(type);
}

function formatLocalDisplay(value) {
  if (!value) return "—";
  const text = String(value).replace("T", " ").slice(0, 16);
  const [datePart, timePart = ""] = text.split(" ");
  const bits = datePart.split("-");
  if (bits.length !== 3) return text;
  return `${bits[2]}/${bits[1]}/${bits[0]} ${timePart}`.trim();
}

/** 库存流水 timestamp 是 UTC naive，展示时换算成委内瑞拉当地时间。 */
export function formatInventoryTimestamp(value) {
  if (!value) return "—";
  const raw = String(value).trim();
  const iso = raw.includes("T") ? raw : raw.replace(" ", "T");
  const hasZone = /Z$|[+-]\d{2}:?\d{2}$/.test(iso);
  const parsed = new Date(hasZone ? iso : `${iso}Z`);
  if (Number.isNaN(parsed.getTime())) return formatLocalDisplay(raw);
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Caracas",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(parsed);
  const pick = (type) => parts.find((part) => part.type === type)?.value || "";
  return `${pick("day")}/${pick("month")}/${pick("year")} ${pick("hour")}:${pick("minute")}`;
}

/** 盘点审计日志 created_at 已是委内瑞拉本地时间，直接格式化。 */
export function formatInventoryLocalTimestamp(value) {
  return formatLocalDisplay(value);
}

export function inventorySignedQty(row) {
  const qty = Math.abs(Number(row?.quantity) || 0);
  const formatted = Number(qty.toFixed(3)).toString().replace(/\.?0+$/, "") || "0";
  const type = String(row?.type || "").toUpperCase();
  const negative = type === "OUT" || type === "ADJUST" || type === "REFUND";
  return `${negative ? "−" : "+"}${formatted}`;
}
