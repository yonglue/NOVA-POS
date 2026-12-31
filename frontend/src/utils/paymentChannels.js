import { apiFetch } from "./api";

/**
 * 自定义支付渠道（Cashea 等 Bs 非现金渠道）前端公共口径。
 * split 键固定为 custom_<id>，金额单位为 Bs。
 */

export const CUSTOM_SPLIT_RE = /^custom_(\d+)$/;

export function isCustomSplitKey(key) {
  return CUSTOM_SPLIT_RE.test(String(key ?? ""));
}

export function customSplitKey(channel) {
  if (!channel) return "";
  return channel.split_key || `custom_${channel.id}`;
}

export function customSplitKeys(split) {
  return Object.keys(split || {}).filter(isCustomSplitKey);
}

/** 所有自定义渠道的 Bs 金额合计 */
export function customBsTotal(split) {
  return customSplitKeys(split).reduce(
    (sum, key) => sum + (Number(split?.[key]) || 0),
    0,
  );
}

/** 当前已录入金额、且要求参考号的自定义渠道（按金额判断） */
export function selectedCustomReferenceChannel(channels, split) {
  const list = Array.isArray(channels) ? channels : [];
  for (const channel of list) {
    if (!channel?.requires_reference) continue;
    const amount = Number(split?.[customSplitKey(channel)]) || 0;
    if (Math.round(amount * 100) > 0) return channel;
  }
  return null;
}

/** 生成结账/小票所需的 custom_<id> → 渠道名称快照 */
export function customChannelLabels(channels, split) {
  const labels = {};
  for (const channel of Array.isArray(channels) ? channels : []) {
    const key = customSplitKey(channel);
    if (!key) continue;
    if (Math.round((Number(split?.[key]) || 0) * 100) > 0) {
      labels[key] = channel.name;
    }
  }
  return labels;
}

export async function fetchPaymentChannels({ includeInactive = false } = {}) {
  const query = includeInactive ? "?include_inactive=true" : "";
  const response = await apiFetch(`/api/payment-channels${query}`, { silent: true });
  if (!response.ok) {
    throw new Error(`PAYMENT_CHANNELS_${response.status}`);
  }
  const data = await response.json();
  return Array.isArray(data?.items) ? data.items : [];
}
