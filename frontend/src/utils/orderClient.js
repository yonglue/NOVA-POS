const GENERIC_CLIENT_PATTERN = /^(?:cliente\s+general|consumidor\s+final)\.?$/i;

/** 订单/库存流水等后端兜底客户名按当前语言本地化前先识别。 */
export function isGenericClientName(name) {
  const text = String(name ?? "").trim();
  return !text || GENERIC_CLIENT_PATTERN.test(text);
}
