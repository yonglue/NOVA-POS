import { describe, it, expect } from "vitest";
import { evaluateCalcExpression } from "./safeCalc";

describe("evaluateCalcExpression", () => {
  it("按优先级计算四则运算与括号", () => {
    expect(evaluateCalcExpression("2+3*4")).toBe("14");
    expect(evaluateCalcExpression("(2+3)*4")).toBe("20");
    expect(evaluateCalcExpression("-5+2")).toBe("-3");
    expect(evaluateCalcExpression(".5*2")).toBe("1");
    expect(evaluateCalcExpression("1.")).toBe("1");
  });

  it("支持百分比写法与全角运算符", () => {
    expect(evaluateCalcExpression("100+10%")).toBe("110");
    expect(evaluateCalcExpression("100-10%")).toBe("90");
    expect(evaluateCalcExpression("10%")).toBe("0.1");
    expect(evaluateCalcExpression("１０＋２")).toBe(null);
    expect(evaluateCalcExpression("2＋3＊4")).toBe("14");
  });

  it("非法表达式与除零返回 null", () => {
    expect(evaluateCalcExpression("alert(1)")).toBe(null);
    expect(evaluateCalcExpression("1+")).toBe(null);
    expect(evaluateCalcExpression("1..2")).toBe(null);
    expect(evaluateCalcExpression("1/0")).toBe(null);
    expect(evaluateCalcExpression("")).toBe(null);
    expect(evaluateCalcExpression(null)).toBe(null);
  });
});
