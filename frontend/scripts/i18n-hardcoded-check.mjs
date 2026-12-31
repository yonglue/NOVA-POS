#!/usr/bin/env node
/**
 * 第一批翻译硬编码门禁。
 *
 * 只检查已迁移的四个页面，避免一次性卡住全仓库历史遗留；
 * 后续每迁完一个页面，就把文件加进 TARGETS。
 *
 * 命中规则：
 *   label="Texto"     模板里的静态 label
 *   label: "Texto"    script 里的表格列 / 选项文案
 * 空 label（纯操作列）和 :label="$tv(...)" 不算。
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");

const TARGETS = [
  "src/components/parts/PartEditForm.vue",
  "src/components/FiscalInvoiceView.vue",
  "src/components/CashRegisterView.vue",
  "src/components/LoginView.vue",
];

const patterns = [
  { name: "模板 label 属性", re: /(?<![:\w-])label\s*=\s*(?:"([^"]*)"|'([^']*)')/g },
  { name: "script label 字段", re: /(?<![:\w-])label\s*:\s*(?:"([^"]*)"|'([^']*)')/g },
];

let violations = 0;

for (const rel of TARGETS) {
  const file = path.join(root, rel);
  const text = fs.readFileSync(file, "utf8");
  const lines = text.split(/\r?\n/);

  for (const { name, re } of patterns) {
    re.lastIndex = 0;
    let match;
    while ((match = re.exec(text)) !== null) {
      const value = (match[1] ?? match[2] ?? "").trim();
      if (!value) continue;
      // 报表类型 X / Z 这类 1–2 位全大写代码不是文案，保留原样。
      if (/^[A-Z]{1,2}$/.test(value)) continue;
      const line = text.slice(0, match.index).split(/\r?\n/).length;
      const source = lines[line - 1]?.trim() || "";
      console.error(`${rel}:${line}  ${name} 未走词典：${source}`);
      violations += 1;
    }
  }
}

// 移动端全部 Vue/JS 文件的 i18n 键存在性检查：所有 $tv/localize/localizeTemplate
// 的字面量 key 必须已登记在 phrasebook.js，避免出现未翻译的回退原文。
const MOBILE_ROOT = path.join(root, "src/mobile");
function walkFiles(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walkFiles(full));
    else if (/\.(vue|js)$/.test(entry.name) && !/\.test\.js$/.test(entry.name)) out.push(full);
  }
  return out;
}

let mobileFiles = 0;
if (fs.existsSync(MOBILE_ROOT)) {
  const sourceUrl = pathToFileURL(path.join(root, "src/locales/phrasebook.js")).href;
  const { PHRASEBOOK } = await import(`${sourceUrl}?t=${Date.now()}`);
  const mobileKeyPattern = /(?:\$tv|localize|localizeTemplate)\(\s*(["'`])((?:\\.|(?!\1).)*)\1/g;
  for (const file of walkFiles(MOBILE_ROOT)) {
    mobileFiles += 1;
    const text = fs.readFileSync(file, "utf8");
    const lines = text.split(/\r?\n/);
    mobileKeyPattern.lastIndex = 0;
    let match;
    while ((match = mobileKeyPattern.exec(text)) !== null) {
      const key = match[2].replace(/\\n/g, "\n").trim();
      if (!key || key.includes("${") || /[\u4e00-\u9fff]/.test(key)) continue;
      if (Object.prototype.hasOwnProperty.call(PHRASEBOOK, key)) continue;
      const line = text.slice(0, match.index).split(/\r?\n/).length;
      const rel = path.relative(root, file);
      console.error(`${rel}:${line}  i18n 键未登记：${key}  ← ${lines[line - 1]?.trim() || ""}`);
      violations += 1;
    }
  }
}

if (violations) {
  console.error(`\n✗ 发现 ${violations} 处 i18n 问题。请改用 $tv("...") / localize("...") 并把新词写进 src/locales/phrasebook.js。`);
  process.exit(1);
}

console.log(`✓ ${TARGETS.length} 个桌面页面未发现硬编码 label；${mobileFiles} 个移动端文件的 i18n 键均已在 phrasebook.js 登记。`);
