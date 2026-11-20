// scripts/scan-i18n-keys.mjs
import fs from 'node:fs'
import path from 'node:path'

const ROOT = process.cwd()
const I18N_FILE = path.join(ROOT, 'frontend/src/composables/useI18n.js')
const SCAN_DIR = path.join(ROOT, 'frontend/src')
const SKIP_DIRS = new Set(['node_modules', 'dist', 'locales', 'i18n'])
const SKIP_FILES = new Set(['useI18n.js'])

function extractTranslationsObject(src) {
  const marker = 'const translations ='
  const start = src.indexOf(marker)
  if (start === -1) throw new Error('未找到 "const translations ="')
  let i = src.indexOf('{', start)
  let depth = 0, inString = false, stringChar = '', escape = false
  for (; i < src.length; i++) {
    const c = src[i]
    if (escape) { escape = false; continue }
    if (inString) {
      if (c === '\\') { escape = true; continue }
      if (c === stringChar) inString = false
      continue
    }
    if (c === '"' || c === "'" || c === '`') { inString = true; stringChar = c; continue }
    if (c === '{') depth++
    else if (c === '}') { depth--; if (depth === 0) return src.slice(start + marker.length, i + 1).trim() }
  }
  throw new Error('花括号不匹配')
}

function flatten(obj, prefix = '') {
  const out = {}
  for (const [k, v] of Object.entries(obj || {})) {
    const full = prefix ? `${prefix}.${k}` : k
    if (v && typeof v === 'object' && !Array.isArray(v)) Object.assign(out, flatten(v, full))
    else out[full] = v
  }
  return out
}

function walk(dir, files = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.')) continue
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      if (SKIP_DIRS.has(entry.name)) continue
      walk(full, files)
    } else if (/\.(vue|js|mjs)$/.test(entry.name) && !SKIP_FILES.has(entry.name)) {
      files.push(full)
    }
  }
  return files
}

const src = fs.readFileSync(I18N_FILE, 'utf8')
const objStr = extractTranslationsObject(src)
let translations
try {
  translations = new Function(`return (${objStr})`)()
} catch (e) {
  console.error('❌ 解析 translations 失败：', e.message)
  process.exit(1)
}

const langs = Object.keys(translations)
console.log('=== 1. 语言列表 ===')
console.log('语言:', langs.join(', '))
const flat = {}
for (const lang of langs) {
  flat[lang] = flatten(translations[lang])
  console.log(`  ${lang}: ${Object.keys(flat[lang]).length} 个 key`)
}

const baseLang = langs[0]
const baseKeys = new Set(Object.keys(flat[baseLang]))
console.log(`\n=== 2. 三语差集（基准 = ${baseLang}）===`)
for (const lang of langs.slice(1)) {
  const set = new Set(Object.keys(flat[lang]))
  const missing = [...baseKeys].filter(k => !set.has(k))
  const extra = [...set].filter(k => !baseKeys.has(k))
  console.log(`\n-- ${lang}: 缺 ${missing.length}，多 ${extra.length} --`)
  for (const k of missing) console.log(`  MISSING  ${k}  ->  ${JSON.stringify(flat[baseLang][k])}`)
  for (const k of extra) console.log(`  EXTRA    ${k}  ->  ${JSON.stringify(flat[lang][k])}`)
}

console.log('\n=== 3. 空值 key ===')
let anyEmpty = false
for (const lang of langs) {
  const empties = Object.entries(flat[lang]).filter(([, v]) => v == null || v === '')
  if (empties.length) {
    anyEmpty = true
    console.log(`  ${lang}: ${empties.length} 个空值`)
    for (const [k] of empties) console.log(`     ${k}`)
  }
}
if (!anyEmpty) console.log('  无空值')

const allDefinedKeys = new Set()
for (const lang of langs) for (const k of Object.keys(flat[lang])) allDefinedKeys.add(k)

const files = walk(SCAN_DIR)
const usedKeys = new Map()
const dynamicHits = []

const dotPattern = /\b(t|tExt|tAuth|\$t)(?:\.value)?\.([a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)+)/g
const fnPattern  = /\b(t|tExt|\$t)\s*\(\s*['"]([a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)+)['"]\s*\)/g
const dynPattern = /\b(t|tExt|\$t)\s*\(\s*`([^`]*\$\{[^`]*)`\s*\)/g

for (const file of files) {
  const content = fs.readFileSync(file, 'utf8')
  const rel = path.relative(ROOT, file)
  const lines = content.split('\n')
  lines.forEach((line, idx) => {
    let m
    dotPattern.lastIndex = 0
    while ((m = dotPattern.exec(line))) {
      const key = m[2]
      if (!usedKeys.has(key)) usedKeys.set(key, [])
      usedKeys.get(key).push(`${rel}:${idx + 1}`)
    }
    fnPattern.lastIndex = 0
    while ((m = fnPattern.exec(line))) {
      const key = m[2]
      if (!usedKeys.has(key)) usedKeys.set(key, [])
      usedKeys.get(key).push(`${rel}:${idx + 1}`)
    }
    dynPattern.lastIndex = 0
    while ((m = dynPattern.exec(line))) {
      dynamicHits.push(`${rel}:${idx + 1}  ->  ${m[0].slice(0, 80)}`)
    }
  })
}

console.log('\n=== 4. 代码引用 vs 字典 ===')
const undefinedKeys = [...usedKeys.keys()].filter(k => !allDefinedKeys.has(k)).sort()
const unusedKeys = [...allDefinedKeys].filter(k => !usedKeys.has(k)).sort()
console.log(`代码中静态引用的 key 数: ${usedKeys.size}`)
console.log(`字典里定义的 key 数:      ${allDefinedKeys.size}`)
console.log(`\n[UNDEFINED] 代码用了但字典没定义（${undefinedKeys.length} 个）:`)
for (const k of undefinedKeys) {
  console.log(`   ${k}   首次出现: ${usedKeys.get(k)[0]}`)
}
console.log(`\n[UNUSED] 字典定义了但代码没用到（${unusedKeys.length} 个）:`)
for (const k of unusedKeys) console.log(`   ${k}`)

if (dynamicHits.length) {
  console.log(`\n[DYNAMIC] 动态 key（模板字符串，无法静态分析，共 ${dynamicHits.length} 处）:`)
  for (const h of dynamicHits.slice(0, 30)) console.log(`   ${h}`)
  if (dynamicHits.length > 30) console.log(`   ... 还有 ${dynamicHits.length - 30} 处`)
}

console.log('\n=== 扫描完成 ===')
