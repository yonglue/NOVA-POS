import { describe, expect, it } from "vitest";
import { pushMobileBack, whenMobileBackSettled } from "./overlay";

function waitForPopState() {
  return new Promise((resolve) => window.addEventListener("popstate", resolve, { once: true }));
}

describe("移动端返回标记", () => {
  it("嵌套弹层按返回只关闭最上层并保留底层标记", async () => {
    const closed = [];
    const releaseDetail = pushMobileBack(() => closed.push("detail"));
    const releaseSheet = pushMobileBack(() => closed.push("sheet"));

    let popped = waitForPopState();
    window.history.back();
    await popped;
    expect(closed).toEqual(["sheet"]);
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    popped = waitForPopState();
    window.history.back();
    await popped;
    expect(closed).toEqual(["sheet", "detail"]);
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);

    releaseSheet();
    releaseDetail();
  });

  it("程序化关闭嵌套上层时不退回底层页面，底层弹层仍可继续返回", async () => {
    const closed = [];
    const releaseDetail = pushMobileBack(() => closed.push("detail"));
    const releaseSheet = pushMobileBack(() => closed.push("sheet"));

    releaseSheet();
    await whenMobileBackSettled();
    expect(closed).toEqual([]);
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    const popped = waitForPopState();
    window.history.back();
    await popped;
    expect(closed).toEqual(["detail"]);

    releaseDetail();
  });

  it("同一时间关闭多个弹层会一起回退对应的历史标记", async () => {
    const closed = [];
    const releaseDetail = pushMobileBack(() => closed.push("detail"));
    const releaseSheet = pushMobileBack(() => closed.push("sheet"));

    releaseSheet();
    releaseDetail();
    await whenMobileBackSettled();
    expect(closed).toEqual([]);
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);
  });

  it("程序化关闭时等待 popstate 结束再接力打开下一个页面", async () => {
    const release = pushMobileBack(() => {});
    release();

    let settled = false;
    const wait = whenMobileBackSettled().then(() => {
      settled = true;
    });
    await Promise.resolve();
    expect(settled).toBe(false);
    await wait;
    expect(settled).toBe(true);
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);
  });

  it("同一帧把旧弹层换成新弹层时只保留新弹层标记，不退回首页", async () => {
    const closed = [];
    const releaseOld = pushMobileBack(() => closed.push("old"));
    releaseOld();
    const releaseNew = pushMobileBack(() => closed.push("new"));

    await whenMobileBackSettled();
    expect(closed).toEqual([]);
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    const popped = waitForPopState();
    window.history.back();
    await popped;
    expect(closed).toEqual(["new"]);
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);
    releaseNew();
  });

  it("先压入新弹层再释放旧弹层也只保留新弹层", async () => {
    const closed = [];
    const releaseOld = pushMobileBack(() => closed.push("old"));
    const releaseNew = pushMobileBack(() => closed.push("new"));
    releaseOld();

    await whenMobileBackSettled();
    expect(closed).toEqual([]);
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    const popped = waitForPopState();
    window.history.back();
    await popped;
    expect(closed).toEqual(["new"]);
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);
    releaseNew();
  });

  it("返回被上层拦截时保留弹层并补回标记", async () => {
    let attempts = 0;
    const release = pushMobileBack(() => {
      attempts += 1;
      return false;
    });

    const popped = waitForPopState();
    window.history.back();
    await popped;
    expect(attempts).toBe(1);
    expect(window.history.state?.__novaMobileLayer).toBe(true);

    release();
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(window.history.state?.__novaMobileLayer).not.toBe(true);
  });
});
