import { flushPromises, mount } from "@vue/test-utils";
import { ref } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { apiFetch, readApiError, showToast } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
  showToast: vi.fn(),
}));

vi.mock("../utils/api", () => ({ apiFetch, readApiError }));
vi.mock("./offline", () => ({ isMobileOnline: { value: true } }));
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => vi.fn()),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  useDialogFocusTrap: vi.fn(),
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
  localizeReactive: (source) => source,
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast }),
}));
vi.mock("../composables/useClientCreditControl", () => ({
  useClientCreditControl: () => ({
    clientCreditControlEnabled: ref(true),
    loadClientCreditControl: vi.fn(),
  }),
}));

import MobileClientEditSheet from "./MobileClientEditSheet.vue";

const profile = {
  id: 7,
  name: "Comercial Yimy",
  client_code: "CLI-007",
  store_name: "Abastos El Sol",
  client_type: "Mayor 1",
  phone: "04141234567",
  address: "Caracas",
  rif_or_cedula: "J-12345678-9",
  notes: "Fiar",
  credit_limit: 200,
  discount_percent: 5,
  payment_terms: 30,
  tax_agent_type: "SPE",
  spe_valid_until: "2027-01-01",
  is_special_taxpayer: true,
};

function jsonResponse(payload) {
  return { ok: true, status: 200, json: vi.fn(async () => payload) };
}

async function mountSheet() {
  const wrapper = mount(MobileClientEditSheet, {
    props: { open: true, clientId: 7 },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
  await flushPromises();
  return wrapper;
}

beforeEach(() => {
  apiFetch.mockReset();
  readApiError.mockClear();
  showToast.mockClear();
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("MobileClientEditSheet", () => {
  it("读取完整档案并在保存时提交 PUT /api/clients/{id}", async () => {
    apiFetch
      .mockResolvedValueOnce(jsonResponse(profile))
      .mockResolvedValueOnce(jsonResponse({ ...profile, phone: "04149999999" }));
    const wrapper = await mountSheet();
    expect(apiFetch).toHaveBeenCalledWith("/api/clients/7/edit-profile", { silent: true });

    const phone = document.getElementById("mobile-client-phone");
    expect(phone.value).toBe("04141234567");
    const rifNumber = document.getElementById("mobile-client-rif-number");
    expect(rifNumber.value).toBe("12345678-9");
    expect(document.getElementById("mobile-client-address").value).toBe("Caracas");
    expect(document.getElementById("mobile-client-tax-agent").value).toBe("SPE");
    expect(document.getElementById("mobile-client-spe-until").value).toBe("2027-01-01");

    phone.value = "04149999999";
    phone.dispatchEvent(new Event("input", { bubbles: true }));
    const saveBtn = document.querySelector('[data-testid="btn-mobile-client-save"]');
    saveBtn.click();
    await flushPromises();

    expect(apiFetch).toHaveBeenCalledTimes(2);
    const [url, options] = apiFetch.mock.calls[1];
    expect(url).toBe("/api/clients/7");
    expect(options.method).toBe("PUT");
    const body = JSON.parse(options.body);
    expect(body.phone).toBe("04149999999");
    expect(body.address).toBe("Caracas");
    expect(body.rif_or_cedula).toBe("J-12345678-9");
    expect(body.tax_agent_type).toBe("SPE");
    expect(body.spe_valid_until).toBe("2027-01-01");
    expect(body.credit_limit).toBe(200);
    expect(body.discount_percent).toBe(5);
    expect(body.payment_terms).toBe(30);
    expect(wrapper.emitted("saved")).toHaveLength(1);
    expect(wrapper.emitted("close")).toHaveLength(1);
    expect(showToast).toHaveBeenCalledWith("Cliente actualizado", "success");
    wrapper.unmount();
  });

  it("名称为空时不提交并提示", async () => {
    apiFetch.mockResolvedValueOnce(jsonResponse(profile));
    const wrapper = await mountSheet();
    const name = document.getElementById("mobile-client-name");
    name.value = "  ";
    name.dispatchEvent(new Event("input", { bubbles: true }));
    document.querySelector('[data-testid="btn-mobile-client-save"]').click();
    await flushPromises();
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(showToast).toHaveBeenCalledWith("El nombre no puede estar vacío", "error");
    expect(document.querySelector('[data-testid="client-edit-error"]').textContent).toContain(
      "El nombre no puede estar vacío",
    );
    wrapper.unmount();
  });


  it("创建模式不读取档案，提交 POST /api/clients 并在成功后提示", async () => {
    apiFetch.mockResolvedValueOnce(jsonResponse({ id: 99, name: "Cliente Nuevo" }));
    const wrapper = mount(MobileClientEditSheet, {
      props: { open: true, clientId: null },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await flushPromises();
    expect(apiFetch).not.toHaveBeenCalled();
    expect(document.body.textContent).toContain("Nuevo cliente");
    expect(document.querySelector('[data-testid="btn-mobile-client-save"]').textContent).toContain(
      "Crear Cliente",
    );

    const name = document.getElementById("mobile-client-name");
    name.value = "Cliente Nuevo";
    name.dispatchEvent(new Event("input", { bubbles: true }));
    const phone = document.getElementById("mobile-client-phone");
    phone.value = "04140001122";
    phone.dispatchEvent(new Event("input", { bubbles: true }));
    document.querySelector('[data-testid="btn-mobile-client-save"]').click();
    await flushPromises();

    expect(apiFetch).toHaveBeenCalledTimes(1);
    const [url, options] = apiFetch.mock.calls[0];
    expect(url).toBe("/api/clients");
    expect(options.method).toBe("POST");
    const body = JSON.parse(options.body);
    expect(body.name).toBe("Cliente Nuevo");
    expect(body.phone).toBe("04140001122");
    expect(wrapper.emitted("saved")[0][0]).toMatchObject({ id: 99, name: "Cliente Nuevo" });
    expect(wrapper.emitted("close")).toHaveLength(1);
    expect(showToast).toHaveBeenCalledWith("Cliente creado con éxito", "success");
    wrapper.unmount();
  });

  it("创建模式未保存返回时先确认", async () => {
    const wrapper = mount(MobileClientEditSheet, {
      props: { open: true, clientId: null },
      attachTo: document.body,
      global: { config: { globalProperties: { $tv: (text) => text } } },
    });
    await flushPromises();
    const name = document.getElementById("mobile-client-name");
    name.value = "Borrador";
    name.dispatchEvent(new Event("input", { bubbles: true }));
    document.querySelector('[data-testid="btn-mobile-client-cancel"]').click();
    await flushPromises();
    expect(wrapper.emitted("close")).toBeUndefined();
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain("Cambios sin guardar");
    wrapper.unmount();
  });

  it("加载失败显示错误并可重试", async () => {
    apiFetch.mockResolvedValueOnce({ ok: false, status: 403, json: async () => ({ detail: "Sin permiso" }) });
    const wrapper = await mountSheet();
    expect(document.querySelector('[data-testid="client-edit-load-error"]').textContent).toContain(
      "detalle",
    );
    expect(document.querySelector('[data-testid="btn-mobile-client-save"]').disabled).toBe(true);
    wrapper.unmount();
  });
});