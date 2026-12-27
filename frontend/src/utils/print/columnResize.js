// @ts-check
/**
 * 纸面拖拽列宽辅助：把预览表格的百分比宽度转换为后端 columns[].width（1–60 相对份额）。
 * width=0 表示自动；这里只在用户实际拖动时把可见列固化为显式份额。
 */

const MIN_COL_PCT = 4;

/** 拖动相邻两列分隔线：保持两列总宽不变，每列至少保留 MIN_COL_PCT%。 */
export function dragColumnWidths(basePercents, leftIndex, deltaPct) {
  const pcts = (basePercents || []).map((v) => Math.max(0, Number(v) || 0));
  const rightIndex = leftIndex + 1;
  if (leftIndex < 0 || rightIndex >= pcts.length) return pcts;
  const pairSum = pcts[leftIndex] + pcts[rightIndex];
  if (pairSum <= 0) return pcts;
  const minPct = Math.min(MIN_COL_PCT, pairSum * 0.2);
  const nextLeft = Math.max(minPct, Math.min(pairSum - minPct, pcts[leftIndex] + deltaPct));
  pcts[leftIndex] = nextLeft;
  pcts[rightIndex] = pairSum - nextLeft;
  return pcts;
}

/**
 * 将百分比宽度数组转换为 1–60 的整数 width，归一化后尽量还原原百分比。
 * 若最大列超过 60%，整体按比例缩小到最大 60，避免超过后端上限。
 */
export function allocateColumnWidths(percents) {
  const pcts = (percents || []).map((v) => Math.max(0, Number(v) || 0));
  const n = pcts.length;
  if (!n) return [];
  const maxPct = Math.max(...pcts);
  const targetSum = Math.max(
    n,
    maxPct > 60 ? Math.floor((60 / maxPct) * 100) : 100,
  );
  const raw = pcts.map((p) => (p / 100) * targetSum);
  const ints = raw.map((v) => Math.max(1, Math.floor(v)));
  let diff = targetSum - ints.reduce((a, b) => a + b, 0);
  if (diff > 0) {
    const order = raw
      .map((v, i) => ({ i, frac: v - Math.floor(v) }))
      .sort((a, b) => b.frac - a.frac);
    let cursor = 0;
    while (diff > 0 && order.length) {
      ints[order[cursor % order.length].i] += 1;
      cursor += 1;
      diff -= 1;
    }
  } else if (diff < 0) {
    let guard = 0;
    while (diff < 0 && guard < 1000) {
      guard += 1;
      let maxIdx = 0;
      for (let i = 1; i < n; i += 1) {
        if (ints[i] > ints[maxIdx]) maxIdx = i;
      }
      if (ints[maxIdx] <= 1) break;
      ints[maxIdx] -= 1;
      diff += 1;
    }
  }
  return ints.map((v) => Math.max(1, Math.min(60, v)));
}
