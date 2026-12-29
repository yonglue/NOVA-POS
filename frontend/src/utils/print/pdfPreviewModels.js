// @ts-check
/**
 * A4/A5/Carta 及 Control Interno 预印单可视化预览的样例数据模型与纸张尺寸常量。
 */

import { formatPlainNumber } from "../money";

const num = (v) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};
// 预览里的金额格式必须与后端 PDF 的 f"{amount:,.2f}" / f"{symbol} {amount:,.2f}" 一致，
// 不随界面语言切换成 es-VE 的逗号小数/点号千分位，否则西语界面会出现「预览 210,00、实打 210.00」。
const plain = (v) => formatPlainNumber(num(v), 2, { grouping: true });
const bs = (v) => `Bs. ${plain(v)}`;
const reportBs = (v) => `Bs ${plain(v)}`;

export const PAPER_MM = {
  a4: { w: 210, h: 297 },
  a5: { w: 148, h: 210 },
  letter: { w: 216, h: 279 },
  preprint: { w: 210, h: 297 },
};

const RATE = 36.5;
const TOTAL = 210;
const TOTAL_BS = TOTAL * RATE;

export const COMPANY = {
  name: "VALERY C.A.",
  rif: "J-12345678-9",
  address: "Valera, Trujillo",
  phone: "+58 271-0000000",
  email: "a@b.com",
  issuerPhone: "+58 414-0000000",
};

const CLIENT = {
  code: "C001",
  name: "Cliente Prueba",
  store: "Bodega Prueba",
  rif: "V-12345678",
  address: "Av. Bolivar, Valera",
  phone: "+58 414-1234567",
};

const ITEMS = [1, 2, 3, 4, 5, 6].map((i) => ({
  item_no: i,
  code: `SKU-00${i}`,
  name: `Producto de prueba ${i}`,
  qty: i,
  unit: "UND",
  unit_price: 10,
  total: 10 * i,
}));

/* ------------------------------------------------------------------ */
/* 样张数据模型                                                         */
/* ------------------------------------------------------------------ */

