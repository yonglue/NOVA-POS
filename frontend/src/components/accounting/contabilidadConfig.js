import { formatBsAmount } from "../../utils/money";
import { localize } from "../../composables/useI18n";

export function buildEntryColumns() {
  return [
  { key: "source_date", label: localize("Fecha"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap" },
  { key: "doc_no", label: localize("Documento"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap" },
  { key: "control_no", label: localize("N° control"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "party_name", label: localize("Razón social"), headerClass: "px-2", cellClass: "px-2" },
  { key: "party_rif", label: "RIF", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "base_bs", label: localize("Base imponible"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "exempt_bs", label: localize("Exento"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "iva_bs", label: localize("IVA"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "igtf_bs", label: localize("IGTF"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "total_bs", label: localize("Total incl. IVA"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono tabular-nums text-[11px]" },
  { key: "retencion_pct", label: localize("Retención %"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "retencion_bs", label: localize("Retención Bs"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "row_flags", label: localize("Alertas"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2" },
];
}

export function buildWithholdingColumns() {
  return [
  { key: "certificate_no", label: localize("Comprobante"), headerClass: "px-3 whitespace-nowrap" },
  { key: "certificate_date", label: localize("Fecha"), headerClass: "px-3 whitespace-nowrap", cellClass: "px-3 whitespace-nowrap font-mono text-[11px]" },
  { key: "direction", label: localize("Dirección"), headerClass: "px-3 whitespace-nowrap" },
  { key: "subject_name", label: localize("Sujeto"), headerClass: "px-3" },
  { key: "base_bs", label: localize("Base imponible"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "iva_bs", label: localize("IVA"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "retencion_pct", label: localize("Retención %"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "retencion_bs", label: localize("Retención Bs"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "period", label: localize("Período"), headerClass: "px-3 whitespace-nowrap" },
  { key: "source_channel", label: localize("Origen"), headerClass: "px-3 whitespace-nowrap" },
  { key: "status", label: localize("Estado"), headerClass: "px-3 whitespace-nowrap" },
];
}

export function buildZColumns() {
  return [
  { key: "z_no", label: localize("N° Z"), headerClass: "px-3" },
  { key: "business_date", label: localize("Fecha"), headerClass: "px-3 whitespace-nowrap" },
  { key: "total_bs", label: localize("Total Z"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "erp_total_bs", label: "ERP", align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "diff_bs", label: localize("Diferencia"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "status", label: localize("Estado"), headerClass: "px-3 whitespace-nowrap" },
];
}

export function buildVoidedColumns() {
  return [
  { key: "doc_no", label: localize("Documento"), headerClass: "px-3" },
  { key: "control_no", label: localize("N° control"), headerClass: "px-3 whitespace-nowrap" },
  { key: "party_name", label: localize("Razón social"), headerClass: "px-3" },
  { key: "total_bs", label: localize("Total incl. IVA"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "void_reason", label: localize("Motivo"), headerClass: "px-3" },
];
}

export const TAXPAYER_LABELS = {
  UNKNOWN: "No definido",
  ORDINARY: "Ordinario",
  SPE: "Especial (SPE)",
  STATE: "Ente público",
  PRECIOUS_METALS: "Metales preciosos",
};
export const FREQUENCY_LABELS = { MONTHLY: "Mensual", BIWEEKLY: "Quincenal" };
export const FLAG_LABELS = {
  CREDIT_NOTE: "Nota de crédito",
  RETENCION_75: "Retención 75%",
  RETENCION_100: "Retención 100%",
  RETENCION_REVERSED: "Reverso de retención",
  RETENCION_STANDARD: "Retención estándar",
  RETENCION_FORM_DEFECT: "Forma defectuosa",
  RETENCION_STORED: "Retención guardada",
  RETENCION_STORED_MISMATCH: "Retención no coincide",
  CREDIT_NOTE_PARENT_MISSING: "Original no encontrada",
  EXEMPT: "Exento",
  EXEMPT_WITH_IVA: "Exento con IVA",
  RIF_MISSING: "RIF inválido",
  RIF_INVALID: "RIF inválido",
  CONTROL_MISSING: "Falta control",
  INVOICE_NO_MISSING: "Falta factura",
  IVA_MISSING: "Sin IVA separado",
  RATE_MISSING: "Sin tasa BCV",
  TOTAL_MISMATCH: "Total no cuadra",
  PURCHASE_WITHHOLDING_IDENTITY_UNKNOWN: "Identidad fiscal desconocida",
};

export function money(value, withSymbol = true) {
  return formatBsAmount(Number(value || 0), { withSymbol });
}

export function taxpayerLabel(value) {
  return localize(TAXPAYER_LABELS[value] || value || "No definido");
}

export function frequencyLabel(value) {
  return localize(FREQUENCY_LABELS[value] || value || "");
}

export function statusFlagLabel(value) {
  const map = {
    OK: "Normal",
    NO_HUBO_ACTIVIDAD: "Sin actividad",
    Z_DIFF_EXCEPTION: "Diferencia Z aprobada",
  };
  return localize(map[value] || value);
}

export function flagLabel(flag) {
  if (!flag || flag.startsWith("PARENT_DOCUMENT_ID:")) return "";
  return localize(FLAG_LABELS[flag] || flag.replaceAll("_", " ").toLowerCase());
}

export function visibleFlags(flags = []) {
  return (flags || []).filter((flag) => flag && !flag.startsWith("PARENT_DOCUMENT_ID:")).slice(0, 4);
}

export function withholdingSourceLabel(value) {
  const map = {
    MANUAL: "Manual",
    IMPORT: "Importado",
    INTEGRATION: "Integración",
  };
  return localize(map[value] || value || "—");
}
