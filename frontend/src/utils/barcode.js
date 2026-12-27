// @ts-check
// EAN-13 校验工具：仅用于标签上的 Código 条码格式判断。

/** 校验 EAN-13：13 位数字 + 校验位正确 */
export function isValidEan13(code) {
  if (!code || typeof code !== "string" || !/^\d{13}$/.test(code)) return false;
  const sum = code
    .slice(0, 12)
    .split("")
    .reduce((acc, ch, i) => acc + Number(ch) * (i % 2 === 0 ? 1 : 3), 0);
  const checksum = (10 - (sum % 10)) % 10;
  return checksum === Number(code[12]);
}
