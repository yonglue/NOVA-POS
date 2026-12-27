import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { useBlockLayout } from "./useBlockLayout";

function makeBlockLayoutHarness() {
  const draft = ref({
    blocks: [
      { type: "header", enabled: true, options: {} },
      { type: "items", enabled: true, options: { columns: [] } },
      { type: "totals", enabled: true, options: {} },
    ],
  });
  const meta = ref({
    table_columns: {
      sales_order: [
        { key: "name", show_key: "show_name", label_key: "label_name" },
        { key: "qty", show_key: "show_qty", label_key: "label_qty" },
      ],
    },
  });
  const blockDefs = ref({
    header: { label: "Encabezado", options: { title: { default: "Título" } } },
    totals: { label: "Totales", options: {} },
  });
  const tableColumnDefs = ref([
    { key: "name", show_key: "show_name", label_key: "label_name" },
    { key: "qty", show_key: "show_qty", label_key: "label_qty" },
  ]);
  const ctx = {
    draft,
    current: ref({ doc_type: "sales_order" }),
    meta,
    blockDefs,
    tableColumnDefs,
    dragIndex: ref(-1),
    dragOverIndex: ref(-1),
    openBlocks: ref({}),
    columnDragKey: ref(""),
    columnDropKey: ref(""),
  };
  return { ctx, ...ctx, blocks: useBlockLayout(ctx) };
}

describe("useBlockLayout", () => {
  it("reorders blocks by drag, buttons, and toggles expansion", () => {
    const { blocks, draft, openBlocks, dragOverIndex, columnDragKey, columnDropKey } = makeBlockLayoutHarness();

    blocks.onDragStart(0, {});
    blocks.onDragOver(2);
    expect(dragOverIndex.value).toBe(2);
    blocks.onDrop(2);
    expect(draft.value.blocks.map((block) => block.type)).toEqual(["items", "totals", "header"]);

    blocks.moveBlock(2, -1);
    expect(draft.value.blocks.map((block) => block.type)).toEqual(["items", "header", "totals"]);

    blocks.toggleBlock("header");
    expect(openBlocks.value.header).toBe(true);
  });

  it("normalizes columns, syncs visibility/labels, and reorders columns", () => {
    const { blocks, draft, current, columnDragKey, columnDropKey } = makeBlockLayoutHarness();
    const body = draft.value;
    blocks.ensureBodyColumns(body, current.value.doc_type);
    const items = body.blocks.find((block) => block.type === "items");
    expect(items.options.columns.map((col) => col.key)).toEqual(["name", "qty"]);

    const [nameCol, qtyCol] = items.options.columns;
    blocks.setColumnVisible(items, nameCol, false);
    expect(nameCol.visible).toBe(false);
    expect(items.options.show_name).toBe(false);

    blocks.setColumnLabel(items, qtyCol, "Cantidad");
    expect(items.options.label_qty).toBe("Cantidad");

    blocks.onColumnDragStart("name", {});
    expect(columnDragKey.value).toBe("name");
    blocks.onColumnDragOver("qty", {});
    expect(columnDropKey.value).toBe("qty");
    blocks.onColumnDrop(items, "qty");
    expect(items.options.columns.map((col) => col.key)).toEqual(["qty", "name"]);
    expect(columnDragKey.value).toBe("");
  });
});