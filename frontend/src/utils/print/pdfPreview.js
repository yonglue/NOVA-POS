// @ts-check
/**
 * A4/A5/Carta 及 Control Interno 预印单的「可视化预览」HTML。
 *
 * 只用于打印格式弹窗内预览与拖拽排序：用固定样例数据还原各类单据的大致版面，
 * 按模板 blocks 顺序/开关/选项实时渲染，并在每个区块上标 data-block-type，
 * 让 PrintTemplatesPanel 现有的纸面拖拽逻辑可以直接复用。
 *
 * 真实打印仍以 PDF 渲染器为准；这里不落账、不请求后端。
 */


import { qrSvg } from "./qr";
import { COMPANY, PAPER_MM, buildModel } from "./pdfPreviewModels";
import { buildCss } from "./pdfPreviewCss";

const esc = (value) =>
  String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

const safeColor = (value, fallback) => {
  const raw = String(value || "").trim();
  if (/^#[0-9a-fA-F]{3,8}$/.test(raw)) return raw;
  if (/^rgba?\(\s*[\d.\s,%]+\)$/.test(raw)) return raw;
  return fallback;
};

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
    left = `<div class="company"><div class="company-brand">${brand.replace(
      'class="company-name"',
      'class="company-name" style="font-size:28px;line-height:33.33px;letter-spacing:0"',
    )}</div></div>`;
  }
  const rightParts = [];
  let title = model.title || "";
  let dateLine = model.dateLine || "";
  const customTitle = String(o.title_text || "").trim();
  if (customTitle) title = customTitle;
  if (model.family === "statement") {
    dateLine = applyDateFormat(dateLine, model.dateFormat);
  }
  if (showTitle) {
    rightParts.push(`<div class="doc-title" style="color:${color};font-size:17.33px;line-height:22.67px">${esc(title)}</div>`);
  }
  if (showDocNo && model.docNo) rightParts.push(`<div class="doc-line">${esc(model.docNo)}</div>`);
  const showDate = on(o, model.dateOption || "show_doc_no", true);
  // 报价单/销售单/采购单的页头日期在真实 PDF 中属于 meta 区块；meta 被禁用时页头不再显示日期。
  const metaControlledDate = ["quotation", "sales_order", "purchase_order"].includes(model.family);
  const dateAllowed = !metaControlledDate || model.metaBlockEnabled !== false;
  if (showDate && dateAllowed && dateLine) rightParts.push(`<div class="doc-line muted">${esc(dateLine)}</div>`);
  // 真实 PDF 的 meta 行（采购单状态/预计交货、报表元信息等）都排在页头右侧，不单独占正文区块。
  const metaOpts = model.metaOptions || {};
  const extraMetaLines = [];
  if (model.family === "report") {
    for (const line of model.metaLines || []) {
      if (typeof line === "string") extraMetaLines.push(line);
      else if (on(metaOpts, `show_${line.key}`, true)) extraMetaLines.push(line.text);
    }
  } else if (metaControlledDate && model.metaBlockEnabled !== false) {
    for (const line of model.metaLines || []) {
      if (typeof line === "string") extraMetaLines.push(line);
      else if (on(metaOpts, `show_${line.key}`, true)) extraMetaLines.push(`${line.label}: ${line.value}`);
    }
  }
  for (const line of extraMetaLines) {
    rightParts.push(`<div class="doc-line muted">${esc(line)}</div>`);
  }
  const right = rightParts.length ? `<div class="doc-head-right">${rightParts.join("")}</div>` : "";
  if (!left && !right) return "";
  return `<div class="doc-head">${left}${right}</div>`;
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

