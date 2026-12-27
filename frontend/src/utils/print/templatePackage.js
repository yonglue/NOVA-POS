// @ts-check
export const PACKAGE_ACTION_KEYS = {
  create: "Nuevo",
  update: "Se actualizará",
  skip: "Sin cambios",
};

export function packageActionClass(action) {
  if (action === "create") return "bg-success/15 text-success";
  if (action === "update") return "bg-warning/15 text-warning";
  return "bg-surface text-muted";
}

export function downloadJsonPayload(payload, filename) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
