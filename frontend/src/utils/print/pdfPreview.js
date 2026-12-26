/**
 * A4/A5/Carta 及 Control Interno 预印单的「可视化预览」HTML。
 *
 * 只用于打印格式弹窗内预览与拖拽排序：用固定样例数据还原各类单据的大致版面，
 * 按模板 blocks 顺序/开关/选项实时渲染，并在每个区块上标 data-block-type，
 * 让 PrintTemplatesPanel 现有的纸面拖拽逻辑可以直接复用。
 *
 * 真实打印仍以 PDF 渲染器为准；这里不落账、不请求后端。
 */

import { formatBsAmount, formatMoney, formatNumber } from "../money";

const esc = (value) =>
  String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

const num = (v) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};
const plain = (v) => formatNumber(num(v), 2);
const usd = (v) => formatMoney(num(v));
const bs = (v) => formatBsAmount(num(v));

const safeColor = (value, fallback) => {
  const raw = String(value || "").trim();
  if (/^#[0-9a-fA-F]{3,8}$/.test(raw)) return raw;
  if (/^rgba?\(\s*[\d.\s,%]+\)$/.test(raw)) return raw;
  return fallback;
};

const PAPER_MM = {
  a4: { w: 210, h: 297 },
  a5: { w: 148, h: 210 },
  letter: { w: 216, h: 279 },
  preprint: { w: 210, h: 297 },
};

const RATE = 36.5;
const TOTAL = 210;
const TOTAL_BS = TOTAL * RATE;

const COMPANY = {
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
      { key: "total_usd", label: "TOTAL USD", value: usd(TOTAL), strong: true },
      { key: "total_bs", label: "Total Bs", value: bs(TOTAL_BS), strong: true },
      { key: "bcv_rate", label: "Tasa aplicada", value: `${plain(RATE)} Bs/USD` },
    ];
  } else {
    totals = [
      { key: "bcv_rate", label: "Tasa BCV", value: `${plain(RATE)} Bs/USD` },
      { key: "discount", label: "Descuento", value: usd(0) },
      { key: "subtotal_bs", label: "Subtotal Bs", value: bs(TOTAL_BS) },
      { key: "subtotal_usd", label: "Subtotal USD", value: plain(TOTAL) },
      { key: "tax_iva", label: "IVA USD", value: plain(0) },
      { key: "total_usd", label: "TOTAL USD:", value: plain(TOTAL), strong: true },
      { key: "total_bs", label: "TOTAL BS:", value: bs(TOTAL_BS), strong: true },
    ];
  }

  const payments = isPo
    ? { title: "PAGOS", rows: [] }
    : isQuote
      ? { title: "PAGOS", rows: [] }
      : {
          title: "PAGOS",
          rows: [
            { key: "method", label: "Efectivo USD", value: plain(TOTAL) },
            { key: "reference", label: "Referencia", value: "REF-123" },
            { key: "change", label: "Vuelto", value: plain(0) },
          ],
        };

  return {
    family: isPo ? "purchase_order" : isQuote ? "quotation" : "sales_order",
    title: isPo ? "ORDEN DE COMPRA" : isQuote ? "COTIZACIÓN" : "FORMA LIBRE",
    defaultTitleColor: isQuote || isPo ? "#111827" : "#c00000",
    docNo: isPo ? "Nro: OC-000123" : isQuote ? "Nro: COT-000456" : "Nro: 000532",
    dateLine: "Fecha: 2026/12/24 10:45",
    company: COMPANY,
    partyLeft: { title: "EMPRESA", lines: leftLines },
    partyRight: right,
    metaLines: [
      { key: "status", label: "Estado", value: "Pendiente" },
      { key: "terms", label: "Condición", value: "Contado" },
      { key: "due_date", label: "Vencimiento", value: "—" },
      { key: "delivery", label: "Entrega estimada", value: "—" },
    ],
    columns,
    rows,
    totals,
    payments,
    notesLines: isQuote ? ["Precios sujetos a disponibilidad"] : ["Sin observaciones."],
    signatures: isPo ? ["Firma quien entrega", "Firma / Sello receptor"] : ["Firmado por", "Recibido por"],
    footerNote: "Documento de control interno",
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
        days_overdue: "23",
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
      system: unit === "Bs " ? bs(system) : plain(system),
      real: unit === "Bs " ? bs(actual) : plain(actual),
      difference: unit === "Bs " ? bs(diff) : `${diff > 0 ? "+" : ""}${plain(diff)}`,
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
      { key: "revenue", label: "Ventas del día (USD)", value: plain(200) },
      { key: "opening_float", label: "Fondo inicial", value: `${plain(50)} / Bs ${plain(0)}` },
      { key: "difference", label: "Diferencia total (USD equiv.)", value: "-5,00", strong: true },
    ],
    notesLines: [
      "Fondo inicial: 50,00 + Bs 0,00",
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
        difference: "-5,00",
      },
    ],
    totals: [
      { key: "shifts", label: "Turnos consolidados", value: "1" },
      { key: "system_total", label: "Sistema total (USD equiv.)", value: plain(100) },
      { key: "real_total", label: "Real total (USD equiv.)", value: plain(95) },
      { key: "difference", label: "Diferencia total (USD equiv.)", value: "-5,00", strong: true },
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
        asig_bs: "—",
        asig_usd: plain(100),
        ded_bs: "—",
        ded_usd: "—",
      },
    ],
    employerLine: "Aportes patronales (informativo): Bs 0,00 · no se descuentan del neto",
    totalsLines: [
      "Total asignaciones Bs: 0,00",
      "Total deducciones Bs: 0,00",
      "Total asignaciones USD: 100,00",
      "Total deducciones USD: 0,00",
    ],
    netLabel: "NETO A PAGAR",
    netValue: plain(110),
    statusLine: "Estado del pago: PAGADO · Forma: EFECTIVO USD",
    signatures: ["Firma del trabajador", "Firma / sello de la empresa"],
    footerNote: "Documento de control interno.",
    footerMeta: "Operador: admin · Tasa BCV: 36,5000",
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
      unit: item.unit,
      unit_price: plain(item.unit_price),
      iva: "16",
      total_ref: plain(item.total),
      total_bs: plain(item.total * RATE),
    })),
    totals: [
      { key: "subtotal", label: "Subtotal USD", value: usd(TOTAL) },
      { key: "tax", label: "IVA", value: usd(0) },
      { key: "total_usd", label: "Total USD", value: usd(TOTAL), strong: true },
      { key: "bcv_rate", label: "Tasa de cambio BCV", value: `${plain(RATE)} Bs/USD` },
      { key: "total_bs", label: "Total Bs", value: bs(TOTAL_BS), strong: true },
    ],
    notesLines: ["Sin observaciones."],
    signatureLabel: "Firma / Sello",
    defaultPageNumbers: false,
  };
}

