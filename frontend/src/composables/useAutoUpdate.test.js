import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../utils/api", () => ({
  apiFetch: vi.fn(),
}));

import { apiFetch } from "../utils/api";
import { useAutoUpdate } from "./useAutoUpdate";

const okJson = (data) => ({
  ok: true,
  status: 200,
  json: async () => data,
});

const errJson = (detail, status = 400) => ({
  ok: false,
  status,
  json: async () => ({ detail }),
});

describe("useAutoUpdate", () => {
  beforeEach(() => {
    apiFetch.mockReset();
  });

  it("loads status flags and percent from update-status", async () => {
    apiFetch.mockResolvedValueOnce(
      okJson({
        phase: "ready",
        percent: 100,
        supported: true,
        pg_password_saved: true,
      }),
    );
    const u = useAutoUpdate();
    const data = await u.fetchStatus();
    expect(apiFetch).toHaveBeenCalledWith("/api/system/update-status", {
      silent: true,
    });
    expect(data.phase).toBe("ready");
    expect(u.supported.value).toBe(true);
    expect(u.pgPasswordSaved.value).toBe(true);
    expect(u.phase.value).toBe("ready");
    expect(u.percent.value).toBe(100);
    expect(u.busy.value).toBe(false);
  });

  it("clamps invalid percent values and defaults to idle", async () => {
    const u = useAutoUpdate();
    expect(u.phase.value).toBe("idle");
    expect(u.percent.value).toBe(0);
    await u.fetchStatus();
    expect(u.status.value).toBe(null);
    u.status.value = { phase: "downloading", percent: 150 };
    expect(u.percent.value).toBe(100);
    expect(u.busy.value).toBe(true);
  });

  it("starts a download, polls progress and stops when ready", async () => {
    vi.useFakeTimers();
    try {
      apiFetch
        .mockResolvedValueOnce(
          okJson({ phase: "downloading", percent: 10, supported: true }),
        )
        .mockResolvedValueOnce(
          okJson({
            phase: "ready",
            percent: 100,
            supported: true,
            pg_password_saved: true,
          }),
        );
      const u = useAutoUpdate({ pollIntervalMs: 100 });
      const data = await u.startDownload();
      expect(apiFetch).toHaveBeenCalledWith("/api/system/update-download", {
        method: "POST",
        silent: true,
      });
      expect(data.phase).toBe("downloading");
      expect(u.percent.value).toBe(10);
      expect(u.busy.value).toBe(true);
      expect(u.polling.value).toBe(true);
      await vi.advanceTimersByTimeAsync(100);
      expect(u.phase.value).toBe("ready");
      expect(u.percent.value).toBe(100);
      expect(u.polling.value).toBe(false);
      expect(apiFetch).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });

  it("exposes backend error code when download is rejected", async () => {
    apiFetch.mockResolvedValueOnce(errJson("installer_unavailable"));
    const u = useAutoUpdate();
    const data = await u.startDownload();
    expect(data).toBe(null);
    expect(u.errorCode.value).toBe("installer_unavailable");
    expect(u.loading.value).toBe(false);
    expect(u.polling.value).toBe(false);
  });

  it("maps non-string errors to forbidden or unavailable", async () => {
    apiFetch.mockResolvedValueOnce({ ok: false, status: 403, json: async () => ({}) });
    const u = useAutoUpdate();
    await u.startDownload();
    expect(u.errorCode.value).toBe("forbidden");

    apiFetch.mockRejectedValueOnce(new Error("network down"));
    const res = await u.startDownload();
    expect(res).toBe(null);
    expect(u.errorCode.value).toBe("unavailable");
  });

  it("posts optional postgres password when installing", async () => {
    apiFetch.mockResolvedValueOnce(okJson({ phase: "installing", version: "4.13.0" }));
    const u = useAutoUpdate();
    const data = await u.startInstall({ postgresPassword: "typed-pw" });
    expect(apiFetch).toHaveBeenCalledWith("/api/system/update-install", {
      method: "POST",
      silent: true,
      body: JSON.stringify({ postgres_password: "typed-pw" }),
    });
    expect(data.phase).toBe("installing");
    expect(u.phase.value).toBe("installing");

    apiFetch.mockResolvedValueOnce(okJson({ phase: "installing" }));
    await u.startInstall();
    expect(apiFetch.mock.calls[1][1].body).toBe("{}");
  });

  it("keeps error code from install rejection", async () => {
    apiFetch.mockResolvedValueOnce(errJson("not_ready", 409));
    const u = useAutoUpdate();
    const data = await u.startInstall();
    expect(data).toBe(null);
    expect(u.errorCode.value).toBe("not_ready");
    expect(u.loading.value).toBe(false);
  });
});