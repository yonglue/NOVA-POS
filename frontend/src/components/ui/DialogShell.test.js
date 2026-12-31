import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it } from "vitest";

import DialogShell from "./DialogShell.vue";
import { resetModalStackForTests } from "./modalStack";

const wrappers = [];

function mountDialog(props = {}) {
  const wrapper = mount(DialogShell, {
    props: { visible: false, title: "Dialog", ...props },
    attachTo: document.body,
    global: { mocks: { $tv: (value) => value } },
  });
  wrappers.push(wrapper);
  return wrapper;
}

function panelZ(index) {
  const panels = document.body.querySelectorAll('[role="dialog"]');
  return Number(panels[index]?.style.zIndex || 0);
}

afterEach(() => {
  while (wrappers.length) wrappers.pop().unmount();
  document.body.innerHTML = "";
  resetModalStackForTests();
});

describe("DialogShell modal stack", () => {
  it("places a dialog opened from another dialog above its parent", async () => {
    const parent = mountDialog();
    const child = mountDialog();
    await parent.setProps({ visible: true });
    await nextTick();
    expect(panelZ(0)).toBe(201);

    await child.setProps({ visible: true });
    await nextTick();
    expect(panelZ(1)).toBe(203);

  });

  it("only closes the top dialog on Escape", async () => {
    const parent = mountDialog();
    const child = mountDialog();
    await parent.setProps({ visible: true });
    await nextTick();
    await child.setProps({ visible: true });
    await nextTick();

    document.dispatchEvent(
      new KeyboardEvent("keydown", {
        key: "Escape",
        bubbles: true,
        cancelable: true,
      }),
    );
    await nextTick();

    expect(parent.emitted("update:visible")).toBeUndefined();
    expect(child.emitted("update:visible")).toEqual([[false]]);
  });

  it("keeps explicit zIndex as the minimum layer", async () => {
    const parent = mountDialog({ zIndex: 300 });
    const child = mountDialog();
    await parent.setProps({ visible: true });
    await nextTick();
    expect(panelZ(0)).toBe(301);

    await child.setProps({ visible: true });
    await nextTick();
    expect(panelZ(1)).toBe(303);
  });
});
