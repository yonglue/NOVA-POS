import { defineComponent, KeepAlive, nextTick, ref } from "vue";
import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  notifyInventoryChanged,
  resetInventorySyncForTests,
  useInventoryChanged,
} from "./useInventorySync.js";

describe("useInventorySync", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    resetInventorySyncForTests();
  });

  afterEach(() => {
    resetInventorySyncForTests();
    vi.useRealTimers();
  });

  it("coalesces rapid notifications and tracks all sources", async () => {
    const handler = vi.fn();
    const Comp = defineComponent({
      setup() {
        useInventoryChanged(handler, { debounceMs: 120 });
        return () => null;
      },
    });

    const wrapper = mount(Comp);
    notifyInventoryChanged({
      source: "mobile-initial-stock",
      partIds: [1],
      stockUpdates: [{ partId: 1, newStock: 5 }],
    });
    notifyInventoryChanged({
      source: "mobile-void-movement",
      partIds: [1, 2],
      stockUpdates: [{ partId: 1, newStock: 7 }],
    });

    expect(handler).not.toHaveBeenCalled();
    vi.advanceTimersByTime(120);
    expect(handler).toHaveBeenCalledTimes(1);
    expect(handler).toHaveBeenCalledWith(
      expect.objectContaining({
        sources: ["mobile-initial-stock", "mobile-void-movement"],
        partIds: [1, 2],
        stockUpdates: [{ partId: 1, newStock: 7 }],
      }),
    );

    wrapper.unmount();
    notifyInventoryChanged({ source: "desktop-audit" });
    vi.advanceTimersByTime(200);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("defers refresh while deactivated in KeepAlive and flushes once on reactivation", async () => {
    const handler = vi.fn();
    const InventoryView = defineComponent({
      name: "InventoryView",
      setup() {
        useInventoryChanged(handler, { debounceMs: 100 });
        return () => null;
      },
    });
    const OtherView = defineComponent({
      name: "OtherView",
      setup() {
        return () => null;
      },
    });

    const activeTab = ref("inventory");
    const Host = defineComponent({
      setup() {
        return { activeTab, InventoryView, OtherView };
      },
      template: `
        <KeepAlive>
          <component :is="activeTab === 'inventory' ? InventoryView : OtherView" />
        </KeepAlive>
      `,
    });

    const wrapper = mount(Host);
    activeTab.value = "other";
    await nextTick();

    notifyInventoryChanged({ source: "desktop-audit" });
    notifyInventoryChanged({ source: "mobile-inventory-ops" });
    vi.advanceTimersByTime(500);
    expect(handler).not.toHaveBeenCalled();

    activeTab.value = "inventory";
    await nextTick();
    vi.advanceTimersByTime(100);
    expect(handler).toHaveBeenCalledTimes(1);
    expect(handler).toHaveBeenCalledWith(
      expect.objectContaining({
        sources: ["desktop-audit", "mobile-inventory-ops"],
      }),
    );

    wrapper.unmount();
  });
});