function orderModel(docType) {
  const isPo = docType === "purchase_order";
  const isQuote = docType === "quotation";
  const leftLines = isPo
    ? [
        ["RIF", COMPANY.rif],
        ["Dirección", COMPANY.address],
        ["Teléfono", COMPANY.phone],
        ["Email", COMPANY.email],
      ]
    : [
        ["RIF", COMPANY.rif],
        ["Dirección", COMPANY.address],
        ["Vendedor", "-"],
        ["Tel. vendedor", COMPANY.issuerPhone],
        ["Tel. empresa", COMPANY.phone],
      ];
  const right = isPo
    ? {
        title: "PROVEEDOR",
        lines: [
          ["", "Proveedor Prueba"],
          ["Contacto", "Carlos"],
          ["Teléfono", "+58 414-0000000"],
          ["Dirección", "Zona Industrial, Valera"],
          ["Factura proveedor", "F-001"],
        ],
      }
    : {
        title: "CLIENTE",
        lines: [
          ["Código", CLIENT.code],
          ["Nombre", CLIENT.name],
          ["RIF", CLIENT.rif],
          ["Dirección", CLIENT.address],
          ["Teléfono", CLIENT.phone],
        ],
      };

  const columns = isPo
    ? [
        { key: "item_no", label: "#", align: "center", w: 7 },
        { key: "desc", label: "Descripción", align: "left", w: 33 },
        { key: "code", label: "SKU / Ref", align: "left", w: 16 },
        { key: "qty", label: "Cant.", align: "right", w: 9 },
        { key: "unit_price", label: "P. Unit", align: "right", w: 16 },
        { key: "total", label: "Importe", align: "right", w: 19 },
      ]
    : [
        { key: "item_no", label: "Item", align: "center", w: 8 },
        { key: "code", label: "Código", align: "left", w: 16 },
        { key: "desc", label: "Descripción", align: "left", w: 38 },
        { key: "unit_price", label: "P. Unit.", align: "right", w: 13 },
        { key: "qty", label: "Cant.", align: "right", w: 9 },
        { key: "total", label: "Total", align: "right", w: 16 },
      ];
  const rows = ITEMS.map((item) => ({
    item_no: String(item.item_no),
    code: item.code,
    desc: item.name,
    qty: String(item.qty),
    unit_price: plain(item.unit_price),
    total: plain(item.total),
  }));

  let totals;
  if (isPo) {
    totals = [
      { key: "base", label: "Base USD", value: plain(TOTAL) },
      { key: "tax_iva", label: "IVA USD", value: plain(0) },
      { key: "tax_igtf", label: "IGTF USD", value: plain(0) },
      { key: "total_usd", label: "TOTAL USD", value: plain(TOTAL), strong: true },
      { key: "total_bs", label: "Total Bs", value: bs(TOTAL_BS) },
      { key: "bcv_rate", label: "Tasa aplicada", value: `${plain(RATE)} Bs/USD` },
      { key: "terms", label: "Condición", value: "Contado" },
    ];
  } else if (isQuote) {
    // 报价单真实 PDF 先输出 _totals_table（折扣/小计/汇率），再输出通栏双币合计。
    totals = [
      { key: "subtotal_usd", label: "Subtotal USD", value: plain(TOTAL) },
      { key: "subtotal_bs", label: "Subtotal Bs", value: bs(TOTAL_BS) },
      { key: "bcv_rate", label: "Tasa BCV", value: `${plain(RATE)} Bs/USD` },
    ];
  } else {
    // 销售单样张为已付款、无折扣、0 税额：与后端 build_order_pdf 实际输出的行保持一致。
    totals = [
      { key: "subtotal_usd", label: "Subtotal USD", value: plain(TOTAL) },
      { key: "subtotal_bs", label: "Subtotal Bs", value: bs(TOTAL_BS) },
      { key: "tax_iva", label: "IVA USD", value: plain(0) },
      { key: "tax_iva_bs", label: "IVA Bs", value: bs(0) },
      { key: "bcv_rate", label: "Tasa BCV", value: `${plain(RATE)} Bs/USD` },
    ];
  }
  const currencyTotals =
    isQuote || !isPo
      ? [
          { key: "total_usd", label: "TOTAL USD:", value: plain(TOTAL) },
          { key: "total_bs", label: "TOTAL BS:", value: bs(TOTAL_BS) },
        ]
      : null;

  // 报价单真实 PDF 的 payments 区块承载固定条款（CONDICIONES），没有付款流水；
  // 采购单真实 PDF 不传 payments 区块；销售单仅在真实存在找零时输出 Vuelto 行。
  // 预览与后端渲染器保持一致，避免显示不存在的 PAGOS / Sin pagos registrados / Vuelto 0.00。
  const payments = isQuote
    ? {
        title: "CONDICIONES",
        rows: [{ key: "conditions", label: "Precios sujetos a disponibilidad", value: "" }],
      }
    : isPo
      ? null
      : {
          title: "PAGOS",
          rows: [
            { key: "method", label: "Efectivo USD", value: plain(TOTAL) },
            { key: "reference", label: "Referencia", value: "REF-123" },
          ],
        };
  const paymentLines = isPo
    ? ["Condición: Contado"]
    : isQuote
      ? ["Condiciones: Precios sujetos a disponibilidad"]
      : [
          "Estado: Pagado",
          "Condición: Contado",
          `Pagado: ${plain(TOTAL)}`,
          "Efectivo USD: " + plain(TOTAL),
          "Referencia: REF-123",
        ];

  return {
    family: isPo ? "purchase_order" : isQuote ? "quotation" : "sales_order",
    title: isPo ? "ORDEN DE COMPRA" : isQuote ? "COTIZACIÓN" : "FORMA LIBRE",
    defaultTitleColor: isQuote || isPo ? "#111827" : "#c00000",
    docNo: isPo ? "Nro: OC-000123" : isQuote ? "Nro: COT-000456" : "Nro: 000532",
    dateLine: "Fecha: 2026/12/24 10:45",
    company: COMPANY,
    partyLeft: { title: "EMPRESA", lines: leftLines },
    partyRight: right,
    // 三类订单的日期都放在页头（受 meta 区块开关控制）；样张没有账期/到期/交货字段：
    // - 报价单：真实 PDF 仅页头日期 + 固定条款，没有独立 meta 行；
    // - 销售单：已付款样张只输出页头 Fecha，不显示 Pendiente/Condición/Vencimiento 等占位；
    // - 采购单：后端在 meta 区块里输出 Estado 与 Entrega estimada，Condición 属于合计行。
    metaLines: isPo
      ? [
          { key: "status", label: "Estado", value: "Pendiente" },
          { key: "delivery", label: "Entrega estimada", value: "—" },
        ]
      : [],
    columns,
    rows,
    totals,
    currencyTotals,
    payments,
    paymentLines,
    notesLines: [],
    signatures: isPo ? ["Firma quien entrega", "Firma / Sello receptor"] : ["Recibido por", "Entregado por"],
    footerNote: isPo ? "Documento de control interno" : "",
    defaultPageNumbers: isPo,
  };
}

