// @ts-check
import { paginateItemRows } from "./pdfPreview";

export function readColumnPercents(colEls) {
  const pcts = colEls.map((el) => {
    const m = String(el.style.width || "").match(/([\d.]+)%/);
    return m ? Number(m[1]) : 0;
  });
  if (pcts.every((v) => v > 0) && pcts.reduce((a, b) => a + b, 0) > 0) return pcts;
  const px = colEls.map((el) => el.getBoundingClientRect().width || 1);
  const sum = px.reduce((a, b) => a + b, 0) || 1;
  return px.map((v) => (v / sum) * 100);
}

/**
 * Splits overflowing rows of the positioned A4 `items` block into continuation pages
 * inside the preview iframe document.
 */
export function paginateA4Preview(doc, elements = []) {
  const canvas = doc.querySelector(".pdf-canvas.positioned");
  if (!canvas) return false;
  const items = canvas.querySelector('[data-block-type="items"]');
  const table = items?.querySelector("table.data");
  const tbody = table?.querySelector("tbody");
  if (!items || !table || !tbody) return false;
  const rows = Array.from(tbody.children).filter((row) => row.tagName === "TR");
  if (!rows.length) return false;
  const boxRect = items.getBoundingClientRect();
  const canvasRect = canvas.getBoundingClientRect();
  if (!(boxRect.height > 0) || !(canvasRect.height > 0)) return false;
  // 与后端 full_bottom 规则一致：明细块底部不能超过画布内容区，超出部分不参与第一页容量。
  const firstCapacity = Math.min(boxRect.height, canvasRect.bottom - boxRect.top);
  const headRow = table.querySelector("thead tr");
  const headerHeight = headRow ? headRow.getBoundingClientRect().height : 0;
  const rowHeights = rows.map((row) => row.getBoundingClientRect().height);
  // 留 2px 边框/子像素余量，避免拆分后第一页表格刚好压线被判为超框。
  const rowsPerPage = Number(items.getAttribute("data-rows-per-page")) || 0;
  const plan = paginateItemRows(
    rowHeights,
    headerHeight,
    Math.max(1, firstCapacity - 2),
    Math.max(1, canvasRect.height - 2),
    rowsPerPage,
  );
  if (!plan.laterCounts.length) return false;
  const totalPages = 1 + plan.laterCounts.length;
  const baseCustomLayer = canvas.querySelector(".custom-el-layer");
  const rootScopeById = new Map();
  for (const el of elements || []) {
    if (!el || !el.id || el.parent_id || el.enabled === false) continue;
    rootScopeById.set(el.id, ["first", "all", "last"].includes(el.page_scope) ? el.page_scope : "first");
  }
  const customLayerForPage = (pageIndex) => {
    if (!baseCustomLayer) return null;
    const layer = baseCustomLayer.cloneNode(true);
    for (const node of Array.from(layer.children)) {
      if (!node.classList?.contains("custom-el")) continue;
      const scope =
        node.getAttribute("data-element-scope") ||
        rootScopeById.get(node.getAttribute("data-element-id") || "") ||
        "first";
      const visible =
        scope === "all" ||
        (scope === "first" && pageIndex === 0) ||
        (scope === "last" && pageIndex === totalPages - 1);
      if (!visible) node.remove();
    }
    return layer;
  };
  if (baseCustomLayer) baseCustomLayer.replaceWith(customLayerForPage(0));
  const overflowRows = rows.slice(plan.firstCount);
  for (const row of overflowRows) row.remove();
  const viewport = doc.querySelector(".viewport");
  const firstSheet = doc.querySelector(".sheet");
  if (!viewport || !firstSheet) return false;
  const contentWmm = canvas.getAttribute("data-content-w-mm") || "178";
  const contentHmm = canvas.getAttribute("data-content-h-mm") || "247";
  const parsedLeft = parseFloat(items.style.left);
  const parsedWidth = parseFloat(items.style.width);
  const left = Number.isFinite(parsedLeft) ? parsedLeft : 0;
  const width = Number.isFinite(parsedWidth) && parsedWidth > 0 ? parsedWidth : Number(contentWmm) || 178;
  const firstStage = firstSheet.querySelector(".paper-stage");
  const firstPaperPage = firstSheet.querySelector(".paper-page");
  const watermark = firstPaperPage?.querySelector(".watermark") || firstSheet.querySelector(".watermark");
  let cursor = 0;
  plan.laterCounts.forEach((count, pageIdx) => {
    const chunk = overflowRows.slice(cursor, cursor + count);
    cursor += count;
    if (!chunk.length) return;
    const wrap = doc.createElement("div");
    wrap.className = "page-wrap";
    wrap.setAttribute("data-page-wrap", String(pageIdx + 2));
    const label = doc.createElement("div");
    label.className = "page-label";
    label.setAttribute("data-page-label", "");
    wrap.appendChild(label);
    const sheet = firstSheet.cloneNode(false);
    const laterCanvas = doc.createElement("div");
    laterCanvas.className = "pdf-canvas positioned";
    laterCanvas.setAttribute("data-continuation-canvas", "1");
    laterCanvas.setAttribute("data-content-w-mm", String(contentWmm));
    laterCanvas.setAttribute("data-content-h-mm", String(contentHmm));
    laterCanvas.style.width = `${contentWmm}mm`;
    laterCanvas.style.height = `${contentHmm}mm`;
    const laterItems = doc.createElement("section");
    laterItems.className = "pdf-block continuation-block";
    laterItems.setAttribute("data-continuation", "items");
    laterItems.style.left = `${left}mm`;
    laterItems.style.top = "0mm";
    laterItems.style.width = `${width}mm`;
    laterItems.style.height = `${contentHmm}mm`;
    const newTable = table.cloneNode(true);
    const newTbody = newTable.querySelector("tbody");
    if (!newTbody) return;
    while (newTbody.firstChild) newTbody.removeChild(newTbody.firstChild);
    for (const row of chunk) newTbody.appendChild(row);
    laterItems.appendChild(newTable);
    laterCanvas.appendChild(laterItems);
    const laterCustomLayer = customLayerForPage(pageIdx + 1);
    if (laterCustomLayer && laterCustomLayer.children.length) laterCanvas.appendChild(laterCustomLayer);
    if (firstStage && firstPaperPage) {
      // 订单类 A5/Letter 预览：沿用逻辑 A4 画布的缩放舞台与页面容器。
      const stage = firstStage.cloneNode(false);
      const paperPage = firstPaperPage.cloneNode(false);
      const pageFrame = firstPaperPage.querySelector(".page-frame");
      if (pageFrame) paperPage.appendChild(pageFrame.cloneNode(true));
      if (watermark) paperPage.appendChild(watermark.cloneNode(true));
      paperPage.appendChild(laterCanvas);
      stage.appendChild(paperPage);
      sheet.appendChild(stage);
    } else {
      if (watermark) sheet.appendChild(watermark.cloneNode(true));
      sheet.appendChild(laterCanvas);
    }
    wrap.appendChild(sheet);
    viewport.appendChild(wrap);
  });
  const labels = Array.from(viewport.querySelectorAll("[data-page-label]"));
  labels.forEach((label, idx) => {
    label.textContent = `Página ${idx + 1} / ${totalPages}`;
  });
  return true;
}

