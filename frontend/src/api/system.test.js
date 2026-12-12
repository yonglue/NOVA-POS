import { afterEach, describe, expect, it, vi } from "vitest"

import { settingsApi, systemApi } from "./system"

afterEach(() => {
  vi.unstubAllGlobals()
})

function stub() {
  const fetchMock = vi.fn(async () => new Response("{}", { status: 200 }))
  vi.stubGlobal("fetch", fetchMock)
  return fetchMock
}

describe("systemApi", () => {
  it("改密码走 PUT 且只提交两个字段", async () => {
    const fetchMock = stub()

    await systemApi.changePassword("old", "new")

    const [url, options] = fetchMock.mock.calls[0]
    expect(String(url)).toContain("/api/auth/password")
    expect(options.method).toBe("PUT")
    expect(JSON.parse(options.body)).toEqual({ old_password: "old", new_password: "new" })
  })

  it("汇率历史带天数参数", async () => {
    const fetchMock = stub()

    await systemApi.bcvHistory(30)

    expect(String(fetchMock.mock.calls[0][0])).toContain("/api/settings/bcv-rate/history?days=30")
  })
})

describe("settingsApi", () => {
  it("保存设置序列化整个对象", async () => {
    const fetchMock = stub()

    await settingsApi.save({ company_name: "Tienda" })

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ company_name: "Tienda" })
  })

  it("Logo 上传走 multipart，删除走 DELETE", async () => {
    const fetchMock = stub()

    await settingsApi.uploadLogo(new File(["x"], "logo.png", { type: "image/png" }))
    await settingsApi.removeLogo()

    const [uploadUrl, uploadOptions] = fetchMock.mock.calls[0]
    expect(String(uploadUrl)).toContain("/api/settings/logo")
    expect(uploadOptions.body).toBeInstanceOf(FormData)
    expect(fetchMock.mock.calls[1][1].method).toBe("DELETE")
  })
})
