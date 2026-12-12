import { afterEach, describe, expect, it, vi } from "vitest"

import { fiscalTerminalsApi } from "./fiscalTerminals"

afterEach(() => {
  vi.unstubAllGlobals()
})

function stub() {
  const fetchMock = vi.fn(async () => new Response("{}", { status: 200 }))
  vi.stubGlobal("fetch", fetchMock)
  return fetchMock
}

describe("fiscalTerminalsApi", () => {
  it("终端与串口走 GET", async () => {
    const fetchMock = stub()

    await fiscalTerminalsApi.serialPorts()
    await fiscalTerminalsApi.terminals()

    const urls = fetchMock.mock.calls.map((call) => String(call[0]))
    expect(urls.some((url) => url.endsWith("/api/fiscal/serial-ports"))).toBe(true)
    expect(urls.some((url) => url.endsWith("/api/fiscal/terminals"))).toBe(true)
  })

  it("编程支付方式带 terminal_id 与 print_report", async () => {
    const fetchMock = stub()

    await fiscalTerminalsApi.programPaymentMethods(7, [{ code: "CASH" }], { printReport: false })

    const [url, options] = fetchMock.mock.calls[0]
    expect(String(url)).toContain("/api/fiscal/terminals/7/payment-methods")
    expect(JSON.parse(options.body)).toEqual({ methods: [{ code: "CASH" }], print_report: false })
  })

  it("重打默认空载荷，设为默认走 POST", async () => {
    const fetchMock = stub()

    await fiscalTerminalsApi.reprint(3)
    await fiscalTerminalsApi.setDefault(3)

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({})
    expect(String(fetchMock.mock.calls[1][0])).toContain("/api/fiscal/terminals/3/default")
    expect(fetchMock.mock.calls[1][1].method).toBe("POST")
  })

  it("配对密钥只提交终端 id", async () => {
    const fetchMock = stub()

    await fiscalTerminalsApi.pairingKey(9)

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ fiscal_terminal_id: 9 })
  })
})
