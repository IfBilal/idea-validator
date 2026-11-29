import { describe, expect, it } from "vitest";
import { fmtConfidence } from "../src/lib/utils";

describe("fmtConfidence", () => {
  it("cuts float noise to three decimals", () => {
    expect(fmtConfidence(0.26666666666666666)).toBe("0.267");
    expect(fmtConfidence(0.5333333333333333)).toBe("0.533");
  });
  it("shows short values exactly, and never rounds 0.495 up to 0.5", () => {
    expect(fmtConfidence(0.3)).toBe("0.3");
    expect(fmtConfidence(0.495)).toBe("0.495");
    expect(fmtConfidence(0.825)).toBe("0.825");
    expect(fmtConfidence(0)).toBe("0");
    expect(fmtConfidence(1)).toBe("1");
  });
  it("never shows 0.5 for a value below 0.5, nor 1 for a value below 1", () => {
    expect(fmtConfidence(0.4996)).toBe("0.499");
    expect(fmtConfidence(0.49999)).toBe("0.499");
    expect(fmtConfidence(0.9996)).toBe("0.999");
    expect(fmtConfidence(0.5)).toBe("0.5");
    expect(fmtConfidence(0.5004)).toBe("0.5");
  });
});