function statementModel() {
  return {
    family: "statement",
    title: "Estado de Cuenta de Cobro",
    defaultTitleColor: "#111827",
    docNo: "",
    dateLine: "Fecha de Emisión: 2026-12-24 10:45",
    dateOption: "show_date",
    company: null,
    partyLeft: {
      title: "VALERY C.A.",
      lines: [
        ["RIF", COMPANY.rif],
        ["Dir", COMPANY.address],
        ["Tel", COMPANY.phone],
      ],
    },
    partyRight: {
      title: "Datos del Cliente",
      lines: [
        ["Código", CLIENT.code],
        ["Cliente/Tienda", CLIENT.store],
        ["RIF", CLIENT.rif],
        ["Dirección", CLIENT.address],
        ["Teléfono", CLIENT.phone],
      ],
    },
    metaLines: [],
    totals: [
      { key: "total_debt", label: "Deuda Total:", value: plain(75) },
      { key: "overdue", label: "Monto Vencido:", value: plain(75) },
    ],
    columns: [
      { key: "order_no", label: "Nro.\nOrden", align: "left", w: 115 },
      { key: "date", label: "Fecha\nEmisión", align: "left", w: 100 },
      { key: "due_date", label: "Vencimiento", align: "center", w: 100 },
      { key: "days_overdue", label: "Días\nVencidos", align: "center", w: 80 },
      { key: "total", label: "Total", align: "right", w: 120 },
      { key: "paid", label: "Pagado", align: "right", w: 120 },
      { key: "pending", label: "Pendiente", align: "right", w: 147 },
    ],
    rows: [
      {
        order_no: "000532",
        date: "2026-11-20",
        due_date: "2026-12-01",
        days_overdue: "25",
        total: plain(100),
        paid: plain(25),
        pending: plain(75),
      },
    ],
    notesLines: [],
    signatures: [],
    footerNote: "Contáctenos para cualquier discrepancia.",
    defaultPageNumbers: true,
  };
}

function shiftCloseModel() {
  /** @type {[string, string, number, number][]} */
  const channels = [
    ["Efectivo USD", "", 100, 95],
    ["Efectivo Bs", "Bs ", 1000, 1000],
    ["Pago Móvil", "Bs ", 0, 0],
    ["Card POS", "Bs ", 0, 0],
    ["Biopago", "Bs ", 0, 0],
    ["Transferencia", "Bs ", 0, 0],
    ["Zelle", "", 0, 0],
    ["USDT", "", 0, 0],
  ];
  const rows = channels.map(([label, unit, system, actual]) => {
    const diff = actual - system;
    return {
      label,
      system: unit === "Bs " ? reportBs(system) : plain(system),
      real: unit === "Bs " ? reportBs(actual) : plain(actual),
      difference: unit === "Bs " ? reportBs(diff) : `${diff > 0 ? "+" : ""}${plain(diff)}`,
    };
  });
  return {
    family: "report",
    title: "ACTA DE CIERRE DE CAJA",
    defaultTitleColor: "#111827",
    docNo: "Nro: Z-7",
    dateLine: "",
    company: COMPANY,
    partyLeft: {
      title: "EMPRESA",
      lines: [
        ["RIF", COMPANY.rif],
        ["Dirección", COMPANY.address],
        ["Teléfono", COMPANY.phone],
        ["Despachado por", "admin"],
      ],
    },
    partyRight: {
      title: "RESUMEN FISCAL",
      lines: [
        ["Base imponible", plain(180)],
        ["IVA", plain(20)],
        ["IGTF", plain(0)],
      ],
    },
    metaLines: [
      { key: "opening", text: "Apertura: 2026-12-23 08:00" },
      { key: "closing", text: "Cierre: 2026-12-23 18:00" },
      { key: "operator", text: "Operador: Ana / Cerró: Ana" },
      { key: "internal_note", text: "Documento interno — arqueo de caja (Cierre Z)" },
    ],
    columns: [
      { key: "label", label: "Canal", align: "left", w: 34 },
      { key: "system", label: "Sistema", align: "right", w: 22 },
      { key: "real", label: "Real", align: "right", w: 22 },
      { key: "difference", label: "Diferencia", align: "right", w: 22 },
    ],
    rows,
    totals: [
      { key: "bcv_rate", label: "Tasa BCV", value: plain(RATE) },
      { key: "revenue", label: "Ventas del día (USD)", value: plain(200), strong: true },
      { key: "opening_float", label: "Fondo inicial", value: `50.00 / Bs 0.00` },
      { key: "difference", label: "Diferencia total (USD equiv.)", value: "-5.00", strong: true },
    ],
    notesLines: [
      "Fondo inicial: 50.00 + Bs 0.00",
      "Autorizado por: -",
      "Motivo de diferencia: Faltante",
      "Notas: Ninguna",
      "Los montos en Bs se comparan contra el sistema a la tasa de cierre indicada.",
    ],
    signatures: ["Contado por", "Revisado por", "Aprobado por"],
    footerNote: "Documento de control interno",
    defaultPageNumbers: true,
  };
}

