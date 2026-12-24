import { mount, flushPromises } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import BulkCreateProductsModal from "./BulkCreateProductsModal.vue";

const stubs = {
  BaseModal: {
    template: "<div><slot /><slot name=\"footer-meta\" /><slot name=\"footer\" /></div>",
  },
  AppButton: {
    inheritAttrs: false,
    template: "<button v-bind=\"$attrs\" :disabled=\"disabled\" @click=\"$emit('click')\"><slot /></button>",
    props: ["disabled"],
  },
};

const mountModal = (props = {}) =>
  mount(BulkCreateProductsModal, {
    props: {
      visible: true,
      existingParts: [{ id: 1, code: "EX-1", brand: "GENERAL", name: "Existente" }],
      ...props,
    },
    global: { mocks: { $tv: (value) => value }, stubs },
  });

describe("BulkCreateProductsModal", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("marks existing pairs as skipped, blocks invalid rows and submits ready rows", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        created: [{ id: 2, code: "NEW-1", name: "Nuevo", brand: "GENERAL", stock: 0 }],
        skipped: [{ row: 2, code: "EX-1", brand: "GENERAL", reason: "existing" }],
        created_count: 1,
        skipped_count: 1,
      }),
    });
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mountModal({
      initialRows: [
        {
          code: "NEW-1",
          name: "Nuevo",
          brand: "GENERAL",
          category: "Filtros",
          base_unit: "Unidad",
          packaging_unit: "Caja",
          packaging_qty: 6,
          price: 10,
          cost_price: 5,
          tax_rate: 0.16,
        },
        { code: "EX-1", name: "Existente", brand: "general", price: 3, cost_price: 1 },
        { code: "", name: "Sin código", price: 3, cost_price: 1 },
      ],
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Listo");
    expect(wrapper.text()).toContain("Ya existe");
    expect(wrapper.text()).toContain("Falta código");

    let submit = wrapper.get('[data-testid="bulk-create-submit"]');
    expect(submit.attributes("disabled")).toBeDefined();
    await wrapper.get('[data-testid="bulk-remove-2"]').trigger("click");
    await flushPromises();
    submit = wrapper.get('[data-testid="bulk-create-submit"]');
    expect(submit.attributes("disabled")).toBeUndefined();
    await submit.trigger("click");
    await flushPromises();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/parts/bulk");
    expect(options.method).toBe("POST");
    const payload = JSON.parse(options.body);
    expect(payload.items).toHaveLength(2);
    expect(payload.items[0]).toMatchObject({
      code: "NEW-1",
      name: "Nuevo",
      brand: "GENERAL",
      packaging_unit: "Caja",
      packaging_qty: 6,
      price: "10.00",
      cost_price: "5.00",
      tax_rate: "0.16",
    });
    expect(payload.items[1].code).toBe("EX-1");
    expect(wrapper.emitted("created")[0][0]).toHaveLength(1);
    expect(wrapper.emitted("update:visible").at(-1)).toEqual([false]);
  });

  it("parses a pasted list and recalculates price from cost and margin", async () => {
    const wrapper = mountModal();
    await wrapper.get('[data-testid="bulk-paste-input"]').setValue(
      "Código;Descripción;Marca;Empaque;Uds. por empaque;IVA (%);Costo;Margen (%)\nP-100;Producto de ejemplo;GENÉRICA;Caja;10;16;4,20;35\nP-101;Artículo de ejemplo;GENERAL;;;;8;2,00;40"
    );
    await wrapper.get('[data-testid="bulk-paste-analyze"]').trigger("click");
    await flushPromises();
    expect(wrapper.findAll('[data-testid^="bulk-row-"]')).toHaveLength(2);
    expect(wrapper.text()).toContain("2 filas");
    expect(wrapper.text()).toContain("Listo");
    const inputs = wrapper.findAll('[data-testid="bulk-row-0"] input');
    const priceInput = inputs.find((el) => el.attributes("aria-label") === "Precio regular");
    expect(priceInput.element.value).toBe("5.67");
    expect(wrapper.get('[data-testid="bulk-create-submit"]').attributes("disabled")).toBeUndefined();
  });

  it("marks duplicate pairs inside the batch as blocking errors", async () => {
    const wrapper = mountModal({
      initialRows: [
        { code: "DUP-1", name: "Primero", brand: "GENÉRICA", price: 10, cost_price: 5 },
        { code: "dup-1", name: "Segundo", brand: "genérica", price: 11, cost_price: 5 },
      ],
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Duplicado en lote");
    expect(wrapper.get('[data-testid="bulk-create-submit"]').attributes("disabled")).toBeDefined();
  });
});
