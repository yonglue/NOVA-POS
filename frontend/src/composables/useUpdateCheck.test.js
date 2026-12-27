import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../utils/api", () => ({
  apiFetch: vi.fn(),
}));

import { apiFetch } from "../utils/api";
import { useUpdateCheck } from "./useUpdateCheck";

const okJson = (data) => ({
  ok: true,
  status: 200,
  json: async () => data,
});

describe("useUpdateCheck", () => {
  beforeEach(() => {
    apiFetch.mockReset();
  });

  it("reports a newer release with its download url", async () => {
    apiFetch.mockResolvedValueOnce(
      okJson({
        enabled: true,
        current_version: "4.12.8",
        latest_version: "4.13.0",
        has_update: true,
        release_url: "https://github.com/yonglue/NOVA-POS/releases/tag/v4.13.0",
        error: "",
      }),
    );
    const u = useUpdateCheck();
    const data = await u.check();
    expect(apiFetch).toHaveBeenCalledWith(
      "/api/system/update-check?force=true",
      { silent: true },
    );
    expect(data.has_update).toBe(true);
    expect(u.hasUpdate.value).toBe(true);
    expect(u.failed.value).toBe(false);
    expect(u.checking.value).toBe(false);
  });

  it("marks up-to-date result as not failed", async () => {
    apiFetch.mockResolvedValueOnce(
      okJson({
        enabled: true,
        current_version: "4.12.8",
        latest_version: "4.12.8",
        has_update: false,
        error: "",
      }),
    );
    const u = useUpdateCheck();
    await u.check();
    expect(u.hasUpdate.value).toBe(false);
    expect(u.failed.value).toBe(false);
  });

  it("treats offline/error/enabled=false as failed without throwing", async () => {
    const u = useUpdateCheck();

    apiFetch.mockResolvedValueOnce(
      okJson({ enabled: true, has_update: false, error: "unavailable" }),
    );
    await u.check();
    expect(u.failed.value).toBe(true);

    apiFetch.mockResolvedValueOnce(
      okJson({ enabled: false, has_update: false, error: "" }),
    );
    await u.check();
    expect(u.failed.value).toBe(true);

    apiFetch.mockRejectedValueOnce(new Error("network down"));
    const res = await u.check();
    expect(res).toBeNull();
    expect(u.result.value).toBeNull();
    expect(u.failed.value).toBe(true);
    expect(u.checking.value).toBe(false);
  });

  it("ignores a second click while a check is in flight", async () => {
    let resolve;
    apiFetch.mockReturnValueOnce(new Promise((r) => { resolve = r; }));
    const u = useUpdateCheck();
    const first = u.check();
    expect(u.checking.value).toBe(true);
    const second = await u.check();
    expect(second).toBeNull();
    expect(apiFetch).toHaveBeenCalledTimes(1);
    resolve(okJson({ enabled: true, has_update: false, error: "" }));
    await first;
    expect(u.checking.value).toBe(false);
  });
});