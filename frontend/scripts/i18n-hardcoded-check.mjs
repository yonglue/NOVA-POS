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
import { fileURLToPath } from "node:url";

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

if (violations) {
  console.error(`\n✗ 发现 ${violations} 处硬编码 label。请改用 $tv("...") 或 localize("...")。`);
  process.exit(1);
}

console.log(`✓ ${TARGETS.length} 个页面未发现硬编码 label。`);
