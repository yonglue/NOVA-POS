import { describe, expect, it } from "vitest";
import {
  customBsTotal,
  customChannelLabels,
  customSplitKey,
  isCustomSplitKey,
  selectedCustomReferenceChannel,
} from "./paymentChannels";

const cashea = { id: 7, name: "Cashea", split_key: "custom_7", requires_reference: true };
const zinli = { id: 8, name: "Zinli", requires_reference: false };

describe("paymentChannels", () => {
  it("识别 custom_<id> 分账键并汇总 Bs 金额", () => {
    expect(customSplitKey(cashea)).toBe("custom_7");
    expect(customSplitKey(zinli)).toBe("custom_8");
    expect(isCustomSplitKey("custom_7")).toBe(true);
    expect(isCustomSplitKey("cardPos")).toBe(false);
    expect(customBsTotal({ custom_7: 200, custom_8: 50.5, cashBs: 10 })).toBe(250.5);
  });

  it("只对已录入金额且需要参考号的渠道要求参考号", () => {
    expect(selectedCustomReferenceChannel([cashea, zinli], { custom_7: 0, cashBs: 100 })).toBeNull();
    expect(selectedCustomReferenceChannel([cashea, zinli], { custom_7: 0.01 })).toBe(cashea);
    expect(selectedCustomReferenceChannel([zinli], { custom_8: 100 })).toBeNull();
  });

  it("只快照本单实际使用的自定义渠道名称", () => {
    expect(customChannelLabels([cashea, zinli], { custom_7: 100, cashUsd: 1 })).toEqual({
      custom_7: "Cashea",
    });
  });
});
