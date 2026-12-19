#!/usr/bin/env node
/**
 * 词库覆盖率校验：找出 $tv() / localize() / localizeTemplate() 用了、但 phrasebook 里没有的词条。
 *
 * 这套项目里 phrasebook 的 key 就是西语原文，翻译调用传入的字符串直接查表；
 * 一旦两边不一致就会静默回退成原文，译文全丢。这个脚本就是防这个的。
 *
 * 用法：node scripts/check-phrasebook.mjs
 * 退出码 1 = 有缺口。
 */
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { pathToFileURL } from "node:url";

const ROOT = new URL("..", import.meta.url).pathname;
const SRC = join(ROOT, "src");
const PHRASEBOOK = join(SRC, "locales/phrasebook.js");

// 1) 词库 key（直接加载真实词典，兼容单双引号与转义）
const { PHRASEBOOK: book } = await import(pathToFileURL(PHRASEBOOK).href);
const keys = new Set(Object.keys(book || {}));

// 2) 所有 .vue / .js 里的 $tv("...") / localize("...") / localizeTemplate("...")
const files = [];
(function walk(dir) {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    const st = statSync(full);
    if (st.isDirectory()) walk(full);
    else if (/\.(vue|js)$/.test(name)) files.push(full);
  }
})(SRC);

const CJK = /[\u4e00-\u9fa5]/;
const missing = [];
for (const file of files) {
  if (file.endsWith("phrasebook.js")) continue;
  const text = readFileSync(file, "utf8");
  for (const m of text.matchAll(/(?:\$tv|\blocalize|\blocalizeTemplate)\(\s*(['"])((?:(?!\1).)*)\1/gs)) {
    const key = m[2].replace(/\\(['"\\nrt])/g, (_, c) => ({ n: "\n", r: "\r", t: "\t", "'": "'", '"': '"', "\\": "\\" }[c]));
    if (!key.trim()) continue;
    if (keys.has(key)) continue;
    // 纯中文的源文案属于残留，单独报
    missing.push({ file: relative(ROOT, file), key, cjk: CJK.test(key) });
  }
}

if (missing.length === 0) {
  console.log(`OK: ${keys.size} 条词条，$tv()/localize()/localizeTemplate() 全部命中`);
  process.exit(0);
}

console.log(`缺口 ${missing.length} 处：`);
for (const item of missing) {
  console.log(`  ${item.cjk ? "[中文残留] " : ""}${item.file}  ${JSON.stringify(item.key)}`);
}
process.exit(1);
