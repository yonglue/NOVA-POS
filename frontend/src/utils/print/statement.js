// @ts-check
/**
 * 客户对账单打印：把隐藏的打印专用模板复制到 body 顶层再调用 window.print()。
 * 这样不会受弹窗容器 overflow / transform / 滚动区裁切，也不会把按钮、
 * 汇总卡和筛选 tab 带进打印流。打印样式与 @page 在 App.vue 的 @media print 中。
 */
export function printStatement() {
  const template = document.getElementById("statement-print-template");
  if (!template) {
    window.print();
    return;
  }

  document.getElementById("statement-print-root")?.remove();
  const root = document.createElement("div");
  root.id = "statement-print-root";
  root.innerHTML = template.innerHTML;
  document.body.appendChild(root);
  document.body.classList.add("statement-printing");

  let cleaned = false;
  const cleanup = () => {
    if (cleaned) return;
    cleaned = true;
    document.body.classList.remove("statement-printing");
    root.remove();
    window.removeEventListener("afterprint", cleanup);
  };
  window.addEventListener("afterprint", cleanup);

  // 等浏览器完成一帧布局后再调起打印，确保打印根节点已挂载。
  requestAnimationFrame(() => {
    window.print();
  });
}
