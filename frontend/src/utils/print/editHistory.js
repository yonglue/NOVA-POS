// @ts-check
/**
 * 模板编辑器撤销/重做历史栈（纯字符串快照，方便序列化与测试）。
 * 连续输入可在调用侧按防抖合并后再 record；这里只负责栈语义。
 */
export function createEditHistory(limit = 60) {
  const cap = Math.max(1, Math.floor(Number(limit) || 60));
  let past = [];
  let future = [];
  let present = null;
  let active = false;

  return {
    reset(snapshot) {
      past = [];
      future = [];
      present = typeof snapshot === "string" ? snapshot : JSON.stringify(snapshot ?? null);
      active = true;
    },
    record(snapshot) {
      if (!active) return false;
      const next = typeof snapshot === "string" ? snapshot : JSON.stringify(snapshot ?? null);
      if (next === present) return false;
      past.push(present);
      if (past.length > cap) past.splice(0, past.length - cap);
      present = next;
      future = [];
      return true;
    },
    undo() {
      if (!active || !past.length) return null;
      future.push(present);
      present = past.pop();
      return present;
    },
    redo() {
      if (!active || !future.length) return null;
      past.push(present);
      if (past.length > cap) past.splice(0, past.length - cap);
      present = future.pop();
      return present;
    },
    canUndo() {
      return active && past.length > 0;
    },
    canRedo() {
      return active && future.length > 0;
    },
    current() {
      return present;
    },
  };
}