import { describe, expect, it } from "vitest";
import { createEditHistory } from "./editHistory";

describe("createEditHistory", () => {
  it("records snapshots and walks undo/redo", () => {
    const h = createEditHistory();
    h.reset('{"a":1}');
    expect(h.canUndo()).toBe(false);
    expect(h.canRedo()).toBe(false);
    expect(h.record('{"a":1}')).toBe(false);
    expect(h.record('{"a":2}')).toBe(true);
    expect(h.canUndo()).toBe(true);
    expect(h.undo()).toBe('{"a":1}');
    expect(h.canRedo()).toBe(true);
    expect(h.redo()).toBe('{"a":2}');
    expect(h.redo()).toBeNull();
  });

  it("clears redo stack on new edit and keeps present after redo", () => {
    const h = createEditHistory();
    h.reset("A");
    h.record("B");
    h.undo();
    expect(h.current()).toBe("A");
    h.record("C");
    expect(h.canRedo()).toBe(false);
    expect(h.redo()).toBeNull();
    expect(h.undo()).toBe("A");
    expect(h.redo()).toBe("C");
  });

  it("caps past entries and ignores operations before reset", () => {
    const h = createEditHistory(2);
    expect(h.canUndo()).toBe(false);
    expect(h.undo()).toBeNull();
    h.reset("A");
    h.record("B");
    h.record("C");
    h.record("D");
    expect(h.undo()).toBe("C");
    expect(h.undo()).toBe("B");
    expect(h.undo()).toBeNull();
  });
});