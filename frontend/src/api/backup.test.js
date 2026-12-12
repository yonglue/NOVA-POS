import { afterEach, describe, expect, it, vi } from "vitest"

import { backupApi } from "./backup"

function stubFetch() {
  const fetchMock = vi.fn(async () => new Response("{}", { status: 200 }))
  vi.stubGlobal("fetch", fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("backupApi", () => {
  it("集中管理备份端点", async () => {
    const fetchMock = stubFetch()

    await backupApi.status()
    await backupApi.list()
    await backupApi.trigger()

    const urls = fetchMock.mock.calls.map((call) => String(call[0]))
    expect(urls.some((url) => url.endsWith("/api/backup/status"))).toBe(true)
    expect(urls.some((url) => url.endsWith("/api/backup/list"))).toBe(true)
    expect(urls.some((url) => url.endsWith("/api/backup/trigger"))).toBe(true)
  })

  it("恢复文件名会做 URL 编码", async () => {
    const fetchMock = stubFetch()

    await backupApi.restore("backup 2026#1.zip")

    const url = String(fetchMock.mock.calls[0][0])
    expect(url).toContain("backup%202026%231.zip")
  })

  it("上传恢复走 multipart", async () => {
    const fetchMock = stubFetch()
    const file = new File(["data"], "dump.zip", { type: "application/zip" })

    await backupApi.uploadRestore(file)

    const [url, options] = fetchMock.mock.calls[0]
    expect(String(url)).toContain("/api/backup/upload-restore")
    expect(options.method).toBe("POST")
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get("file")).toBe(file)
  })
})
