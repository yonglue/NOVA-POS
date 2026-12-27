import { localize } from "./useI18n";
import { fitPositionedBlocks } from "../utils/print/previewDom";

/**
 * Free-layout interactions inside the preview iframe: A4/label 2D dragging,
 * eight-way resizing, snapping guides, marquee multi-select, grouped elements
 * and edit-page focus. Returns a cleanup callback, or null when not in layout mode.
 */
export function setupPreviewFreeLayout(ctx) {
  const {
    doc,
    blocks,
    A4_LAYOUT_BLOCKS,
    LABEL_LAYOUT_BLOCKS,
    activateElementLayout,
    setApplyElementNudgeDom,
    clearElementSelection,
    draft,
    elementBoundsFor,
    elementLabel,
    elementList,
    frozenPreviewHtml,
    invalidatePreview,
    isElementLocked,
    isLabelLayoutTarget,
    isLayoutActive,
    layoutBox,
    layoutOverlap,
    previewEditPage,
    previewHtml,
    refreshPreviewOverflow,
    restoreLayoutBlock,
    roundLayoutHalf,
    saveA4LayoutBox,
    saveLabelLayoutBox,
    selectElement,
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock,
    setElementSelection,
    setSyncLayoutSelection,
    toggleElementSelection,
  } = ctx;

  let syncLayoutSelection = null;
  let activeLayoutCleanup = null;

  if (isLayoutActive.value) {
    const win = doc.defaultView || doc;
    const isLabel = isLabelLayoutTarget.value;
    const allowedBlocks = isLabel ? LABEL_LAYOUT_BLOCKS : A4_LAYOUT_BLOCKS;
    const firstCanvasEl = isLabel ? null : doc.querySelector(".pdf-canvas");
    let canvasEl = firstCanvasEl;
    let activeEditPage = 1;
    if (!isLabel && previewEditPage.value > 1) {
      const pageCanvas = doc.querySelector(`.page-wrap[data-page-wrap="${previewEditPage.value}"] .pdf-canvas.positioned`);
      if (pageCanvas) {
        canvasEl = pageCanvas;
        activeEditPage = previewEditPage.value;
      } else {
        previewEditPage.value = 1;
      }
    }
    const onFirstEditPage = isLabel || activeEditPage === 1;
    const targetEls = onFirstEditPage ? blocks.filter((el) => allowedBlocks.includes(el.getAttribute("data-block-type") || "")) : [];
    const labelEl = isLabel ? doc.querySelector(".label") : null;
    const ready = isLabel
      ? Boolean(labelEl?.classList.contains("positioned"))
      : Boolean(canvasEl?.classList.contains("positioned"));
    const hasRootElements = !isLabel && Boolean(draft.value?.elements?.some((el) => el && typeof el === "object" && el.enabled !== false && !el.parent_id));
    if ((targetEls.length || hasRootElements) && ready) {
      doc.body.classList.add("is-layout-editing");
      const labelRect = labelEl ? labelEl.getBoundingClientRect() : { width: 1, height: 1 };
      const canvasRect = canvasEl ? canvasEl.getBoundingClientRect() : { width: 1, height: 1 };
      const paperSize = draft.value?.paper_size || {};
      const paperW = isLabel ? Math.max(5, Number(paperSize.width_mm) || 40) : 0;
      const paperH = isLabel ? Math.max(5, Number(paperSize.height_mm) || 60) : 0;
      const a4ContentWidthMm = isLabel
        ? 0
        : Math.max(40, Number(canvasEl?.getAttribute?.("data-content-w-mm")) || 178);
      const a4ContentHeightMm = isLabel
        ? 0
        : Math.max(40, Number(canvasEl?.getAttribute?.("data-content-h-mm")) || 247);
      const mmPerPx = isLabel
        ? paperW / Math.max(1, labelRect.width || 1)
        : a4ContentWidthMm / Math.max(1, canvasRect.width || 1);
      const minSizeFor = (type) => {
        if (isLabel) return { w: 5, h: 3 };
        return { w: 12, h: type === "items" ? 15 : 5 };
      };

      const elByType = new Map();
      const frameByType = new Map();
      const boxByType = new Map();
      const elementDomByKey = new Map();
      const elementScopeByKey = new Map();
      const layoutFrames = [];
      let marqueeEl = null;
      let layoutTip = null;
      let activeLayout = null;
      let guideV = null;
      let guideH = null;
      let lastLayoutTap = { type: "", at: 0, x: 0, y: 0 };

      const showLayoutTip = (clientX, clientY, text) => {
        if (!layoutTip) {
          layoutTip = doc.createElement("div");
          layoutTip.className = "col-resize-tip";
          doc.body.appendChild(layoutTip);
        }
        layoutTip.textContent = text;
        layoutTip.style.display = "block";
        const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 170);
        layoutTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
        layoutTip.style.top = `${Math.max(8, clientY - 30)}px`;
      };
      const hideLayoutTip = () => {
        if (layoutTip) layoutTip.style.display = "none";
      };

      const frameStyleFor = (box) =>
        `left:${box.x}mm;top:${box.y}mm;width:${box.w}mm;height:${box.h}mm;`;

      const applyBlockDom = (type, box) => {
        const el = elByType.get(type);
        if (!el) return;
        el.style.left = `${box.x}mm`;
        el.style.top = `${box.y}mm`;
        el.style.width = `${box.w}mm`;
        el.style.height = `${box.h}mm`;
        if (!isLabel) el.style.marginLeft = "";
        const frame = frameByType.get(type);
        if (frame) frame.setAttribute("style", frameStyleFor(box));
        boxByType.set(type, { ...box });
        fitPositionedBlocks(doc);
        refreshPreviewOverflow(doc);
      };

      const overlapSetFor = () => {
        const overlapping = new Set();
        if (isLabel) return overlapping;
        const entries = Array.from(boxByType.entries()).filter(([key]) => !String(key).startsWith("el:"));
        for (let i = 0; i < entries.length; i += 1) {
          const [ta, a] = entries[i];
          for (let j = i + 1; j < entries.length; j += 1) {
            const [tb, b] = entries[j];
            const overlapX = a.x < b.x + b.w - 0.5 && a.x + a.w - 0.5 > b.x;
            const overlapY = a.y < b.y + b.h - 0.5 && a.y + a.h - 0.5 > b.y;
            if (overlapX && overlapY) {
              overlapping.add(ta);
              overlapping.add(tb);
            }
          }
        }
        return overlapping;
      };

      const updateOverlap = () => {
        const overlapping = overlapSetFor();
        for (const [type, frame] of frameByType) {
          frame.classList.toggle("is-overlapping", overlapping.has(type));
        }
        layoutOverlap.value = overlapping.size;
        return overlapping;
      };

      const hideGuides = () => {
        if (guideV) guideV.style.display = "none";
        if (guideH) guideH.style.display = "none";
      };
      const showGuides = (vx, hy) => {
        if (guideV) {
          if (vx == null) guideV.style.display = "none";
          else {
            guideV.style.display = "block";
            guideV.style.left = `${vx}mm`;
          }
        }
        if (guideH) {
          if (hy == null) guideH.style.display = "none";
          else {
            guideH.style.display = "block";
            guideH.style.top = `${hy}mm`;
          }
        }
      };
      const snapAxis = (anchors, targets, threshold = 2) => {
        let best = null;
        for (const anchor of anchors) {
          for (const target of targets) {
            const delta = target - anchor;
            if (Math.abs(delta) <= threshold && (!best || Math.abs(delta) < Math.abs(best.delta))) {
              best = { delta, target };
            }
          }
        }
        return best;
      };
      const snapTargetsFor = (excludeType, scopeId = "__page__") => {
        const exclude = new Set(Array.isArray(excludeType) ? excludeType : [excludeType]);
        let boundsW = a4ContentWidthMm;
        let boundsH = a4ContentHeightMm;
        if (scopeId && scopeId !== "__page__") {
          const parentEl = elementList.value.find((item) => item && item.id === scopeId);
          const b = elementBoundsFor(parentEl);
          boundsW = b.w;
          boundsH = b.h;
        }
        const xs = [0, boundsW / 2, boundsW];
        const ys = [0, boundsH / 2, boundsH];
        for (const [t, b] of boxByType) {
          if (exclude.has(t)) continue;
          if ((elementScopeByKey.get(t) || "__page__") !== scopeId) continue;
          xs.push(b.x, b.x + b.w / 2, b.x + b.w);
          ys.push(b.y, b.y + b.h / 2, b.y + b.h);
        }
        return { xs, ys };
      };

      for (const el of targetEls) {
        const type = el.getAttribute("data-block-type") || "";
        if (!type) continue;
        elByType.set(type, el);
        const raw = layoutBox(type) || {};
        const min = minSizeFor(type);
        let box;
        if (isLabel) {
          box = {
            x: Math.max(0, Number(raw.x_mm) || 0),
            y: Math.max(0, Number(raw.y_mm) || 0),
            w: Math.max(min.w, Number(raw.w_mm) || min.w),
            h: Math.max(min.h, Number(raw.h_mm) || min.h),
          };
        } else {
          box = {
            x: Math.max(0, Number(raw.x_mm) || 0),
            y: Math.max(0, Number(raw.y_mm) || 0),
            w: Math.max(min.w, Number(raw.w_mm) || a4ContentWidthMm),
            h: Math.max(min.h, Number(raw.h_mm) || min.h),
          };
          box.w = Math.max(min.w, Math.min(box.w, a4ContentWidthMm));
          box.h = Math.max(min.h, Math.min(box.h, a4ContentHeightMm));
          box.x = Math.max(0, Math.min(box.x, Math.max(0, a4ContentWidthMm - box.w)));
          box.y = Math.max(0, Math.min(box.y, Math.max(0, a4ContentHeightMm - box.h)));
        }
        boxByType.set(type, box);
        const frame = doc.createElement("div");
        frame.className = "layout-frame";
        frame.setAttribute("data-layout-frame", type);
        frame.setAttribute("style", frameStyleFor(box));
        const resizeDirs = [
          ["nw", "corner nw"], ["ne", "corner ne"], ["se", "corner se"], ["sw", "corner sw"],
          ["n", "edge n"], ["s", "edge s"], ["e", "edge e"], ["w", "edge w"],
        ];
        for (const [dir, cls] of resizeDirs) {
          const handle = doc.createElement("span");
          handle.className = `layout-resize-handle ${cls}`;
          handle.dataset.layoutResize = type;
          handle.dataset.layoutDir = dir;
          handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
          frame.appendChild(handle);
        }
        (isLabel ? labelEl : canvasEl).appendChild(frame);
        frameByType.set(type, frame);
        layoutFrames.push(frame);
        if (!isLabel) applyBlockDom(type, box);
      }

      if (!isLabel && canvasEl) {
        const allElementDom = Array.from(canvasEl.querySelectorAll(".custom-el[data-element-id]"));
        const findRootDom = (id) =>
          allElementDom.find((node) => node.getAttribute("data-element-id") === id && !node.dataset.elementParent) || null;
        const findChildDom = (parentDom, id) =>
          Array.from(parentDom.querySelectorAll(".custom-el[data-element-id]")).find(
            (node) => node.getAttribute("data-element-id") === id && node.dataset.elementParent,
          ) || null;
        const selectedIds = new Set(
          selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : [],
        );
        const resizeDirs = [
          ["nw", "corner nw"], ["ne", "corner ne"], ["se", "corner se"], ["sw", "corner sw"],
          ["n", "edge n"], ["s", "edge s"], ["e", "edge e"], ["w", "edge w"],
        ];
        const createElementFrame = (el, key, box, parentDom, locked) => {
          const frame = doc.createElement("div");
          frame.className = `layout-frame layout-frame-element${locked ? " is-locked" : ""}`;
          frame.setAttribute("data-layout-frame", key);
          frame.setAttribute("data-layout-element-frame", el.id);
          frame.setAttribute("data-layout-label", locked ? `${elementLabel(el)} · ${localize("Bloqueado")}` : elementLabel(el));
          frame.setAttribute("style", frameStyleFor(box));
          if (selectedIds.has(el.id)) frame.classList.add("is-selected");
          if (!locked) {
            for (const [dir, cls] of resizeDirs) {
              const handle = doc.createElement("span");
              handle.className = `layout-resize-handle ${cls}`;
              handle.dataset.layoutResize = key;
              handle.dataset.layoutDir = dir;
              handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
              frame.appendChild(handle);
            }
          }
          parentDom.appendChild(frame);
          frameByType.set(key, frame);
          layoutFrames.push(frame);
        };
        const customLayerEl = canvasEl.querySelector(".custom-el-layer");
        const rootElements = (draft.value?.elements || []).filter(
          (el) => el && typeof el === "object" && el.enabled !== false && !el.parent_id && el.id,
        );
        for (const el of rootElements) {
          const dom = findRootDom(el.id);
          if (!dom) continue;
          const key = `el:${el.id}`;
          const box = {
            x: Math.max(0, Number(el.x_mm) || 0),
            y: Math.max(0, Number(el.y_mm) || 0),
            w: Math.max(1, Number(el.w_mm) || 1),
            h: Math.max(0.5, Number(el.h_mm) || 0.5),
          };
          box.w = Math.max(1, Math.min(box.w, a4ContentWidthMm));
          box.h = Math.max(0.5, Math.min(box.h, a4ContentHeightMm));
          box.x = Math.max(0, Math.min(box.x, Math.max(0, a4ContentWidthMm - box.w)));
          box.y = Math.max(0, Math.min(box.y, Math.max(0, a4ContentHeightMm - box.h)));
          elementDomByKey.set(key, dom);
          boxByType.set(key, box);
          elementScopeByKey.set(key, "__page__");
          // 根元素帧挂在自由元素层内，确保与子元素一起高于区块边框与缩放手柄。
          createElementFrame(el, key, box, customLayerEl || canvasEl, isElementLocked(el));
          // 自由容器的子元素：frame 挂到 .custom-el-body 内，坐标使用容器内部 mm 空间。
          if (el.type === "group" && (el.group_layout || "free") === "free") {
            const bounds = elementBoundsFor(el);
            const childElements = (draft.value?.elements || []).filter(
              (item) => item && item.parent_id === el.id && item.enabled !== false && item.id,
            );
            for (const child of childElements) {
              const childDom = findChildDom(dom, child.id);
              if (!childDom || !childDom.parentElement) continue;
              const childKey = `el:${child.id}`;
              const cbox = {
                x: Math.max(0, Number(child.x_mm) || 0),
                y: Math.max(0, Number(child.y_mm) || 0),
                w: Math.max(1, Number(child.w_mm) || 1),
                h: Math.max(0.5, Number(child.h_mm) || 0.5),
              };
              cbox.w = Math.max(1, Math.min(cbox.w, bounds.w));
              cbox.h = Math.max(0.5, Math.min(cbox.h, bounds.h));
              cbox.x = Math.max(0, Math.min(cbox.x, Math.max(0, bounds.w - cbox.w)));
              cbox.y = Math.max(0, Math.min(cbox.y, Math.max(0, bounds.h - cbox.h)));
              elementDomByKey.set(childKey, childDom);
              boxByType.set(childKey, cbox);
              elementScopeByKey.set(childKey, el.id);
              createElementFrame(child, childKey, cbox, childDom.parentElement, isElementLocked(child));
            }
          }
        }
        guideV = doc.createElement("div");
        guideV.className = "layout-guide v";
        guideV.setAttribute("data-layout-guide", "v");
        guideH = doc.createElement("div");
        guideH.className = "layout-guide h";
        guideH.setAttribute("data-layout-guide", "h");
        canvasEl.appendChild(guideV);
        canvasEl.appendChild(guideH);
        marqueeEl = doc.createElement("div");
        marqueeEl.className = "layout-marquee";
        marqueeEl.style.cssText =
          "position:absolute;display:none;border:1px dashed #2563eb;background:rgba(37,99,235,0.08);z-index:41;pointer-events:none;box-sizing:border-box;";
        canvasEl.appendChild(marqueeEl);
        layoutFrames.push(guideV, guideH, marqueeEl);
        updateOverlap();
      }

      const syncSelectionDom = (ids) => {
        const active = new Set((ids || []).map((id) => `el:${id}`));
        for (const [k, f] of frameByType) {
          if (k.startsWith("el:")) f.classList.toggle("is-selected", active.has(k));
          else if (active.size) f.classList.remove("is-selected");
        }
      };
      syncLayoutSelection = syncSelectionDom;
      setSyncLayoutSelection(syncSelectionDom);
      setApplyElementNudgeDom((moves) => {
        for (const move of moves) {
          const key = `el:${move.el.id}`;
          const box = { x: move.x, y: move.y, w: move.w, h: move.h };
          const dom = elementDomByKey.get(key);
          if (dom) {
            dom.style.left = `${box.x}mm`;
            dom.style.top = `${box.y}mm`;
          }
          const frame = frameByType.get(key);
          if (frame) frame.setAttribute("style", frameStyleFor(box));
          if (boxByType.has(key)) boxByType.set(key, { ...box });
        }
        updateOverlap();
      });

      const startMarquee = (startEvent) => {
        if (!marqueeEl || !canvasEl) return;
        const rect = canvasEl.getBoundingClientRect();
        const additive = Boolean(startEvent.shiftKey || startEvent.metaKey || startEvent.ctrlKey);
        const baseIds = additive ? [...selectedElementIds.value] : [];
        const clampX = (px) => Math.max(0, Math.min(a4ContentWidthMm, (px - rect.left) * mmPerPx));
        const clampY = (px) => Math.max(0, Math.min(a4ContentHeightMm, (px - rect.top) * mmPerPx));
        const startX = clampX(startEvent.clientX);
        const startY = clampY(startEvent.clientY);
        let active = false;
        const boxEl = marqueeEl;
        const move = (ev) => {
          const cx = clampX(ev.clientX);
          const cy = clampY(ev.clientY);
          if (!active && Math.hypot(ev.clientX - startEvent.clientX, ev.clientY - startEvent.clientY) < 3) return;
          active = true;
          doc.body.classList.add("is-layout-dragging");
          hideGuides();
          boxEl.style.display = "block";
          boxEl.style.left = `${Math.min(startX, cx)}mm`;
          boxEl.style.top = `${Math.min(startY, cy)}mm`;
          boxEl.style.width = `${Math.abs(cx - startX)}mm`;
          boxEl.style.height = `${Math.abs(cy - startY)}mm`;
        };
        const finish = (ev) => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          boxEl.style.display = "none";
          doc.body.classList.remove("is-layout-dragging");
          if (!active) {
            if (!additive) {
              selectedLayoutBlock.value = "";
              clearElementSelection();
            }
            return;
          }
          active = false;
          if (!ev || typeof ev.clientX !== "number" || typeof ev.clientY !== "number") return;
          const endX = clampX(ev.clientX);
          const endY = clampY(ev.clientY);
          const mx1 = Math.min(startX, endX);
          const my1 = Math.min(startY, endY);
          const mx2 = Math.max(startX, endX);
          const my2 = Math.max(startY, endY);
          if (mx2 - mx1 < 1 && my2 - my1 < 1) return;
          const hits = [];
          for (const [key, b] of boxByType) {
            if (!key.startsWith("el:")) continue;
            if ((elementScopeByKey.get(key) || "__page__") !== "__page__") continue;
            if (!frameByType.has(key)) continue;
            const elId = key.slice(3);
            const el = elementList.value.find((item) => item && item.id === elId);
            if (!el || el.parent_id) continue;
            if (b.x < mx2 && b.x + b.w > mx1 && b.y < my2 && b.y + b.h > my1) hits.push(elId);
          }
          const merged = [...baseIds];
          for (const id of hits) if (!merged.includes(id)) merged.push(id);
          if (merged.length) {
            selectedLayoutBlock.value = "";
            setElementSelection(merged, hits[hits.length - 1] || merged[merged.length - 1]);
            activateElementLayout();
          } else if (!additive) {
            selectedLayoutBlock.value = "";
            clearElementSelection();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      const onLayoutPointerDown = (e) => {
        if (e.button !== 0) return;
        const handle = e.target?.closest?.(".layout-resize-handle");
        const blockEl = e.target?.closest?.("[data-block-type]");
        const clickedCustom = e.target?.closest?.(".custom-el[data-element-id]");
        // 区块通常铺满页面，按住 Shift 拖动可直接框选元素，避免与区块拖动冲突。
        if (!isLabel && e.shiftKey && !handle && !clickedCustom && canvasEl) {
          e.preventDefault();
          e.stopPropagation();
          startMarquee(e);
          return;
        }
        let type = handle?.dataset?.layoutResize || blockEl?.getAttribute?.("data-block-type") || "";
        if (!type && clickedCustom && !isLabel) {
          const clickedId = clickedCustom.getAttribute("data-element-id") || "";
          if (clickedId && frameByType.has(`el:${clickedId}`)) {
            type = `el:${clickedId}`;
          } else if (clickedId) {
            e.preventDefault();
            e.stopPropagation();
            selectElement(clickedId, e);
            return;
          }
        }
        if (!type) {
          if (!isLabel && canvasEl && e.target && !e.target.closest?.(".custom-el[data-element-id]")) {
            e.preventDefault();
            e.stopPropagation();
            startMarquee(e);
          }
          return;
        }
        const isElementTarget = type.startsWith("el:");
        if (isElementTarget) {
          if (!frameByType.has(type)) return;
        } else if (!elByType.has(type)) return;
        e.preventDefault();
        e.stopPropagation();
        const additive = Boolean(e.shiftKey || e.metaKey || e.ctrlKey);
        if (isElementTarget) {
          const clickedId = type.slice(3);
          selectedLayoutBlock.value = "";
          if (additive) {
            toggleElementSelection(clickedId);
            return;
          }
          if (!selectedElementIds.value.includes(clickedId)) {
            setElementSelection([clickedId], clickedId);
          } else {
            selectedElementId.value = clickedId;
            syncLayoutSelection?.(selectedElementIds.value);
          }
          for (const [k, f] of frameByType) if (!k.startsWith("el:")) f.classList.remove("is-selected");
        } else if (!isLabel) {
          selectedLayoutBlock.value = type;
          clearElementSelection();
          for (const [k, f] of frameByType) if (!k.startsWith("el:")) f.classList.toggle("is-selected", k === type);
        }
        let dragKeys = [];
        if (isElementTarget) {
          const clickedEl = elementList.value.find((el) => el && el.id === type.slice(3));
          if (isElementLocked(clickedEl)) {
            hideLayoutTip();
            hideGuides();
            return;
          }
          const resizeMode = Boolean(handle?.dataset?.layoutDir);
          if (resizeMode) {
            dragKeys = [type];
          } else {
            const selectedIdsNow = selectedElementIds.value.includes(type.slice(3))
              ? selectedElementIds.value
              : [type.slice(3)];
            dragKeys = selectedIdsNow
              .map((id) => `el:${id}`)
              .filter((key) => frameByType.has(key) && boxByType.has(key) && elementDomByKey.has(key))
              .filter((key) => {
                const el = elementList.value.find((item) => item && item.id === key.slice(3));
                return el && !isElementLocked(el);
              })
              .filter((key) => {
                const el = elementList.value.find((item) => item && item.id === key.slice(3));
                return !(el && el.parent_id && selectedIdsNow.includes(el.parent_id));
              });
            if (!dragKeys.includes(type)) return;
          }
        }
        const now = Date.now();
        if (
          !isElementTarget &&
          lastLayoutTap.type === type &&
          now - lastLayoutTap.at < 350 &&
          Math.hypot(e.clientX - lastLayoutTap.x, e.clientY - lastLayoutTap.y) < 6
        ) {
          lastLayoutTap = { type: "", at: 0, x: 0, y: 0 };
          hideLayoutTip();
          hideGuides();
          restoreLayoutBlock(type);
          return;
        }
        lastLayoutTap = { type, at: now, x: e.clientX, y: e.clientY };
        const frame = frameByType.get(type);
        const current = boxByType.get(type);
        if (!frame || !current) return;
        const startBox = { ...current };
        const startX = e.clientX;
        const startY = e.clientY;
        const resizeDir = handle?.dataset?.layoutDir || "";
        const isResize = Boolean(resizeDir);
        const dirN = resizeDir.includes("n");
        const dirS = resizeDir.includes("s");
        const dirE = resizeDir.includes("e");
        const dirW = resizeDir.includes("w");
        const dragStarts = new Map();
        if (isElementTarget && !isResize) {
          for (const key of dragKeys) {
            const b = boxByType.get(key);
            const el = elementList.value.find((item) => item && item.id === key.slice(3));
            if (!b || !el) continue;
            dragStarts.set(key, { box: { ...b }, bounds: elementBoundsFor(el) });
          }
        }
        const primaryBounds = isElementTarget
          ? dragStarts.get(type)?.bounds || elementBoundsFor(elementList.value.find((item) => item && item.id === type.slice(3)))
          : { w: a4ContentWidthMm, h: a4ContentHeightMm };
        const primaryScope = isElementTarget ? elementScopeByKey.get(type) || "__page__" : "__page__";
        const min = minSizeFor(type);
        const limitText = localize(primaryScope === "__page__" ? "Límite de página" : "Límite del contenedor");
        const overlapText = localize("Superpuesto");
        const box = { ...startBox };
        let active = false;

        const move = (ev) => {
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (!active && Math.hypot(dx, dy) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            frame.classList.add("is-active");
            doc.body.classList.add("is-layout-dragging");
          }
          const dxMm = dx * mmPerPx;
          const dyMm = dy * mmPerPx;
          if (isElementTarget) {
            let wasClamped = false;
            const minEl = { w: 1, h: 0.5 };
            const boundsW = primaryBounds.w;
            const boundsH = primaryBounds.h;
            const targets = ev.altKey ? { xs: [], ys: [] } : snapTargetsFor(isResize ? [type] : dragKeys, primaryScope);
            let snappedX = null;
            let snappedY = null;
            const snapEdge = (value, anchor, axis, minValue, maxValue) => {
              const hit = snapAxis([anchor], targets[axis]);
              if (!hit) return value;
              const next = roundLayoutHalf(value + hit.delta);
              if (next < minValue - 0.001 || next > maxValue + 0.001) return value;
              if (axis === "xs") snappedX = hit.target;
              else snappedY = hit.target;
              return next;
            };
            const applyBox = (key, targetBox) => {
              const elId = key.slice(3);
              const elObj = elementList.value.find((el) => el && el.id === elId);
              if (elObj) {
                elObj.x_mm = targetBox.x;
                elObj.y_mm = targetBox.y;
                elObj.w_mm = targetBox.w;
                elObj.h_mm = targetBox.h;
              }
              const dom = elementDomByKey.get(key);
              if (dom) {
                dom.style.left = `${targetBox.x}mm`;
                dom.style.top = `${targetBox.y}mm`;
                dom.style.width = `${targetBox.w}mm`;
                dom.style.height = `${targetBox.h}mm`;
              }
              const targetFrame = frameByType.get(key) || frame;
              targetFrame.setAttribute("style", frameStyleFor(targetBox));
              boxByType.set(key, { ...targetBox });
            };
            if (isResize) {
              const rightEdge = startBox.x + startBox.w;
              const bottomEdge = startBox.y + startBox.h;
              box.x = startBox.x;
              box.y = startBox.y;
              box.w = startBox.w;
              box.h = startBox.h;
              if (dirW) {
                const rawX = startBox.x + dxMm;
                if (rawX < 0) wasClamped = true;
                let nextX = Math.max(0, Math.min(rightEdge - minEl.w, roundLayoutHalf(rawX)));
                nextX = snapEdge(nextX, nextX, "xs", 0, rightEdge - minEl.w);
                box.x = nextX;
                box.w = rightEdge - nextX;
              } else if (dirE) {
                const maxW = Math.max(minEl.w, boundsW - startBox.x);
                const rawW = startBox.w + dxMm;
                if (rawW < minEl.w || rawW > maxW) wasClamped = true;
                let nextW = Math.max(minEl.w, Math.min(maxW, roundLayoutHalf(rawW)));
                nextW = snapEdge(nextW, startBox.x + nextW, "xs", minEl.w, maxW);
                box.w = nextW;
              }
              if (dirN) {
                const rawY = startBox.y + dyMm;
                if (rawY < 0) wasClamped = true;
                let nextY = Math.max(0, Math.min(bottomEdge - minEl.h, roundLayoutHalf(rawY)));
                nextY = snapEdge(nextY, nextY, "ys", 0, bottomEdge - minEl.h);
                box.y = nextY;
                box.h = bottomEdge - nextY;
              } else if (dirS) {
                const maxH = Math.max(minEl.h, boundsH - startBox.y);
                const rawH = startBox.h + dyMm;
                if (rawH < minEl.h || rawH > maxH) wasClamped = true;
                let nextH = Math.max(minEl.h, Math.min(maxH, roundLayoutHalf(rawH)));
                nextH = snapEdge(nextH, startBox.y + nextH, "ys", minEl.h, maxH);
                box.h = nextH;
              }
              applyBox(type, box);
            } else {
              const maxX = Math.max(0, boundsW - startBox.w);
              const maxY = Math.max(0, boundsH - startBox.h);
              const rawX = startBox.x + dxMm;
              const rawY = startBox.y + dyMm;
              if (rawX < 0 || rawX > maxX) wasClamped = true;
              if (rawY < 0 || rawY > maxY) wasClamped = true;
              let nextX = Math.max(0, Math.min(maxX, roundLayoutHalf(rawX)));
              let nextY = Math.max(0, Math.min(maxY, roundLayoutHalf(rawY)));
              const hitX = snapAxis([nextX, nextX + startBox.w / 2, nextX + startBox.w], targets.xs);
              if (hitX) {
                const candidate = roundLayoutHalf(nextX + hitX.delta);
                if (candidate >= 0 && candidate <= maxX) {
                  nextX = candidate;
                  snappedX = hitX.target;
                }
              }
              const hitY = snapAxis([nextY, nextY + startBox.h / 2, nextY + startBox.h], targets.ys);
              if (hitY) {
                const candidate = roundLayoutHalf(nextY + hitY.delta);
                if (candidate >= 0 && candidate <= maxY) {
                  nextY = candidate;
                  snappedY = hitY.target;
                }
              }
              box.x = nextX;
              box.y = nextY;
              box.w = startBox.w;
              box.h = startBox.h;
              const deltaX = box.x - startBox.x;
              const deltaY = box.y - startBox.y;
              if (dragStarts.size > 1) {
                for (const [key, start] of dragStarts) {
                  if (key === type) {
                    applyBox(type, box);
                    continue;
                  }
                  const maxTX = Math.max(0, start.bounds.w - start.box.w);
                  const maxTY = Math.max(0, start.bounds.h - start.box.h);
                  const moved = {
                    w: start.box.w,
                    h: start.box.h,
                    x: Math.max(0, Math.min(maxTX, roundLayoutHalf(start.box.x + deltaX))),
                    y: Math.max(0, Math.min(maxTY, roundLayoutHalf(start.box.y + deltaY))),
                  };
                  applyBox(key, moved);
                }
              } else {
                applyBox(type, box);
              }
            }
            if (primaryScope === "__page__") showGuides(snappedX, snappedY);
            else hideGuides();
            const suffix = wasClamped ? ` · ${limitText}` : "";
            if (isResize) showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm${suffix}`);
            else {
              const countText = dragStarts.size > 1 ? ` · ${dragStarts.size}` : "";
              showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm${countText}${suffix}`);
            }
            return;
          }
          if (isLabel) {
            if (isResize) {
              let nextX = startBox.x;
              let nextY = startBox.y;
              let nextW = startBox.w;
              let nextH = startBox.h;
              if (dirE) nextW = Math.max(min.w, Math.min(paperW - startBox.x, roundLayoutHalf(startBox.w + dxMm)));
              if (dirS) nextH = Math.max(min.h, Math.min(paperH - startBox.y, roundLayoutHalf(startBox.h + dyMm)));
              if (dirW) {
                const right = startBox.x + startBox.w;
                nextX = Math.max(0, Math.min(right - min.w, roundLayoutHalf(startBox.x + dxMm)));
                nextW = right - nextX;
              }
              if (dirN) {
                const bottom = startBox.y + startBox.h;
                nextY = Math.max(0, Math.min(bottom - min.h, roundLayoutHalf(startBox.y + dyMm)));
                nextH = bottom - nextY;
              }
              box.x = roundLayoutHalf(nextX);
              box.y = roundLayoutHalf(nextY);
              box.w = roundLayoutHalf(nextW);
              box.h = roundLayoutHalf(nextH);
              saveLabelLayoutBox(type, box);
              applyBlockDom(type, box);
              showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm`);
            } else {
              box.x = Math.max(0, Math.min(paperW - startBox.w, roundLayoutHalf(startBox.x + dxMm)));
              box.y = Math.max(0, Math.min(paperH - startBox.h, roundLayoutHalf(startBox.y + dyMm)));
              saveLabelLayoutBox(type, box);
              applyBlockDom(type, box);
              showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm`);
            }
            return;
          }
          const targets = ev.altKey ? { xs: [], ys: [] } : snapTargetsFor(type);
          let snappedX = null;
          let snappedY = null;
          let clamped = false;
          if (isResize) {
            const rightEdge = startBox.x + startBox.w;
            const bottomEdge = startBox.y + startBox.h;
            box.x = startBox.x;
            box.y = startBox.y;
            box.w = startBox.w;
            box.h = startBox.h;
            if (dirW) {
              const rawX = startBox.x + dxMm;
              if (rawX < 0) clamped = true;
              let nextX = Math.max(0, Math.min(rightEdge - min.w, roundLayoutHalf(rawX)));
              const sx = snapAxis([nextX], targets.xs);
              if (sx) {
                nextX = Math.max(0, Math.min(rightEdge - min.w, roundLayoutHalf(nextX + sx.delta)));
                snappedX = sx.target;
              }
              box.x = nextX;
              box.w = rightEdge - nextX;
            } else if (dirE) {
              const maxW = Math.max(min.w, a4ContentWidthMm - startBox.x);
              const rawW = startBox.w + dxMm;
              if (rawW < min.w || rawW > maxW) clamped = true;
              let nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(rawW)));
              const sx = snapAxis([startBox.x + nextW], targets.xs);
              if (sx) {
                nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(nextW + sx.delta)));
                snappedX = sx.target;
              }
              box.w = nextW;
            }
            if (dirN) {
              const rawY = startBox.y + dyMm;
              if (rawY < 0) clamped = true;
              let nextY = Math.max(0, Math.min(bottomEdge - min.h, roundLayoutHalf(rawY)));
              const sy = snapAxis([nextY], targets.ys);
              if (sy) {
                nextY = Math.max(0, Math.min(bottomEdge - min.h, roundLayoutHalf(nextY + sy.delta)));
                snappedY = sy.target;
              }
              box.y = nextY;
              box.h = bottomEdge - nextY;
            } else if (dirS) {
              const maxH = Math.max(min.h, a4ContentHeightMm - startBox.y);
              const rawH = startBox.h + dyMm;
              if (rawH < min.h || rawH > maxH) clamped = true;
              let nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(rawH)));
              const sy = snapAxis([startBox.y + nextH], targets.ys);
              if (sy) {
                nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(nextH + sy.delta)));
                snappedY = sy.target;
              }
              box.h = nextH;
            }
          } else {
            const maxX = Math.max(0, a4ContentWidthMm - startBox.w);
            const maxY = Math.max(0, a4ContentHeightMm - startBox.h);
            const rawX = startBox.x + dxMm;
            const rawY = startBox.y + dyMm;
            if (rawX < 0 || rawX > maxX) clamped = true;
            if (rawY < 0 || rawY > maxY) clamped = true;
            let nextX = roundLayoutHalf(rawX);
            let nextY = roundLayoutHalf(rawY);
            const sx = snapAxis([nextX, nextX + startBox.w / 2, nextX + startBox.w], targets.xs);
            if (sx) {
              nextX = roundLayoutHalf(nextX + sx.delta);
              snappedX = sx.target;
            }
            const sy = snapAxis([nextY, nextY + startBox.h / 2, nextY + startBox.h], targets.ys);
            if (sy) {
              nextY = roundLayoutHalf(nextY + sy.delta);
              snappedY = sy.target;
            }
            box.x = Math.max(0, Math.min(maxX, nextX));
            box.y = Math.max(0, Math.min(maxY, nextY));
            box.w = startBox.w;
            box.h = startBox.h;
            if (box.x !== nextX || box.y !== nextY) clamped = true;
          }
          showGuides(snappedX, snappedY);
          saveA4LayoutBox(type, box);
          applyBlockDom(type, box);
          const overlapping = updateOverlap();
          const suffixParts = [];
          if (clamped) suffixParts.push(limitText);
          if (overlapping.has(type)) suffixParts.push(overlapText);
          const suffix = suffixParts.length ? ` · ${suffixParts.join(" · ")}` : "";
          if (isResize) {
            showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm${suffix}`);
          } else {
            showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm${suffix}`);
          }
        };
        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          frame.classList.remove("is-active");
          doc.body.classList.remove("is-layout-dragging");
          hideLayoutTip();
          hideGuides();
          activeLayout = null;
          if (!isLabel) updateOverlap();
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        activeLayout = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          frame.classList.remove("is-active");
          doc.body.classList.remove("is-layout-dragging");
          hideLayoutTip();
          hideGuides();
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      doc.addEventListener("pointerdown", onLayoutPointerDown);
      activeLayoutCleanup = () => {
        try {
          activeLayout?.();
          activeLayout = null;
          layoutTip?.remove();
          layoutTip = null;
          marqueeEl?.remove();
          marqueeEl = null;
          doc.body.classList.remove("is-layout-editing", "is-layout-dragging");
          doc.removeEventListener("pointerdown", onLayoutPointerDown);
          for (const item of layoutFrames) item.remove();
          layoutFrames.length = 0;
          frameByType.clear();
          boxByType.clear();
          elementDomByKey.clear();
          elementScopeByKey.clear();
          layoutOverlap.value = 0;
          syncLayoutSelection = null;
          setSyncLayoutSelection(null);
          setApplyElementNudgeDom(null);
        } catch {
          /* iframe 已销毁 */
        }
      };
    }
  }

  return activeLayoutCleanup;
}
