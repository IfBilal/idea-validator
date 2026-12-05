import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { RunPanel } from "@/components/RunPanel";
import { VerdictCard } from "@/components/VerdictCard";
import { errorMessage } from "@/lib/errors";
import { ApiError } from "@/lib/api";
import { failureText, toolLabel } from "@/lib/runLabels";
import { initialRunState, type RunState } from "@/lib/runState";
import { evidenceLabel, plainText, sentence } from "@/lib/verdict";
import nogoFeasibility from "./fixtures/m11_nogo_gate_feasibility.json";

const st = (over: Partial<RunState>): RunState => ({ ...initialRunState, phase: "running", ...over });

describe("D3 plain words", () => {
  it("humanises engine strings", () => {
    expect(plainText("score 61.76 between T_no and T_go")).toBe("score 61.76 between the NO-GO and GO thresholds");
    expect(plainText("evidence for demand_pain")).toBe("evidence for demand and pain");
    expect(plainText("weakest dimension: learning")).toBe("weakest dimension: learning value");
    expect(sentence("this text was refused by the input check")).toMatch(/^This text did not pass the input check/);
    expect(errorMessage(new ApiError(422, "VALIDATION_ERROR", "this text was refused by the input check"))).toContain("This text did not pass");
  });
  it("names an evidence chip by card name, else platform and domain, else source number", () => {
    expect(evidenceLabel({ card_name: "Notion API limits" }, 0)).toBe("Notion API limits");
    expect(evidenceLabel({ platform: "reddit", url: "https://www.reddit.com/r/x" }, 0)).toBe("reddit · reddit.com");
    expect(evidenceLabel({ url: "javascript:x" }, 2)).toBe("Source 3");
  });
  it("labels tools, falling back to the agent and then the raw name", () => {
    expect(toolLabel("m2.get_idea_version", "orchestrator")).toBe("Loading the saved idea");
    expect(toolLabel("m8.zzz", "skeptic")).toBe("Challenging the idea");
    expect(toolLabel("m8.zzz")).toBe("m8.zzz");
  });
  it("renders the hours hint as a sentence with a one-click what-if", async () => {
    const onTryText = vi.fn();
    render(<VerdictCard raw={nogoFeasibility} onTryText={onTryText} />);
    expect(screen.queryByText(/feasibility_gate/)).not.toBeInTheDocument();
    expect(screen.queryByText(/re-evaluate/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Try this change" }));
    expect(onTryText).toHaveBeenCalledWith("Raise your hours per week from 20 to 30.");
  });
});

describe("D1 failure words", () => {
  it("maps quota, budget and unknown reasons", () => {
    expect(failureText("Groq rate limit hit (429)", "failed")).toMatch(/quota is used up/);
    expect(failureText("token_budget", "stopped")).toMatch(/budget/);
    expect(failureText("the run failed", "failed")).toBe("The run could not finish. Please try again.");
  });
});

describe("D6 and D7 run panel", () => {
  it("shows only the spend when the cap is unknown", () => {
    render(<RunPanel state={st({ spent: { cost_usd: 0.008, pages: 0 } })} status="live" />);
    expect(screen.getByText("$0.008 spent")).toBeInTheDocument();
    expect(screen.queryByText(/pages/)).not.toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });
  it("collapses a finished run into one line with a toggle", () => {
    const done = st({ phase: "done", startedAt: "2026-01-01T00:00:00Z", endedAt: "2026-01-01T00:03:00Z", spent: { steps: 7 } });
    render(<RunPanel state={done} status="closed" collapseWhenDone />);
    expect(screen.getByText("Run finished in 3 min, 7 steps")).toBeInTheDocument();
  });
});
