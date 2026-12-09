// 全站键盘流：回车/Shift+回车跳格，最后一格回车提交；上下键跳格。
//
// 设计边界：
// - BaseInput 自己处理回车（会 stopPropagation），这里导出同一套 helper 给它复用。
// - 全局监听只处理原生 <input>，且只在 form / dialog / drawer 内生效；
//   工具栏搜索框没有 scope，回车仍交给页面搜索。
// - POS、批量盘点、价格调整、盘点表等专用键盘区通过 data-kb-ignore 跳过；
//   所有 table 内的输入也跳过，保留各自的行列导航。
// - 数字框不再用上下键加减；任何输入框都不通过方向键改值。
// - 短字段四向跳格；带 data-kb-longtext 的长文本保留光标，仅在开头/结尾时左右跳格。

const FIELD_SELECTOR = [
  "input:not([type='hidden']):not([type='file']):not([type='button']):not([type='submit']):not([type='reset']):not([type='checkbox']):not([type='radio']):not([disabled]):not([readonly])",
  "select:not([disabled])",
  "textarea:not([disabled])",
].join(",");

const isVisible = (el) => {
  if (!el || el.disabled) return false;
  if (el.getAttribute("aria-hidden") === "true") return false;
  return el.getClientRects().length > 0;
};

/** 当前输入框所属的键盘作用域：表单优先，其次弹窗/抽屉。 */
export function getKeyboardScope(target) {
  if (!target?.closest) return null;
  return (
    target.closest("form") ||
    target.closest('[role="dialog"]') ||
    target.closest(".erp-modal-content")
  );
}

export function getFocusableFields(scope, { skipDedicated = true } = {}) {
  if (!scope?.querySelectorAll) return [];
  return Array.from(scope.querySelectorAll(FIELD_SELECTOR)).filter(
    (el) =>
      isVisible(el) && (!skipDedicated || !el.closest("[data-kb-ignore]")),
  );
}

/** 焦点移到上/下一格；到了边界返回 false。 */
export function focusAdjacentField(
  scope,
  current,
  direction = 1,
  options = {},
) {
  const fields = getFocusableFields(scope, options);
  const index = fields.indexOf(current);
  if (index < 0) return false;
  const next = fields[index + direction];
  if (!next) return false;
  next.focus();
  if (typeof next.select === "function") next.select();
  return true;
}

function visibleButtons(scope, selector) {
  if (!scope?.querySelectorAll) return [];
  return Array.from(scope.querySelectorAll(selector)).filter((button) => {
    if (!isVisible(button)) return false;
    if (button.closest("[data-kb-ignore]")) return false;
    // 弹窗顶部的关闭/工具按钮不参与“末格提交”。
    if (button.closest("header")) return false;
    // 分段控件/页签不是提交按钮。
    if (button.closest('[role="tablist"]') || button.hasAttribute("aria-selected")) {
      return false;
    }
    return true;
  });
}

function clickFirst(buttons) {
  if (!buttons.length) return false;
  buttons[0].click();
  return true;
}

/**
 * 最后一格回车时找提交目标：
 * 1) 表单 requestSubmit（触发原生校验和 @submit）；
 * 2) 显式 data-kb-submit；
 * 3) type=submit；
 * 4) 唯一的 primary 写操作按钮（AppButton variant=primary + writeAction）。
 * 找不到或有多个主操作时不猜，交给页面原逻辑。
 */
export function submitScope(scope) {
  if (!scope) return false;

  const form = scope.matches?.("form") ? scope : scope.querySelector("form");
  const dialog =
    scope.closest?.('[role="dialog"]') ||
    scope.closest?.(".erp-modal-content");

  // 1) 表单内部有明确的 submit 按钮：走原生 requestSubmit（含校验和 @submit）。
  if (form) {
    const submitter = visibleButtons(
      form,
      'button[type="submit"], input[type="submit"]',
    )[0];
    if (submitter && typeof form.requestSubmit === "function") {
      form.requestSubmit(submitter);
      return true;
    }
  }

  // 下面是弹窗/抽屉的兜底；普通页面表单不乱猜主按钮，避免把“新建”当保存。
  if (!dialog) return false;

  // 2) 显式标记的提交按钮（抽屉/弹窗把保存按钮放在 form 外时用这个）。
  const explicit = visibleButtons(dialog, "[data-kb-submit]");
  if (explicit.length === 1) return clickFirst(explicit);

  // 3) 弹窗/抽屉里唯一的 submit 按钮。
  const submitButton = visibleButtons(
    dialog,
    'button[type="submit"], input[type="submit"]',
  );
  if (submitButton.length === 1) return clickFirst(submitButton);

  // 4) 唯一的 primary 写操作按钮（AppButton variant=primary + writeAction）。
  const writePrimary = visibleButtons(
    dialog,
    "button.bg-accent[data-license-write]",
  );
  if (writePrimary.length === 1) return clickFirst(writePrimary);

  // 5) 兜底：唯一 primary 按钮；多个主操作时不猜。
  const primary = visibleButtons(dialog, "button.bg-accent");
  if (primary.length === 1) return clickFirst(primary);

  return false;
}

