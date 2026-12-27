// @ts-check
/**
 * 热敏纸宽（80mm / 58mm）的本地设置。
 * 桌面端代理与浏览器降级共用同一设置，键名沿用 print-agent 的纸宽概念。
 */

export const THERMAL_PAPERS = ["thermal80", "thermal58"];
export const THERMAL_PAPER_KEY = "novapos_thermal_paper";

export const normalizeThermalPaper = (value) =>
  THERMAL_PAPERS.includes(value) ? value : "thermal80";

export const getThermalPaper = () => {
  try {
    return normalizeThermalPaper(localStorage.getItem(THERMAL_PAPER_KEY));
  } catch {
    return "thermal80";
  }
};

export const setThermalPaper = (value) => {
  const paper = normalizeThermalPaper(value);
  try {
    localStorage.setItem(THERMAL_PAPER_KEY, paper);
  } catch {
    // 隐私模式 / 无 localStorage：使用默认值即可，不阻塞打印。
  }
  return paper;
};