// @ts-check
const POSITION_DIFF_KEYS = [
  "x_mm",
  "y_mm",
  "w_mm",
  "h_mm",
  "font_scale",
  "align",
  "padding_mm",
  "border",
  "border_width_mm",
  "border_color",
  "background_color",
];

/**
 * Pure structural diff between two print template bodies.
 */
export function diffBodies(baseBody, nextBody, { templateSettingsOptions = [], labelLayoutOptions = [] } = {}) {
  const rows = [];
  const base = baseBody || {};
  const next = nextBody || {};
  const baseSize = base.paper_size || {};
  const nextSize = next.paper_size || {};
  if (baseSize.width_mm !== nextSize.width_mm || baseSize.height_mm !== nextSize.height_mm) {
    rows.push({
      label: "paper_size",
      from: `${baseSize.width_mm || "-"}×${baseSize.height_mm || "-"} mm`,
      to: `${nextSize.width_mm || "-"}×${nextSize.height_mm || "-"} mm`,
    });
  }
  const baseSettings = base.settings || {};
  const nextSettings = next.settings || {};
  if ((base.orientation || "") !== (next.orientation || "")) {
    rows.push({
      label: "orientation",
      from: String(base.orientation || "portrait"),
      to: String(next.orientation || "portrait"),
    });
  }
  for (const opt of templateSettingsOptions) {
    if (JSON.stringify(baseSettings[opt.key]) !== JSON.stringify(nextSettings[opt.key])) {
      rows.push({
        label: `settings.${opt.key}`,
        from: String(baseSettings[opt.key] ?? "—"),
        to: String(nextSettings[opt.key] ?? "—"),
      });
    }
  }
  const baseLayout = base.layout || {};
  const nextLayout = next.layout || {};
  for (const opt of labelLayoutOptions) {
    if (JSON.stringify(baseLayout[opt.key]) !== JSON.stringify(nextLayout[opt.key])) {
      rows.push({
        label: `layout.${opt.key}`,
        from: String(baseLayout[opt.key] ?? "—"),
        to: String(nextLayout[opt.key] ?? "—"),
      });
    }
  }
  const basePositions = base.positions || {};
  const nextPositions = next.positions || {};
  for (const type of new Set([...Object.keys(basePositions), ...Object.keys(nextPositions)])) {
    const aBox = basePositions[type] || {};
    const bBox = nextPositions[type] || {};
    for (const key of POSITION_DIFF_KEYS) {
      if (JSON.stringify(aBox[key]) !== JSON.stringify(bBox[key])) {
        rows.push({
          label: `positions.${type}.${key}`,
          from: String(aBox[key] ?? "—"),
          to: String(bBox[key] ?? "—"),
        });
      }
    }
  }
  const orderOf = (body) =>
    (body.blocks || [])
      .filter((b) => b && b.enabled)
      .map((b) => b.type)
      .join(" → ");
  if (orderOf(base) !== orderOf(next)) {
    rows.push({ label: "orden", from: orderOf(base) || "—", to: orderOf(next) || "—" });
  }
  const byType = (body) => {
    const map = new Map();
    for (const b of body.blocks || []) if (b && b.type) map.set(b.type, b);
    return map;
  };
  const baseMap = byType(base);
  const nextMap = byType(next);
  const types = new Set([...baseMap.keys(), ...nextMap.keys()]);
  for (const type of types) {
    const a = baseMap.get(type);
    const b = nextMap.get(type);
    const aOn = Boolean(a?.enabled);
    const bOn = Boolean(b?.enabled);
    if (aOn !== bOn) {
      rows.push({ label: `${type}.enabled`, from: String(aOn), to: String(bOn) });
    }
    const keys = new Set([...Object.keys(a?.options || {}), ...Object.keys(b?.options || {})]);
    for (const key of keys) {
      const av = a?.options?.[key];
      const bv = b?.options?.[key];
      if (key === "columns" && Array.isArray(av) && Array.isArray(bv)) {
        const aCols = new Map(av.map((entry) => [entry.key, entry]));
        const bCols = new Map(bv.map((entry) => [entry.key, entry]));
        const aOrder = av.map((entry) => entry.key).join(" → ");
        const bOrder = bv.map((entry) => entry.key).join(" → ");
        if (aOrder !== bOrder) rows.push({ label: `${type}.columns.orden`, from: aOrder, to: bOrder });
        for (const colKey of new Set([...aCols.keys(), ...bCols.keys()])) {
          const left = aCols.get(colKey) || {};
          const right = bCols.get(colKey) || {};
          for (const field of ["visible", "width", "align", "label"]) {
            if (String(left[field] ?? "") !== String(right[field] ?? "")) {
              rows.push({
                label: `${type}.columns.${colKey}.${field}`,
                from: String(left[field] ?? "—"),
                to: String(right[field] ?? "—"),
              });
            }
          }
        }
        continue;
      }
      if (JSON.stringify(av) !== JSON.stringify(bv)) {
        rows.push({ label: `${type}.${key}`, from: String(av ?? "—"), to: String(bv ?? "—") });
      }
    }
  }
  return rows;
}
