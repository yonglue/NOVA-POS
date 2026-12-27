// @ts-check
import { t } from "../composables/useI18n";
import { useI18n } from "../composables/useI18n";
import { apiFetch } from "./api";

const parseFilename = (res, fallback) => {
  const cd = res.headers.get("Content-Disposition") || "";
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd);
  if (m && m[1]) {
    try {
      return decodeURIComponent(m[1]);
    } catch {
      return m[1];
    }
  }
  return fallback;
};

export async function apiDownload(url, fallbackName = "download") {
  try {
    const res = await apiFetch(url);
    if (!res.ok) {
      if (res.status === 401 || res.status === 403) return false;
      throw new Error(`${t("common_ext.downloadFailed")} (${res.status})`);
    }
    const blob = await res.blob();
    const name = parseFilename(res, fallbackName);
    const href = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = href;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
    return true;
  } catch (e) {
    console.error("[apiDownload]", e);
    window.dispatchEvent(
      new CustomEvent("api:global-error", {
        detail: { message: e.message || t("common_ext.downloadFailed"), status: -1 },
      }),
    );
    return false;
  }
}
