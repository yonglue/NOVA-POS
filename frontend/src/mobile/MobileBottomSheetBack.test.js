import { nextTick } from "vue";
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import MobileBottomSheet from "./ui/MobileBottomSheet.vue";

const globalConfig = {
  config: { globalProperties: { $tv: (text) => text } },
};

afterEach(() => {
  document.body.innerHTML = "";
  window.history.replaceState(null, "", "/");
});

describe("MobileBottomSheet 返回栈守卫", () => {
  it("beforeClose 返回 false 时不关闭且保留返回标记，允许再次拦截或关闭", async () => {
    const beforeClose = vi
      .fn()
      .mockReturnValueOnce(false)
      .mockReturnValueOnce(false)
      .mockReturnValueOnce(true);
    const wrapper = mount(MobileBottomSheet, {
      props: { open: true, title: "Formulario", beforeClose },
      attachTo: document.body,
      global: globalConfig,
    });
    await flushPromises();
    await nextTick();

    expect(window.history.state?.__novaMobileLayer).toBe(true);

    // 点关闭按钮：guard 拦截，不 emit close
    document.querySelector('button[aria-label="Cerrar"]').click();
    await nextTick();
    expect(beforeClose).toHaveBeenCalledTimes(1);
    expect(wrapper.emitted("close")).toBeUndefined();
    expect(document.querySelector('[role="dialog"]')).not.toBeNull();

    // 系统返回第一次：guard 再次拦截，返回标记被补回，弹层仍保留
    window.dispatchEvent(new PopStateEvent("popstate", { state: {} }));
    await nextTick();
    expect(beforeClose).toHaveBeenCalledTimes(2);
    expect(wrapper.emitted("close")).toBeUndefined();
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    // 系统返回第二次：guard 放行，弹层关闭
    window.dispatchEvent(new PopStateEvent("popstate", { state: {} }));
    await nextTick();
    expect(beforeClose).toHaveBeenCalledTimes(3);
    expect(wrapper.emitted("close")).toHaveLength(1);

    wrapper.unmount();
  });
});
