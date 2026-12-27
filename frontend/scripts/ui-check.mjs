#!/usr/bin/env node
/**
 * UI 一致性自查（静态扫描）
 * 用法：npm run ui:check
 *
 * 检查项：
 *  1. 暗色高危写法：bg-white（小票除外）、任意值颜色、text-black、浅色 tint 无映射
 *  2. 共享组件采用率：原生 <table>/<button> 剩余数量（迁移进度）
 *  3. 表格里是否又写回 py-*（纵向密度应由 style.css 统一）
 *  4. 金额是否绕过 utils/money.js
 */
import fs from "fs";
import path from "path";

const ROOT = path.resolve(process.cwd(), "src");
const files = [];
(function walk(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.(vue|js)$/.test(p)) files.push(p);
  }
})(ROOT);

const rules = [
  {
    id: "hardcoded-white",
    // 允许 bg-white/10、bg-white/20 这类在品牌渐变上的半透明叠加
    desc: "写死 bg-white（非半透明、非小票）",
    re: /(?<!:)bg-white(?![\/])/g,
  },
  {
    // style.css 没有定义任何 -soft 底色，写了也生成不出 CSS。
    // 状态底色一律用 bg-{token}/10；wholesale-soft 是唯一真实定义的例外。
    // AppButton 的 variant="danger-soft" 不是 CSS 类，这里只匹配 bg- 前缀。
    id: "undef-soft-token",
    desc: "未定义的 -soft 底色（应改用 bg-{token}/10）",
    re: /bg-(?:accent|success|warning|danger|info)-soft\b/g,
  },
  {
    // 例外：#25D366 是 WhatsApp 品牌色；dark:bg-[#0b1120] 是登录页刻意加深的底色
    id: "arbitrary-color",
    desc: "任意值颜色（品牌色/登录底已豁免）",
    re: /(bg|text|border)-\[#(?!(?:0b1120|25D366))[0-9a-fA-F]{3,8}\]/g,
  },
  {
    id: "text-black",
    desc: "text-black（小票区除外）",
    re: /(?<!:)text-black/g,
  },
  {
    // !py-0 是空的合法写法，不算违规
    id: "table-py",
    desc: "表格 th/td 又写了 py-*（!py-0 除外）",
    re: /<t[dh][^>]*class="[^"]*(?<!!)\s py-(?!0\b)[a-z0-9.]*/g,
  },
  {
    id: "cell-py-override",
    desc: "BaseTable 的 cellClass/headerClass 又写了 py-*（行高应由 style.css 统一）",
    re: /(cellClass|headerClass):\s*['"][^'"]*\bpy-\d/g,
  },
  {
    id: "modal-hardcoded-scrim",
    desc: "弹窗遮罩写死 dark 色（应统一用 erp-modal-overlay）",
    re: /fixed inset-0[^"]*bg-(?:slate|black|gray)-\d{2,3}\/\d{2,3}/g,
  },
  {
    id: "redundant-ui-alias",
    desc: "文案又写入纯别名括号（Fiado / Distribuidor / Minorista / Compra / Venta / Arqueo Teórico / Cerrar / Contacto / Cumplimiento）",
    re: /\((?:Fiado|fiado|Distribuidor|Minorista|minorista|Compra|Venta|Arqueo Teórico|Cerrar|Contacto|Cumplimiento)\)/g,
  },
  {
    id: "raw-price",
    // 排除 CSS 尺寸单位（%、mm、px），避免把版式布局计算误报成手写金额
    desc: "手写 toFixed 金额（应用 money.js）",
    re: /\.toFixed\(2\)(?!\s*(?:\)\s*\+\s*["']%|\}\s*(?:%|mm|px)|\+\s*["'](?:%|mm|px)))/g,
  },
  {
    id: "dup-money-fmt",
    desc: "本地重复实现千分位（应统一走 utils/money.js）",
    re: /toLocaleString\(["']en-US["']/g,
  },
];

const BRAND_PALETTE_FILES = new Set([
  "components/LoginView.vue",
  "display/CustomerDisplayView.vue",
]);
let total = 0;
const byRule = {};
const detail = {};
// 逐行扫描：便于做"同一行含 receipt-paper 即豁免"这类精确例外
for (const f of files) {
  const src = fs.readFileSync(f, "utf-8");
  const rel = path.relative(ROOT, f);
  const lines = src.split("\n");
  const isMoneyUtil = rel.endsWith("utils/money.js"); // 金额格式化工具自身允许用 toFixed
  for (const r of rules) {
    let n = 0;
    for (const line of lines) {
      if (line.includes("receipt-paper")) continue; // 小票预览区：白底黑字是设计意图
      if (line.includes("data-ui-allow-bg-white")) continue; // 显式豁免：开关圆点等必须为纯白的中性控件
      if (isMoneyUtil) continue; // 金额工具自身是唯一实现处
      // 登录品牌页与客显使用独立设计色板，不跟随后台主题 token。
      if (r.id === "arbitrary-color" && BRAND_PALETTE_FILES.has(rel)) continue;
      // 打印预览画布背景固定使用中性纸台灰，避免暗色主题下与白纸边界混淆。
      if (
        r.id === "arbitrary-color" &&
        (rel === "components/PrintTemplatesPanel.vue" || rel === "components/print/TemplatePreviewWorkspace.vue") &&
        line.includes("bg-[#e8ecf2]")
      ) continue;
      r.re.lastIndex = 0;
      const m = line.match(r.re);
      if (m) n += m.length;
    }
    if (n) {
      byRule[r.id] = (byRule[r.id] || 0) + n;
      total += n;
      (detail[r.id] ||= []).push(`${rel} (${n})`);
    }
  }
}

const count = (re) => files.reduce((n, f) => {
  const s = fs.readFileSync(f, "utf-8");
  return n + ((s.match(re) || []).length);
}, 0);

console.log("\n=== UI 一致性自查 ===\n");
for (const r of rules) {
  const n = byRule[r.id] || 0;
  console.log(`${n === 0 ? "✓" : "!"} ${r.desc}: ${n}`);
  if (n && n <= 12) detail[r.id].forEach((d) => console.log(`    - ${d}`));
}

console.log("\n=== 共享组件迁移进度 ===");
console.log(`原生 <table>（文件数）: ${files.filter((f) => /<table/.test(fs.readFileSync(f, "utf-8"))).length}`);
console.log(`BaseTable 使用文件数    : ${files.filter((f) => /<BaseTable/.test(fs.readFileSync(f, "utf-8"))).length}`);
console.log(`原生 <button> 出现次数   : ${count(/<button/g)}`);
console.log(`AppButton 出现次数       : ${count(/<AppButton/g)}`);

console.log("\n提示：样式类问题会在运行时以暗色截图暴露；这里只挡住已知高危写法。\n");
process.exit(total === 0 ? 0 : 1);
