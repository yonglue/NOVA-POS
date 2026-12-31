import { defineComponent, h } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  showToast: vi.fn(),
  fetchMobileCached: vi.fn(),
  check: vi.fn(async () => {}),
}));

vi.mock("./offline", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    fetchMobileCached: mocks.fetchMobileCached,
    isMobileOnline: vueRef(true),
  };
});
vi.mock("./ui/overlay", () => ({
  isIOSStandalonePwa: () => false,
  lockMobileScroll: vi.fn(() => () => {}),
  useDialogFocusTrap: vi.fn(),
  useMobileBack: vi.fn(),
  useVisualViewportFrame: () => ({ frame: {}, active: () => false }),
}));
vi.mock("../composables/useI18n", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    localize: (value) => value,
    localizeReactive: (source) => source,
    getLanguage: () => "es",
    useI18n: () => ({ currentLang: vueRef("es"), setLanguage: vi.fn() }),
  };
});
vi.mock("../composables/useTheme", async () => {
  const { ref: vueRef } = await import("vue");
  return { useTheme: () => ({ isDark: vueRef(false), setTheme: vi.fn() }) };
});
vi.mock("../composables/useAppVersion", async () => {
  const { ref: vueRef } = await import("vue");
  return { useAppVersion: () => ({ serverVersion: vueRef("4.12.9"), check: mocks.check }) };
});
vi.mock("../composables/useAuth", async () => {
  const { ref: vueRef } = await import("vue");
  return {
    useAuth: () => ({
      currentUserObj: vueRef({ role: "super_admin", username: "elias" }),
      handleLogout: vi.fn(),
    }),
  };
});
vi.mock("../composables/useCapabilities", async () => {
  const { ref: vueRef } = await import("vue");
  return { useCapabilities: () => ({ readonly: vueRef(false) }) };
});
vi.mock("../composables/usePermissions", () => ({
  usePermissions: () => ({ hasPermission: () => true }),
}));
vi.mock("../composables/useNotifications", () => ({
  useNotifications: () => ({ showToast: mocks.showToast }),
}));
vi.mock("../composables/useExports", () => ({
  useExports: () => ({
    downloadDatabaseBackup: vi.fn(async () => true),
    downloadPartsTemplate: vi.fn(async () => true),
  }),
}));

import MobileSettingsView from "./MobileSettingsView.vue";
import { isMobileOnline } from "./offline";

const DetailSheetStub = defineComponent({
  name: "MobileDetailSheet",
  props: { open: { type: Boolean, default: false } },
  setup(props, { slots }) {
    return () => (props.open ? h("div", { class: "sheet" }, slots.default?.()) : null);
  },
});

function mountSettings() {
  return mount(MobileSettingsView, {
    attachTo: document.body,
    global: {
      mocks: { $tv: (text) => text },
      stubs: {
        MobileChangePasswordSheet: true,
        MobileConfirmDialog: true,
        MobileDetailSheet: DetailSheetStub,
        Teleport: true,
      },
    },
  });
}

const cashPayload = {
  usd_total: 120,
  bs_total: 3600,
  entries: [
    {
      id: 1,
      client_name: "Cliente Prueba",
      amount: 120,
      amount_usd: 120,
      currency: "USD",
      timestamp: "2026-12-30T10:00:00",
      receipt_no: "MOV-1",
      voided: false,
    },
  ],
};

beforeEach(() => {
  mocks.showToast.mockClear();
  mocks.fetchMobileCached.mockReset();
  isMobileOnline.value = true;
});

afterEach(() => {
  document.body.innerHTML = "";
  isMobileOnline.value = true;
});

describe("MobileSettingsView 现金收款明细", () => {
  it("请求失败且无旧数据时显示错误态与重试，而不是空态", async () => {
    mocks.fetchMobileCached.mockImplementation((url) => {
      if (String(url).includes("/api/mobile/payments/access")) {
        return Promise.resolve({ ok: true, data: { can_write: true } });
      }
      if (String(url).includes("/api/mobile/payments/cash-ledger")) {
        return Promise.resolve({ ok: false });
      }
      return Promise.resolve({ ok: true, data: {} });
    });
    const wrapper = mountSettings();
    await flushPromises();

    const viewDetail = wrapper.findAll("button").find((btn) => btn.text().includes("Ver detalle"));
    await viewDetail.trigger("click");
    await flushPromises();

    expect(wrapper.find('[data-testid="cash-ledger-error"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="cash-ledger-error"]').text()).toContain("Reintentar");
    expect(wrapper.text()).not.toContain("Todavía no hay cobros en efectivo.");

    mocks.fetchMobileCached.mockImplementation((url) => {
      if (String(url).includes("/api/mobile/payments/cash-ledger")) {
        return Promise.resolve({ ok: true, data: cashPayload });
      }
      return Promise.resolve({ ok: true, data: { can_write: true } });
    });
    const retry = wrapper.find('[data-testid="cash-ledger-error"] button');
    await retry.trigger("click");
    await flushPromises();
    expect(wrapper.find('[data-testid="cash-ledger-error"]').exists()).toBe(false);
    expect(wrapper.text()).toContain("Cliente Prueba");
    wrapper.unmount();
  });

  it("刷新失败时保留旧明细并提示显示的是旧数据", async () => {
    let online = true;
    mocks.fetchMobileCached.mockImplementation((url) => {
      if (String(url).includes("/api/mobile/payments/access")) {
        return Promise.resolve({ ok: true, data: { can_write: true } });
      }
      if (String(url).includes("/api/mobile/payments/cash-ledger")) {
        return online
          ? Promise.resolve({ ok: true, data: cashPayload })
          : Promise.reject(new Error("network"));
      }
      return Promise.resolve({ ok: true, data: {} });
    });
    const wrapper = mountSettings();
    await flushPromises();

    online = false;
    const viewDetail = wrapper.findAll("button").find((btn) => btn.text().includes("Ver detalle"));
    await viewDetail.trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("Cliente Prueba");
    expect(wrapper.find('[data-testid="cash-ledger-stale"]').text()).toContain(
      "No se pudo actualizar. Mostrando datos anteriores.",
    );
    wrapper.unmount();
  });

  it("离线时显示下载提示并禁用下载入口", async () => {
    isMobileOnline.value = false;
    mocks.fetchMobileCached.mockResolvedValue({ ok: false });
    const wrapper = mountSettings();
    await flushPromises();

    expect(wrapper.find('[data-testid="settings-download-offline"]').exists()).toBe(true);
    expect(wrapper.get('[data-testid="mobile-download-backup"]').attributes("disabled")).toBeDefined();
    expect(wrapper.get('[data-testid="mobile-download-import-template"]').attributes("disabled")).toBeDefined();
    wrapper.unmount();
  });
});