function buildModel(docType) {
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

/* ------------------------------------------------------------------ */
/* 选项工具                                                             */
/* ------------------------------------------------------------------ */

const optsOf = (block) => (block && block.options) || {};
const on = (opts, key, fallback = true) =>
  opts[key] === undefined || opts[key] === null ? fallback : Boolean(opts[key]);

const COLUMN_OPTION = {
  item_no: "show_item_no",
  code: "show_code",
  unit_price: "show_unit_price",
  qty: "show_qty",
  total: "show_total",
  system: "show_system",
  real: "show_real",
  difference: "show_difference",
  cashier: "show_cashier",
  closed_at: "show_closed_at",
  due_date: "show_due_date",
  days_overdue: "show_days_overdue",
  paid: "show_paid",
  pending: "show_pending",
  asig_bs: "show_asig_bs",
  asig_usd: "show_asig_usd",
  ded_bs: "show_ded_bs",
  ded_usd: "show_ded_usd",
  iva: "show_iva",
  total_ref: "show_total_ref",
  total_bs: "show_total_bs",
};

function textLines(lines) {
  return (lines || [])
    .map(([label, value]) => {
      const l = label ? `<span class="kv-label">${esc(label)}</span>` : "";
      return `<div class="kv-line">${l}<span>${esc(value)}</span></div>`;
    })
    .join("");
}

/* ------------------------------------------------------------------ */
/* 各区块 HTML                                                          */
/* ------------------------------------------------------------------ */

function headerBlock(block, model) {
  const o = optsOf(block);
  const color = safeColor(o.title_color, model.defaultTitleColor || "#111827");
  const showCompany = on(o, "show_company", true) && model.company;
  const showLogo = on(o, "show_logo", false);
  const showTitle = on(o, "show_title", true);
  const showDocNo = on(o, "show_doc_no", true);
  const logoHtml = showLogo ? `<span class="logo-box">LOGO</span>` : "";
  let left = "";
  if (model.company && (showCompany || showLogo)) {
    const brand = [logoHtml, showCompany ? `<div class="company-name">${esc(model.company.name)}</div>` : ""]
      .filter(Boolean)
      .join("");
    const meta = showCompany
      ? `<div class="company-meta">
           <span>RIF: ${esc(model.company.rif)}</span>
           <span>${esc(model.company.address)}</span>
           <span>${esc(model.company.phone)}</span>
         </div>`
      : "";
    left = `<div class="company"><div class="company-brand">${brand}</div>${meta}</div>`;
  }
  const rightParts = [];
  let title = model.title || "";
  let dateLine = model.dateLine || "";
  const customTitle = String(o.title_text || "").trim();
  if (customTitle) title = customTitle;
  if (model.family === "statement") {
    dateLine = applyDateFormat(dateLine, model.dateFormat);
  }
  if (showTitle) rightParts.push(`<div class="doc-title" style="color:${color}">${esc(title)}</div>`);
  if (showDocNo && model.docNo) rightParts.push(`<div class="doc-line">${esc(model.docNo)}</div>`);
  const showDate = on(o, model.dateOption || "show_doc_no", true);
  if (showDate && dateLine) rightParts.push(`<div class="doc-line muted">${esc(dateLine)}</div>`);
  const right = rightParts.length ? `<div class="doc-head-right">${rightParts.join("")}</div>` : "";
  if (!left && !right) return "";
  return `<div class="doc-head">${left}${right}</div>${
    showTitle || (showDocNo && model.docNo)
      ? `<div class="head-rule" style="background:${color}"></div>`
      : ""
  }`;
}

function applyDateFormat(value, fmt) {
  const raw = String(value ?? "");
  if (fmt !== "DD/MM/YYYY" && fmt !== "DD-MM-YYYY") return raw;
  const sep = fmt === "DD/MM/YYYY" ? "/" : "-";
  return raw.replace(/(\d{4})-(\d{2})-(\d{2})/, (_, y, m, d) => `${d}${sep}${m}${sep}${y}`);
}

const plainText = (value) =>
  String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim()
    .toLowerCase();

function companyLineVisible(line, o) {
  const label = plainText(Array.isArray(line) ? line[0] : line);
  if (!label) return true;
  if (!on(o, "show_rif", true) && (label.startsWith("rif") || label.startsWith("tax id"))) return false;
  if (!on(o, "show_address", true) && (label.startsWith("direccion") || label.startsWith("address") || label.startsWith("dir"))) {
    return false;
  }
  if (!on(o, "show_phone", true) && label.startsWith("tel")) return false;
  if (!on(o, "show_email", true) && (label.startsWith("email") || label.startsWith("e-mail") || label.startsWith("correo"))) {
    return false;
  }
  return true;
}

function partiesBlock(block, model) {
  const o = optsOf(block);
  const showLeft = on(o, "show_company", true);
  const showRight = on(o, "show_client", true);
  const parts = [];
  if (showLeft && model.partyLeft) {
    const lines = (model.partyLeft.lines || []).filter((line) => companyLineVisible(line, o));
    parts.push(`<div class="party">
      <h3>${esc(model.partyLeft.title)}</h3>
      ${textLines(lines)}
    </div>`);
  }
  if (showRight && model.partyRight) {
    let rightLines = model.partyRight.lines || [];
    if (model.family === "statement") {
      rightLines = rightLines.filter(([label]) => {
        const l = plainText(label);
        if (!on(o, "show_client_address", true) && l.startsWith("direccion")) return false;
        if (!on(o, "show_client_phone", true) && l.startsWith("telefono")) return false;
        return true;
      });
    } else if (model.family === "report") {
      rightLines = rightLines.filter(([label]) => {
        const l = plainText(label);
        if (l.startsWith("ventas del dia")) return on(o, "show_daily_sales", true);
        if (l.startsWith("base imponible")) return on(o, "show_fiscal_base", true);
        if (l.startsWith("iva")) return on(o, "show_fiscal_iva", true);
        if (l.startsWith("igtf")) return on(o, "show_fiscal_igtf", true);
        return true;
      });
    }
    parts.push(`<div class="party">
      <h3>${esc(model.partyRight.title)}</h3>
      ${textLines(rightLines)}
    </div>`);
  }
  if (!parts.length) return "";
  return `<div class="parties" style="grid-template-columns:repeat(${parts.length},1fr)">${parts.join("")}</div>`;
}

function metaBlock(block, model) {
  const o = optsOf(block);
  if (model.family === "report") {
    const lines = (model.metaLines || []).filter((line) =>
      typeof line === "string" ? true : on(o, `show_${line.key}`, true),
    );
    if (!lines.length) return "";
    return `<div class="meta-lines">${lines
      .map((line) => `<div>${esc(typeof line === "string" ? line : line.text)}</div>`)
      .join("")}</div>`;
  }
  if (model.family === "preprint") {
    const lines = [];
    if (on(o, "show_doc_no", true)) lines.push(["Nro:", model.orderNo]);
    if (on(o, "show_date", true)) lines.push(["Fecha:", model.dateLine]);
    lines.push(["Vendedor:", model.seller]);
    return `<div class="meta-grid">${lines
      .map(
        ([label, value]) =>
          `<div class="kv-line"><span class="kv-label">${esc(label)}</span><span>${esc(value)}</span></div>`,
      )
      .join("")}</div>`;
  }
  const lines = (model.metaLines || []).filter((line) => on(o, `show_${line.key}`, true));
  if (!lines.length) return "";
  return `<div class="meta-grid">${lines
    .map(
      (line) =>
        `<div class="kv-line"><span class="kv-label">${esc(line.label)}</span><span>${esc(line.value)}</span></div>`,
    )
    .join("")}</div>`;
}

function itemsBlock(block, model) {
  const o = optsOf(block);
  const columnConfig = new Map(
    (Array.isArray(o.columns) ? o.columns : [])
      .filter((entry) => entry && typeof entry === "object" && typeof entry.key === "string")
      .map((entry) => [entry.key, entry]),
  );
  const columnOrder = new Map(
    (Array.isArray(o.columns) ? o.columns : [])
      .filter((entry) => entry && typeof entry === "object" && typeof entry.key === "string")
      .map((entry, index) => [entry.key, index]),
  );
  let columns = (model.columns || [])
    .map((col, index) => ({ ...col, __index: index }))
    .filter((col) => {
      const entry = columnConfig.get(col.key);
      if (entry && entry.visible === false) return false;
      const optionKey = COLUMN_OPTION[col.key];
      return !optionKey || on(o, optionKey, true);
    });
  if (!columns.length) return "";
  if (columnOrder.size) {
    columns.sort(
      (a, b) =>
        (columnOrder.has(a.key) ? columnOrder.get(a.key) : 10000) -
          (columnOrder.has(b.key) ? columnOrder.get(b.key) : 10000) ||
        a.__index - b.__index,
    );
  }

  let rows = model.rows || [];
  if (model.family === "preprint") {
    const limit = Number(o.rows_per_page);
    if (Number.isFinite(limit) && limit > 0 && rows.length > limit) {
      const hiddenCount = rows.length - limit;
      rows = rows.slice(0, limit);
      rows = rows.concat([{ __more: `… ${hiddenCount} fila(s) más en la siguiente página` }]);
    }
  }

  const widthMode = String(o.column_width || "auto");
  const n = columns.length;
  const baseWeights = columns.map((col, pos) => {
    if (widthMode === "equal") return 100 / Math.max(1, n);
    if (widthMode === "first_wide") return pos === 0 ? 42 : n > 1 ? 58 / (n - 1) : 100;
    return Number(col.w) || 10;
  });
  const baseSum = baseWeights.reduce((a, b) => a + b, 0) || 1;
  const weights = columns.map((col, pos) => {
    const entry = columnConfig.get(col.key);
    const custom = Number(entry?.width) || 0;
    if (custom > 0) return custom;
    return (baseWeights[pos] / baseSum) * 100;
  });
  const sum = weights.reduce((a, b) => a + b, 0) || 1;
  const widthPercents = weights.map((w) => ((w / sum) * 100).toFixed(2) + "%");

  const alignMode = String(o.align || "auto");
  const cellAlign = (col) => {
    const custom = String(columnConfig.get(col.key)?.align || "auto");
    if (custom !== "auto") return custom;
    return alignMode === "auto" ? col.align || "left" : alignMode;
  };
  const fontSize = String(o.font_size || "normal");
  const sizeChoices = ["small", "normal", "large"];
  const headerFontSize = sizeChoices.includes(String(o.header_font_size))
    ? String(o.header_font_size)
    : sizeChoices.includes(fontSize) ? fontSize : "normal";
  const bodyFontSize = sizeChoices.includes(String(o.body_font_size))
    ? String(o.body_font_size)
    : sizeChoices.includes(fontSize) ? fontSize : "normal";
  const tight = model.family === "preprint" || columns.length >= 8;
  const cls = [
    "data",
    tight ? "tight" : "",
    on(o, "striped", true) ? "" : "no-stripe",
    o.compact ? "compact" : "",
    `head-${headerFontSize}`,
    `body-${bodyFontSize}`,
  ]
    .filter(Boolean)
    .join(" ");

  const rowHeightMm = Number(o.row_height_mm) || 0;
  const headerHeightMm = Number(o.header_height_mm) || 0;
  const padVars = [];
  if (rowHeightMm > 0) padVars.push(`--row-pad-y:${Math.max(0.3, rowHeightMm / 2 - 1.4).toFixed(2)}mm`);
  if (headerHeightMm > 0) padVars.push(`--head-pad-y:${Math.max(0.3, headerHeightMm / 2 - 1.4).toFixed(2)}mm`);
  const tableStyle = padVars.length ? ` style="${padVars.join(";")}"` : "";

  const head = columns
    .map((col) => {
      const custom =
        String(columnConfig.get(col.key)?.label || "").trim() ||
        String(o[`label_${col.key}`] || "").trim();
      let label = custom || col.label;
      if (
        !custom &&
        model.family === "preprint" &&
        col.key === "total_ref" &&
        label === "TOTAL REF."
      ) {
        label = "TOTAL\nREF.";
      } else if (
        !custom &&
        model.family === "preprint" &&
        col.key === "total_bs" &&
        label === "TOTAL BS"
      ) {
        label = "TOTAL\nBS";
      }
      return `<th data-col-key="${esc(col.key)}" style="text-align:${cellAlign(col)}">${esc(label).replace(/\n/g, "<br>")}</th>`;
    })
    .join("");
  const body = rows
    .map((row) => {
      if (row.__more) {
        return `<tr class="more-row"><td colspan="${columns.length}">${esc(row.__more)}</td></tr>`;
      }
      return `<tr>${columns
        .map((col) => {
          const align = cellAlign(col);
          const numeric = align === "right" || align === "center";
          let value = row[col.key] ?? "";
          let cellHtml = esc(value);
          if (model.family === "statement") {
            if (col.key === "date" || col.key === "due_date") {
              cellHtml = esc(applyDateFormat(value, model.dateFormat));
            } else if (col.key === "days_overdue" && Number(value) > 0 && on(o, "highlight_overdue", true)) {
              cellHtml = `<span class="overdue-red">${esc(value)}</span>`;
            }
          }
          return `<td${numeric ? ' class="num"' : ""} style="text-align:${align}">${cellHtml}</td>`;
        })
        .join("")}</tr>`;
    })
    .join("");

  const extra =
    model.family === "payslip" && on(o, "show_employer_contributions", true) && model.employerLine
      ? `<div class="muted-note">${esc(model.employerLine)}</div>`
      : "";

  return `<table class="${cls}"${tableStyle}>
    <colgroup>${widthPercents.map((w) => `<col style="width:${w}">`).join("")}</colgroup>
    <thead><tr>${head}</tr></thead>
    <tbody>${body}</tbody>
  </table>${extra}`;
}

function totalsBlock(block, model) {
  const o = optsOf(block);
  const rows = model.totals || [];
  const visible = rows.filter((row) => {
    if (model.family === "statement") {
      if (row.key === "total_debt") return on(o, "show_total_debt", true);
      if (row.key === "overdue") return on(o, "show_overdue", true);
      return true;
    }
    if (model.family === "preprint") {
      if (row.key === "bcv_rate") return on(o, "show_rate", true);
      if (row.key === "total_bs") return on(o, "dual_currency", true);
      return true;
    }
    if (model.family === "report") {
      if (!row.key) return true;
      return on(o, `show_${row.key}`, true);
    }
    if (model.family === "payslip") return true;
    // pdf 家族
    if (row.key === "bcv_rate") return on(o, "show_bcv_rate", true);
    if (row.key === "discount") return on(o, "show_discount", true);
    if (row.key === "tax_iva" || row.key === "tax_igtf") return on(o, "show_tax", true);
    if (row.key === "subtotal_usd" || row.key === "subtotal_bs" || row.key === "base") {
      return on(o, "show_subtotal", true);
    }
    if (row.key === "total_bs") return on(o, "dual_currency", true);
    return true;
  });

  if (model.family === "statement") {
    if (!visible.length) return "";
    const cells = visible
      .map(
        (row) =>
          `<div class="money-cell"><b>${esc(row.label)}</b> <span class="money-red">${esc(row.value)}</span></div>`,
      )
      .join("");
    return `<div class="money-row" style="grid-template-columns:repeat(${visible.length},1fr)">${cells}</div>`;
  }

  const html = [];
  if (visible.length) {
    html.push(`<div class="totals-wrap"><div class="totals-list">${visible
      .map(
        (row) =>
          `<div class="total-row${row.strong ? " strong" : ""}">
             <span class="t-label">${esc(row.label)}</span>
             <span class="t-val">${esc(row.value)}</span>
           </div>`,
      )
      .join("")}</div></div>`);
  }
  if (model.family === "payslip") {
    const colOpts = model.payslipItemsOpts || {};
    const colEntry = (key) =>
      (Array.isArray(colOpts.columns) ? colOpts.columns : []).find(
        (entry) => entry && entry.key === key,
      );
    const colVisible = (key, legacy) => {
      const entry = colEntry(key);
      if (entry && entry.visible === false) return false;
      return on(colOpts, legacy, true);
    };
    const totalsLines = (model.totalsLines || []).filter((line) => {
      if (line.startsWith("Total asignaciones Bs")) return colVisible("asig_bs", "show_asig_bs");
      if (line.startsWith("Total deducciones Bs")) return colVisible("ded_bs", "show_ded_bs");
      if (line.startsWith("Total asignaciones USD")) return colVisible("asig_usd", "show_asig_usd");
      if (line.startsWith("Total deducciones USD")) return colVisible("ded_usd", "show_ded_usd");
      return true;
    });
    if (totalsLines.length) {
      html.unshift(
        `<div class="totals-lines">${totalsLines.map((l) => `<div>${esc(l)}</div>`).join("")}</div>`,
      );
    }
    if (model.netLabel) {
      const emphasized = on(o, "emphasize_net", true);
      html.push(
        `<div class="net-row${emphasized ? "" : " plain"}"><span>${esc(model.netLabel)}</span><span class="net-val">${esc(model.netValue)}</span></div>`,
      );
    }
    if (on(o, "show_payment_status", true) && model.statusLine) {
      html.push(`<div class="muted-note">${esc(model.statusLine)}</div>`);
    }
  }
  return html.join("");
}

function paymentsBlock(block, model) {
  const o = optsOf(block);
  const payments = model.payments;
  if (!payments) return "";
  const rows = (payments.rows || []).filter((row) => {
    if (row.key === "reference") return on(o, "show_reference", true);
    if (row.key === "change") return on(o, "show_change", true);
    return true;
  });
  return `<div class="block-title">${esc(payments.title || "PAGOS")}</div>${
    rows.length
      ? `<table class="data mini"><tbody>${rows
          .map(
            (row) =>
              `<tr><td>${esc(row.label)}</td><td class="right">${esc(row.value)}</td></tr>`,
          )
          .join("")}</tbody></table>`
      : `<p class="placeholder">Sin pagos registrados</p>`
  }`;
}

function notesBlock(block, model) {
  const o = optsOf(block);
  let lines = [...(model.notesLines || [])];
  if (model.hideEmptyBlocks) {
    lines = lines.filter((line) => !/^sin observaciones\.?$/i.test(String(line).trim()));
  }
  const extra = String(o.text || "").trim();
  if (extra) lines.push(extra);
  if (!lines.length && model.hideEmptyBlocks) return "";
  return `<div class="block-title">OBSERVACIONES</div>${
    lines.length
      ? `<div class="notes">${lines.map((line) => `<div>${esc(line)}</div>`).join("")}</div>`
      : `<p class="placeholder">Sin observaciones</p>`
  }`;
}

function signaturesBlock(block, model) {
  const o = optsOf(block);
  const base = model.signatures || [];
  let labels = base.slice();
  if (model.family === "payslip") {
    labels = [0, 1].map((i) => {
      const key = i === 0 ? "left_label" : "right_label";
      return String(o[key] || "").trim() || base[i] || "";
    });
  } else if (model.family === "report") {
    labels = base.map((label, i) => {
      const key = ["first_label", "second_label", "third_label"][i];
      return key ? String(o[key] || "").trim() || label : label;
    });
  } else {
    labels = base.map((label, i) => {
      const key = ["first_label", "second_label"][i];
      return key ? String(o[key] || "").trim() || label : label;
    });
  }
  if (!labels.length) return "";
  return `<div class="sigs" style="grid-template-columns:repeat(${labels.length},1fr)">${labels
    .map(
      (label) =>
        `<div class="sig"><div class="sig-space"></div><div class="sig-label">${esc(label)}</div></div>`,
    )
    .join("")}</div>`;
}

function footerBlock(block, model) {
  const o = optsOf(block);
  const custom = String(o.text || "").trim();
  const note = custom || model.footerNote || "";
  const meta = model.family === "payslip" && !custom ? model.footerMeta || "" : "";
  const showPages = on(o, "show_page_numbers", Boolean(model.defaultPageNumbers));
  if (!note && !meta && !showPages) return "";
  return `<div class="doc-footer">
    <span>${esc(note)}${meta ? `<span class="footer-sep">·</span>${esc(meta)}` : ""}</span>
    ${showPages ? `<span>Página 1 de 1</span>` : ""}
  </div>`;
}

function prefaceHeaderForPayroll(block, model) {
  const o = optsOf(block);
  const color = safeColor(o.title_color, model.defaultTitleColor);
  const title = String(o.title_text || "").trim() || model.title;
  const metaParts = [];
  if (model.company) {
    metaParts.push(`<span>RIF: ${esc(model.company.rif)}</span>`);
    if (on(o, "show_address", true)) metaParts.push(`<span>${esc(model.company.address)}</span>`);
    if (on(o, "show_phone", true)) metaParts.push(`<span>Tel: ${esc(model.company.phone)}</span>`);
  }
  const company =
    on(o, "show_company", true) && model.company
      ? `<div class="company">
           <div class="company-name">${esc(model.company.name)}</div>
           <div class="company-meta">${metaParts.join("")}</div>
         </div>`
      : "";
  const docNo = on(o, "show_doc_no", true) && model.docNo ? `<div class="doc-line">${esc(model.docNo)}</div>` : "";
  const worker = model.workerLines?.length
    ? `<div class="worker-grid">${model.workerLines
        .map(
          ([label, value]) =>
            `<div class="kv-line"><span class="kv-label">${esc(label)}</span><span>${esc(value)}</span></div>`,
        )
        .join("")}</div>`
    : "";
  return `<div class="doc-head">
      ${company}
      <div class="doc-head-right">
        <div class="doc-title" style="color:${color}">${esc(title)}</div>
        ${docNo}
        <div class="doc-line muted">${esc(model.copyLabel || "")}</div>
      </div>
    </div>
    <div class="head-rule" style="background:${color}"></div>
    ${worker}`;
}

function prefaceHeaderForControlInterno(block, model) {
  const o = optsOf(block);
  const showCompany = on(o, "show_company", true);
  const company = showCompany
    ? `<div class="company">
         <div class="company-name">${esc(COMPANY.name)}</div>
         <div class="company-meta"><span>RIF: ${esc(COMPANY.rif)}</span><span>${esc(COMPANY.address)}</span></div>
       </div>`
    : "";
  return `<div class="doc-head">
      ${company}
      <div class="doc-head-right">
        <div class="doc-title" style="color:${model.defaultTitleColor}">${esc(model.title)}</div>
      </div>
    </div>
    <div class="head-rule" style="background:${model.defaultTitleColor}"></div>`;
}

function controlInternoClientBlock(block, model) {
  const o = optsOf(block);
  const lines = (model.clientLines || []).filter((line) => {
    if (line.key === "client") return on(o, "show_client", true);
    if (line.key === "client_rif") return on(o, "show_client_rif", true);
    if (line.key === "client_phone") return on(o, "show_client_phone", true);
    if (line.key === "client_address") return on(o, "show_client_address", true);
    return true;
  });
  if (!lines.length) return "";
  return `<div class="party party-inline">
    ${lines
      .map(
        (line) =>
          `<div class="kv-line"><span class="kv-label">${esc(line.label)}</span><span>${esc(line.value)}</span></div>`,
      )
      .join("")}
  </div>`;
}

function controlInternoSignatureBlock(block, model) {
  return `<div class="sigs" style="grid-template-columns:1fr 1fr">
    <div class="sig"><div class="sig-space"></div><div class="sig-label">${esc(model.signatureLabel)}</div></div>
    <div></div>
  </div>`;
}

/* ------------------------------------------------------------------ */
/* 区块分发                                                             */
/* ------------------------------------------------------------------ */

function renderBlock(block, model) {
  const type = block.type;
  if (model.family === "payslip") {
    if (type === "header") return prefaceHeaderForPayroll(block, model);
    if (type === "items") return itemsBlock(block, model);
    if (type === "totals") return totalsBlock(block, model);
    if (type === "signatures") return signaturesBlock(block, model);
    if (type === "footer") return footerBlock(block, model);
    return "";
  }
  if (model.family === "preprint") {
    if (type === "header") return prefaceHeaderForControlInterno(block, model);
    if (type === "client_block") return controlInternoClientBlock(block, model);
    if (type === "meta") return metaBlock(block, model);
    if (type === "items") return itemsBlock(block, model);
    if (type === "totals") return totalsBlock(block, model);
    if (type === "notes") return notesBlock(block, model);
    if (type === "signature") return controlInternoSignatureBlock(block, model);
    return "";
  }
  switch (type) {
    case "header":
      return headerBlock(block, model);
    case "parties":
      return partiesBlock(block, model);
    case "meta":
      return metaBlock(block, model);
    case "items":
      return itemsBlock(block, model);
    case "totals":
      return totalsBlock(block, model);
    case "payments":
      return paymentsBlock(block, model);
    case "notes":
      return notesBlock(block, model);
    case "signatures":
      return signaturesBlock(block, model);
    case "footer":
      return footerBlock(block, model);
    default:
      return "";
  }
}

function buildCss(paper, pxWidth, pageMarginMm = 0, logicalPaper = false) {
  const mm = PAPER_MM[paper] || PAPER_MM.a4;
  const scale = pxWidth / 794;
  const pxHeight = Math.round((pxWidth * mm.h) / mm.w);
  const padX = pageMarginMm > 0 ? `${pageMarginMm}mm` : `${Math.round(52 * scale)}px`;
  const padY = pageMarginMm > 0 ? `${pageMarginMm}mm` : `${Math.round(44 * scale)}px`;
  const padBottom = pageMarginMm > 0 ? `${pageMarginMm}mm` : `${Math.round(44 * scale * 0.85)}px`;
  const baseFont = logicalPaper ? "11.5" : Math.max(8.5, 11.5 * scale).toFixed(1);
  const logicalW = 794;
  const logicalH = Math.round((logicalW * 297) / 210);
  const fitScale = Math.min(pxWidth / logicalW, pxHeight / logicalH);
  const sheetCss = logicalPaper
    ? `
    .sheet {
      position: relative;
      width: ${pxWidth}px;
      min-height: ${pxHeight}px;
      background: #fff;
      box-shadow: 0 6px 24px rgba(15,23,42,.16);
      display: flex;
      justify-content: center;
      align-items: flex-start;
      overflow: hidden;
    }
    .paper-stage {
      position: relative;
      width: ${Math.round(logicalW * fitScale)}px;
      height: ${Math.round(logicalH * fitScale)}px;
      flex: 0 0 auto;
      overflow: hidden;
    }
    .paper-page {
      position: absolute;
      top: 0;
      left: 0;
      width: ${logicalW}px;
      min-height: ${logicalH}px;
      background: #fff;
      padding: ${padY} ${padX} ${padBottom};
      font-size: ${baseFont}px;
      line-height: 1.42;
      display: flex;
      flex-direction: column;
      gap: 1.05em;
      transform: scale(${fitScale.toFixed(6)});
      transform-origin: top left;
    }`
    : `
    .sheet {
      width: ${pxWidth}px;
      min-height: ${pxHeight}px;
      background: #fff;
      padding: ${padY} ${padX} ${padBottom};
      box-shadow: 0 6px 24px rgba(15,23,42,.16);
      font-size: ${baseFont}px;
      line-height: 1.42;
      display: flex;
      flex-direction: column;
      gap: 1.05em;
    }
    .sheet { position: relative; overflow: hidden; }`;
  return `
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; background: #e8ecf2; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      color: #111827;
      -webkit-font-smoothing: antialiased;
    }
    .viewport { padding: 18px; display: flex; flex-direction: column; justify-content: flex-start; align-items: center; gap: 16px; min-height: 100vh; }
    .page-wrap { display: flex; flex-direction: column; align-items: center; gap: 6px; }
    .page-label { font-size: 11px; font-weight: 700; color: #64748b; letter-spacing: .02em; }
${sheetCss}
    .watermark {
      position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
      transform: rotate(-32deg); font-weight: 800; font-size: 58px; letter-spacing: .06em;
      color: #cbd5e1; opacity: .85; pointer-events: none; user-select: none; z-index: 0;
      white-space: nowrap; overflow: hidden;
    }
    .pdf-canvas { position: relative; z-index: 1; width: 100%; display: flex; flex-direction: column; gap: 1.05em; }
    .pdf-canvas.positioned { display: block; }
    .pdf-canvas.positioned .pdf-block { position: absolute; overflow: hidden; }
    .pdf-canvas.positioned .pdf-block.is-overflowing { outline: 2px solid #f59e0b; outline-offset: -2px; }
    .block-warning {
      position: absolute; top: 2px; right: 2px; z-index: 9; pointer-events: none;
      background: #b45309; color: #fff; font-size: 9px; font-weight: 700; line-height: 1.2;
      padding: 2px 5px; border-radius: 3px; white-space: nowrap; box-shadow: 0 1px 3px rgba(15,23,42,.2);
    }
    .pdf-block { min-width: 0; border-radius: 2px; position: relative; z-index: 1; box-sizing: border-box; }
    .pdf-block[data-block-align="left"], .pdf-block[data-block-align="left"] * { text-align: left !important; }
    .pdf-block[data-block-align="center"], .pdf-block[data-block-align="center"] * { text-align: center !important; }
    .pdf-block[data-block-align="right"], .pdf-block[data-block-align="right"] * { text-align: right !important; }
    .doc-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1.4em; }
    .company-brand { display: flex; align-items: center; gap: .8em; }
    .company-name { font-size: 1.65em; font-weight: 800; letter-spacing: -0.01em; line-height: 1.15; white-space: nowrap; }
    .logo-box {
      display: inline-flex; align-items: center; justify-content: center;
      border: 1.5px dashed #94a3b8; border-radius: 6px;
      padding: .4em .7em; font-size: .78em; font-weight: 800; color: #64748b;
      letter-spacing: .08em; background: #f8fafc; line-height: 1;
    }
    .company-meta { margin-top: .28em; color: #6b7280; font-size: .86em; display: flex; flex-direction: column; gap: .1em; }
    .doc-head-right { text-align: right; flex-shrink: 0; }
    .doc-title { font-size: 1.42em; font-weight: 800; letter-spacing: .02em; line-height: 1.2; }
    .doc-line { font-size: .95em; margin-top: .22em; }
    .doc-line.muted { color: #6b7280; font-size: .88em; }
    .head-rule { height: 2px; width: 100%; border-radius: 1px; margin-top: .35em; opacity: .9; }
    .parties { display: grid; gap: 1em; }
    .party {
      border: 1px solid #e5e7eb;
      border-radius: 6px;
      padding: .65em .8em;
      background: #fbfcfd;
      min-width: 0;
    }
    .party h3 {
      margin: 0 0 .35em;
      font-size: .82em;
      letter-spacing: .07em;
      color: #b91c1c;
      text-transform: uppercase;
    }
    .party-inline { display: flex; flex-direction: column; gap: .25em; }
    .kv-line { display: flex; flex-wrap: wrap; gap: .25em; font-size: .94em; padding: .06em 0; }
    .kv-label { font-weight: 700; color: #111827; }
    .meta-grid { display: grid; grid-template-columns: 1fr 1fr; gap: .2em 1.8em; }
    .meta-lines { display: flex; flex-direction: column; gap: .18em; font-size: .94em; }
    .meta-lines > div:last-child { color: #6b7280; font-size: .9em; }
    .block-title {
      font-size: .88em;
      font-weight: 800;
      letter-spacing: .08em;
      border-bottom: 1.5px solid #111827;
      padding-bottom: .22em;
      margin-bottom: .5em;
    }
    table.data { width: 100%; border-collapse: collapse; table-layout: fixed; }
    table.data th {
      background: #eef2f7;
      font-size: .88em;
      font-weight: 700;
      padding: var(--head-pad-y, .45em) .45em;
      border: 1px solid #d1d5db;
      line-height: 1.25;
    }
    table.data td {
      padding: var(--row-pad-y, .42em) .45em;
      border: 1px solid #e5e7eb;
      font-size: .94em;
      overflow-wrap: anywhere;
    }
    table.data.compact th { padding: var(--head-pad-y, .25em) .4em; }
    table.data.compact td { padding: var(--row-pad-y, .25em) .4em; }
    table.data.tight { font-size: .8em; }
    table.data.tight th { padding: var(--head-pad-y, .3em) .25em; overflow-wrap: normal; }
    table.data.tight td { padding: var(--row-pad-y, .3em) .25em; overflow-wrap: normal; }
    table.data td.num { white-space: nowrap; }
    table.data:not(.no-stripe) tbody tr:nth-child(even) td { background: #f8fafc; }
    table.data.head-small th { font-size: .77em; }
    table.data.head-normal th { font-size: .88em; }
    table.data.head-large th { font-size: 1.02em; }
    table.data.body-small td { font-size: .83em; }
    table.data.body-normal td { font-size: .94em; }
    table.data.body-large td { font-size: 1.09em; }
    table.data.mini td { border: 1px solid #e5e7eb; }
    table.data td.right, table.data th.right { text-align: right; }
    table.data .more-row td { text-align: center; color: #6b7280; font-style: italic; }
    .totals-wrap { display: flex; justify-content: flex-end; }
    .totals-list {
      min-width: 17em;
      border: 1px solid #e5e7eb;
      border-radius: 6px;
      padding: .5em .75em;
      display: flex;
      flex-direction: column;
      gap: .22em;
      background: #fcfcfd;
    }
    .total-row { display: flex; justify-content: space-between; gap: 1.2em; font-size: .94em; }
    .total-row .t-val { font-variant-numeric: tabular-nums; }
    .total-row.strong {
      border-top: 1.5px solid #111827;
      margin-top: .15em;
      padding-top: .3em;
      font-weight: 800;
    }
    .money-row { display: grid; gap: .8em; }
    .money-cell {
      border: 1px solid #e5e7eb;
      border-radius: 6px;
      padding: .55em .7em;
      text-align: center;
      font-size: 1.02em;
      background: #fcfcfd;
    }
    .money-red { color: #dc2626; font-weight: 800; }
    .overdue-red { color: #dc2626; font-weight: 800; }
    .totals-lines { display: flex; flex-direction: column; gap: .15em; font-size: .94em; margin-bottom: .5em; }
    .net-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-top: 2px solid #111827;
      border-bottom: 2px solid #111827;
      padding: .4em .2em;
      margin-top: .6em;
      font-weight: 800;
      letter-spacing: .03em;
    }
    .net-val { font-size: 1.35em; }
    .net-row.plain { border-top: 1px solid #d1d5db; border-bottom: 0; font-weight: 700; padding: .35em .2em; }
    .net-row.plain .net-val { font-size: 1.05em; font-weight: 700; }
    .muted-note { color: #6b7280; font-size: .88em; margin-top: .55em; }
    .notes { display: flex; flex-direction: column; gap: .18em; font-size: .93em; }
    .placeholder { margin: 0; color: #9ca3af; font-style: italic; font-size: .93em; }
    .sigs { display: grid; gap: 1.4em; margin-top: .4em; }
    .sig { text-align: center; font-size: .92em; }
    .sig-space { height: 2.6em; border-bottom: 1px solid #111827; margin-bottom: .3em; }
    .sig-label { color: #374151; }
    .doc-footer {
      margin-top: auto;
      padding-top: .55em;
      border-top: 1px solid #d1d5db;
      display: flex;
      justify-content: space-between;
      gap: 1em;
      color: #6b7280;
      font-size: .86em;
    }
    .footer-sep { margin: 0 .4em; }
    .worker-grid { display: grid; grid-template-columns: 1fr 1fr; gap: .2em 1.8em; margin-top: .7em; }
    .print-layer { position: relative; z-index: 1; }
  `;
}

/**
 * 把明细行按页面可容纳高度分页：第一页使用明细区块框高，后续页使用整页内容区高度。
 * rowHeights 与 headerHeight/容量均使用同一像素单位，容差 0.5px。
 */
export function paginateItemRows(rowHeights, headerHeight, firstCapacity, laterCapacity, rowsPerPage = 0) {
  const heights = (Array.isArray(rowHeights) ? rowHeights : []).map((v) => Math.max(0, Number(v) || 0));
  const header = Math.max(0, Number(headerHeight) || 0);
  const firstCap = Math.max(0, Number(firstCapacity) || 0);
  const laterCap = Math.max(0, Number(laterCapacity) || 0);
  const maxRows = Math.max(0, Math.floor(Number(rowsPerPage) || 0));
  if (!heights.length) return { firstCount: 0, laterCounts: [] };
  const fit = (start, capacity) => {
    let used = header;
    let count = 0;
    while (start + count < heights.length) {
      if (maxRows > 0 && count >= maxRows) break;
      const h = heights[start + count];
      if (count > 0 && used + h > capacity + 0.5) break;
      used += h;
      count += 1;
      if (used > capacity + 0.5) break;
    }
    return count;
  };
  const firstCount = fit(0, firstCap);
  if (firstCount >= heights.length) return { firstCount: heights.length, laterCounts: [] };
  const laterCounts = [];
  let cursor = firstCount;
  while (cursor < heights.length) {
    const count = Math.max(1, fit(cursor, laterCap));
    laterCounts.push(count);
    cursor += count;
  }
  return { firstCount, laterCounts };
}

/**
 * 生成 A4/A5/Carta/Control Interno 预览 HTML。
 * 模板未启用/无法识别的区块跳过；每个可见区块带 data-block-type 供纸面拖拽。
 */
export function renderPdfPreviewHtml(docType, paper, template) {
  const model = buildModel(docType);
  if (!model) return "";
  const blocks = Array.isArray(template?.blocks) ? template.blocks : [];
  if (template?.settings?.hide_empty_blocks) model.hideEmptyBlocks = true;
  const headerEnabled = blocks.find((b) => b && b.type === "header" && b.enabled !== false);
  const headerOpts = headerEnabled?.options || {};
  if (model.family === "statement") {
    const fmt = String(headerOpts.date_format || "YYYY-MM-DD");
    model.dateFormat = fmt === "DD/MM/YYYY" || fmt === "DD-MM-YYYY" ? fmt : "YYYY-MM-DD";
  }
  if (model.family === "payslip") {
    const itemsBlock = blocks.find((b) => b && b.type === "items" && b.enabled !== false);
    model.payslipItemsOpts = itemsBlock?.options || {};
  }
  const positions = template && template.positions && typeof template.positions === "object" ? template.positions : null;
  const supportsPositions = ["sales_order", "quotation", "purchase_order"].includes(model.family);
  const mm = PAPER_MM[paper] || PAPER_MM.a4;
  const pxWidth = Math.round((mm.w / 210) * 794);
  const marginRaw = Number(headerOpts.page_margin_mm) || 0;
  const hasCustomMargin = marginRaw >= 5 && marginRaw <= 20;
  const layoutMarginMm = hasCustomMargin ? marginRaw : 16;
  const cssMarginMm = supportsPositions ? layoutMarginMm : hasCustomMargin ? marginRaw : 0;
  // 订单/报价单/采购单的 A5/Letter 输出由 A4 排版等比缩放居中（_fit_pdf_to_paper），
  // 因此自由排版坐标始终使用 A4 逻辑内容区 178×247mm，预览用 .paper-stage 等比缩放展示。
  const contentWmm = supportsPositions
    ? Math.max(20, 210 - 2 * layoutMarginMm)
    : Math.max(20, mm.w - 2 * layoutMarginMm);
  const contentHmm = supportsPositions
    ? Math.max(20, 297 - layoutMarginMm - 34)
    : Math.max(20, mm.h - layoutMarginMm - 34);
  const A4_POSITION_TYPES = ["header", "parties", "items", "totals", "payments", "notes", "signatures"];
  const hasAbsolute =
    Boolean(positions) &&
    supportsPositions &&
    Object.values(positions).some(
      (box) => box && typeof box === "object" && ("y_mm" in box || "h_mm" in box),
    );
  const fmtMm = (value) => String(Math.round(Number(value) * 100) / 100);
  const sections = [];
  let cursorYmm = 0;
  for (const block of blocks) {
    if (!block || block.enabled === false) continue;
    if (hasAbsolute && (block.type === "meta" || block.type === "footer")) continue;
    const inner = renderBlock(block, model);
    if (!inner) continue;
    let boxStyle = "";
    let blockAlignAttr = "";
    if (hasAbsolute) {
      if (A4_POSITION_TYPES.includes(block.type)) {
        const raw = positions[block.type];
        let x = 0;
        let y = 0;
        let w = contentWmm;
        let h = 0;
        if (raw && typeof raw === "object" && "y_mm" in raw) {
          x = Number(raw.x_mm) || 0;
          y = Number(raw.y_mm) || 0;
          w = Number(raw.w_mm) || 0;
          h = Number(raw.h_mm) || 0;
        } else {
          // 与后端一致：未提供二维坐标的区块按顺序向下占位。
          x = 0;
          y = cursorYmm;
          w = contentWmm;
          h = Math.min(30, Math.max(6, contentHmm - cursorYmm));
          cursorYmm = Math.min(contentHmm, y + h + 5);
        }
        x = Math.max(0, Math.min(x, Math.max(0, contentWmm - 5)));
        y = Math.max(0, Math.min(y, Math.max(0, contentHmm - 3)));
        w = Math.max(5, Math.min(w || contentWmm, contentWmm - x));
        h = Math.max(3, Math.min(h || contentHmm - y, contentHmm - y));
        const extra = [];
        const styleBox = raw && typeof raw === "object" ? raw : {};
        const fontScale = Math.max(70, Math.min(150, Math.round(Number(styleBox.font_scale) || 100)));
        if (fontScale !== 100) extra.push(`font-size:${fontScale}%`);
        const align = ["left", "center", "right"].includes(styleBox.align) ? styleBox.align : "auto";
        if (align !== "auto") {
          blockAlignAttr = ` data-block-align="${esc(align)}"`;
          extra.push(`text-align:${align}`);
        }
        const paddingMm = Math.max(0, Math.min(10, Number(styleBox.padding_mm) || 0));
        if (paddingMm > 0) extra.push(`padding:${fmtMm(paddingMm)}mm`);
        const borderWidth = Math.max(0.1, Math.min(2, Number(styleBox.border_width_mm) || 0.3));
        if (styleBox.border === true) {
          const borderColor = safeColor(styleBox.border_color, "#94a3b8");
          extra.push(`border:${fmtMm(borderWidth)}mm solid ${borderColor}`);
        }
        const bg = safeColor(styleBox.background_color, "");
        if (bg) extra.push(`background:${bg}`);
        boxStyle = ` style="left:${fmtMm(x)}mm;top:${fmtMm(y)}mm;width:${fmtMm(w)}mm;height:${fmtMm(h)}mm${extra.length ? `;${extra.join(";")}` : ""}"`;
      }
    } else if (positions && supportsPositions) {
      const box = positions[block.type];
      if (box && typeof box === "object") {
        const x = Math.max(0, Math.min(150, Number(box.x_mm) || 0));
        const w = Math.max(0, Math.min(210, Number(box.w_mm) || 0));
        const parts = [];
        if (x > 0) parts.push(`margin-left:${x}mm`);
        if (w > 0) parts.push(`width:${w}mm`);
        if (parts.length) boxStyle = ` style="${parts.join(";")}"`;
      }
    }
    let rowsPerPageAttr = "";
    if (block.type === "items") {
      const rppRaw = hasAbsolute ? block.options?.rows_per_page : 0;
      const rpp = Math.max(0, Math.floor(Number(rppRaw) || 0));
      if (rpp > 0) rowsPerPageAttr = ` data-rows-per-page="${rpp}"`;
    }
    sections.push(`<section class="pdf-block" data-block-type="${esc(block.type)}"${blockAlignAttr}${rowsPerPageAttr}${boxStyle}>${inner}</section>`);
  }
  let printLayerStyle = "";
  if (model.family === "preprint") {
    const metaBlock = blocks.find((b) => b && b.type === "meta");
    const mo = metaBlock?.options || {};
    const clampMm = (value) => Math.max(-10, Math.min(10, Number(value) || 0));
    const dx = clampMm(mo.offset_x_mm);
    const dy = clampMm(mo.offset_y_mm);
    if (dx || dy) {
      const scale = pxWidth / 210;
      printLayerStyle = ` style="transform:translate(${(dx * scale).toFixed(2)}px, ${(dy * scale).toFixed(2)}px)"`;
    }
  }
  const layerHtml =
    model.family === "preprint"
      ? `<div class="print-layer"${printLayerStyle}>${sections.join("\n    ")}</div>`
      : sections.join("\n    ");
  const canvasStyle = hasAbsolute
    ? ` data-content-w-mm="${fmtMm(contentWmm)}" data-content-h-mm="${fmtMm(contentHmm)}" style="width:${fmtMm(contentWmm)}mm;height:${fmtMm(contentHmm)}mm"`
    : "";
  const canvasHtml = `<div class="pdf-canvas${hasAbsolute ? " positioned" : ""}"${canvasStyle}>
    ${layerHtml}
  </div>`;
  const watermarkText = String(headerOpts.watermark_text || "").trim();
  const watermarkColor = safeColor(headerOpts.watermark_color, "#cbd5e1");
  const watermarkHtml = watermarkText
    ? `<div class="watermark" style="color:${watermarkColor}">${esc(watermarkText)}</div>`
    : "";
  return `<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vista previa</title>
<style>${buildCss(paper, pxWidth, cssMarginMm, supportsPositions)}</style>
</head>
<body>
<div class="viewport">
  <div class="page-wrap" data-page-wrap="1">
    <div class="page-label" data-page-label>Página 1</div>
    <main class="sheet">
      ${
        supportsPositions
          ? `<div class="paper-stage">
        <div class="paper-page">
          ${watermarkHtml}
          ${canvasHtml}
        </div>
      </div>`
          : `${watermarkHtml}
      ${canvasHtml}`
      }
    </main>
  </div>
</div>
</body>
</html>`;
}

export const PDF_PREVIEW_DOC_TYPES = [
  "sales_order",
  "quotation",
  "purchase_order",
  "client_statement",
  "shift_close",
  "daily_close",
  "payroll_slip",
  "control_interno",
];