const NON_EDITABLE_INPUT_TYPES = new Set([
  "hidden",
  "file",
  "button",
  "submit",
  "reset",
  "checkbox",
  "radio",
  "range",
  "color",
]);

/** 原生 input 是否可编辑（回车可参与跳格/提交）。 */
export function isEditableInput(el) {
  if (!el || el.tagName !== "INPUT") return false;
  if (el.disabled || el.readOnly) return false;
  if (el.getAttribute("role") === "combobox") return false;
  if (el.getAttribute("aria-autocomplete")) return false;
  const type = (el.getAttribute("type") || "text").toLowerCase();
  return !NON_EDITABLE_INPUT_TYPES.has(type);
}

/**
 * 安装全局键盘流。App.vue 只调用一次；返回清理函数。
 * 已有 @keydown.prevent 的控件会先设置 defaultPrevented，这里自动跳过。
 */
export function installKeyboardFlow() {
  // 捕获阶段先掐掉数字框的原生步进（上下键/微调按钮），
  // 但不停冒泡，让下面的跳格逻辑和表格自己的导航继续工作。
  const preventNumberStep = (event) => {
    if (event.defaultPrevented || event.isComposing) return;
    const target = event.target;
    if (!(target instanceof HTMLInputElement) || target.type !== "number") return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
    }
  };

  const onKeydown = (event) => {
    const target = event.target;
    const isNumberInput =
      target instanceof HTMLInputElement && target.type === "number";

    // 数字框的 defaultPrevented 来自上面的 preventNumberStep，不能因此跳过跳格。
    if ((event.defaultPrevented && !isNumberInput) || event.isComposing) return;
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    // Shift+方向键用于选择文本，不能被跳格逻辑抢走。
    if (event.shiftKey && event.key.startsWith("Arrow")) return;
    if (!(target instanceof HTMLElement)) return;
    if (!isEditableInput(target)) return;
    if (target.closest("[data-kb-ignore]")) return;
    // 表格有自己的行列导航，统一跳过。
    if (target.closest("table")) return;

    const scope = getKeyboardScope(target);
    if (!scope) return;

    if (event.key === "Enter") {
      const direction = event.shiftKey ? -1 : 1;
      if (focusAdjacentField(scope, target, direction)) {
        event.preventDefault();
        return;
      }
      // 最后一格：自动提交/保存；Shift+回车不提交。
      if (direction === 1 && submitScope(scope)) {
        event.preventDefault();
      }
      return;
    }

    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const direction = event.key === "ArrowDown" ? 1 : -1;
      const moved = focusAdjacentField(scope, target, direction);
      // 数字框即使到边界也不能让浏览器改值。
      if (moved || isNumberInput) {
        event.preventDefault();
      }
      return;
    }

    // 左右键：
    // - 短字段（默认）四向跳格，适合商品价格、库存、编码等数据录入；
    // - 长文本通过 data-kb-longtext 标记，保留光标编辑，只在光标贴边时跳格。
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const direction = event.key === "ArrowLeft" ? -1 : 1;
      const longText = target.closest("[data-kb-longtext]");
      if (!longText) {
        if (focusAdjacentField(scope, target, direction)) {
          event.preventDefault();
        }
        return;
      }
      const start = target.selectionStart;
      const end = target.selectionEnd;
      if (start == null || end == null || start !== end) return;
      const atBoundary =
        direction === -1 ? start === 0 : start === target.value.length;
      if (atBoundary && focusAdjacentField(scope, target, direction)) {
        event.preventDefault();
      }
    }
  };

  window.addEventListener("keydown", preventNumberStep, true);
  window.addEventListener("keydown", onKeydown);
  return () => {
    window.removeEventListener("keydown", preventNumberStep, true);
    window.removeEventListener("keydown", onKeydown);
  };
}
