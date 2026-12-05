import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { VerdictCard } from "@/components/VerdictCard";
import insufficientAbstained from "./fixtures/m11_insufficient_risk_abstained.json";

type Card = Record<string, unknown>;
const withCauses = (causes: Record<string, { cause: string; detail: string }>): Card => ({
  ...(insufficientAbstained as Card),
  abstention_causes: causes,
});

describe("INSUFFICIENT_EVIDENCE says why (PDF U10)", () => {
  it("a scoring outage is not presented as thin evidence", () => {
    render(
      <VerdictCard
        raw={withCauses({
          risk: { cause: "scoring_failed", detail: "scorer error: RATE_LIMITED" },
        })}
      />,
    );
    expect(screen.getByText(/scoring model was unavailable/i)).toBeInTheDocument();
    expect(screen.queryByText(/we don.t guess when the evidence is thin/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/deeper search is offered/i)).not.toBeInTheDocument();
  });

  it("missing evidence keeps the thin-evidence wording and the deeper-search hint", () => {
    render(
      <VerdictCard
        raw={withCauses({ risk: { cause: "no_evidence", detail: "no evidence" } })}
      />,
    );
    expect(screen.getByText(/we don.t guess when the evidence is thin/i)).toBeInTheDocument();
    expect(screen.getByText(/deeper search is offered while the run is still going/i)).toBeInTheDocument();
  });

  it("a mix of causes is not called an outage", () => {
    render(
      <VerdictCard
        raw={withCauses({
          risk: { cause: "scoring_failed", detail: "x" },
          learning: { cause: "claim_removed", detail: "quote does not support" },
        })}
      />,
    );
    expect(screen.queryByText(/scoring model was unavailable/i)).not.toBeInTheDocument();
  });

  it("an outage with a failed gate does not say it is not a verdict about the idea", () => {
    render(
      <VerdictCard
        raw={{
          ...withCauses({ risk: { cause: "scoring_failed", detail: "x" } }),
          gates: { evidence: "fail", feasibility: "not_evaluated", risk: "not_evaluated", duplicate: "not_evaluated" },
        }}
      />,
    );
    expect(screen.queryByText(/not a verdict about your idea/i)).not.toBeInTheDocument();
  });
});
