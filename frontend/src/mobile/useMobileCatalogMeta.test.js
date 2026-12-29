import { defineComponent, ref } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { apiFetchMock } = vi.hoisted(() => ({
  apiFetchMock: vi.fn(),
}));

vi.mock("../utils/api", () => ({
  apiFetch: apiFetchMock,
}));

vi.mock("./offline", () => ({
  isMobileOnline: ref(true),
}));

import {
  MOBILE_CATEGORIES_QUERY_KEY,
  MOBILE_UNITS_QUERY_KEY,
  useMobileCatalogMeta,
} from "./useMobileCatalogMeta";

function mountCatalogMeta(enabled = true) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  let result;
  const Host = defineComponent({
    setup() {
      result = useMobileCatalogMeta(enabled);
      return () => null;
    },
  });
  const wrapper = mount(Host, {
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
    },
  });
  return { wrapper, queryClient, result };
}

describe("useMobileCatalogMeta", () => {
  beforeEach(() => {
    apiFetchMock.mockReset();
  });

  it("loads and normalizes category and unit names via vue-query", async () => {
    apiFetchMock.mockImplementation(async (url) => {
      if (url === "/api/categories") {
        return { ok: true, json: async () => [{ id: 1, name: "Frenos" }, { id: 2, name: "Filtros" }] };
      }
      if (url === "/api/units") {
        return { ok: true, json: async () => [{ id: 10, name: "Unidad", allows_decimal: false }] };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    const { result, wrapper } = mountCatalogMeta(true);
    await flushPromises();

    expect(result.categoryNames.value).toEqual(["Frenos", "Filtros"]);
    expect(result.unitNames.value).toEqual(["Unidad"]);
    expect(result.units.value).toEqual([{ id: 10, name: "Unidad", allows_decimal: false }]);
    wrapper.unmount();
  });

  it("does not fetch when disabled", async () => {
    const { wrapper } = mountCatalogMeta(false);
    await flushPromises();
    expect(apiFetchMock).not.toHaveBeenCalled();
    wrapper.unmount();
  });

  it("invalidates shared query keys", async () => {
    apiFetchMock.mockResolvedValue({ ok: true, json: async () => [] });
    const { result, queryClient, wrapper } = mountCatalogMeta(true);
    const spy = vi.spyOn(queryClient, "invalidateQueries");
    await flushPromises();

    await result.invalidateCategories();
    await result.invalidateUnits();

    expect(spy).toHaveBeenCalledWith({ queryKey: MOBILE_CATEGORIES_QUERY_KEY });
    expect(spy).toHaveBeenCalledWith({ queryKey: MOBILE_UNITS_QUERY_KEY });
    wrapper.unmount();
  });
});
