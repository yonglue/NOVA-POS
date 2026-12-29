import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { decodeFromConstraintsMock, decodeFromImageElementMock } = vi.hoisted(() => ({
  decodeFromConstraintsMock: vi.fn(),
  decodeFromImageElementMock: vi.fn(),
}));

vi.mock("@zxing/browser", () => ({
  BrowserMultiFormatReader: class {
    decodeFromConstraints = decodeFromConstraintsMock;
    decodeFromImageElement = decodeFromImageElementMock;
  },
}));

vi.mock("@zxing/library", () => ({
  DecodeHintType: { POSSIBLE_FORMATS: "POSSIBLE_FORMATS" },
}));

vi.mock("./scanFormats", () => ({
  SCAN_FORMATS: ["EAN_13"],
}));

import MobileBarcodeScanner from "./MobileBarcodeScanner.vue";

describe("MobileBarcodeScanner", () => {
  beforeEach(() => {
    decodeFromConstraintsMock.mockReset();
    decodeFromImageElementMock.mockReset();
    Object.defineProperty(window, "isSecureContext", {
      value: true,
      configurable: true,
    });
    Object.defineProperty(navigator, "mediaDevices", {
      value: { getUserMedia: vi.fn() },
      configurable: true,
    });
  });

  it("submits manual barcode without requiring camera", async () => {
    decodeFromConstraintsMock.mockRejectedValue(Object.assign(new Error("denied"), { name: "NotAllowedError" }));

    const wrapper = mount(MobileBarcodeScanner, {
      props: { open: true },
      global: {
        mocks: {
          $tv: (s) => s,
        },
        stubs: {
          MobileDetailSheet: {
            props: ["open", "title"],
            template: '<div v-if="open"><slot /></div>',
          },
          Transition: false,
        },
      },
    });
    await flushPromises();

    await wrapper.find('[data-testid="barcode-manual-toggle"]').trigger("click");
    await flushPromises();
    const input = wrapper.find('#mobile-barcode-manual');
    await input.setValue("7501234567890");
    await wrapper.find('[data-testid="barcode-manual-submit"]').trigger("click");

    expect(wrapper.emitted("detected")).toEqual([["7501234567890"]]);
    wrapper.unmount();
  });

  it("shows insecure context error on plain HTTP", async () => {
    Object.defineProperty(window, "isSecureContext", {
      value: false,
      configurable: true,
    });

    const wrapper = mount(MobileBarcodeScanner, {
      props: { open: true },
      global: {
        mocks: {
          $tv: (s) => s,
        },
        stubs: {
          MobileDetailSheet: {
            props: ["open", "title"],
            template: '<div v-if="open"><slot /></div>',
          },
          Transition: false,
        },
      },
    });
    await flushPromises();

    expect(wrapper.find('[data-testid="barcode-camera-error"]').exists()).toBe(true);
    expect(decodeFromConstraintsMock).not.toHaveBeenCalled();
    wrapper.unmount();
  });
});
