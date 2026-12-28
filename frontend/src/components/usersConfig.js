import { localize } from "../composables/useI18n";

export function buildPermissionGroups(t) {
  return [
    {
      title: t.value.staff.permGroupPos || "Detal y Caja",
      permissions: [
        { key: "pos:access", label: localize("Acceder a Detal") },
        { key: "pos:checkout", label: localize("Cobrar y Facturar") },
        { key: "pos:refund", label: localize("Iniciar devoluciones (requiere aprobación admin)") },
        { key: "pos:hold", label: localize("Retener y recuperar pedidos") },
        { key: "pos:discount", label: localize("Aplicar descuentos") },
        { key: "pos:price_override", label: localize("Autorizar cambios de precio") },
        { key: "sales:history_all", label: localize("Ver historial de ventas de toda la tienda") },
      ],
    },
    {
      title: t.value.staff.permGroupInventory || "Inventario",
      permissions: [
        { key: "parts:view", label: localize("Ver inventario") },
        { key: "parts:manage", label: localize("Editar productos y precios") },
        { key: "parts:stock_adjust", label: localize("Ajustar stock y movimientos") },
        { key: "parts:import", label: localize("Importar y exportar CSV") },
      ],
    },
    {
      title: t.value.staff.permGroupClients || "Clientes",
      permissions: [
        { key: "clients:view", label: localize("Ver clientes") },
        { key: "clients:manage", label: localize("Gestionar clientes (crear, eliminar, crédito)") },
        { key: "clients:edit", label: localize("Editar datos del cliente en caja") },
        { key: "fiado:pay", label: localize("Cobrar crédito") },
        { key: "clients:pii", label: localize("Ver teléfono, RIF y dirección del cliente en ventas") },
      ],
    },
    {
      title: localize("Compras"),
      permissions: [
        { key: "procurement:view", label: localize("Ver compras y proveedores") },
        { key: "procurement:create", label: localize("Crear órdenes de compra") },
        { key: "procurement:receive", label: localize("Recibir mercancía") },
        { key: "procurement:cancel", label: localize("Anular órdenes de compra") },
        { key: "procurement:pay", label: localize("Pagar proveedores") },
        { key: "procurement:suppliers", label: localize("Crear y editar proveedores") },
      ],
    },
    {
      title: t.value.staff.permGroupQuotations || "Cotizaciones",
      permissions: [
        { key: "quotations:export", label: localize("Exportar cotizaciones en PDF") },
      ],
    },
    {
      title: t.value.staff.permGroupFinancial || "Finanzas",
      permissions: [
        { key: "financial:view", label: localize("Ver finanzas") },
        { key: "financial:manage", label: localize("Gestionar gastos") },
        { key: "shift:report", label: localize("Cierre de caja (Z)") },
        { key: "shift:manage", label: localize("Gestionar cajas y turnos de otros usuarios") },
        { key: "transactions:history", label: localize("Historial de movimientos") },
        { key: "payroll:view", label: localize("Consultar nómina") },
        { key: "payroll:manage", label: localize("Gestionar nómina") },
        { key: "payroll:approve", label: localize("Aprobar y reabrir nómina") },
        { key: "payroll:pay", label: localize("Registrar pagos de nómina") },
      ],
    },
    {
      title: localize("Datos sensibles"),
      permissions: [
        { key: "data:cost_view", label: localize("Ver costos y precios de compra") },
        { key: "data:profit_view", label: localize("Ver ganancias y utilidad") },
      ],
    },
    {
      title: localize("Facturación fiscal"),
      permissions: [
        { key: "fiscal:manage", label: localize("Gestionar modo fiscal y terminales") },
        { key: "fiscal:manual", label: localize("Registrar facturas fiscales manualmente") },
        { key: "fiscal:internal_sale", label: localize("Emitir recibos internos (histórico, sin efecto)") },
      ],
    },
    {
      title: localize("Contabilidad"),
      permissions: [
        { key: "accounting:view", label: localize("Ver libros de IVA y retenciones") },
        { key: "accounting:manage", label: localize("Generar borradores y bloquear libros") },
        { key: "accounting:reissue", label: localize("Reemitir un libro bloqueado") },
        { key: "accounting:export", label: localize("Exportar libros en PDF, TXT o XML") },
      ],
    },
    {
      title: t.value.staff.permGroupSettings || "Sistema",
      permissions: [
        { key: "settings:manage", label: localize("Configuración de empresa") },
        { key: "settings:rate_manage", label: localize("Actualizar tasa BCV") },
        { key: "db:maintenance", label: localize("Mantenimiento de base de datos") },
        { key: "users:manage", label: localize("Gestión de usuarios") },
      ],
    },
  ];
}

export const PROFILE_LABELS = {
  full_name: "Nombre completo",
  id_number: "Cédula / RIF",
  phone: "Teléfono",
  email: "Correo",
  position: "Cargo",
  department: "Departamento",
  hire_date: "Fecha de ingreso",
  address: "Dirección",
  emergency_contact_name: "Contacto de emergencia",
  emergency_contact_phone: "Teléfono de emergencia",
  notes: "Notas",
};

export function buildRoleOptions() {
  return [
  { value: "staff", label: localize("Empleado") },
  { value: "cashier", label: localize("Cajero") },
  { value: "warehouse", label: localize("Almacén") },
  { value: "manager", label: localize("Gerente") },
  { value: "accountant", label: localize("Contador") },

  ];
}

export function getRoleLabel(roleVal, options) {
  const role = (options || []).find((r) => r.value === roleVal);
  if (role) return role.label;
  const fallback = {
    super_admin: localize("Superadministrador"),
    admin: localize("Administrador"),
  };
  return fallback[roleVal] || roleVal.toUpperCase();
}

export function getRoleColorClass(roleVal) {
  if (roleVal === "cashier")
    return "bg-warning/10 text-warning border-warning/40";
  if (roleVal === "warehouse")
    return "bg-success/10 text-success border-success/40";
  if (roleVal === "manager")
    return "bg-accent/10 text-accent border-accent/30";
  if (roleVal === "accountant")
    return "bg-surface-raised text-secondary border-line-strong";
  return "bg-accent/10 text-accent border-accent/20";
}
