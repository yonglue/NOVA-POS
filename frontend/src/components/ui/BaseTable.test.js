import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { defineComponent } from "vue";
import BaseTable from "./BaseTable.vue";

const columns = [
  { key: "code", label: "Código", headerClass: "px-2", cellClass: "px-2" },
  { key: "name", label: "Nombre", align: "right", headerClass: "px-2", cellClass: "px-2" },
];

const rows = [
  { id: 1, code: "A1", name: "Uno" },
  { id: 2, code: "B2", name: "Dos" },
];

function mountTable(props = {}, extra = {}) {
  return mount(BaseTable, {
    props: { columns, data: rows, rowKey: "id", ...props },
    global: { mocks: { $tv: (value) => value } },
    ...extra,
  });
}

describe("BaseTable", () => {
  it("exposes rowIndex to cell slots and merges rowClass/rowAttrs", async () => {
    const Host = defineComponent({
      components: { BaseTable },
      setup: () => ({
        columns,
        rows,
        rowClass: (row) => `tint-row-${row.id}`,
        rowAttrs: (row) => ({ "data-testid": `row-${row.id}` }),
      }),
      template: `
        <BaseTable :columns="columns" :data="rows" row-key="id" :row-class="rowClass" :row-attrs="rowAttrs">
          <template #cell-code="{ row, index }"><span class="slot-code">{{ row.code }}-{{ index }}</span></template>
        </BaseTable>
      `,
    });
    const wrapper = mount(Host, { global: { mocks: { $tv: (value) => value } } });
    const codes = wrapper.findAll(".slot-code").map((el) => el.text());
    expect(codes).toEqual(["A1-0", "B2-1"]);

    const trs = wrapper.findAll("tbody tr");
    expect(trs[0].classes()).toContain("tint-row-1");
    expect(trs[1].classes()).toContain("tint-row-2");
    expect(trs[0].attributes("data-testid")).toBe("row-1");
    expect(trs[1].attributes("data-testid")).toBe("row-2");

    await trs[1].trigger("click");
    expect(wrapper.findComponent(BaseTable).emitted("row-click")[0][0]).toEqual(rows[1]);
  });

  it("keeps default scrolling and switches to fill/sticky mode when fill is set", () => {
    const plain = mountTable();
    expect(plain.find("table").classes()).not.toContain("erp-table-sticky");
    expect(plain.classes()).not.toContain("flex");

    const filled = mountTable({ fill: true, embedded: true });
    expect(filled.classes()).toContain("flex");
    expect(filled.classes()).toContain("min-h-0");
    expect(filled.find("table").classes()).toContain("erp-table-sticky");
    expect(filled.find(".overflow-x-auto").classes()).toContain("overflow-y-auto");
  });

  it("renders footer slot per column", () => {
    const Host = defineComponent({
      components: { BaseTable },
      setup: () => ({ columns, rows }),
      template: `
        <BaseTable :columns="columns" :data="rows" row-key="id">
          <template #footer="{ column }"><span v-if="column === 'code'" class="foot-code">Total</span></template>
        </BaseTable>
      `,
    });
    const wrapper = mount(Host, { global: { mocks: { $tv: (value) => value } } });
    expect(wrapper.find("tfoot").exists()).toBe(true);
    expect(wrapper.findAll("tfoot td")).toHaveLength(2);
    expect(wrapper.find(".foot-code").text()).toBe("Total");
  });
});
