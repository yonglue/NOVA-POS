// @ts-check
/**
 * PDF 可视化预览 HTML 的内联样式表生成。
 */

import { PAPER_MM } from "./pdfPreviewModels";

export function buildCss(paper, pxWidth, pageMarginMm = 0, logicalPaper = false, landscape = false) {
  const baseMm = PAPER_MM[paper] || PAPER_MM.a4;
  const mm = landscape ? { w: baseMm.h, h: baseMm.w } : baseMm;
  const scale = pxWidth / (landscape ? 1123 : 794);
  const pxHeight = Math.round((pxWidth * mm.h) / mm.w);
  const padX = pageMarginMm > 0 ? `${pageMarginMm}mm` : landscape ? "40px" : `${Math.round(52 * scale)}px`;
  const padY = pageMarginMm > 0 ? `${pageMarginMm}mm` : landscape ? "40px" : `${Math.round(44 * scale)}px`;
  const padBottom = pageMarginMm > 0 ? `${pageMarginMm}mm` : landscape ? "44px" : `${Math.round(44 * scale * 0.85)}px`;
  const baseFont = logicalPaper || landscape ? "11.5" : Math.max(8.5, 11.5 * scale).toFixed(1);
  const logicalW = landscape ? 1123 : 794;
  const logicalH = landscape ? 794 : 1123;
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
    .page-frame { position: absolute; border: .6px solid #cbd5e1; pointer-events: none; z-index: 0; }
    .watermark {
      position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
      transform: rotate(-32deg); font-weight: 800; font-size: 58px; letter-spacing: .06em;
      color: #cbd5e1; opacity: .85; pointer-events: none; user-select: none; z-index: 0;
      white-space: nowrap; overflow: hidden;
    }
    .custom-el-layer { position: absolute; inset: 0; z-index: 2; pointer-events: none; }
    .custom-el-layer .custom-el { pointer-events: auto; }
    .custom-el.is-selected, .custom-el.is-active { outline: 2px solid #4f8cff; outline-offset: 1px; }
    .pdf-canvas { position: relative; z-index: 1; width: 100%; display: flex; flex-direction: column; gap: 1.05em; }
    .pdf-canvas.positioned { display: block; }
    .pdf-canvas.positioned .pdf-block { position: absolute; overflow: hidden; }
    .pdf-fit { width: 100%; transform-origin: top left; }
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
    .doc-head-right .doc-line { font-size: 11.33px; line-height: 16px; margin-top: 0; }
    .doc-head-right .doc-line.muted { color: #475569; font-size: 11.33px; }
    .head-rule { height: 2px; width: 100%; border-radius: 1px; margin-top: .35em; opacity: .9; }
    .parties { display: grid; gap: 1em; }
    .parties { gap: 0; }
    .party {
      border: 1px solid #cbd5e1;
      border-radius: 0;
      padding: .55em .7em;
      background: #fafbfd;
      min-width: 0;
    }
    .party + .party { border-left: 0; }
    .party h3 {
      margin: 0 0 .2em;
      font-size: 11.5px;
      line-height: 15px;
      letter-spacing: .05em;
      color: #111827;
      text-transform: uppercase;
    }
    .party .kv-line { font-size: 11px; line-height: 15px; padding: 0; gap: .25em; }
    .party-inline { display: flex; flex-direction: column; gap: .25em; }
    .kv-line { display: flex; flex-wrap: wrap; gap: .25em; font-size: .94em; padding: .06em 0; }
    .kv-label { font-weight: 700; color: #111827; }
    .meta-grid { display: grid; grid-template-columns: 1fr 1fr; gap: .2em 1.8em; }
    .meta-lines { display: flex; flex-direction: column; gap: .18em; font-size: .94em; }
    .meta-lines > div:last-child { color: #6b7280; font-size: .9em; }
    .statement-head { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 6px 0 10px; }
    .statement-title { font-size: 24px; line-height: 30px; font-weight: 800; letter-spacing: .02em; color: #0f172a; }
    .statement-date { font-size: 12px; line-height: 16px; color: #64748b; }
    .block-title {
      font-size: .88em;
      font-weight: 800;
      letter-spacing: .08em;
      border-bottom: 1.5px solid #111827;
      padding-bottom: .22em;
      margin-bottom: .5em;
    }
    .block-title.plain {
      border-bottom: 0;
      padding-bottom: 0;
      margin-bottom: .3em;
      letter-spacing: .05em;
    }
    .payments-block { width: 100%; }
    .payments-table { display: flex; flex-direction: column; }
    .payments-table .pay-row {
      display: grid; grid-template-columns: 60% 40%; gap: .25em;
      padding: 2.67px 0; font-size: 12px; line-height: 17.33px; color: #475569;
    }
    .payments-table .pay-row:last-child { border-bottom: .5px solid #cbd5e1; }
    .payments-table .pay-row .right { text-align: right; font-variant-numeric: tabular-nums; }
    .notes-box {
      border: .8px solid #cbd5e1;
      background: #fcfdfe;
      padding: 9.33px 12px;
    }
    .notes-box .block-title { margin-bottom: .35em; }
    .notes-box .notes { font-size: 10.67px; line-height: 15.33px; }
    table.data { width: 100%; border-collapse: collapse; table-layout: fixed; }
    table.data th {
      background: #fafbfd;
      color: #0f172a;
      font-size: .88em;
      font-weight: 700;
      padding: var(--head-pad-y, .45em) .45em;
      border: .5px solid #cbd5e1;
      border-bottom: 1px solid #64748b;
      line-height: 1.25;
    }
    table.data td {
      padding: var(--row-pad-y, .42em) .45em;
      border: .5px solid #cbd5e1;
      color: #475569;
      font-size: .94em;
      overflow-wrap: anywhere;
    }
    /* 紧凑明细按后端 compact=true 的 pt 行高折算：10pt 行距（small 档 ×0.88）+ 上下 1pt 内边距。 */
    table.data.compact th {
      padding: var(--head-pad-y, 2.67px) 5.33px;
      line-height: 1.2;
    }
    table.data.compact td {
      padding: var(--row-pad-y, 1.33px) 5.33px;
      line-height: 13.33px;
    }
    table.data.compact.head-small th { line-height: 11.15px; }
    table.data.compact.head-normal th { line-height: 12.67px; }
    table.data.compact.head-large th { line-height: 14.7px; }
    table.data.compact.body-small td { line-height: 11.73px; }
    table.data.compact.body-normal td { line-height: 13.33px; }
    table.data.compact.body-large td { line-height: 15.47px; }
    table.data.tight { font-size: .8em; }
    table.data.tight th { padding: var(--head-pad-y, .3em) .25em; overflow-wrap: normal; }
    table.data.tight td { padding: var(--row-pad-y, .3em) .25em; overflow-wrap: normal; }
    table.data td.num { white-space: nowrap; }
    table.data:not(.no-stripe) tbody tr:nth-child(even) td { background: #fcfdfe; }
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
    .totals-table { width: 45%; display: flex; flex-direction: column; }
    .pdf-canvas.positioned .totals-table { width: 100%; }
    /* 尺寸按后端 _totals_table / _dual_currency_totals 的 pt 折算为逻辑 px（1pt = 1.333px），
       这样自由排版区块高度不足时 KeepInFrame(shrink) 的缩放比例才能与预览一致。 */
    .totals-table .total-row {
      display: grid; grid-template-columns: 55% 45%;
      padding: 5.33px 0; font-size: 12px; line-height: 17.33px; color: #475569;
    }
    .totals-table .total-row .t-label { text-align: right; }
    .totals-table .total-row .t-val { text-align: right; font-variant-numeric: tabular-nums; }
    .totals-table .total-row.strong { font-size: 14px; line-height: 20px; font-weight: 800; color: #111827; }
    .totals-table .total-row.top-rule { border-top: 1px solid #111827; }
    .totals-table .total-row.bottom-rule { border-bottom: 1px solid #cbd5e1; }
    .currency-totals {
      display: grid; grid-template-columns: 1fr 1fr;
      margin-top: 10.67px; padding: 10.67px 13.33px;
      background: #fafbfd; border-top: 1px solid #111827; border-bottom: 1px solid #cbd5e1;
    }
    .currency-totals .ct-cell.right { text-align: right; }
    .currency-totals .ct-label { font-size: 12px; line-height: 16px; font-weight: 700; color: #6b7280; }
    .currency-totals .ct-val { font-size: 20px; line-height: 25.33px; font-weight: 800; color: #111827; font-variant-numeric: tabular-nums; }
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
    .totals-list .total-row { display: flex; justify-content: space-between; gap: 1.2em; font-size: .94em; }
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
    .preprint-notes-space { height: 3.1em; border-bottom: 1px solid #334155; background: linear-gradient(to bottom, transparent 48%, #334155 48%, #334155 calc(48% + 1px), transparent calc(48% + 1px)); }
    .payroll-cut-line { border-top: 1px dashed #94a3b8; margin: .55em 0 .15em; padding-top: .25em; text-align: center; font-size: .76em; letter-spacing: .1em; color: #64748b; }
    .payroll-copy-ghost { pointer-events: none; }
    .placeholder { margin: 0; color: #9ca3af; font-style: italic; font-size: .93em; }
    .sigs { display: grid; gap: 0; margin-top: 0; }
    .sig { text-align: center; font-size: 10.67px; line-height: 14.67px; color: #64748b; padding: 8px; }
    .sig-space { height: 34.67px; }
    .sig-line { white-space: nowrap; overflow: hidden; }
    .sig-label { color: #64748b; }
    /* 工资条签名保留横线在上、标签在下的后端版式。 */
    .sig > .sig-space + .sig-label { height: 0; }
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
