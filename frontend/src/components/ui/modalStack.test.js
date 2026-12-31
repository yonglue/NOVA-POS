import { afterEach, describe, expect, it } from "vitest";

import {
  acquireModalLayer,
  getModalLayerZ,
  releaseModalLayer,
  resetModalStackForTests,
} from "./modalStack";

afterEach(() => {
  resetModalStackForTests();
});

describe("modalStack", () => {
  it("stacks later-opened dialogs above earlier ones", () => {
    const first = acquireModalLayer(200);
    const second = acquireModalLayer(200);

    expect(getModalLayerZ(first)).toBe(200);
    expect(getModalLayerZ(second)).toBe(202);
  });

  it("keeps explicit minimum z-index and still stacks above it", () => {
    const explicit = acquireModalLayer(300);
    const nested = acquireModalLayer(200);

    expect(getModalLayerZ(explicit)).toBe(300);
    expect(getModalLayerZ(nested)).toBe(302);
  });

  it("compacts layers when a parent dialog closes", () => {
    const parent = acquireModalLayer(200);
    const child = acquireModalLayer(200);
    releaseModalLayer(parent);

    expect(getModalLayerZ(child)).toBe(200);

    releaseModalLayer(child);
    const reopened = acquireModalLayer(200);
    expect(reopened).toBeGreaterThan(0);
    expect(getModalLayerZ(reopened)).toBe(200);
  });
});
