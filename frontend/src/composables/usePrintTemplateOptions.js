import { computed, ref } from "vue";
import {
  BookOpenText,
  CalendarClock,
  ClipboardList,
  Clock,
  FileBarChart,
  FileText,
  ReceiptText,
  ShoppingCart,
  Tag,
  Wallet,
} from "lucide-vue-next";
import { localize } from "./useI18n";
import { buildPreviewSwitcher, previewPaperShort, printComboKey } from "../utils/print/previewSwitcher";
import { applyPresetToDraft, presetMatchesDraft } from "../utils/print/templatePresets";
import { getThermalPaper, setThermalPaper } from "../utils/print/thermalPaper";
import { getPdfPaper, setPdfPaper } from "../utils/print/pdfPaper";

const DOC_ICONS = {
  sales_order: FileText,
  quotation: BookOpenText,
  control_interno: ClipboardList,
  purchase_order: ShoppingCart,
  sales_receipt: ReceiptText,
  label: Tag,
  client_statement: FileBarChart,
  shift_close: Clock,
  daily_close: CalendarClock,
  payroll_slip: Wallet,
};

const THERMAL_PAPER_OPTIONS = [
  { value: "thermal80", label: "80 mm" },
  { value: "thermal58", label: "58 mm" },
];

const PDF_PAPER_OPTIONS = [
  { value: "a4", label: "A4" },
  { value: "a5", label: "A5" },
  { value: "letter", label: "Carta" },
];

const PRESET_PREVIEW_LINES = {
  classic: [70, 100, 86, 62],
  compact: [75, 100, 100, 100, 70, 88],
  minimal: [68, 100, 55],
  detailed: [65, 100, 82, 100, 74, 100, 62, 88],
};

const LAYOUT_CHOICE_NAMES = {
  auto: "Automático",
  solid: "Línea continua",
  dashed: "Línea discontinua",
  dotted: "Línea de puntos",
  none: "Sin borde",
  small: "Pequeño",
  normal: "Normal",
  large: "Grande",
  show: "Mostrar",
  hide: "No mostrar",
  left: "Izquierda",
  center: "Centro",
  right: "Derecha",
  equal: "Iguales",
  first_wide: "Primera más ancha",
  doc_no: "Número de documento",
  total: "Total",
  custom: "Personalizado",
};

/**
 * 打印模板编辑器的元数据派生、纸张/方向选择与预设管理。
 * 结构变更（方向、预设）通过回调交由主面板统一清理布局与选择状态。
 */
