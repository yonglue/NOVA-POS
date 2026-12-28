import { formatBsAmount, formatMoney } from "../../utils/money";
import { localize } from "../../composables/useI18n";

export const CURRENCY_OPTIONS = [
  { value: "USD", label: "USD" },
  { value: "VES", label: "VES" },
];

export function buildPayrollColumns() {
  return [
  { key: "employee", label: localize("Empleado"), headerClass: "px-2", cellClass: "px-2" },
  { key: "base", label: localize("Sueldo base"), align: "right", headerClass: "px-2 w-28", cellClass: "px-2" },
  { key: "bonus", label: localize("Bono"), align: "right", headerClass: "px-2 w-24", cellClass: "px-2" },
  { key: "deductions", label: localize("Otras deducciones"), align: "right", headerClass: "px-2 w-28", cellClass: "px-2" },
  { key: "contributions", label: localize("Aportes"), align: "right", headerClass: "px-2 w-24", cellClass: "px-2" },
  { key: "cost", label: localize("Costo empresa"), align: "right", headerClass: "px-2 w-28", cellClass: "px-2" },
  { key: "net", label: localize("Neto"), align: "right", headerClass: "px-2 w-24", cellClass: "px-2" },
  { key: "currency", label: localize("Moneda"), headerClass: "px-2 w-24", cellClass: "px-2" },
  { key: "method", label: localize("Forma de pago"), headerClass: "px-2 w-28", cellClass: "px-2" },
  { key: "pay", label: localize("Pago"), headerClass: "px-2 w-28", cellClass: "px-2" },
];
}

export function buildPeriodColumns() {
  return [
  { key: "id", label: "ID", headerClass: "px-3 w-16", cellClass: "px-3" },
  { key: "range", label: localize("Período"), headerClass: "px-3", cellClass: "px-3" },
  { key: "items", label: localize("Empleados"), headerClass: "px-3", cellClass: "px-3" },
  { key: "total", label: localize("Total neto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "arrow", label: "", headerClass: "px-2 w-10", cellClass: "px-2", align: "right" },
];
}

export function salaryTypeLabel(value) {
  return   ({
    MONTHLY: localize("Mensual"),
    BIWEEKLY: localize("Quincenal"),
    WEEKLY: localize("Semanal"),
    DAILY: localize("Diario"),
    HOURLY: localize("Por hora"),
  })[value] || value || "—";
}

export function statusLabel(status) {
  return ({
    DRAFT: localize("Borrador"),
    APPROVED: localize("Aprobada"),
    PAID: localize("Pagada"),
  })[status] || status;
}

export function statusClass(status) {
  return ({
    DRAFT: "bg-warning/10 text-warning border-warning/40",
    APPROVED: "bg-accent/10 text-accent border-accent/30",
    PAID: "bg-success/10 text-success border-success/40",
  })[status] || "bg-surface-raised text-muted border-line";
}

export function costStatusLabel(status) {
  return ({
    POSTED: localize("Costo en Finanzas"),
    REVERSED: localize("Costo revertido"),
  })[status] || status;
}

export function costStatusClass(status) {
  return ({
    POSTED: "bg-success/10 text-success border-success/40",
    REVERSED: "bg-danger/10 text-danger border-danger/30",
  })[status] || "bg-surface-raised text-muted border-line";
}

export function payrollMoney(value, currency = "USD") {
  return String(currency).toUpperCase() === "VES" ? formatBsAmount(value) : formatMoney(value);
}

export function legalDeductionsOf(row) {
  return Math.max(Number(row.deductions || 0) - Number(row.manual_deductions || 0), 0);
}

export function companyCostOf(row, isLegalPeriod) {
  return isLegalPeriod
    ? Number(row.employer_cost_ves || row.total_cost || 0)
    : Number(row.total_cost || 0) > 0
      ? Number(row.total_cost)
      : Number(row.base_salary || 0) + Number(row.bonus || 0) + Number(row.employer_contributions || 0);
}

export function netOf(row, isLegalPeriod) {
  if (isLegalPeriod) return Number(row.net_ves || 0);
  const base = Number(row.base_salary) || 0;
  const bonus = Number(row.bonus) || 0;
  const deductions = Number(row.deductions) || 0;
  const manual = Number(row.manual_deductions) || 0;
  const legal = Math.max(deductions - manual, 0);
  return Math.round((base + bonus - (manual + legal)) * 100) / 100;
}
