// 从 src/locales/phrasebook.js 生成按语言拆分的 JSON 词典。
// 运行时只按当前语言 fetch 一份 JSON，避免把 3800+ 条中英文词条全部打进 JS bundle。
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");
const sourceUrl = pathToFileURL(resolve(root, "src/locales/phrasebook.js")).href;
const { PHRASEBOOK } = await import(`${sourceUrl}?t=${Date.now()}`);

const dictionaries = { zh: {}, en: {}, es: {} };
for (const [key, entry] of Object.entries(PHRASEBOOK || {})) {
  if (!entry || typeof entry !== "object") continue;
  if (typeof entry.zh === "string") dictionaries.zh[key] = entry.zh;
  if (typeof entry.en === "string") dictionaries.en[key] = entry.en;
  // 西语原文就是 key，只把大小写/措辞有修正的条目单独输出，保持旧版 es 文案完全一致
  if (typeof entry.es === "string" && entry.es !== key) dictionaries.es[key] = entry.es;
}

const outDir = resolve(root, "public/locales");
mkdirSync(outDir, { recursive: true });
for (const [lang, data] of Object.entries(dictionaries)) {
  const outFile = resolve(outDir, `phrasebook-${lang}.json`);
  writeFileSync(outFile, JSON.stringify(data), "utf8");
  console.log(`[phrasebook] ${lang}: ${Object.keys(data).length} entries -> ${outFile}`);
}