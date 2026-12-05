import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { VerdictCard } from "@/components/VerdictCard";
import { gateMeaning } from "@/lib/verdict";
import riskAbstained from "./fixtures/m11_insufficient_risk_abstained.json";
import go from "./fixtures/m11_go.json";

// Issue #353: a card with the risk dimension unscored must not read as "no risk found".
function gatesList() {
  return screen.getByRole("list", { name: "Must-pass checks" });
}

describe("gate wording says only what was checked (#353)", () => {
  it("risk gate passed but risk never scored: no blocker detected, risk not assessed", () => {
    render(<VerdictCard raw={riskAbstained} />);
    const risk = within(gatesList()).getByText(/^Risk/, { selector: "li" });
    expect(risk.textContent).toMatch(/no automatic blocker was detected/);
    expect(risk.textContent).toMatch(/risk itself was not assessed/);
    expect(gatesList().textContent).not.toMatch(/no serious legal, safety or platform problem/);
  });

  it("risk gate passed and risk scored: only the blocker statement", () => {
    render(<VerdictCard raw={go} />);
    const risk = within(gatesList()).getByText(/^Risk/, { selector: "li" });
    expect(risk.textContent).toMatch(/no automatic blocker was detected/);
    expect(risk.textContent).not.toMatch(/not assessed/);
  });

  it("the other three gates do not claim more than they check", () => {
    expect(gateMeaning("evidence", "pass", true)).toMatch(/counts sources, not whether they support/);
    expect(gateMeaning("feasibility", "pass", true)).toMatch(/estimate from the wording/);
    expect(gateMeaning("duplicate", "pass", true)).toMatch(/among the cards we hold/);
    expect(gateMeaning("risk", "fail", false)).toMatch(/blocker was flagged/);
    expect(gateMeaning("risk", "not_evaluated", false)).toMatch(/not checked/);
  });
});
