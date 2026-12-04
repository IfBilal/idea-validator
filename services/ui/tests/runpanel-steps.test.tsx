import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RunPanel } from "@/components/RunPanel";
import { initialRunState, type RunState } from "@/lib/runState";

const step = (id: string, agent: string, status: "done" | "running") => ({ stepId: id, agent, status, round: undefined });
const state = (steps: RunState["steps"]): RunState => ({ ...initialRunState, phase: "running", steps });

describe("the live steps list", () => {
  it("folds consecutive steps of one agent into a single line with a count", () => {
    const steps = [...Array.from({ length: 16 }, (_, i) => step(`o${i}`, "orchestrator", "done")), step("s1", "scorer", "running")];
    render(<RunPanel state={state(steps)} status="live" />);
    const list = screen.getByRole("list", { name: "Steps" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("Coordinating the run ×16");
    expect(rows[1]).toHaveTextContent("Scoring");
    expect(rows[1]).not.toHaveTextContent("×");
  });

  it("does not fold steps of different agents that alternate", () => {
    const steps = [step("a", "orchestrator", "done"), step("b", "scorer", "done"), step("c", "orchestrator", "done")];
    render(<RunPanel state={state(steps)} status="live" />);
    expect(within(screen.getByRole("list", { name: "Steps" })).getAllByRole("listitem")).toHaveLength(3);
  });
});
