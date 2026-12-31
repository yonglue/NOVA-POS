import { describe, expect, it } from "vitest"

import { balanceUsd, paidTotalBs, paidTotalUsd, settledIgtfUsd } from "./calc"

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


describe("settledIgtfUsd", () => {
  it("混合渠道+找零按扣找零后的净 USD 现金算 IGTF，和服务端同一点", () => {
    // 100 货款 + 100 USD cash + 5000 Bs(cardPos) @100；找零后净 USD 现金 51.55
    expect(settledIgtfUsd(100, { cashUsd: 100, cardPos: 5000 }, 100, 0.03)).toBe(1.55)
  })

  it("纯美元现金刚好覆盖货款+IGTF", () => {
    expect(settledIgtfUsd(100, { cashUsd: 103 }, 100, 0.03)).toBe(3)
  })

  it("只收玻利瓦尔不收 IGTF", () => {
    expect(settledIgtfUsd(100, { cashUsd: 0, cashBs: 10000 }, 100, 0.03)).toBe(0)
  })

  it("多付美元金额超过货款时 IGTF 上限仍是货款", () => {
    expect(settledIgtfUsd(100, { cashUsd: 200 }, 100, 0.03)).toBe(3)
  })
})

describe("自定义支付渠道（custom_<id>）", () => {
  it("按 Bs 渠道计入已付 USD 与已付 Bs", () => {
    expect(paidTotalUsd({ custom_7: 400, cashUsd: 0 }, 40)).toBe(10)
    expect(paidTotalUsd({ custom_7: 400, cashUsd: 5 }, 40)).toBe(15)
    expect(paidTotalBs({ custom_7: 400, cashBs: 50 }, 40)).toBe(450)
  })

  it("自定义 Bs 渠道按非现金渠道口径处理（不产生 IGTF，找零只由现金承担）", () => {
    expect(settledIgtfUsd(10, { custom_7: 400 }, 40, 0.03)).toBe(0)
    expect(settledIgtfUsd(100, { cashUsd: 100, custom_7: 2000 }, 100, 0.03)).toBe(
      settledIgtfUsd(100, { cashUsd: 100, cardPos: 2000 }, 100, 0.03),
    )
  })
})
