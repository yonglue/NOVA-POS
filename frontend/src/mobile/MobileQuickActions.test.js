import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  showToast: vi.fn(),
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
  fetchMobileCached: vi.fn(),
}));

vi.mock("../utils/api", () => ({
  apiFetch: mocks.apiFetch,
  readApiError: mocks.readApiError,
}));
vi.mock("./offline", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    isMobileOnline: vueRef(true),
    fetchMobileCached: mocks.fetchMobileCached,
  };
});
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
  whenMobileBackSettled: vi.fn(async () => {}),
}));
vi.mock("../composables/useI18n", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    localize: (value) => value,
    localizeTemplate: (text, params = {}) =>
      String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
    useI18n: () => ({ currentLang: vueRef("es") }),
  };
});
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: () => true }),
}));
vi.mock("../composables/useAuth", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    useAuth: () => ({ currentUserObj: vueRef({ role: "manager", username: "admin" }) }),
  };
});
vi.mock("../utils/expenseReceipt", () => ({
  isImageReceiptUrl: () => false,
  uploadExpenseReceipt: vi.fn(),
}));

import MobileQuickActions from "./MobileQuickActions.vue";
import { isMobileOnline } from "./offline";

function mountActions() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return mount(MobileQuickActions, {
    attachTo: document.body,
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
      stubs: { MobilePaymentSheet: true },
      config: { globalProperties: { $tv: (text) => text } },
    },
  });
}

async function openExpenseForm(wrapper) {
  await wrapper.get('[data-testid="mobile-quick-add"]').trigger("click");
  await nextTick();
  await wrapper.get('[data-testid="quick-action-expense"]').trigger("click");
  await nextTick();
  await vi.waitFor(() => {
    expect(document.getElementById("quick-expense-desc")).toBeTruthy();
  });
  await flushPromises();
}

beforeEach(() => {
  mocks.showToast.mockClear();
  mocks.apiFetch.mockReset();
  mocks.fetchMobileCached.mockImplementation((url) => {
    if (String(url).includes("/api/mobile/payments/access")) {
      return Promise.resolve({ ok: true, data: { can_write: true } });
    }
    if (String(url).includes("/api/settings/bcv-rate")) {
      return Promise.resolve({ ok: true, data: { rate: 36.5 } });
    }
    return Promise.resolve({ ok: true, data: [] });
  });
  isMobileOnline.value = true;
});

afterEach(() => {
  document.body.innerHTML = "";
  isMobileOnline.value = true;
});

describe("MobileQuickActions 登记费用", () => {
  it("已填写内容时关闭先确认，取消保留表单，确认后才关闭", async () => {
    const wrapper = mountActions();
    await flushPromises();
    await openExpenseForm(wrapper);

    const description = document.getElementById("quick-expense-desc");
    description.value = "Alquiler";
    description.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();

    const backButton = document.querySelector('button[aria-label="Volver"]');
    backButton.click();
    await nextTick();
    expect(document.getElementById("quick-expense-desc")).toBeTruthy();
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain("Hay cambios sin guardar");

    const cancelButton = [...document.querySelectorAll('[role="alertdialog"] button')].find((btn) =>
      btn.textContent.includes("Cancelar"),
    );
    cancelButton.click();
    await nextTick();
    expect(document.getElementById("quick-expense-desc")?.value).toBe("Alquiler");

    backButton.click();
    await nextTick();
    const discardButton = [...document.querySelectorAll('[role="alertdialog"] button')].find((btn) =>
      btn.textContent.includes("Descartar"),
    );
    discardButton.click();
    await nextTick();
    expect(document.getElementById("quick-expense-desc")).toBeNull();
    wrapper.unmount();
  });

  it("离线时显示提示并禁用保存", async () => {
    isMobileOnline.value = false;
    const wrapper = mountActions();
    await flushPromises();
    await openExpenseForm(wrapper);

    const offline = document.querySelector('[data-testid="quick-expense-offline"]');
    expect(offline?.textContent).toContain(
      "Sin conexión: registrar gastos y subir comprobantes requieren conexión.",
    );
    const saveButton = [...document.querySelectorAll("button")].find(
      (btn) => btn.textContent.trim() === "Guardar",
    );
    expect(saveButton?.disabled).toBe(true);
    expect(mocks.apiFetch).not.toHaveBeenCalled();
    wrapper.unmount();
  });
});