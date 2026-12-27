import { computed } from "vue";

/**
 * Manages block ordering/expansion and `items` table column configuration
 * for the active template draft.
 */
export function useBlockLayout({
  draft,
  current,
  meta,
  blockDefs,
  tableColumnDefs,
  dragIndex,
  dragOverIndex,
  openBlocks,
  columnDragKey,
  columnDropKey,
}) {
  function onDragStart(index, event) {
    dragIndex.value = index;
    try {
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", String(index));
    } catch {
      /* 某些环境不支持 dataTransfer，忽略 */
    }
  }

  function onDragOver(index) {
    if (dragIndex.value >= 0) dragOverIndex.value = index;
  }

  function resetDrag() {
    dragIndex.value = -1;
    dragOverIndex.value = -1;
  }

  function onDrop(index) {
    const from = dragIndex.value;
    resetDrag();
    if (!draft.value || from < 0 || from === index) return;
    const list = draft.value.blocks;
    if (from >= list.length || index >= list.length) return;
    const [moved] = list.splice(from, 1);
    list.splice(index, 0, moved);
  }

  function toggleBlock(type) {
    openBlocks.value = { ...openBlocks.value, [type]: !openBlocks.value[type] };
  }

  const blockLabel = (type) => blockDefs.value[type]?.label || type;
  const blockOptions = (type) =>
    Object.entries(blockDefs.value[type]?.options || {}).map(([key, spec]) => ({ key, ...spec }));

  /** 只要有任一区块展开着，就显示「全部收起」；全部收起时点一下则全部展开。 */
  const anyBlockOpen = computed(() => {
    if (!draft.value) return false;
    return draft.value.blocks.some(
      (b) => b.enabled && openBlocks.value[b.type] === true && blockOptions(b.type).length > 0,
    );
  });

  function toggleAllBlocks() {
    if (!draft.value) return;
    const open = !anyBlockOpen.value;
    const next = {};
    for (const block of draft.value.blocks) next[block.type] = open;
    openBlocks.value = next;
  }

  const genericBlockOptions = (type) => {
    const legacyKeys = new Set(
      tableColumnDefs.value.flatMap((def) => [def.show_key, def.label_key].filter(Boolean)),
    );
    return blockOptions(type).filter((opt) => opt.type !== "columns" && !legacyKeys.has(opt.key));
  };

  const columnDefFor = (key) =>
    tableColumnDefs.value.find((def) => def.key === key) || { key, label: key };
  const blockColumnEntries = (block) =>
    Array.isArray(block?.options?.columns) ? block.options.columns : [];
  const columnVisible = (block, col) => {
    if (col.visible === false) return false;
    const showKey = columnDefFor(col.key).show_key;
    if (showKey && block.options?.[showKey] === false) return false;
    return true;
  };

  function setColumnVisible(block, col, checked) {
    col.visible = Boolean(checked);
    const showKey = columnDefFor(col.key).show_key;
    if (showKey) block.options[showKey] = Boolean(checked);
  }

  function setColumnLabel(block, col, value) {
    col.label = String(value || "").slice(0, 30);
    const labelKey = columnDefFor(col.key).label_key;
    if (labelKey) block.options[labelKey] = col.label;
  }

  function defaultColumnsFor(docType) {
    const defs = meta.value?.table_columns?.[docType] || [];
    return defs.map((def) => ({ key: def.key, visible: true, width: 0, align: "auto", label: "" }));
  }

  function ensureBodyColumns(body, docType) {
    const defs = meta.value?.table_columns?.[docType] || [];
    if (!body || !defs.length) return;
    const items = (body.blocks || []).find((block) => block && block.type === "items");
    if (!items) return;
    const opts = items.options || (items.options = {});
    const raw = Array.isArray(opts.columns) ? opts.columns : [];
    const byKey = new Map();
    for (const entry of raw) {
      if (entry && typeof entry === "object" && defs.some((def) => def.key === entry.key)) {
        byKey.set(entry.key, { ...entry });
      }
    }
    const next = [];
    for (const def of defs) {
      const legacyVisible = def.show_key && opts[def.show_key] === false ? false : true;
      const legacyLabel = def.label_key ? String(opts[def.label_key] || "").trim() : "";
      const existing = byKey.get(def.key);
      if (existing) {
        next.push({
          key: def.key,
          visible: existing.visible !== false && legacyVisible,
          width: Math.max(0, Math.min(60, Number(existing.width) || 0)),
          align: ["auto", "left", "center", "right"].includes(existing.align) ? existing.align : "auto",
          label: String(existing.label || legacyLabel || "").trim().slice(0, 30),
        });
      } else {
        next.push({
          key: def.key,
          visible: legacyVisible,
          width: 0,
          align: "auto",
          label: legacyLabel,
        });
      }
    }
    opts.columns = next;
  }

  function onColumnDragStart(key, event) {
    columnDragKey.value = key;
    columnDropKey.value = "";
    if (event?.dataTransfer) {
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", key);
    }
  }

  function onColumnDragOver(key, event) {
    event?.preventDefault?.();
    columnDropKey.value = key;
  }

  function resetColumnDrag() {
    columnDragKey.value = "";
    columnDropKey.value = "";
  }

  function onColumnDrop(block, targetKey) {
    const list = block?.options?.columns;
    if (!Array.isArray(list) || !columnDragKey.value) return;
    const from = list.findIndex((entry) => entry.key === columnDragKey.value);
    const to = list.findIndex((entry) => entry.key === targetKey);
    if (from < 0 || to < 0 || from === to) {
      resetColumnDrag();
      return;
    }
    const [moved] = list.splice(from, 1);
    list.splice(to, 0, moved);
    resetColumnDrag();
  }

  function resetBlock(block) {
    const specs = blockDefs.value[block.type]?.options || {};
    const next = {};
    for (const [key, spec] of Object.entries(specs)) {
      next[key] = JSON.parse(JSON.stringify(spec.default));
    }
    if (block.type === "items" && tableColumnDefs.value.length) {
      next.columns = defaultColumnsFor(current.value?.doc_type);
    }
    block.options = next;
  }

  function moveBlock(index, delta) {
    if (!draft.value) return;
    const to = index + delta;
    const list = draft.value.blocks;
    if (to < 0 || to >= list.length) return;
    [list[index], list[to]] = [list[to], list[index]];
  }

  return {
    onDragStart,
    onDragOver,
    resetDrag,
    onDrop,
    toggleBlock,
    anyBlockOpen,
    toggleAllBlocks,
    blockLabel,
    blockOptions,
    genericBlockOptions,
    columnDefFor,
    blockColumnEntries,
    columnVisible,
    setColumnVisible,
    setColumnLabel,
    defaultColumnsFor,
    ensureBodyColumns,
    onColumnDragStart,
    onColumnDragOver,
    onColumnDrop,
    resetColumnDrag,
    resetBlock,
    moveBlock,
  };
}
