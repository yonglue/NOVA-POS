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
