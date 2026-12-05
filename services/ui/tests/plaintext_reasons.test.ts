import { describe, expect, it } from "vitest";
import { plainText } from "@/lib/verdict";

describe("plainText keeps every dimension word of an engine reason", () => {
  // review of #337: a dimension id inside a sentence was replaced by 'an internal problem'
  it("abstained dimensions", () => {
    const out = plainText("abstained (no evidence): demand_pain, differentiation; 3 of 6 scored");
    expect(out).toContain("differentiation");
    expect(out).not.toMatch(/internal problem/i);
    expect(out).not.toContain("demand_pain");
  });
  it("weakest scored dimension", () => {
    const out = plainText("weakest scored dimension: demand_pain");
    expect(out).not.toMatch(/internal problem/i);
    expect(out).toMatch(/demand/i);
  });
  it("every dimension id maps to words and an unknown word is left alone", () => {
    for (const id of ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]) {
      const out = plainText(`unscored: ${id}`);
      expect(out).not.toMatch(/internal problem/i);
      expect(out).not.toContain("_");
    }
    expect(plainText("a reason with the word frobnicate in it")).toContain("frobnicate");
  });
});