function dailyCloseModel() {
  return {
    family: "report",
    title: "ACTA DE CIERRE DIARIO",
    defaultTitleColor: "#111827",
    docNo: "Nro: D-20261223",
    dateLine: "",
    company: COMPANY,
    partyLeft: {
      title: "EMPRESA",
      lines: [
        ["RIF", COMPANY.rif],
        ["Dirección", COMPANY.address],
        ["Teléfono", COMPANY.phone],
        ["Elaborado por", "Administrador"],
      ],
    },
    partyRight: {
      title: "RESUMEN DEL DÍA",
      lines: [
        ["Ventas del día", plain(200)],
        ["Base imponible", plain(180)],
        ["IVA", plain(20)],
        ["IGTF", plain(0)],
      ],
    },
    metaLines: [
      { key: "operation_date", text: "Fecha de operación: 2026-12-23" },
      { key: "issued_at", text: "Emitido: 2026/12/24 10:45" },
      { key: "closed_shifts", text: "Turnos cerrados: 1" },
      { key: "internal_note", text: "Documento interno — resumen consolidado de caja" },
    ],
    columns: [
      { key: "label", label: "Turno", align: "left", w: 12 },
      { key: "cashier", label: "Cajero", align: "left", w: 25 },
      { key: "closed_at", label: "Cierre", align: "left", w: 20 },
      { key: "system", label: "Sistema USD", align: "right", w: 14 },
      { key: "real", label: "Real USD", align: "right", w: 14 },
      { key: "difference", label: "Diferencia", align: "right", w: 15 },
    ],
    rows: [
      {
        label: "Z-7",
        cashier: "Ana",
        closed_at: "2026-12-23 18:00",
        system: plain(100),
        real: plain(95),
        difference: "-5.00",
      },
    ],
    totals: [
      { key: "shifts", label: "Turnos consolidados", value: "1" },
      { key: "system_total", label: "Sistema total (USD equiv.)", value: plain(100) },
      { key: "real_total", label: "Real total (USD equiv.)", value: plain(95) },
      { key: "difference", label: "Diferencia total (USD equiv.)", value: "-5.00", strong: true },
    ],
    notesLines: [
      "Cada turno conserva su propia acta Z, operador y autorización de diferencia.",
      "Este documento solo consolida turnos del día; no redistribuye efectivo entre cajas.",
      "Los montos en Bs se convierten a USD usando la tasa snapshot de cada turno.",
    ],
    signatures: ["Contado por", "Revisado por", "Aprobado por"],
    footerNote: "Documento de control interno",
    defaultPageNumbers: true,
  };
}