function statementHeaderBlock(block, model) {
  const o = optsOf(block);
  const customTitle = String(o.title_text || "").trim();
  const title = customTitle || model.title || "Estado de Cuenta de Cobro";
  const showTitle = on(o, "show_title", true);
  const showDate = on(o, "show_date", true);
  const dateLine = applyDateFormat(model.dateLine || "", model.dateFormat);
  if (!showTitle && !showDate) return "";
  return `<div class="statement-head">
    ${showTitle ? `<div class="statement-title">${esc(title)}</div>` : ""}
    ${showDate && dateLine ? `<div class="statement-date">${esc(dateLine)}</div>` : ""}
  </div>`;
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
  // 后端 build_order_pdf / build_quotation_pdf 默认 compact_rows=True，模板未显式关闭时保持紧凑行高。
  const compactDefault = ["quotation", "sales_order"].includes(model.family);
  const compact = o.compact === undefined || o.compact === null ? compactDefault : Boolean(o.compact);
  const cls = [
    "data",
    tight ? "tight" : "",
    on(o, "striped", true) ? "" : "no-stripe",
    compact ? "compact" : "",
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
    if (row.key === "tax_iva" || row.key === "tax_iva_bs" || row.key === "tax_igtf") {
      return on(o, "show_tax", true);
    }
    if (row.key === "subtotal_usd" || row.key === "subtotal_bs" || row.key === "base") {
      return on(o, "show_subtotal", true);
    }
    if (row.key === "total_bs") return on(o, "dual_currency", true);
    // 采购单的「Condición」行由后端 bopt("meta", "show_terms") 控制，不存在于 totals 选项里。
    if (row.key === "terms") return on(model.metaOptions || {}, "show_terms", true);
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

  // 订单/报价/采购/班次报表的合计区：与后端 _totals_table + _dual_currency_totals 对齐。
  if (["sales_order", "quotation", "purchase_order", "report"].includes(model.family)) {
    const firstStrong = visible.findIndex((row) => row.strong);
    const firstEmph = firstStrong >= 0 ? firstStrong : 0;
    const rowsHtml = visible
      .map((row, index) => {
        const cls = [
          "total-row",
          row.strong ? "strong" : "",
          index === firstEmph ? "top-rule" : "",
          index === visible.length - 1 ? "bottom-rule" : "",
        ]
          .filter(Boolean)
          .join(" ");
        return `<div class="${cls}"><span class="t-label">${esc(row.label)}</span><span class="t-val">${esc(row.value)}</span></div>`;
      })
      .join("");
    const tableHtml = rowsHtml ? `<div class="totals-wrap"><div class="totals-table">${rowsHtml}</div></div>` : "";
    const currencyRows = on(o, "dual_currency", true) ? model.currencyTotals || [] : [];
    const currencyHtml = currencyRows.length
      ? `<div class="currency-totals">${currencyRows
          .map(
            (row, index) =>
              `<div class="ct-cell${index === 0 ? "" : " right"}"><div class="ct-label">${esc(row.label)}</div><div class="ct-val">${esc(row.value)}</div></div>`,
          )
          .join("")}</div>`
      : "";
    return tableHtml + currencyHtml;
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
  return `<div class="payments-block"><div class="block-title plain">${esc(payments.title || "PAGOS")}</div>${
    rows.length
      ? `<div class="payments-table">${rows
          .map(
            (row) =>
              `<div class="pay-row"><span>${esc(row.label)}</span><span class="right">${esc(row.value)}</span></div>`,
          )
          .join("")}</div>`
      : ""
  }</div>`;
}

function notesBlock(block, model) {
  const o = optsOf(block);
  const extra = String(o.text || "").trim();
  // 控制内部单（预印纸套打）固定印「OBSERVACIONES:」+ 两条手写横线，不输出任何占位文案。
  if (model.family === "preprint") {
    return `<div class="block-title">OBSERVACIONES:</div>${
      extra
        ? `<div class="notes">${esc(extra)}</div>`
        : `<div class="notes preprint-notes-space" aria-hidden="true"></div>`
    }`;
  }
  let lines = [...(model.notesLines || [])];
  if (model.hideEmptyBlocks) {
    lines = lines.filter((line) => !/^sin observaciones\.?$/i.test(String(line).trim()));
  }
  if (extra) lines.push(extra);
  // 报价单/销售单/采购单真实 PDF 在无备注时不绘制 OBSERVACIONES 空占位。
  if (["quotation", "sales_order", "purchase_order"].includes(model.family) && !lines.length) return "";
  if (!lines.length && model.hideEmptyBlocks) return "";
  return `<div class="notes-box"><div class="block-title plain">OBSERVACIONES</div>${
    lines.length
      ? `<div class="notes">${lines.map((line) => `<div>${esc(line)}</div>`).join("")}</div>`
      : `<p class="placeholder">Sin observaciones</p>`
  }</div>`;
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
  if (model.family === "payslip") {
    return `<div class="sigs" style="grid-template-columns:repeat(${labels.length},1fr)">${labels
      .map(
        (label) =>
          `<div class="sig"><div class="sig-space"></div><div class="sig-label">${esc(label)}</div></div>`,
      )
      .join("")}</div>`;
  }
  return `<div class="sigs" style="grid-template-columns:repeat(${labels.length},1fr)">${labels
    .map(
      (label) =>
        `<div class="sig"><div class="sig-label">${esc(label)}</div><div class="sig-space"></div><div class="sig-line">__________________________</div><div class="sig-date">Fecha: ____ / ____ / ______</div></div>`,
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
/* A4 原子元素层（template.elements）                                  */
/* ------------------------------------------------------------------ */

const elementKey = (value) =>
  String(value ?? "")
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");

function elementLineValue(lines, prefixes) {
  const wanted = new Set((prefixes || []).map(elementKey));
  for (const entry of lines || []) {
    const label = Array.isArray(entry) ? entry[0] : "";
    const value = Array.isArray(entry) ? entry[1] : entry;
    if (label && wanted.has(elementKey(label))) return String(value ?? "").trim();
    const text = Array.isArray(entry) ? "" : String(entry ?? "").trim();
    if (!text) continue;
    const colon = text.search(/[:：]/);
    if (colon > 0 && wanted.has(elementKey(text.slice(0, colon)))) {
      return text.slice(colon + 1).trim();
    }
  }
  return "";
}

function elementPartyText(lines) {
  return (lines || [])
    .map((entry) => {
      if (Array.isArray(entry)) {
        const [label, value] = entry;
        return label ? `${label}: ${value ?? ""}` : String(value ?? "");
      }
      return String(entry ?? "");
    })
    .filter((line) => String(line).trim())
    .join("\n");
}

function elementFieldValue(field, model) {
  const company = model.company || {};
  const rightLines = model.partyRight?.lines || [];
  const leftLines = model.partyLeft?.lines || [];
  const findTotal = (keys, predicate) => {
    for (const list of [model.currencyTotals, model.totals]) {
      for (const row of list || []) {
        if (!row) continue;
        if (keys.includes(row.key)) return String(row.value ?? "");
        if (predicate && predicate(elementKey(row.label))) return String(row.value ?? "");
      }
    }
    return "";
  };
  const dateLine = String(model.dateLine || "");
  const dateColon = dateLine.search(/[:：]/);
  const docDate = dateColon >= 0 ? dateLine.slice(dateColon + 1).trim() : dateLine.trim();
  const metaLines = [
    dateLine,
    ...(model.metaLines || []).map((line) =>
      line && line.label ? `${line.label}: ${line.value ?? ""}` : String(line?.value ?? line ?? ""),
    ),
  ].filter((line) => String(line).trim());
  switch (field) {
    case "company_name":
      return company.name || "";
    case "company_rif":
      return company.rif || "";
    case "company_address":
      return company.address || "";
    case "company_phone":
      return company.phone || "";
    case "company_email":
      return company.email || "";
    case "company_lines":
      return elementPartyText(leftLines);
    case "doc_title":
      return model.title || "";
    case "doc_no":
      return model.docNo || "";
    case "doc_date":
      return docDate;
    case "doc_meta":
      return metaLines.join("\n");
    case "client_code":
      return elementLineValue(rightLines, ["codigo", "code"]);
    case "client_name":
      return elementLineValue(rightLines, ["nombre", "name", "razon social"]) || "";
    case "client_rif":
      return elementLineValue(rightLines, ["rif"]);
    case "client_address":
      return elementLineValue(rightLines, ["direccion", "dir", "address"]);
    case "client_phone":
      return elementLineValue(rightLines, ["telefono", "tel", "phone"]);
    case "client_lines":
      return elementPartyText(rightLines);
    case "subtotal_usd":
      return findTotal(["subtotal_usd", "base"], (label) => label.includes("subtotal usd") || label.includes("base usd"));
    case "subtotal_bs":
      return findTotal(["subtotal_bs"], (label) => label.includes("subtotal bs"));
    case "discount_usd":
      return findTotal(["discount"], (label) => label.includes("descuento") || label.includes("discount"));
    case "tax_usd":
      return findTotal(["tax_iva"], (label) => label === "iva usd");
    case "tax_bs":
      return findTotal(["tax_iva_bs"], (label) => label === "iva bs");
    case "igtf_usd":
      return findTotal(["tax_igtf"], (label) => label.includes("igtf usd"));
    case "total_usd":
      return findTotal(["total_usd"], (label) => label.includes("total usd"));
    case "total_bs":
      return findTotal(["total_bs"], (label) => label.includes("total bs"));
    case "exchange_rate":
      return findTotal(["bcv_rate"], (label) => label.includes("tasa"));
    case "notes":
      return (model.notesLines || []).join("\n");
    case "page_number":
      return "1";
    default:
      return "";
  }
}

function elementQrValue(el, model) {
  const content = ["summary", "doc_no", "items", "company", "client", "totals", "payment", "custom"].includes(el.qr_content)
    ? el.qr_content
    : "summary";
  if (content === "custom") return String(el.qr_text ?? "").trim();
  const value = (field) => String(elementFieldValue(field, model) ?? "").trim();
  if (content === "doc_no") return value("doc_no");
  if (content === "items") {
    const rows = Array.isArray(model.rows) ? model.rows : [];
    const lines = rows
      .slice(0, 5)
      .map((row) => {
        const desc = String(row?.desc ?? row?.description ?? row?.name ?? "").trim();
        if (!desc) return "";
        const qty = String(row?.qty ?? "").trim();
        const total = String(row?.total ?? "").trim();
        return `${desc}${qty ? ` x${qty}` : ""}${total ? ` = ${total}` : ""}`;
      })
      .filter(Boolean);
    if (rows.length > 5) lines.push(`... +${rows.length - 5}`);
    return lines.join("\n");
  }
  const lines = [];
  const add = (label, val) => {
    if (val) lines.push(label ? `${label}: ${val}` : val);
  };
  if (content === "company") {
    add("", value("company_name"));
    add("RIF", value("company_rif"));
    add("Direccion", value("company_address"));
    add("Telefono", value("company_phone"));
    add("Email", value("company_email"));
  } else if (content === "client") {
    add("", value("client_name"));
    add("RIF", value("client_rif"));
    add("Direccion", value("client_address"));
    add("Telefono", value("client_phone"));
  } else if (content === "totals") {
    add("Total USD", value("total_usd"));
    add("Total Bs", value("total_bs"));
    add("Tasa", value("exchange_rate"));
  } else if (content === "payment") {
    const head = [value("doc_title"), value("doc_no")].filter(Boolean).join(" ");
    add("", head);
    for (const line of model.paymentLines || []) {
      const text = String(line ?? "").trim();
      if (text) lines.push(text);
    }
    add("Total USD", value("total_usd"));
    add("Total Bs", value("total_bs"));
  } else {
    const head = [value("doc_title"), value("doc_no")].filter(Boolean).join(" ");
    add("", head);
    add("Fecha", value("doc_date"));
    add("Cliente", value("client_name"));
    add("RIF", value("client_rif"));
    add("Total USD", value("total_usd"));
    add("Total Bs", value("total_bs"));
  }
  return lines.join("\n");
}

function renderCustomElementsHtml(elements, model) {
  if (!Array.isArray(elements) || !elements.length) return "";
  const active = elements.filter((el) => el && typeof el === "object" && el.enabled !== false && el.id);
  if (!active.length) return "";
  const childrenByParent = new Map();
  for (const el of active) {
    const parent = String(el.parent_id || "");
    if (!parent) continue;
    if (!childrenByParent.has(parent)) childrenByParent.set(parent, []);
    childrenByParent.get(parent).push(el);
  }
  const mmValue = (value) => `${Math.round((Number(value) || 0) * 100) / 100}mm`;
  const flexAlign = { left: "flex-start", center: "center", right: "flex-end" };
  const SHAPE_KINDS = ["rectangle", "rounded_rect", "circle", "ellipse", "triangle", "diamond", "check", "cross", "arrow_right"];
  const SYMBOL_SHAPES = ["check", "cross", "arrow_right"];
  const clampMm = (value, fallback) => Math.max(0.1, Math.min(2, Number(value) || fallback));
  const renderShapeSvg = (el, w, h) => {
    const f = (n) => Math.round(n * 1000) / 1000;
    const shape = SHAPE_KINDS.includes(el.shape) ? el.shape : "rectangle";
    const thickness = clampMm(el.border_width_mm, 0.3);
    const isSymbol = SYMBOL_SHAPES.includes(shape);
    const stroke = isSymbol ? safeColor(el.color, "#0f172a") : safeColor(el.border_color, "#cbd5e1");
    const fill = isSymbol || !el.background_color ? "none" : safeColor(el.background_color, "none");
    const strokeWidth = isSymbol || el.border ? thickness : 0;
    const common = `fill="${fill}" stroke="${strokeWidth ? stroke : "none"}" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round"`;
    let geom = "";
    if (shape === "rounded_rect") {
      const r = Math.min(Math.max(0, Math.min(20, Number(el.corner_radius_mm) || 0)), w / 2, h / 2);
      geom = `<rect x="0" y="0" width="${w}" height="${h}" rx="${r}" ry="${r}" ${common} />`;
    } else if (shape === "circle") {
      const d = Math.min(w, h);
      geom = `<circle cx="${f(w / 2)}" cy="${f(h / 2)}" r="${f(d / 2)}" ${common} />`;
    } else if (shape === "ellipse") {
      geom = `<ellipse cx="${f(w / 2)}" cy="${f(h / 2)}" rx="${f(w / 2)}" ry="${f(h / 2)}" ${common} />`;
    } else if (shape === "triangle") {
      geom = `<polygon points="${f(w / 2)},0 ${w},${h} 0,${h}" ${common} />`;
    } else if (shape === "diamond") {
      geom = `<polygon points="${f(w / 2)},0 ${w},${f(h / 2)} ${f(w / 2)},${h} 0,${f(h / 2)}" ${common} />`;
    } else if (shape === "check") {
      geom = `<path d="M ${f(w * 0.14)} ${f(h * 0.52)} L ${f(w * 0.4)} ${f(h * 0.78)} L ${f(w * 0.86)} ${f(h * 0.22)}" ${common} />`;
    } else if (shape === "cross") {
      geom = `<path d="M ${f(w * 0.2)} ${f(h * 0.2)} L ${f(w * 0.8)} ${f(h * 0.8)} M ${f(w * 0.8)} ${f(h * 0.2)} L ${f(w * 0.2)} ${f(h * 0.8)}" ${common} />`;
    } else if (shape === "arrow_right") {
      geom = `<path d="M ${f(w * 0.08)} ${f(h * 0.5)} L ${f(w * 0.88)} ${f(h * 0.5)} M ${f(w * 0.6)} ${f(h * 0.22)} L ${f(w * 0.9)} ${f(h * 0.5)} L ${f(w * 0.6)} ${f(h * 0.78)}" ${common} />`;
    } else {
      geom = `<rect x="0" y="0" width="${w}" height="${h}" ${common} />`;
    }
    const flipCss = `${el.flip_h ? "scaleX(-1)" : ""}${el.flip_v ? " scaleY(-1)" : ""}`.trim();
    const flipStyle = flipCss ? `transform:${flipCss};transform-origin:center;` : "";
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true" style="display:block;width:100%;height:100%;overflow:visible;${flipStyle}">${geom}</svg>`;
  };

  const renderElement = (el, mode) => {
    const type = String(el.type || "text");
    const x = Number(el.x_mm) || 0;
    const y = Number(el.y_mm) || 0;
    const w = Math.max(1, Number(el.w_mm) || 1);
    const h = Math.max(0.5, Number(el.h_mm) || 0.5);
    let positionCss = "";
    if (mode === "root" || mode === "free") {
      positionCss = `position:absolute;left:${mmValue(x)};top:${mmValue(y)};width:${mmValue(w)};height:${mmValue(h)};`;
    } else if (mode === "row") {
      positionCss =
        (Number(el.w_mm) > 0 ? `flex:0 0 auto;width:${mmValue(w)};` : "flex:1 1 0;min-width:0;") +
        (Number(el.h_mm) > 0 ? `height:${mmValue(h)};align-self:flex-start;` : "align-self:stretch;");
    } else if (mode === "column") {
      positionCss =
        (Number(el.h_mm) > 0 ? `flex:0 0 auto;height:${mmValue(h)};` : "flex:1 1 0;min-height:0;") +
        (Number(el.w_mm) > 0 ? `width:${mmValue(w)};` : "width:100%;");
    }
    const pad = Math.max(0, Math.min(8, Number(el.padding_mm) || 0));
    const borderCss = el.border
      ? `border:${Math.max(0.1, Math.min(2, Number(el.border_width_mm) || 0.3))}mm solid ${safeColor(el.border_color, "#cbd5e1")};`
      : "";
    const shapeKind = SHAPE_KINDS.includes(el.shape) ? el.shape : "rectangle";
    const isSymbolShape = type === "shape" && SYMBOL_SHAPES.includes(shapeKind);
    const isClosedShape = type === "shape" && !isSymbolShape;
    const bgCss = !isClosedShape && el.background_color ? `background:${safeColor(el.background_color, "transparent")};` : "";
    const outerCss =
      positionCss +
      "box-sizing:border-box;overflow:hidden;z-index:2;" +
      bgCss +
      (!isClosedShape ? borderCss : "");
    const inset = `${mmValue(pad)}`;
    let body = "";
    if (type === "shape") {
      const innerW = Math.max(1, w - pad * 2);
      const innerH = Math.max(0.5, h - pad * 2);
      body = `<div class="custom-el-body" style="position:absolute;inset:${inset};display:flex;align-items:center;justify-content:center;overflow:hidden;">${renderShapeSvg(el, innerW, innerH)}</div>`;
    } else if (type === "rect") {
      body = "";
    } else if (type === "line") {
      const color = safeColor(el.color, "#0f172a");
      const thickness = `${Math.max(0.1, Math.min(2, Number(el.border_width_mm) || 0.3))}mm`;
      const style = ["solid", "dashed", "dotted"].includes(el.line_style) ? el.line_style : "solid";
      const horizontal = w >= h;
      body = `<div class="custom-el-body" style="position:absolute;inset:${inset};display:flex;align-items:center;justify-content:center;overflow:hidden;">${
        horizontal
          ? `<div style="width:100%;border-top:${thickness} ${style} ${color};"></div>`
          : `<div style="height:100%;border-left:${thickness} ${style} ${color};"></div>`
      }</div>`;
    } else if (type === "group") {
      const layoutMode = ["free", "row", "column"].includes(el.group_layout) ? el.group_layout : "free";
      const gap = Math.max(0, Math.min(20, Number(el.gap_mm) || 0));
      const children = childrenByParent.get(el.id) || [];
      const innerDisplay =
        layoutMode === "row"
          ? `display:flex;flex-direction:row;gap:${mmValue(gap)};align-items:stretch;`
          : layoutMode === "column"
            ? `display:flex;flex-direction:column;gap:${mmValue(gap)};align-items:flex-start;`
            : "";
      const childMode = layoutMode === "free" ? "free" : layoutMode;
      body = `<div class="custom-el-body" style="position:absolute;inset:${inset};overflow:hidden;${innerDisplay}">${children
        .map((child) => renderElement(child, childMode))
        .join("")}</div>`;
    } else if (type === "field" && el.field === "qr_code") {
      const align = ["left", "center", "right"].includes(el.align) ? el.align : "left";
      const valign = ["top", "middle", "bottom"].includes(el.valign) ? el.valign : "top";
      const justify = flexAlign[align] || "flex-start";
      const items = valign === "middle" ? "center" : valign === "bottom" ? "flex-end" : "flex-start";
      const ecLevel = ["L", "M", "Q", "H"].includes(el.qr_ec) ? el.qr_ec : "M";
      const payload = elementQrValue(el, model);
      const innerW = Math.max(1, w - pad * 2);
      const innerH = Math.max(0.5, h - pad * 2);
      const side = Math.min(innerW, innerH);
      const svg = payload
        ? qrSvg(payload, { label: "QR", margin: 2, ecLevel }).replace(
            "<svg ",
            '<svg style="display:block;width:100%;height:100%;" ',
          )
        : "";
      const oversize = Boolean(payload && !svg);
      body = `<div class="custom-el-body" style="position:absolute;inset:${inset};display:flex;justify-content:${justify};align-items:${items};overflow:hidden;">${
        svg
          ? `<div style="width:${side}mm;height:${side}mm;flex:0 0 auto;line-height:0;">${svg}</div>`
          : oversize
            ? `<div style="width:${side}mm;height:${side}mm;flex:0 0 auto;display:flex;align-items:center;justify-content:center;background:#fee2e2;color:#b91c1c;font-size:8px;font-weight:700;line-height:1;">QR</div>`
            : ""
      }</div>`;
    } else {
      const raw = type === "field" ? elementFieldValue(el.field, model) : String(el.text ?? "");
      const text = el.uppercase ? raw.toUpperCase() : raw;
      const align = ["left", "center", "right"].includes(el.align) ? el.align : "left";
      const valign = ["top", "middle", "bottom"].includes(el.valign) ? el.valign : "top";
      const justify = flexAlign[align] || "flex-start";
      const items = valign === "middle" ? "center" : valign === "bottom" ? "flex-end" : "flex-start";
      const color = safeColor(el.color, "#0f172a");
      const fontSize = `${Math.max(5, Math.min(40, Number(el.font_size) || 10)) * (4 / 3)}px`;
      const weight = el.font_weight === "bold" ? "700" : "400";
      const decoration = el.underline ? "text-decoration:underline;" : "";
      const safeText = esc(text).replace(/\n/g, "<br/>");
      body = `<div class="custom-el-body" style="position:absolute;inset:${inset};display:flex;justify-content:${justify};align-items:${items};overflow:hidden;">` +
        `<div style="width:100%;text-align:${align};font-size:${fontSize};line-height:1.25;font-weight:${weight};color:${color};${decoration}white-space:pre-wrap;word-break:break-word;font-family:inherit;">${safeText}</div></div>`;
    }
    const scopeAttr = !el.parent_id && ["first", "all", "last"].includes(el.page_scope) && el.page_scope !== "first" ? ` data-element-scope="${esc(el.page_scope)}"` : "";
    return `<div class="custom-el custom-el-${esc(type)}" data-element-id="${esc(el.id)}" data-element-type="${esc(type)}"${el.parent_id ? ` data-element-parent="${esc(el.parent_id)}"` : ""}${el.locked ? ' data-element-locked="1"' : ""}${scopeAttr} style="${outerCss}">${body}</div>`;
  };

  const roots = active.filter((el) => !el.parent_id);
  return `<div class="custom-el-layer">${roots.map((el) => renderElement(el, "root")).join("")}</div>`;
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
      return model.family === "statement" ? statementHeaderBlock(block, model) : headerBlock(block, model);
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
  const activeMetaBlock = blocks.find((b) => b && b.type === "meta" && b.enabled !== false);
  model.metaBlockEnabled = Boolean(activeMetaBlock);
  model.metaOptions = activeMetaBlock?.options || {};
  const positions = template && template.positions && typeof template.positions === "object" ? template.positions : null;
  const supportsPositions = ["sales_order", "quotation", "purchase_order"].includes(model.family);
  const templateOrientation =
    template?.orientation === "portrait" || template?.orientation === "landscape" ? template.orientation : null;
  const orientation = templateOrientation || (model.family === "statement" ? "landscape" : "portrait");
  const isLandscape = orientation === "landscape";
  const baseMm = PAPER_MM[paper] || PAPER_MM.a4;
  const mm = isLandscape ? { w: baseMm.h, h: baseMm.w } : baseMm;
  const pxWidth = Math.round(isLandscape ? (mm.w / 297) * 1123 : (mm.w / 210) * 794);
  const marginRaw = Number(headerOpts.page_margin_mm) || 0;
  const hasCustomMargin = marginRaw >= 5 && marginRaw <= 20;
  const layoutMarginMm = hasCustomMargin ? marginRaw : 16;
  const cssMarginMm = supportsPositions ? layoutMarginMm : hasCustomMargin ? marginRaw : 0;
  // 订单/报价单/采购单的 A5/Letter 输出由 A4 排版等比缩放居中（_fit_pdf_to_paper），
  // 因此自由排版坐标始终使用 A4 逻辑内容区（纵 178×247mm / 横 265×160mm），预览用 .paper-stage 等比缩放展示。
  const logicalBaseW = isLandscape ? 297 : 210;
  const logicalBaseH = isLandscape ? 210 : 297;
  const contentWmm = supportsPositions
    ? Math.max(20, logicalBaseW - 2 * layoutMarginMm)
    : Math.max(20, mm.w - 2 * layoutMarginMm);
  const contentHmm = supportsPositions
    ? Math.max(20, logicalBaseH - layoutMarginMm - 34)
    : Math.max(20, mm.h - layoutMarginMm - 34);
  const A4_POSITION_TYPES = ["header", "parties", "items", "totals", "payments", "notes", "signatures"];
  const hasAbsolute =
    Boolean(positions) &&
    supportsPositions &&
    Object.values(positions).some(
      (box) => box && typeof box === "object" && ("y_mm" in box || "h_mm" in box),
    );
  const fmtMm = (value) => String(Math.round(Number(value) * 100) / 100);
  const frameMargin = supportsPositions ? layoutMarginMm : hasCustomMargin ? marginRaw : 16;
  const frameInset = Math.max(0, frameMargin - 2);
  const pageFrameHtml = ["sales_order", "quotation", "purchase_order", "report"].includes(model.family)
    ? `<div class="page-frame" style="left:${fmtMm(frameInset)}mm;right:${fmtMm(frameInset)}mm;top:${fmtMm(frameInset)}mm;bottom:30mm"></div>`
    : "";
  const sections = [];
  let cursorYmm = 0;
  for (const block of blocks) {
    if (!block || block.enabled === false) continue;
    if (hasAbsolute && (block.type === "meta" || block.type === "footer")) continue;
    // meta 行已进入页头右侧；不再单独输出正文区块（与真实 PDF 一致）。
    if (block.type === "meta" && ["quotation", "sales_order", "purchase_order", "report"].includes(model.family)) continue;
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
        const x = Math.max(0, Math.min(290, Number(box.x_mm) || 0));
        const w = Math.max(0, Math.min(logicalBaseW, Number(box.w_mm) || 0));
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
    // 自由排版区块在真实 PDF 里由 KeepInFrame(mode="shrink") 整体等比缩小；
    // 预览用内层 .pdf-fit 承接缩放，外层保持拖拽框尺寸不变，便于编辑器测量与命中。
    const bodyHtml =
      hasAbsolute && block.type !== "items" && A4_POSITION_TYPES.includes(block.type)
        ? `<div class="pdf-fit">${inner}</div>`
        : inner;
    sections.push(`<section class="pdf-block" data-block-type="${esc(block.type)}"${blockAlignAttr}${rowsPerPageAttr}${boxStyle}>${bodyHtml}</section>`);
  }
  // 工资条真实 PDF 在同一张 A4 上上下印两联（COPIA — EMPRESA / ORIGINAL — TRABAJADOR），
  // 中间有裁切线。预览第一联保留 data-block-type 供拖拽编辑，第二联只做只读视觉镜像。
  let payrollSecondCopyHtml = "";
  if (model.family === "payslip" && !isLandscape) {
    model.copyLabel = "ORIGINAL — TRABAJADOR";
    const ghostSections = [];
    for (const block of blocks) {
      if (!block || block.enabled === false) continue;
      const inner = renderBlock(block, model);
      if (!inner) continue;
      ghostSections.push(`<section class="pdf-block payroll-copy-ghost">${inner}</section>`);
    }
    if (ghostSections.length) {
      payrollSecondCopyHtml = `<div class="payroll-cut-line">LÍNEA DE CORTE</div>${ghostSections.join("\n    ")}`;
    }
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
      : `${sections.join("\n    ")}${payrollSecondCopyHtml ? `\n    ${payrollSecondCopyHtml}` : ""}`;
  const canvasStyle = hasAbsolute
    ? ` data-content-w-mm="${fmtMm(contentWmm)}" data-content-h-mm="${fmtMm(contentHmm)}" style="width:${fmtMm(contentWmm)}mm;height:${fmtMm(contentHmm)}mm"`
    : "";
  const elementsHtml =
    supportsPositions && ["sales_order", "quotation", "purchase_order"].includes(model.family)
      ? renderCustomElementsHtml(template?.elements, model)
      : "";
  const canvasHtml = `<div class="pdf-canvas${hasAbsolute ? " positioned" : ""}"${canvasStyle}>
    ${layerHtml}
    ${elementsHtml}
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
<style>${buildCss(paper, pxWidth, cssMarginMm, supportsPositions, isLandscape)}</style>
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
          ${pageFrameHtml}
          ${watermarkHtml}
          ${canvasHtml}
        </div>
      </div>`
          : `${pageFrameHtml}${watermarkHtml}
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