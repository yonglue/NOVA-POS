// src/composables/useShiftCount.js
//
// 交班点钞的唯一计算口径。
//
// 在此之前，后台钱箱页（CashRegisterView）和收银台关班弹窗（PosShiftModal）
// 各写了一份同样的 channelRows / closeSummary / diff / statusPill。两份逻辑
// 逐行相同，但只要改一处忘了另一处，就会出现"后台显示有差额、前台显示已平"
// 这种最伤信任的 bug。这里只做抽取，不改任何公式。
//
// 口径备忘：
// - 五个渠道：Punto de venta / Biopago / Pago Móvil / Efectivo Bs / Efectivo USD
// - 玻利瓦尔渠道的差额要按汇率折回美元再加总，否则 40 万 Bs 的差额会被当成 40 万 USD
// - 盲点（blind）：未关账时后端不下发 expected，前端只收实点数，差额提交后才由服务端给

import { computed } from "vue";
import { Banknote, CreditCard, DollarSign, Fingerprint, Smartphone } from "lucide-vue-next";
import { localize } from "./useI18n";
import { formatBsAmount, formatMoney, parseMoneyInput } from "../utils/money";

/** 五个收银渠道。顺序即点钞顺序，不要按字母重排。 */
export const SHIFT_CHANNELS = [
  { key: "cardPos", label: "Punto de venta", currency: "Bs", icon: CreditCard, iconTone: "bg-accent/10 text-accent" },
  { key: "biopago", label: "Biopago", currency: "Bs", icon: Fingerprint, iconTone: "bg-accent/10 text-accent" },
  { key: "pagoMovil", label: "Pago Móvil", currency: "Bs", icon: Smartphone, iconTone: "bg-success/10 text-success" },
  { key: "cashBs", label: "Efectivo Bs", currency: "Bs", icon: Banknote, iconTone: "bg-warning/10 text-warning" },
  { key: "cashUsd", label: "Efectivo USD", currency: "USD", icon: DollarSign, iconTone: "bg-surface-muted text-secondary" },
];

/** 空点钞表：每次打开关班面板都要重置，不能带上一班残留。 */
export function blankCounts() {
  return Object.fromEntries(SHIFT_CHANNELS.map((channel) => [channel.key, null]));
}

export const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;

const isBlank = (value) => value === null || value === undefined || value === "";

/** 输入框文本 → 两位小数；空、非法、负数一律当作"还没数" */
export function toActual(value) {
  if (isBlank(value)) return null;
  const raw = String(value).trim();
  if (!raw) return null;
  const number = parseMoneyInput(raw);
  if (!Number.isFinite(number) || number < 0) return null;
  return round2(number);
}

export const formatChannel = (value, currency) =>
  currency === "USD" ? formatMoney(value) : formatBsAmount(value);

export const bareChannel = (value, currency) =>
  currency === "USD"
    ? formatMoney(value, { withSymbol: false })
    : formatBsAmount(value, { withSymbol: false });

export const signedChannel = (value, currency) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "—";
  return `${value > 0 ? "+" : "−"} ${formatChannel(Math.abs(value), currency)}`;
};

export const signedMoney = (value) => {
  if (value === null || value === undefined) return "—";
  if (Math.abs(value) < 0.005) return formatMoney(0);
  return `${value > 0 ? "+" : "−"} ${formatMoney(Math.abs(value))}`;
};

/**
 * 点钞状态。
 *
 * @param {object} options
 * @param {import("vue").Ref<object>} options.current   当前班次数据（含 cash / channels）
 * @param {import("vue").Ref<object>} options.actuals   实点数，键同 SHIFT_CHANNELS
 * @param {import("vue").ComputedRef<boolean>} options.isClosed 班次已关
 * @param {import("vue").ComputedRef<boolean>} options.blind    盲点模式（未关账且后端不给 expected）
 * @param {import("vue").ComputedRef<number>} options.rate      Bs/USD 汇率
 */
