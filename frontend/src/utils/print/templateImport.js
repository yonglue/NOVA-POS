// @ts-check
/**
 * 打印模板与自由元素片段的导入归一化纯函数（从 PrintTemplatesPanel.vue 抽离）。
 * 无 Vue 依赖，便于单元测试与复用。
 */

export const IMPORT_ELEMENT_ID_RE = /^[a-zA-Z][a-zA-Z0-9_-]{0,39}$/;

export function addImportFix(map, key, count = 1) {
  if (!count) return;
  map[key] = (map[key] || 0) + count;
}

export function importFixesToArray(map) {
  return Object.entries(map || {}).map(([key, count]) => ({ key, count }));
}

export function coerceImportBoolean(value, fallback) {
  if (typeof value === "boolean") return value;
  if (value === "true" || value === 1) return true;
  if (value === "false" || value === 0) return false;
  return fallback;
}

export function makeImportElementId(type, used) {
  const stem = `el_${String(type || "el").replace(/[^a-zA-Z0-9_]/g, "")}_imp`.slice(0, 32);
  let seq = 1;
  let candidate = "";
  do {
    candidate = `${stem}_${seq}`.slice(0, 40);
    seq += 1;
  } while (used.has(candidate));
  return candidate;
}

export function mergeKnownImportObject(source, defaults, fixesMap) {
  const result = JSON.parse(JSON.stringify(defaults || {}));
  if (!source || typeof source !== "object" || Array.isArray(source)) return result;
  let unknown = 0;
  for (const [key, value] of Object.entries(source)) {
    if (!(key in result)) {
      unknown += 1;
      continue;
    }
    const fallback = result[key];
    if (typeof fallback === "boolean") {
      const next = coerceImportBoolean(value, fallback);
      if (next !== value) addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
      result[key] = next;
    } else if (typeof fallback === "number") {
      const num = Number(value);
      if (Number.isFinite(num)) result[key] = num;
      else {
        addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
        result[key] = fallback;
      }
    } else if (typeof fallback === "string") {
      result[key] = String(value ?? "");
    } else {
      result[key] = JSON.parse(JSON.stringify(value));
    }
  }
  addImportFix(fixesMap, "Se omitieron campos desconocidos", unknown);
  return result;
}

/**
 * 归一化自由元素数组。
 * @param {unknown} raw
 * @param {{ defaults: Record<string, any>, typeKeys: Set<string>, fieldKeys: Set<string>, allowedKeys: Set<string>, fallbackField?: string }} ctx
 */
