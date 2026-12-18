import { describe, expect, it } from "vitest"

import { balanceUsd, paidTotalBs, paidTotalUsd } from "./calc"

describe("paidTotalUsd", () => {
  it("汇率未就绪时只认美元现金，不拿 1 冒充", () => {
    expect(paidTotalUsd({ cashUsd: 10, cashBs: 999, cardPos: 50 }, 0)).toBe(10)
  })

  it("玻利瓦尔渠道按汇率折算，最后只舍入一次", () => {
    const paid = paidTotalUsd(
      { cashUsd: 1, cashBs: 3, pagoMovil: 3, biopago: 3, cardPos: 0 },
      3,
    )
    // 1 + (3+3+3)/3 = 4.00，逐渠道先舍入会得到 1 + 0.99 = 1.99 之类的误差
    expect(paid).toBe(4)
  })

  it("支持分币精度", () => {
    expect(paidTotalUsd({ cashUsd: 0.1, cashBs: 0, pagoMovil: 0, biopago: 0, cardPos: 0 }, 36.5)).toBe(0.1)
  })
})

describe("paidTotalBs", () => {
  it("Bs 渠道按原币直接汇总，不再用四舍五入后的 USD 反乘汇率", () => {
    expect(paidTotalBs({ cashBs: 20000, cashUsd: 0 }, 939.5581)).toBe(20000)
    expect(paidTotalBs({ cashBs: 100, cardPos: 50 }, 939.5581)).toBe(150)
  })

  it("美元现金按当前汇率折算成 Bs", () => {
    expect(paidTotalBs({ cashUsd: 2 }, 36.5)).toBe(73)
    expect(paidTotalBs({ cashUsd: 2, cashBs: 10 }, 0)).toBe(10)
  })
})

describe("balanceUsd", () => {
  it("按分相减，避免浮点尾差", () => {
    expect(balanceUsd(10, 3.3)).toBe(6.7)
    expect(balanceUsd(0.3, 0.1)).toBe(0.2)
  })

  it("付多了返回负数，由调用方决定是否夹到 0", () => {
    expect(balanceUsd(10, 12)).toBe(-2)
  })
})