export function useShiftCount({ current, actuals, isClosed, blind, rate }) {
  const cash = computed(() => current.value?.cash || {});
  const channels = computed(() => current.value?.channels || {});

  const channelRows = computed(() =>
    SHIFT_CHANNELS.map((def) => {
      const payload = channels.value?.[def.key] || {};
      const expected = round2(payload.expected ?? 0);
      const rawActual = isClosed.value ? payload.actual : actuals.value?.[def.key];
      const actual = toActual(rawActual);
      const diff = actual === null || blind.value ? null : round2(actual - expected);
      return {
        ...def,
        label: localize(def.label),
        expected,
        actual,
        diff,
        expectedText: blind.value ? "—" : formatChannel(expected, def.currency),
        actualText: formatChannel(actual ?? 0, def.currency),
        diffText: signedChannel(diff, def.currency),
      };
    }),
  );

  const allCounted = computed(() => channelRows.value.every((channel) => channel.actual !== null));

  const diff = computed(() => {
    if (isClosed.value) return Number(cash.value.difference_usd ?? 0);
    if (blind.value || !allCounted.value) return null;
    const fxRate = Number(rate.value);
    const hasBsDiff = channelRows.value.some(
      (channel) => channel.currency === "Bs" && Math.abs(channel.diff || 0) >= 0.005,
    );
    if (hasBsDiff && (!Number.isFinite(fxRate) || fxRate <= 0)) return null;
    return round2(
      channelRows.value.reduce(
        (total, channel) =>
          total + (channel.diff || 0) / (channel.currency === "Bs" ? fxRate || 1 : 1),
        0,
      ),
    );
  });

  const hasDiff = computed(() => diff.value !== null && Math.abs(diff.value) >= 0.01);

  const diffTone = (value) => {
    if (value === null || value === undefined || Math.abs(value) < 0.005) return "text-muted";
    return value < 0 ? "text-danger" : "text-warning";
  };

  const totalTone = computed(() => {
    if (diff.value === null) return "text-muted";
    if (Math.abs(diff.value) < 0.01) return "text-success";
    return diff.value < 0 ? "text-danger" : "text-warning";
  });

  /** 双币两份小计：Bs 渠道与 USD 渠道分开，避免汇率折算把它们揉成一个数 */
  const closeSummary = computed(() => {
    const bsRows = channelRows.value.filter((channel) => channel.currency === "Bs");
    const usdRow = channelRows.value.find((channel) => channel.key === "cashUsd");
    const bsComplete = bsRows.every((channel) => channel.actual !== null);
    const expectedBs = blind.value
      ? null
      : round2(bsRows.reduce((total, channel) => total + channel.expected, 0));
    const countedBs = bsComplete
      ? round2(bsRows.reduce((total, channel) => total + (channel.actual || 0), 0))
      : null;
    const diffBs = bsComplete
      ? round2(bsRows.reduce((total, channel) => total + (channel.diff || 0), 0))
      : null;
    return {
      expectedBs,
      countedBs,
      diffBs,
      expectedUsd: blind.value ? null : round2(usdRow?.expected ?? 0),
      countedUsd: usdRow?.actual ?? null,
      diffUsd: usdRow?.diff ?? null,
    };
  });

  const statusPill = computed(() => {
    if (isClosed.value) {
      return { text: localize("Cerrada"), class: "border-success/20 bg-success/10 text-success" };
    }
    if (diff.value === null) {
      return { text: localize("Caja abierta"), class: "border-accent/20 bg-accent/10 text-accent" };
    }
    if (hasDiff.value) {
      return { text: localize("Con diferencia"), class: "border-warning/25 bg-warning/10 text-warning" };
    }
    return { text: localize("Cuadrado"), class: "border-success/20 bg-success/10 text-success" };
  });

  return {
    cash,
    channels,
    channelRows,
    allCounted,
    diff,
    hasDiff,
    diffTone,
    totalTone,
    closeSummary,
    statusPill,
  };
}