export function normalizeImportElements(raw, ctx) {
  const fixes = {};
  if (!Array.isArray(raw)) {
    return { elements: [], fixes, invalidList: raw !== undefined && raw !== null };
  }
  const { defaults, typeKeys, fieldKeys, allowedKeys, fallbackField } = ctx;
  const cleaned = [];
  const used = new Set();
  for (const entry of raw) {
    if (!entry || typeof entry !== "object" || Array.isArray(entry) || !typeKeys.has(String(entry.type || ""))) {
      addImportFix(fixes, "Se omitieron elementos inválidos");
      continue;
    }
    const copy = JSON.parse(JSON.stringify(entry));
    let unknownFields = 0;
    for (const key of Object.keys(copy)) {
      if (!allowedKeys.has(key)) {
        delete copy[key];
        unknownFields += 1;
      }
    }
    addImportFix(fixes, "Se omitieron campos desconocidos", unknownFields);
    const type = String(copy.type);
    copy.type = type;
    let id = typeof copy.id === "string" ? copy.id.trim() : "";
    if (!IMPORT_ELEMENT_ID_RE.test(id)) {
      id = makeImportElementId(type, used);
      addImportFix(fixes, "Se corrigieron ID inválidos");
    } else if (used.has(id)) {
      id = makeImportElementId(type, used);
      addImportFix(fixes, "Se renombraron ID duplicados");
    }
    copy.id = id;
    used.add(id);
    if (type === "field") {
      const field = typeof copy.field === "string" ? copy.field.trim() : "";
      if (!fieldKeys.has(field)) {
        if (!fallbackField) {
          addImportFix(fixes, "Se omitieron elementos inválidos");
          used.delete(id);
          continue;
        }
        copy.field = fallbackField;
        addImportFix(fixes, "Se corrigieron campos de datos desconocidos");
      } else {
        copy.field = field;
      }
    } else {
      copy.field = "";
    }
    for (const [key, fallback] of Object.entries(defaults)) {
      if (copy[key] === undefined || copy[key] === null) copy[key] = JSON.parse(JSON.stringify(fallback));
    }
    let rangeFix = false;
    for (const key of ["x_mm", "y_mm", "w_mm", "h_mm"]) {
      const num = Number(copy[key]);
      const fallback = Number(defaults[key]);
      if (!Number.isFinite(num) || num < 0) {
        copy[key] = Number.isFinite(fallback) && fallback >= 0 ? Math.round(fallback * 10) / 10 : 0;
        rangeFix = true;
      } else {
        copy[key] = Math.round(num * 10) / 10;
      }
    }
    const fontSize = Number(copy.font_size);
    if (!Number.isFinite(fontSize) || fontSize < 5 || fontSize > 40) {
      const fallback = Number(defaults.font_size);
      copy.font_size = Number.isFinite(fallback) ? Math.min(40, Math.max(5, fallback)) : 10;
      rangeFix = true;
    } else {
      copy.font_size = Math.round(fontSize * 10) / 10;
    }
    const padding = Number(copy.padding_mm);
    if (!Number.isFinite(padding) || padding < 0 || padding > 8) {
      const fallback = Number(defaults.padding_mm);
      copy.padding_mm = Number.isFinite(fallback) ? Math.min(8, Math.max(0, fallback)) : 0;
      rangeFix = true;
    }
    for (const key of ["enabled", "locked", "flip_h", "flip_v", "underline", "uppercase", "border"]) {
      const expected = Boolean(defaults[key]);
      const next = coerceImportBoolean(copy[key], expected);
      if (next !== copy[key]) rangeFix = true;
      copy[key] = next;
    }
    copy.parent_id = typeof copy.parent_id === "string" ? copy.parent_id.trim() : "";
    addImportFix(fixes, "Se corrigieron valores fuera de rango", rangeFix ? 1 : 0);
    cleaned.push(copy);
  }
  const byId = new Map(cleaned.map((el) => [el.id, el]));
  let parentFixes = 0;
  for (const el of cleaned) {
    if (el.type === "group" && el.parent_id) {
      el.parent_id = "";
      parentFixes += 1;
    }
  }
  for (const el of cleaned) {
    const pid = String(el.parent_id || "").trim();
    if (!pid) {
      el.parent_id = "";
      continue;
    }
    const parent = byId.get(pid);
    if (!parent || parent.id === el.id || parent.type !== "group" || parent.parent_id) {
      el.parent_id = "";
      parentFixes += 1;
    } else {
      el.parent_id = pid;
    }
  }
  addImportFix(fixes, "Se limpiaron referencias de contenedor inválidas", parentFixes);
  return { elements: cleaned, fixes, invalidList: false };
}

export function normalizeImportedSnippets(raw, elementCtx) {
  const list = Array.isArray(raw) ? raw : Array.isArray(raw?.snippets) ? raw.snippets : null;
  if (!list) return { errorKey: "Archivo de fragmentos inválido", fixes: [] };
  const fixes = {};
  const now = Date.now().toString(36);
  const items = [];
  list.forEach((item, index) => {
    if (!item || typeof item !== "object" || Array.isArray(item) || typeof item.name !== "string") {
      addImportFix(fixes, "Se omitieron fragmentos inválidos");
      return;
    }
    const name = item.name.trim().slice(0, 30);
    if (!name || !Array.isArray(item.elements)) {
      addImportFix(fixes, "Se omitieron fragmentos inválidos");
      return;
    }
    const normalized = normalizeImportElements(item.elements, elementCtx);
    for (const [key, count] of Object.entries(normalized.fixes)) addImportFix(fixes, key, count);
    if (!normalized.elements.length) {
      addImportFix(fixes, "Se omitieron fragmentos inválidos");
      return;
    }
    items.push({
      id: `sn_imp_${now}_${index}_${Math.random().toString(36).slice(2, 6)}`,
      name,
      elements: normalized.elements,
    });
  });
  if (!items.length) return { errorKey: "Archivo de fragmentos inválido", fixes: importFixesToArray(fixes) };
  return { items, fixes: importFixesToArray(fixes) };
}

/**
 * 归一化导入的单个模板 JSON body。
 * @param {unknown} raw
 * @param {{
 *   blockDefs: Record<string, any>,
 *   settingsDefaults?: Record<string, any>,
 *   layoutDefaults?: Record<string, any>,
 *   family: string,
 *   orientationSupported: boolean,
 *   orientationDefault: string,
 *   elementsAvailable: boolean,
 *   elementLimit: number,
 *   elementCtx: Parameters<typeof normalizeImportElements>[1],
 *   ensureBodyColumns?: (body: any) => void,
 * }} opts
 */
