import { nextTick } from "vue";

/** PosCartTable 单元格焦点与键盘导航（Tab/Enter/方向键/删除/结账快捷键）。 */
export function usePosCartNavigation({
  displayRows,
  codeInputs,
  descInputs,
  codeButtons,
  cellRefs,
  hasPackagingUnit,
  emit,
  emitSelect,
  commitRow,
  clearRow,
}) {

const focusCode = (index) => {
  if (index < 0) index = 0;
  // 只保留当前商品行 + 1 行空白输入行
  if (index >= displayRows.value.length) index = 0;
  const row = displayRows.value[index];
  if (!row) return;
  nextTick(() => {
    const el = row.code ? codeButtons.get(row._key) : codeInputs.get(row._key);
    el?.focus?.();
    if (!row.code && typeof el?.select === "function") el.select();
  });
};

const focusDesc = (index) => {
  if (index < 0) index = 0;
  if (index >= displayRows.value.length) index = 0;
  const row = displayRows.value[index];
  if (!row) return;
  if (row.code) {
    focusCode(index);
    return;
  }
  nextTick(() => {
    const el = descInputs.get(row._key);
    el?.focus?.();
    if (typeof el?.select === "function") el.select();
  });
};

const focusCell = (rowIndex, col) => {
  const row = displayRows.value[rowIndex];
  if (!row) return;
  if (!row.code || col === "code") {
    focusCode(rowIndex);
    return;
  }
  const el = cellRefs.get(`${row._key}:${col}`);
  if (!el) {
    focusCode(rowIndex);
    return;
  }
  nextTick(() => {
    el.focus?.();
    if (typeof el.select === "function") el.select();
  });
};

const focusCellByRow = (row, col) => {
  const index = displayRows.value.indexOf(row);
  if (index === -1) return;
  focusCell(index, col);
};

const focusFirstEmptyCode = () => {
  // Route legacy callers to the standalone scan bar.
  emit("request-search");
};

const focusNextEmptyCode = () => {
  emit("request-search");
};

const moveForwardFrom = (row, col) => {
  const columns = hasPackagingUnit(row) ? ["qty", "unit", "price"] : ["qty", "price"];
  const index = columns.indexOf(col);
  if (index >= 0 && index < columns.length - 1) {
    focusCellByRow(row, columns[index + 1]);
    return;
  }
  const nextIndex = (displayRows.value.indexOf(row) + 1) % displayRows.value.length;
  focusCode(nextIndex);
};

const moveBackwardFrom = (row, col) => {
  const columns = hasPackagingUnit(row) ? ["qty", "unit", "price"] : ["qty", "price"];
  const index = columns.indexOf(col);
  if (index > 0) {
    focusCellByRow(row, columns[index - 1]);
    return;
  }
  focusCode(displayRows.value.indexOf(row));
};

const moveRow = (row, col, step) => {
  const currentIndex = displayRows.value.indexOf(row);
  let targetIndex = currentIndex + step;
  if (targetIndex < 0) return;
  if (targetIndex >= displayRows.value.length) targetIndex = 0;
  const targetRow = displayRows.value[targetIndex];
  if (!targetRow) return;
  if (targetRow.code && cellRefs.get(`${targetRow._key}:${col}`)) {
    focusCellByRow(targetRow, col);
  } else {
    focusCode(targetIndex);
  }
};

const handleCellKeydown = (event, row, col) => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    emit("request-checkout");
    return;
  }
  if (event.ctrlKey && event.key === "Delete") {
    event.preventDefault();
    event.stopPropagation();
    clearRow(row);
    return;
  }

  if (event.key === "Tab") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    if (event.shiftKey) moveBackwardFrom(row, col);
    else moveForwardFrom(row, col);
    return;
  }

  // 数量格直接按 - / + 就加减，别让输入框把减号吃成空值再去校验。
  if (col === "qty" && (event.key === "-" || event.key === "+")) {
    event.preventDefault();
    event.stopPropagation();
    const allowDecimal =
      (row.unit_code || "base") === "base" &&
      Boolean(row.base_unit_allows_decimal);
    const step = event.key === "+" ? 1 : -1;
    row.quantity = Math.max(
      allowDecimal ? 0.001 : 1,
      Number(row.quantity || 1) + step,
    );
    commitRow(row);
    return;
  }

  if (event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    if (col === "qty") moveForwardFrom(row, "qty");
    else if (col === "unit") moveForwardFrom(row, "unit");
    else {
      const nextIndex = (displayRows.value.indexOf(row) + 1) % displayRows.value.length;
      focusCode(nextIndex);
    }
    return;
  }

  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    event.stopPropagation();
    commitRow(row);
    moveRow(row, col, event.key === "ArrowDown" ? 1 : -1);
    return;
  }

  if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    const index = displayRows.value.indexOf(row);
    emitSelect(row);
    focusCode(index);
  }
};

const handleFilledCodeKeydown = (event, row) => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    emit("request-checkout");
    return;
  }
  if (event.ctrlKey && event.key === "Delete") {
    event.preventDefault();
    event.stopPropagation();
    clearRow(row);
    return;
  }
  if (event.key === "Enter" || event.key === "Tab") {
    event.preventDefault();
    event.stopPropagation();
    if (event.shiftKey) moveBackwardFrom(row, "qty");
    else focusCellByRow(row, "qty");
    return;
  }
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    event.stopPropagation();
    moveRow(row, "code", event.key === "ArrowDown" ? 1 : -1);
    return;
  }
  if (event.key === "Escape") {
    event.preventDefault();
    focusFirstEmptyCode();
  }
};

  return {
    focusCode,
    focusDesc,
    focusCell,
    focusCellByRow,
    focusFirstEmptyCode,
    focusNextEmptyCode,
    handleCellKeydown,
    handleFilledCodeKeydown,
  };
}
