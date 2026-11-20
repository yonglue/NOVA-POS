// EAN-13 校验与生成工具
// 使用 "200" 前缀（内部使用段，不占用国际条码组织分配的号段）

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

/** 根据 12 位数字前缀计算 EAN-13 校验位 */
export function genChecksum(d12) {
  if (!/^\d{12}$/.test(d12)) return "";
  const sum = d12
    .split("")
    .reduce((acc, ch, i) => acc + Number(ch) * (i % 2 === 0 ? 1 : 3), 0);
  return String((10 - (sum % 10)) % 10);
}

/** 从任意 seed（如 OEM）稳定生成 EAN-13，同 seed 永远同值 */
export function autoGenerateBarcode(seed) {
  const src = (
    seed || Date.now().toString(36) + Math.random().toString(36)
  ).trim();
  // FNV-1a 32-bit hash
  let h = 2166136261;
  for (let i = 0; i < src.length; i++) {
    h ^= src.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  // 200 + 9 位数字（h 是 32 位，toString 最多 10 位，padStart 兜底）
  const digits = String(h).padStart(9, "0").slice(-9);
  const d12 = "200" + digits;
  return d12 + genChecksum(d12);
}
