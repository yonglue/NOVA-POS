import { apiDownload } from "../utils/download";

function currentLang() {
  try {
    const saved = (localStorage.getItem("tostiyk_lang") || "es").toLowerCase().slice(0, 2);
    return ["es", "zh", "en"].includes(saved) ? saved : "es";
  } catch {
    return "es";
  }
}

function withExportParams(path, params = {}) {
  const query = new URLSearchParams();
  const lang = params.lang || currentLang();
  const format = params.format || "xlsx";
  if (params.q) query.append("q", params.q);
  if (params.role) query.append("role", params.role);
  if (params.action) query.append("action", params.action);
  if (params.txType && params.txType !== "ALL") query.append("tx_type", params.txType);
  if (params.kind && params.kind !== "all") query.append("kind", params.kind);
  if (params.startDate) query.append("start_date", params.startDate);
  if (params.endDate) query.append("end_date", params.endDate);
  if (params.dateFrom) query.append("date_from", params.dateFrom);
  if (params.dateTo) query.append("date_to", params.dateTo);
  if (params.method) query.append("method", params.method);
  if (params.operator) query.append("operator", params.operator);
  if (params.movementType) query.append("type", params.movementType);
  if (params.minAmount) query.append("min_amount", params.minAmount);
  if (params.maxAmount) query.append("max_amount", params.maxAmount);
  if (params.includeArchived) query.append("include_archived", "true");
  query.append("lang", lang);
  query.append("format", format);
  return `${path}?${query.toString()}`;
}

function fallback(name, params = {}) {
  const lang = (params.lang || currentLang()).toUpperCase();
  const ext = ["csv", "pdf"].includes(params.format) ? params.format : "xlsx";
  return `${name}_${lang}.${ext}`;
}


/** 报表中心（/api/export/reportes）统一导出地址：PC 与移动端共用同一套参数口径。 */
export function buildReportExportUrl({
  section = "summary",
  format = "xlsx",
  lang,
  startDate = "",
  endDate = "",
  allTime = false,
  q = "",
  operator = "",
  report = "",
  mode = "",
  reports = "",
  filters = {},
} = {}) {
  const query = new URLSearchParams();
  if (reports) query.set("reports", reports);
  else query.set("section", section || "summary");
  query.set("format", format || "xlsx");
  query.set("lang", lang || currentLang());
  if (allTime) query.set("all_time", "true");
  else {
    if (startDate) query.set("start_date", startDate);
    if (endDate) query.set("end_date", endDate);
  }
  if (q) query.set("q", q);
  if (operator) query.set("operator", operator);
  if (report) query.set("report", report);
  if (mode) query.set("mode", mode);
  for (const [key, value] of Object.entries(filters || {})) {
    if (value === undefined || value === null || value === "") continue;
    query.set(key, String(value));
  }
  return `/api/export/reportes?${query.toString()}`;
}

export function useExports() {
  const exportTransactionsExcel = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/transactions", params),
      fallback("TOS_Transactions", params),
    );
  const exportPartsExcel = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/parts", params),
      fallback("TOS_Parts", params),
    );
  const exportLowStock = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/low-stock", params),
      fallback("TOS_LowStock", params),
    );
  const exportClientsExcel = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/clients", params),
      fallback("TOS_Clients", params),
    );
  const exportClientMovements = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/client-movements", params),
      fallback("TOS_ClientMovements", params),
    );
  const exportFinancialReport = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/financial", params),
      fallback("TOS_Financial", params),
    );
  const exportAuditLogs = (params = {}) =>
    apiDownload(
      withExportParams("/api/export/audit-logs", params),
      fallback("TOS_AuditLogs", params),
    );
  const exportReportes = (params = {}) => {
    const label = params.reports ? "Seleccion" : params.section || "summary";
    return apiDownload(
      buildReportExportUrl(params),
      params.fallbackName || fallback(`TOS_Reporte_${label}`, params),
    );
  };
  const downloadDatabaseBackup = () =>
    apiDownload("/api/backup/download", "tos_backup.db");
  const downloadPartsTemplate = () =>
    apiDownload("/api/export/template/parts", "TOS_Parts_Template.xlsx");
  return {
    exportTransactionsExcel,
    exportPartsExcel,
    exportLowStock,
    exportClientsExcel,
    exportClientMovements,
    exportFinancialReport,
    exportAuditLogs,
    exportReportes,
    downloadDatabaseBackup,
    downloadPartsTemplate,
  };
}