export function usePrintTemplateOptions({
  combos,
  commitPendingHistory,
  current,
  draft,
  getSaving = () => false,
  invalidatePreview,
  meta,
  resetLayoutAfterStructureChange = () => {},
  resetLayoutBeforePreset = () => {},
  resetOpenBlocks = () => {},
  showToast,
  syncHistoryFlags = () => {},
  versions,
}) {
  const docIcon = (docType) => DOC_ICONS[docType] || FileText;
  const docTypeLabel = (docType) => localize(meta.value?.doc_types?.[docType]?.label || docType);

  const thermalPaper = ref(getThermalPaper());
  const pdfPaper = ref(getPdfPaper());

  const comboKey = (c) => printComboKey(c);
  const isSelected = (c) => Boolean(current.value) && comboKey(current.value) === comboKey(c);

  const family = computed(() => {
    if (!meta.value || !current.value) return "pdf";
    return (
      meta.value.doc_families?.[current.value.doc_type] ||
      meta.value.papers?.[current.value.paper]?.family ||
      "pdf"
    );
  });

  const blockDefs = computed(() => meta.value?.block_defs?.[family.value] || {});

  const labelLimits = computed(
    () =>
      meta.value?.label_limits || {
        width_mm: { min: 20, max: 100 },
        height_mm: { min: 15, max: 100 },
      },
  );

  const labelLayoutOptions = computed(() => meta.value?.label_layout?.options || []);

  const orientationChoices = computed(
    () =>
      meta.value?.orientation?.choices || [
        { key: "portrait", label: "Vertical" },
        { key: "landscape", label: "Horizontal" },
      ],
  );

  const orientationSupported = computed(() => {
    const families = meta.value?.orientation?.supported_families || ["pdf", "statement", "report", "payslip"];
    return families.includes(family.value);
  });

  /** 与 pdfPreview 的页面边距/内容区算法保持一致（订单类 PDF 自由排版逻辑内容区）。 */
  const a4ContentSize = computed(() => {
    const headerBlock = (draft.value?.blocks || []).find((block) => block && block.type === "header");
    const rawMargin = Number(headerBlock?.options?.page_margin_mm) || 0;
    const margin = rawMargin >= 5 && rawMargin <= 20 ? rawMargin : 16;
    const landscape = orientationSupported.value && draft.value?.orientation === "landscape";
    const pageW = landscape ? 297 : 210;
    const pageH = landscape ? 210 : 297;
    return {
      w: Math.max(20, pageW - 2 * margin),
      h: Math.max(20, pageH - margin - 34),
    };
  });

  const orientationDefault = computed(
    () =>
      meta.value?.orientation?.defaults?.[current.value?.doc_type] ||
      (current.value?.doc_type === "client_statement" ? "landscape" : "portrait"),
  );

  const labelOrientation = computed(() => {
    const w = Number(draft.value?.paper_size?.width_mm) || 0;
    const h = Number(draft.value?.paper_size?.height_mm) || 0;
    return w > h ? "landscape" : "portrait";
  });

  function setTemplateOrientation(orientation) {
    if (!draft.value || !orientationSupported.value) return;
    if (orientation !== "portrait" && orientation !== "landscape") return;
    if (draft.value.orientation === orientation) return;
    invalidatePreview();
    draft.value.orientation = orientation;
    resetLayoutAfterStructureChange();
  }

  function setLabelOrientation(orientation) {
    if (!draft.value?.paper_size) return;
    const currentOrientation = labelOrientation.value;
    if (orientation === currentOrientation) return;
    const limits = labelLimits.value;
    const wMin = Number(limits.width_mm?.min ?? 20);
    const wMax = Number(limits.width_mm?.max ?? 120);
    const hMin = Number(limits.height_mm?.min ?? 20);
    const hMax = Number(limits.height_mm?.max ?? 150);
    const rawW = Number(draft.value.paper_size.width_mm) || 40;
    const rawH = Number(draft.value.paper_size.height_mm) || 60;
    let nextW = rawH;
    let nextH = rawW;
    if (orientation === "landscape" && !(nextW > nextH)) {
      nextW = Math.max(nextH + 1, rawH);
    }
    if (orientation === "portrait" && !(nextH > nextW)) {
      nextH = Math.max(nextW + 1, rawH);
    }
    if (orientation === "landscape") {
      nextW = Math.min(wMax, Math.max(wMin, nextW));
      nextH = Math.min(hMax, Math.max(hMin, nextH));
      if (nextW <= nextH) nextW = Math.min(wMax, nextH + 1);
    } else {
      nextH = Math.min(hMax, Math.max(hMin, nextH));
      nextW = Math.min(wMax, Math.max(wMin, nextW));
      if (nextH <= nextW) nextH = Math.min(hMax, nextW + 1);
    }
    invalidatePreview();
    draft.value.paper_size.width_mm = Math.round(nextW * 10) / 10;
    draft.value.paper_size.height_mm = Math.round(nextH * 10) / 10;
    resetLayoutAfterStructureChange();
  }

  /**
   * 按路径写 draft 字段（左面板通过 patch-draft 事件回传，子组件不直接改 prop）。
   * @param {(string|number)[]} path
   * @param {unknown} value
   */
  function patchDraft(path, value) {
    let target = draft.value;
    for (let i = 0; i < path.length - 1; i += 1) {
      target = target?.[path[i]];
      if (target == null) return;
    }
    if (target == null) return;
    target[path[path.length - 1]] = value;
  }

  const templateSettingsOptions = computed(() => meta.value?.template_settings?.options || []);
  const tableColumnDefs = computed(() => meta.value?.table_columns?.[current.value?.doc_type] || []);
  const columnDragKey = ref("");
  const columnDropKey = ref("");

  const layoutChoiceName = (choice) => LAYOUT_CHOICE_NAMES[choice] || choice;

  const paperShort = (paper) => localize(previewPaperShort(paper));

  const comboGroups = computed(() => {
    const groups = [];
    const index = new Map();
    for (const combo of combos.value) {
      if (!index.has(combo.doc_type)) {
        const group = { doc_type: combo.doc_type, label: combo.doc_label, items: [], customCount: 0, hasDraft: false };
        index.set(combo.doc_type, group);
        groups.push(group);
      }
      const group = index.get(combo.doc_type);
      group.items.push(combo);
      if (combo.source === "custom") group.customCount += 1;
      if (combo.has_draft) group.hasDraft = true;
    }
    for (const group of groups) {
      const seen = new Set();
      group.summary = group.items
        .map((combo) => paperShort(combo.paper))
        .filter((label) => {
          if (seen.has(label)) return false;
          seen.add(label);
          return true;
        })
        .join(" · ");
    }
    return groups;
  });

  const previewSwitcher = computed(() => buildPreviewSwitcher(combos.value, current.value));

  const presets = ref([]);
  const presetPreviewLines = (id) => PRESET_PREVIEW_LINES[id] || PRESET_PREVIEW_LINES.classic;
  const activePresetId = computed(() => {
    if (!draft.value) return null;
    const match = presets.value.find((preset) => presetMatchesDraft(draft.value, preset.body, family.value));
    return match?.id || null;
  });
  const activePreset = computed(() => presets.value.find((preset) => preset.id === activePresetId.value) || null);
  const draftVersions = computed(() => versions.value.filter((ver) => ver && ver.status === "draft"));

  function chooseThermalPaper(value) {
    thermalPaper.value = setThermalPaper(value);
    showToast(localize("Papel térmico actualizado"), "success");
  }

  function choosePdfPaper(value) {
    pdfPaper.value = setPdfPaper(value);
    showToast(localize("Papel PDF actualizado"), "success");
  }

  function applyPreset(preset) {
    if (!preset?.body || !draft.value || getSaving()) return;
    if (activePresetId.value === preset.id) return;
    commitPendingHistory();
    invalidatePreview();
    resetLayoutBeforePreset();
    const next = applyPresetToDraft(draft.value, preset.body, family.value);
    draft.value = next;
    commitPendingHistory();
    syncHistoryFlags();
    resetOpenBlocks();
    showToast(`${localize("Diseño aplicado")}: ${localize(preset.label)}`, "success");
  }

  return {
    a4ContentSize,
    activePreset,
    activePresetId,
    applyPreset,
    blockDefs,
    choosePdfPaper,
    chooseThermalPaper,
    columnDragKey,
    columnDropKey,
    comboGroups,
    comboKey,
    docIcon,
    docTypeLabel,
    draftVersions,
    family,
    isSelected,
    labelLayoutOptions,
    labelLimits,
    labelOrientation,
    layoutChoiceName,
    orientationChoices,
    orientationDefault,
    orientationSupported,
    paperShort,
    patchDraft,
    pdfPaper,
    pdfPaperOptions: PDF_PAPER_OPTIONS,
    presetPreviewLines,
    presets,
    previewSwitcher,
    setLabelOrientation,
    setTemplateOrientation,
    tableColumnDefs,
    templateSettingsOptions,
    thermalPaper,
    thermalPaperOptions: THERMAL_PAPER_OPTIONS,
  };
}
