import { afterEach, describe, expect, it } from "vitest";
import { installMobileZoomLock, MOBILE_ZOOM_LOCK_CLASS } from "./zoomLock";

const originalWidth = window.innerWidth;
let cleanup = null;

const setWidth = (value) => {
  Object.defineProperty(window, "innerWidth", { configurable: true, value });
};

const touchEvent = (type, touchCount) => {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, "touches", { value: { length: touchCount } });
  return event;
};

afterEach(() => {
  cleanup?.();
  cleanup = null;
  setWidth(originalWidth);
  document.documentElement.classList.remove(MOBILE_ZOOM_LOCK_CLASS);
});

describe("mobile zoom lock", () => {
  it("locks mobile layout and blocks Safari pinch gestures", () => {
    setWidth(390);
    cleanup = installMobileZoomLock();
    expect(document.documentElement.classList.contains(MOBILE_ZOOM_LOCK_CLASS)).toBe(true);

    for (const type of ["gesturestart", "gesturechange"]) {
      const event = new Event(type, { bubbles: true, cancelable: true });
      document.dispatchEvent(event);
      expect(event.defaultPrevented).toBe(true);
    }
  });

  it("blocks multi-touch move but keeps single-finger scrolling untouched", () => {
    setWidth(390);
    cleanup = installMobileZoomLock();

    document.dispatchEvent(touchEvent("touchstart", 1));
    const singleMove = touchEvent("touchmove", 1);
    document.dispatchEvent(singleMove);
    expect(singleMove.defaultPrevented).toBe(false);

    document.dispatchEvent(touchEvent("touchstart", 2));
    const pinchMove = touchEvent("touchmove", 2);
    document.dispatchEvent(pinchMove);
    expect(pinchMove.defaultPrevented).toBe(true);

    document.dispatchEvent(touchEvent("touchend", 0));
    const orphanMove = touchEvent("touchmove", 2);
    document.dispatchEvent(orphanMove);
    expect(orphanMove.defaultPrevented).toBe(false);
  });

  it("does not affect desktop layout", () => {
    setWidth(1280);
    cleanup = installMobileZoomLock();
    expect(document.documentElement.classList.contains(MOBILE_ZOOM_LOCK_CLASS)).toBe(false);

    const gesture = new Event("gesturestart", { bubbles: true, cancelable: true });
    document.dispatchEvent(gesture);
    expect(gesture.defaultPrevented).toBe(false);

    document.dispatchEvent(touchEvent("touchstart", 2));
    const move = touchEvent("touchmove", 2);
    document.dispatchEvent(move);
    expect(move.defaultPrevented).toBe(false);
  });

  it("syncs lock class across resize and cleans up on dispose", () => {
    setWidth(1280);
    cleanup = installMobileZoomLock();
    expect(document.documentElement.classList.contains(MOBILE_ZOOM_LOCK_CLASS)).toBe(false);

    setWidth(390);
    window.dispatchEvent(new Event("resize"));
    expect(document.documentElement.classList.contains(MOBILE_ZOOM_LOCK_CLASS)).toBe(true);

    const gesture = new Event("gesturestart", { bubbles: true, cancelable: true });
    document.dispatchEvent(gesture);
    expect(gesture.defaultPrevented).toBe(true);

    cleanup();
    cleanup = null;
    expect(document.documentElement.classList.contains(MOBILE_ZOOM_LOCK_CLASS)).toBe(false);
    const afterDispose = new Event("gesturestart", { bubbles: true, cancelable: true });
    document.dispatchEvent(afterDispose);
    expect(afterDispose.defaultPrevented).toBe(false);
  });
});