function payrollModel() {
  return {
    family: "payslip",
    title: "RECIBO DE PAGO",
    defaultTitleColor: "#111827",
    docNo: "REC-3-9",
    copyLabel: "COPIA — EMPRESA",
    company: COMPANY,
    workerLines: [
      ["Trabajador:", "Luis Perez"],
      ["Código:", "E001"],
      ["Período:", "2026-12-01 → 2026-12-15"],
      ["Emisión:", "2026/12/24 10:45"],
    ],
    columns: [
      { key: "concept", label: "Concepto", align: "left", w: 36 },
      { key: "asig_bs", label: "Asig. Bs", align: "right", w: 16 },
      { key: "asig_usd", label: "Asig. USD", align: "right", w: 16 },
      { key: "ded_bs", label: "Ded. Bs", align: "right", w: 16 },
      { key: "ded_usd", label: "Ded. USD", align: "right", w: 16 },
    ],
    rows: [
      {
        concept: "Salario base",
        asig_bs: "",
        asig_usd: plain(100),
        ded_bs: "",
        ded_usd: "",
      },
    ],
    employerLine: "Aportes patronales (informativo): Bs 0.00 · no se descuentan del neto",
    totalsLines: [
      "Total asignaciones Bs: 0.00",
      "Total deducciones Bs: 0.00",
      "Total asignaciones USD: 100.00",
      "Total deducciones USD: 0.00",
    ],
    netLabel: "NETO A PAGAR",
    netValue: plain(110),
    statusLine: "Estado del pago: PAGADO · Forma: EFECTIVO USD",
    signatures: ["Firma del trabajador", "Firma / sello de la empresa"],
    footerNote: "Documento de control interno.",
    footerMeta: "Operador: admin · Tasa BCV: 36.5000",
    defaultPageNumbers: false,
  };
}

function controlInternoModel() {
  return {
    family: "preprint",
    title: "CONTROL INTERNO",
    defaultTitleColor: "#111827",
    orderNo: "000532",
    dateLine: "23/12/2026 10:00",
    seller: "—",
    company: COMPANY,
    clientLines: [
      { key: "client", label: "CLIENTE:", value: CLIENT.name },
      { key: "client_rif", label: "RIF / C.I.:", value: CLIENT.rif },
      { key: "client_phone", label: "TELÉFONO:", value: CLIENT.phone },
      { key: "client_address", label: "DIRECCIÓN:", value: CLIENT.address },
    ],
    columns: [
      { key: "code", label: "CÓDIGO", align: "left", w: 13 },
      { key: "desc", label: "DESCRIPCIÓN", align: "left", w: 37 },
      { key: "qty", label: "CANT.", align: "right", w: 8 },
      { key: "unit", label: "UNIDAD", align: "center", w: 10 },
      { key: "unit_price", label: "REF.", align: "center", w: 10 },
      { key: "iva", label: "IVA %", align: "right", w: 7 },
      { key: "total_ref", label: "TOTAL REF.", align: "right", w: 8 },
      { key: "total_bs", label: "TOTAL BS", align: "right", w: 7 },
    ],
    rows: ITEMS.map((item) => ({
      code: item.code,
      desc: item.name,
      qty: String(item.qty),
      unit: "Unidad",
      unit_price: plain(item.unit_price),
      iva: "0%",
      total_ref: plain(item.total),
      total_bs: plain(item.total * RATE),
    })),
    totals: [
      { key: "subtotal", label: "Subtotal USD", value: `USD ${plain(TOTAL)}` },
      { key: "tax", label: "IVA 0%", value: "USD 0.00" },
      { key: "total_usd", label: "Total USD", value: `USD ${plain(TOTAL)}`, strong: true },
      { key: "bcv_rate", label: "Tasa de cambio BCV", value: `${formatPlainNumber(RATE, 4)} Bs/USD` },
      { key: "total_bs", label: "Total Bs", value: reportBs(TOTAL_BS), strong: true },
    ],
    notesLines: [],
    signatureLabel: "Firma / Sello",
    defaultPageNumbers: false,
  };
}

export function buildModel(docType) {
  if (docType === "sales_order" || docType === "quotation" || docType === "purchase_order") {
    return orderModel(docType);
  }
  if (docType === "client_statement") return statementModel();
  if (docType === "shift_close") return shiftCloseModel();
  if (docType === "daily_close") return dailyCloseModel();
  if (docType === "payroll_slip") return payrollModel();
  if (docType === "control_interno") return controlInternoModel();
  return null;
}
