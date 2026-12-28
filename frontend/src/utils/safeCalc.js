// @ts-check
/**
 * 安全四则运算计算器：替代 BaseInput 中的 new Function，
 * 支持 + - * / 括号、正负号与百分比写法（100+10% → 110）。
 * 非法表达式返回 null，不抛异常。
 */
export function evaluateCalcExpression(expr) {
  if (typeof expr !== "string") return null;

  let sanitized = expr
    .replace(/％/g, "%")
    .replace(/＋/g, "+")
    .replace(/－/g, "-")
    .replace(/＊/g, "*")
    .replace(/／/g, "/")
    .replace(/（/g, "(")
    .replace(/）/g, ")")
    .replace(/\s+/g, "");

  sanitized = sanitized.replace(
    /([\d\.]+)([\+\-])([\d\.]+)%/g,
    "($1*(1$2$3/100))",
  );
  sanitized = sanitized.replace(/([\d\.]+)%/g, "($1/100)");

  if (!/^[\d+\-*/().]+$/.test(sanitized)) return null;

  let index = 0;
  const peek = () => sanitized[index];

  const parseNumber = () => {
    const match = /^(?:\d+(?:\.\d*)?|\.\d+)/.exec(sanitized.slice(index));
    if (!match) throw new Error("number expected");
    index += match[0].length;
    return Number(match[0]);
  };

  /** @type {() => number} */
  let parseExpr;

  const parseFactor = () => {
    const ch = peek();
    if (ch === "+" || ch === "-") {
      index += 1;
      const value = parseFactor();
      return ch === "-" ? -value : value;
    }
    if (ch === "(") {
      index += 1;
      const value = parseExpr();
      if (peek() !== ")") throw new Error(") expected");
      index += 1;
      return value;
    }
    return parseNumber();
  };

  const parseTerm = () => {
    let value = parseFactor();
    while (peek() === "*" || peek() === "/") {
      const op = peek();
      index += 1;
      const rhs = parseFactor();
      if (op === "/" && rhs === 0) throw new Error("division by zero");
      value = op === "*" ? value * rhs : value / rhs;
    }
    return value;
  };

  parseExpr = () => {
    let value = parseTerm();
    while (peek() === "+" || peek() === "-") {
      const op = peek();
      index += 1;
      const rhs = parseTerm();
      value = op === "+" ? value + rhs : value - rhs;
    }
    return value;
  };

  try {
    const res = parseExpr();
    if (index !== sanitized.length || !Number.isFinite(res)) return null;
    return String(Math.round(res * 10000) / 10000);
  } catch (e) {
    return null;
  }
}
