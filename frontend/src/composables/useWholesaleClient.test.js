import { describe, it, expect, vi, beforeEach } from "vitest";
import { ref, nextTick } from "vue";

vi.mock("./useI18n", () => ({ localize: (s) => s }));
vi.mock("../utils/api", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, apiFetch: vi.fn() };
});

import { apiFetch } from "../utils/api";
import { useWholesaleClient } from "./useWholesaleClient";

function setup() {
  const partsList = [
    {
      id: 1,
      code: "A001",
      name: "Arroz",
      brand: "GENERAL",
      price: 10,
      mayorista_price: 8,
      mayor2_price: 6,
      packaging_qty: 1,
      stock: 20,
    },
  ];
  const props = {
    partsList,
    clientsList: [{ id: 1, name: "Cliente Base", client_type: "Regular" }],
  };
  const cartItems = ref([
    {
      code: "A001",
      brand: "GENERAL",
      quantity: 2,
      price: 10,
      unit_code: "base",
      price_tier: "Normal",
      tier_manual: false,
    },
  ]);
  const selectedIndex = ref(0);
  const lastScan = ref(null);
  const scrollToCartIndex = vi.fn();
  const cartTableRef = ref({ scrollToCartIndex });
  const pendingQuoteId = ref(null);
  const toastNotify = vi.fn();
  const client = useWholesaleClient({
    props,
    toastNotify,
    cartItems,
    selectedIndex,
    lastScan,
    cartTableRef,
    pendingQuoteId,
  });
  return {
    client,
    props,
    cartItems,
    selectedIndex,
    lastScan,
    pendingQuoteId,
    toastNotify,
    scrollToCartIndex,
  };
}

describe("useWholesaleClient", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("没有自建客户时使用父级客户列表，自建客户后优先展示自建列表", () => {
    const { client, toastNotify } = setup();
    expect(client.clientsSource.value).toEqual([{ id: 1, name: "Cliente Base", client_type: "Regular" }]);

    client.addNewClient({ id: 2, name: "Cliente Nuevo", client_type: "Mayorista" });

    expect(client.clientsSource.value[0]).toMatchObject({ id: 2, name: "Cliente Nuevo" });
    expect(client.client.value.id).toBe(2);
    expect(client.clientPickerVisible.value).toBe(false);
    expect(toastNotify).toHaveBeenCalledWith("Cliente creado y seleccionado");
  });

  it("选择客户后按客户档位重算普通行价格与基础数量", () => {
    const { client, cartItems } = setup();
    client.selectClient({ id: 3, name: "Mayorista", client_type: "Mayorista" });

    expect(client.clientPriceTier.value).toBe("Mayor 1");
    expect(client.clientPickerVisible.value).toBe(false);
    expect(cartItems.value[0]).toMatchObject({
      price_tier: "Mayor 1",
      base_price: 8,
      price: 8,
      packaging_qty: 1,
      base_quantity: 2,
    });
  });

  it("手选过档位的行不会被切换客户覆盖", () => {
    const { client, cartItems } = setup();
    cartItems.value[0].tier_manual = true;
    cartItems.value[0].price_tier = "Mayor 2";

    client.selectClient({ id: 3, name: "Mayorista", client_type: "Mayorista" });

    expect(cartItems.value[0].price_tier).toBe("Mayor 2");
    expect(cartItems.value[0].base_price).toBe(6);
    expect(cartItems.value[0].price).toBe(6);
  });

  it("清空客户后恢复 Normal 档位价格", () => {
    const { client, cartItems } = setup();
    client.selectClient({ id: 3, name: "Mayorista", client_type: "Mayorista" });
    client.clearClient();

    expect(client.client.value).toBeNull();
    expect(cartItems.value[0]).toMatchObject({ price_tier: "Normal", base_price: 10, price: 10 });
  });

  it("打开编辑客户前先拉取完整档案，失败时提示", async () => {
    const { client, toastNotify } = setup();
    apiFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 9, name: "Completo", address: "Calle 1" }),
    });

    await client.openEditClient({ id: 9, name: "Resumen" });

    expect(apiFetch).toHaveBeenCalledWith("/api/clients/9/edit-profile");
    expect(client.editingClient.value).toMatchObject({ id: 9, address: "Calle 1" });
    expect(client.editClientVisible.value).toBe(true);
    expect(client.clientPickerVisible.value).toBe(false);

    apiFetch.mockResolvedValueOnce({
      ok: false,
      status: 404,
      json: async () => ({ detail: "No existe" }),
    });
    await client.openEditClient({ id: 10 });
    expect(toastNotify).toHaveBeenCalledWith("No existe", "error");
  });

  it("历史订单回填会跳过找不到的商品并选中首行", async () => {
    const { client, cartItems, selectedIndex, scrollToCartIndex, lastScan } = setup();
    cartItems.value = [];

    const result = client.loadHistoryOrder([
      { code: "A001", quantity: 3, unit_code: "base" },
      { code: "NO-EXISTE", quantity: 1 },
    ]);
    await nextTick();

    expect(result).toEqual({ count: 1, skipped: 1 });
    expect(cartItems.value).toHaveLength(1);
    expect(cartItems.value[0]).toMatchObject({ code: "A001", quantity: 3 });
    expect(selectedIndex.value).toBe(0);
    expect(lastScan.value).toMatchObject({ status: "ok", quantity: 1 });
    expect(scrollToCartIndex).toHaveBeenCalledWith(0);
  });

  it("报价草稿按快照原样载入并匹配客户", () => {
    const { client, cartItems, selectedIndex, pendingQuoteId, toastNotify } = setup();
    client.applyMayorQuoteDraft({
      quotationId: 55,
      quotationNo: "COT-55",
      clientId: 1,
      clientName: "Cliente Base",
      items: [{ code: "A001", quantity: 4, price: 7.5, price_tier: "Mayor 1" }],
    });

    expect(cartItems.value[0]).toMatchObject({ code: "A001", quantity: 4, price: 7.5 });
    expect(selectedIndex.value).toBe(0);
    expect(pendingQuoteId.value).toBe(55);
    expect(client.client.value.id).toBe(1);
    expect(toastNotify).toHaveBeenCalledWith("Cotización cargada a Mayor: COT-55", "success");
  });
});
