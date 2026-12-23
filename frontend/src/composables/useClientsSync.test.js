import { defineComponent, KeepAlive, nextTick, ref } from "vue";
import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  notifyClientsChanged,
  resetClientsSyncForTests,
  useClientsChanged,
} from "./useClientsSync.js";

describe("useClientsSync", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    resetClientsSyncForTests();
  });

  afterEach(() => {
    resetClientsSyncForTests();
    vi.useRealTimers();
  });

  it("coalesces rapid notifications and stops after unmount", () => {
    const handler = vi.fn();
    const Comp = defineComponent({
      setup() {
        useClientsChanged(handler, { debounceMs: 120 });
        return () => null;
      },
    });

    const wrapper = mount(Comp);
    notifyClientsChanged({ source: "mobile-payment", clientIds: [10] });
    notifyClientsChanged({ source: "mobile-quick-action", clientIds: [10, 22] });

    expect(handler).not.toHaveBeenCalled();
    vi.advanceTimersByTime(120);
    expect(handler).toHaveBeenCalledTimes(1);
    expect(handler).toHaveBeenCalledWith(
      expect.objectContaining({
        sources: ["mobile-payment", "mobile-quick-action"],
        clientIds: [10, 22],
      }),
    );

    wrapper.unmount();
    notifyClientsChanged({ source: "mobile-payment", clientIds: [99] });
    vi.advanceTimersByTime(200);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("defers refresh while deactivated in KeepAlive and flushes once on reactivation", async () => {
    const handler = vi.fn();
    const ClientsTab = defineComponent({
      name: "ClientsTab",
      setup() {
        useClientsChanged(handler, { debounceMs: 100 });
        return () => null;
      },
    });
    const HomeTab = defineComponent({
      name: "HomeTab",
      setup() {
        return () => null;
      },
    });

    const activeTab = ref("clients");
    const Host = defineComponent({
      setup() {
        return { activeTab, ClientsTab, HomeTab };
      },
      template: `
        <KeepAlive>
          <component :is="activeTab === 'clients' ? ClientsTab : HomeTab" />
        </KeepAlive>
      `,
    });

    const wrapper = mount(Host);
    activeTab.value = "home";
    await nextTick();

    notifyClientsChanged({ source: "mobile-payment", clientIds: [5] });
    vi.advanceTimersByTime(500);
    expect(handler).not.toHaveBeenCalled();

    activeTab.value = "clients";
    await nextTick();
    vi.advanceTimersByTime(100);
    expect(handler).toHaveBeenCalledTimes(1);
    expect(handler).toHaveBeenCalledWith(
      expect.objectContaining({
        sources: ["mobile-payment"],
        clientIds: [5],
      }),
    );

    wrapper.unmount();
  });
});
