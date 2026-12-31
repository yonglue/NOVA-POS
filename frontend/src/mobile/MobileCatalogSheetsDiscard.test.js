import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchMobileCached: vi.fn(),
  showToast: vi.fn(),
}));

vi.mock("@tanstack/vue-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn() }),
}));
vi.mock("./offline", async () => {
  const { ref } = await import("vue");
  return {
    fetchMobileCached: mocks.fetchMobileCached,
    isMobileOnline: ref(true),
  };
});
vi.mock("./ui/overlay", () => ({
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
  localizeReactive: (source) => source,
  localizeTemplate: (text, params = {}) =>
    String(text).replace(/\{(\w+)\}/g, (_, key) => String(params[key] ?? "")),
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: () => true }),
}));
vi.mock("../utils/api", () => ({
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "detalle"),
}));

import MobileCategoriesSheet from "./MobileCategoriesSheet.vue";
import MobileUnitsSheet from "./MobileUnitsSheet.vue";

async function mountSheet(component) {
  const wrapper = mount(component, {
    props: { open: false },
    attachTo: document.body,
    global: { config: { globalProperties: { $tv: (text) => text } } },
  });
  await wrapper.setProps({ open: true });
  await flushPromises();
  return wrapper;
}

beforeEach(() => {
  mocks.fetchMobileCached.mockReset();
  mocks.showToast.mockClear();
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("分类/单位内联编辑未保存确认", () => {
  it("分类编辑或新增未保存时，关闭先确认并可取消", async () => {
    mocks.fetchMobileCached.mockResolvedValue({
      ok: true,
      data: [{ id: 10, name: "Bebidas", product_count: 2 }],
    });
    const wrapper = await mountSheet(MobileCategoriesSheet);
    document.querySelector('[data-testid="mobile-category-edit"]').click();
    await nextTick();
    const editInput = document.querySelector('[data-testid="mobile-category-edit-name"]');
    editInput.value = "Bebidas frías";
    editInput.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();

    document.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    expect(wrapper.emitted("close")).toBeUndefined();
    const dialog = document.querySelector('[role="alertdialog"]');
    expect(dialog?.textContent).toContain("Hay cambios sin guardar");

    [...document.querySelectorAll('[role="alertdialog"] button')]
      .find((button) => button.textContent.includes("Cancelar"))
      .click();
    await nextTick();
    expect(document.querySelector('[role="alertdialog"]')).toBeNull();
    expect(document.querySelector('[data-testid="mobile-category-edit-name"]')?.value).toBe("Bebidas frías");

    document.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    [...document.querySelectorAll('[role="alertdialog"] button')]
      .find((button) => button.textContent.includes("Descartar"))
      .click();
    await nextTick();
    expect(wrapper.emitted("close")).toHaveLength(1);
    wrapper.unmount();
  });

  it("输入新单位名称未保存时，关闭先确认", async () => {
    mocks.fetchMobileCached.mockResolvedValue({ ok: true, data: [] });
    const wrapper = await mountSheet(MobileUnitsSheet);
    const newInput = document.querySelector('[data-testid="mobile-unit-new-name"]');
    newInput.value = "Docena";
    newInput.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();

    document.querySelector('button[aria-label="Volver"]').click();
    await nextTick();
    expect(wrapper.emitted("close")).toBeUndefined();
    expect(document.querySelector('[role="alertdialog"]')?.textContent).toContain("Hay cambios sin guardar");
    wrapper.unmount();
  });
});