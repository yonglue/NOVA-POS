import { veDateKey } from "../utils/veDate";

// 移动端统一的日期时间显示格式（与订单/客户页语言分支一致）
export function formatMobileDateOnly(value, lang = "es") {
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return value ? String(value) : "";
  if (lang === "zh") return `${match[1]}-${match[2]}-${match[3]}`;
  if (lang === "en") return `${match[2]}/${match[3]}/${match[1]}`;
  return `${match[3]}/${match[2]}/${match[1]}`;
}

export function formatMobileDateTime(value, lang = "es") {
  const raw = String(value || "");
  const match = raw.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return formatMobileDateOnly(raw, lang);
  const datePart = lang === "zh"
    ? `${match[1]}-${match[2]}-${match[3]}`
    : lang === "en"
      ? `${match[2]}/${match[3]}/${match[1]}`
      : `${match[3]}/${match[2]}/${match[1]}`;
  return `${datePart} ${match[4]}:${match[5]}`;
}

const PERIOD_LOCALE_MAP = { es: "es-VE", zh: "zh-CN", en: "en-US" };
const periodDateFormatters = new Map();

function getPeriodDateFormatter(locale, includeYear) {
  const key = `${locale}:${includeYear ? "y" : "n"}`;
  let formatter = periodDateFormatters.get(key);
  if (!formatter) {
    formatter = new Intl.DateTimeFormat(locale, {
      day: "numeric",
      month: "short",
      ...(includeYear ? { year: "numeric" } : {}),
    });
    periodDateFormatters.set(key, formatter);
  }
  return formatter;
}

export function formatCompactPeriodDate(iso, lang = "es") {
  if (!iso) return "";
  const [year, month, day] = String(iso).split("-").map(Number);
  if (!year || !month || !day) return String(iso);
  try {
    const currentYear = Number(veDateKey().slice(0, 4));
    const includeYear = year !== currentYear;
    const locale = PERIOD_LOCALE_MAP[lang] || "es-VE";
    const text = getPeriodDateFormatter(locale, includeYear).format(new Date(year, month - 1, day));
    return text.charAt(0).toUpperCase() + text.slice(1);
  } catch {
    return String(iso);
  }
}

export function formatCompactPeriodRange(start, end, lang = "es") {
  if (!start || !end) return "";
  if (start === end) return formatCompactPeriodDate(start, lang);
  return `${formatCompactPeriodDate(start, lang)} – ${formatCompactPeriodDate(end, lang)}`;
}
