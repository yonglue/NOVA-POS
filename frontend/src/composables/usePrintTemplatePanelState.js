import { computed, nextTick, ref } from "vue";
import { localize } from "./useI18n";

/**
 * 打印格式主面板的界面状态与派生状态：文档列表、当前模板、编辑弹窗、
 * 自由排版进入态、预览加载回调以及未保存判断。
 */
export function usePrintTemplatePanelState() {
  const meta = ref(null);
  const combos = ref([]);
  const loadingList = ref(true);
  const current = ref(null);
  const loadingDetail = ref(false);
  const draft = ref(null);
  const savedSnapshot = ref("");
  const nameInput = ref("");
  const noteInput = ref("");
  const versions = ref([]);
  const saving = ref(false);
  const resetting = ref(false);
  const deletingDraft = ref(false);
  const deletingDraftVersion = ref(0);
  const copyLayoutMenuOpen = ref(false);
  const copyingLayout = ref(false);
  const deleteDraftDialogVisible = ref(false);
  const deleteDraftTargetVersion = ref(null);
  const discardDialogVisible = ref(false);
  const discardTargetCombo = ref(null);
  const activating = ref(0);
  const importInput = ref(null);
  const exportingPackage = ref(false);
  const previewingPackage = ref(false);
  const importReviewBusy = ref(false);
  const pendingPackage = ref(null);
  const shortcutsOpen = ref(false);
  const preflightOpen = ref(false);
  const importReview = ref(null);
  const diffOpen = ref(false);
  const diffVersion = ref(0);
  const diffRows = ref([]);

  const editorOpen = ref(false);
  const openBasic = ref(false);
  const openPresets = ref(false);
  const openBlocks = ref({});
  const openVersions = ref(false);
  const blockMenuType = ref("");
  const moreMenuOpen = ref(false);
  const dragIndex = ref(-1);
  const dragOverIndex = ref(-1);

  const selectedLayoutBlock = ref("");
  const previewEditPage = ref(1);
  const previewPageCount = ref(1);

  const layoutMode = ref(false);
  const layoutBaseline = ref({});
  // 进入自由排版时临时生成的坐标：若未手动改动几何/样式，退出时自动还原，不计入未保存更改。
  const layoutEntryDraft = ref("");
  const layoutEntryPositions = ref(null);
  const layoutCapturedPositions = ref("");
  const layoutAutoCaptured = ref(false);
  const layoutOverlap = ref(0);
  const previewOverflow = ref(0);
  const previewOverflowBlockTypes = ref([]);
  const selectedElementId = ref("");
  const selectedElementIds = ref([]);

  let previewLoadHandler = null;
  function setPreviewLoadHandler(handler) {
    previewLoadHandler = handler;
  }
  function onPreviewLoad() {
    previewLoadHandler?.();
  }

  const flashBlock = ref("");
  let flashTimer = null;
  function focusBlock(type) {
    openBlocks.value = { ...openBlocks.value, [type]: true };
    flashBlock.value = type;
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = setTimeout(() => {
      flashBlock.value = "";
    }, 1200);
    nextTick(() => {
      document
        .querySelector(`[data-testid="print-block-${type}"]`)
        ?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }
  function cleanupFocusTimer() {
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = null;
  }

  const dirty = computed(() => {
    if (!draft.value) return false;
    // 进入自由排版时自动采集坐标属于预览态：即使已写入 draft.positions，
    // 只要几何未变、仅做进入时的临时采集，就不应显示「未保存的更改」。
    if (
      layoutMode.value &&
      layoutAutoCaptured.value &&
      layoutEntryDraft.value &&
      JSON.stringify(draft.value.positions ?? null) === layoutCapturedPositions.value
    ) {
      const probe = JSON.parse(JSON.stringify(draft.value));
      if (layoutEntryPositions.value == null) delete probe.positions;
      else probe.positions = JSON.parse(JSON.stringify(layoutEntryPositions.value));
      if (JSON.stringify(probe) === layoutEntryDraft.value) {
        return JSON.stringify(probe) !== savedSnapshot.value;
      }
    }
    return JSON.stringify(draft.value) !== savedSnapshot.value;
  });

  function statusLabel(status) {
    if (status === "active") return localize("Activa");
    if (status === "draft") return localize("Borrador");
    return localize("Archivada");
  }
  function statusClass(status) {
    if (status === "active") return "bg-success/15 text-success";
    if (status === "draft") return "bg-warning/15 text-warning";
    return "bg-surface text-muted";
  }

  return {
    meta,
    combos,
    loadingList,
    current,
    loadingDetail,
    draft,
    savedSnapshot,
    nameInput,
    noteInput,
    versions,
    saving,
    resetting,
    deletingDraft,
    deletingDraftVersion,
    copyLayoutMenuOpen,
    copyingLayout,
    deleteDraftDialogVisible,
    deleteDraftTargetVersion,
    discardDialogVisible,
    discardTargetCombo,
    activating,
    importInput,
    exportingPackage,
    previewingPackage,
    importReviewBusy,
    pendingPackage,
    shortcutsOpen,
    preflightOpen,
    importReview,
    diffOpen,
    diffVersion,
    diffRows,
    editorOpen,
    openBasic,
    openPresets,
    openBlocks,
    openVersions,
    blockMenuType,
    moreMenuOpen,
    dragIndex,
    dragOverIndex,
    selectedLayoutBlock,
    previewEditPage,
    previewPageCount,
    layoutMode,
    layoutBaseline,
    layoutEntryDraft,
    layoutEntryPositions,
    layoutCapturedPositions,
    layoutAutoCaptured,
    layoutOverlap,
    previewOverflow,
    previewOverflowBlockTypes,
    selectedElementId,
    selectedElementIds,
    dirty,
    statusLabel,
    statusClass,
    onPreviewLoad,
    setPreviewLoadHandler,
    flashBlock,
    focusBlock,
    cleanupFocusTimer,
  };
}