export function normalizeImportedBody(raw, opts) {
  /** @type {any} */
  const rawAny = raw;
  const source = rawAny && typeof rawAny === "object" && rawAny.body && typeof rawAny.body === "object" ? rawAny.body : rawAny;
  if (!source || typeof source !== "object" || Array.isArray(source) || !Array.isArray(source.blocks)) {
    return { errorKey: "Archivo JSON inválido: falta la lista de bloques (blocks)." };
  }
  const fixesMap = {};
  const allowedBlockSet = new Set(Object.keys(opts.blockDefs || {}));
  const seenBlocks = new Set();
  const blocks = [];
  let droppedBlocks = 0;
  let duplicateBlocks = 0;
  for (const block of source.blocks) {
    const type = block && typeof block === "object" && typeof block.type === "string" ? block.type : "";
    if (!type || (allowedBlockSet.size && !allowedBlockSet.has(type))) {
      droppedBlocks += 1;
      continue;
    }
    if (seenBlocks.has(type)) {
      duplicateBlocks += 1;
      continue;
    }
    seenBlocks.add(type);
    let enabled = true;
    if (block.enabled !== undefined) {
      enabled = coerceImportBoolean(block.enabled, true);
      if (enabled !== block.enabled) addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
    }
    blocks.push({
      type,
      enabled,
      options: block.options && typeof block.options === "object" && !Array.isArray(block.options)
        ? JSON.parse(JSON.stringify(block.options))
        : {},
    });
  }
  addImportFix(fixesMap, "Se omitieron bloques inválidos", droppedBlocks);
  addImportFix(fixesMap, "Se omitieron bloques duplicados", duplicateBlocks);
  if (!blocks.length) {
    return { errorKey: "Archivo JSON inválido: falta la lista de bloques (blocks).", fixes: importFixesToArray(fixesMap) };
  }
  const body = { schema: source.schema ?? 1, blocks };
  if (source.paper_size && typeof source.paper_size === "object") {
    const width = Number(source.paper_size.width_mm);
    const height = Number(source.paper_size.height_mm);
    if (Number.isFinite(width) && width > 0 && Number.isFinite(height) && height > 0) {
      body.paper_size = { width_mm: Math.round(width * 10) / 10, height_mm: Math.round(height * 10) / 10 };
    } else {
      addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
    }
  }
  const settingsDefaults = opts.settingsDefaults || { copies: 1, hide_empty_blocks: false };
  body.settings = mergeKnownImportObject(source.settings, settingsDefaults, fixesMap);
  if (opts.family === "label") {
    body.layout = mergeKnownImportObject(source.layout, opts.layoutDefaults || {}, fixesMap);
  }
  if (opts.orientationSupported) {
    const rawOrientation = source.orientation;
    const validOrientation = rawOrientation === "portrait" || rawOrientation === "landscape";
    body.orientation = validOrientation ? rawOrientation : opts.orientationDefault;
    if (rawOrientation !== undefined && !validOrientation) {
      addImportFix(fixesMap, "Se corrigieron valores fuera de rango");
    }
  } else if (source.orientation !== undefined) {
    addImportFix(fixesMap, "Se omitieron campos desconocidos", 1);
  }
  if (source.positions && typeof source.positions === "object" && !Array.isArray(source.positions)) {
    body.positions = JSON.parse(JSON.stringify(source.positions));
  }
  if (source.elements !== undefined) {
    if (!opts.elementsAvailable) {
      const droppedCount = Array.isArray(source.elements) ? Math.max(1, source.elements.length) : 1;
      addImportFix(fixesMap, "Se omitieron elementos no admitidos para este documento", droppedCount);
    } else {
      const normalizedElements = normalizeImportElements(source.elements, opts.elementCtx);
      for (const [key, count] of Object.entries(normalizedElements.fixes)) addImportFix(fixesMap, key, count);
      if (normalizedElements.invalidList) addImportFix(fixesMap, "Se omitieron elementos inválidos");
      if (normalizedElements.elements.length > opts.elementLimit) {
        return {
          errorKey: "El archivo supera el límite de elementos",
          errorDetail: `${normalizedElements.elements.length}/${opts.elementLimit}`,
          fixes: importFixesToArray(fixesMap),
        };
      }
      if (normalizedElements.elements.length) body.elements = normalizedElements.elements;
    }
  }
  if (typeof opts.ensureBodyColumns === "function") opts.ensureBodyColumns(body);
  return { body, fixes: importFixesToArray(fixesMap) };
}
