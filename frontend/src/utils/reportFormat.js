// @ts-check
import {
  formatBsAmount,
  formatMoney,
  formatNumber,
  formatPercent,
} from "./money";

export function formatReportInt(value, language) {
  if (value === null || value === undefined) return "—";
  const locale =
    language === "zh" ? "zh-CN" : language === "en" ? "en-US" : "es-VE";
  return Number(value || 0).toLocaleString(locale, { maximumFractionDigits: 0 });
}

export function formatReportMoney(value, key = "") {
  if (value === null || value === undefined) return "—";
  const number = Number(value || 0);
  if (key === "bcv_rate_snapshot" || key === "bcv_rate" || key === "exchange_rate") {
    return formatNumber(number, 2);
  }
  if (key === "amount") return formatNumber(number, 2);
  if (key === "total_bs" || key.endsWith("_bs")) {
    return formatBsAmount(number);
  }
  return formatMoney(number);
}

export function formatReportText(col, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (col?.value_labels?.[value]) return col.value_labels[value];
  if (col?.kind === "date") {
    return String(value).replace("T", " ").replace("Z", "").slice(0, 16);
  }
  return String(value);
}

export function formatReportPct(value) {
  if (value === null || value === undefined || value === "") return "—";
  return formatPercent(value, 2);
}

export function isReportStatusColumn(col) {
  return (
    ["order_status", "po_status", "payment_status"].includes(col?.kind) ||
    (col?.kind === "bool" && ["over_limit", "is_active"].includes(col.key))
  );
}

export function reportBadgeType(col, value) {
  if (col?.kind === "order_status") {
    return (
      {
        COMPLETED: "success",
        REFUNDED: "danger",
        PENDING: "warning",
        CANCELLED: "gray",
      }[value] || "gray"
    );
  }
  if (col?.kind === "po_status") {
    return (
      {
        PENDING: "warning",
        PARTIALLY_RECEIVED: "warning",
        RECEIVED: "success",
        CANCELLED: "gray",
      }[value] || "gray"
    );
  }
  if (col?.kind === "payment_status") {
    return (
      {
        PAID: "success",
        PARTIAL: "warning",
        UNPAID: "danger",
      }[value] || "gray"
    );
  }
  if (col?.kind === "bool") {
    if (col.key === "over_limit") return value ? "danger" : "gray";
    if (col.key === "is_active") return value ? "success" : "gray";
    return value ? "success" : "gray";
  }
  return "gray";
}

export function reportDifferenceClass(value) {
  const number = Number(value || 0);
  if (number < 0) return "text-danger";
  if (number > 0) return "text-success";
  return "text-muted";
}

export function reportCellClass(col) {
  if (col?.key === "phone") return "font-mono text-xs whitespace-nowrap";
  if (col?.kind === "code") return "font-mono text-xs";
  if (col?.kind === "date") {
    return "font-mono text-xs text-muted whitespace-nowrap";
  }
  if (col?.key === "details") return "max-w-[360px] truncate";
  return "";
}