export function fitPositionedBlocks(doc) {
  const canvas = doc.querySelector(".pdf-canvas.positioned");
  const win = doc.defaultView;
  if (!canvas || !win) return;
  const px = (value) => Number.parseFloat(value) || 0;
  for (const el of canvas.querySelectorAll(".pdf-block")) {
    if (el.getAttribute("data-block-type") === "items") continue;
    const fit = Array.from(el.children).find((child) => child.classList?.contains("pdf-fit"));
    if (!fit) continue;
    fit.style.transform = "none";
    const cs = win.getComputedStyle(el);
    const padX = px(cs.paddingLeft) + px(cs.paddingRight);
    const padY = px(cs.paddingTop) + px(cs.paddingBottom);
    const availW = Math.max(1, el.clientWidth - padX);
    const availH = Math.max(1, el.clientHeight - padY);
    const naturalW = Math.max(1, el.scrollWidth - padX);
    const naturalH = Math.max(1, el.scrollHeight - padY);
    const scale = Math.min(1, availW / naturalW, availH / naturalH);
    if (scale < 0.995) {
      fit.style.transform = `scale(${scale.toFixed(4)})`;
      el.dataset.fitScale = scale.toFixed(4);
    } else {
      delete el.dataset.fitScale;
    }
  }
}

export function measurePreviewOverflow(doc, warningText = "Excede el bloque") {
  let count = 0;
  const overflowBlockTypes = [];
  for (const el of doc.querySelectorAll(".pdf-canvas.positioned .pdf-block")) {
    const scaled = Number(el.dataset.fitScale || 1) < 0.995;
    const overflow = scaled || el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
    el.classList.toggle("is-overflowing", overflow);
    let badge = Array.from(el.children).find((child) => child.classList?.contains("block-warning"));
    if (overflow) {
      count += 1;
      const blockType = el.getAttribute("data-block-type") || "";
      if (blockType && !overflowBlockTypes.includes(blockType)) overflowBlockTypes.push(blockType);
      if (!badge) {
        badge = doc.createElement("span");
        badge.className = "block-warning";
        el.appendChild(badge);
      }
      badge.textContent = warningText;
    } else if (badge) {
      badge.remove();
    }
  }
  return { count, overflowBlockTypes };
}
