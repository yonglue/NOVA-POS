// 移动端弹层共用的滚动锁：同时锁 body 与 MobileLayout 的内部滚动容器，
// 支持多个弹层叠加（详情上再开收款/历史/图片预览），按引用计数释放。
let lockCount = 0;
let previous = null;

function findScroller() {
  return document.querySelector("[data-mobile-scroll]");
}

export function lockMobileScroll() {
  if (typeof document === "undefined") return () => {};

  if (lockCount === 0) {
    const scroller = findScroller();
    previous = {
      bodyOverflow: document.body.style.overflow,
      scrollerOverflow: scroller ? scroller.style.overflowY : "",
    };
    document.body.style.overflow = "hidden";
    if (scroller) scroller.style.overflowY = "hidden";
  }
  lockCount += 1;

  let released = false;
  return () => {
    if (released) return;
    released = true;
    lockCount = Math.max(0, lockCount - 1);
    if (lockCount > 0) return;
    document.body.style.overflow = previous?.bodyOverflow || "";
    const scroller = findScroller();
    if (scroller) scroller.style.overflowY = previous?.scrollerOverflow || "";
    previous = null;
  };
}

export function isTextEntryTarget(target) {
  if (!(target instanceof Element)) return false;
  const editable = target.closest("[contenteditable='true']");
  if (editable) return true;
  const field = target.closest("textarea, select, input");
  if (!field) return false;
  if (field.tagName !== "INPUT") return true;
  const type = (field.getAttribute("type") || "text").toLowerCase();
  return !["button", "submit", "reset", "checkbox", "radio", "file", "range", "color", "hidden"].includes(type);
}