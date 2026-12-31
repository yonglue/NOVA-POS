import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import MobileIconButton from "./MobileIconButton.vue";

describe("MobileIconButton", () => {
  it("默认 plain 无边框，outline 为描边白底胶囊", () => {
    const plain = mount(MobileIconButton, { props: { ariaLabel: "Accion" } });
    expect(plain.classes()).toContain("h-10");
    expect(plain.classes()).not.toContain("border");

    const outline = mount(MobileIconButton, { props: { ariaLabel: "Exportar", tone: "outline" } });
    expect(outline.classes()).toContain("border");
    expect(outline.classes()).toContain("border-line");
    expect(outline.classes()).toContain("bg-surface");
    expect(outline.classes()).toContain("rounded-full");
  });
});
