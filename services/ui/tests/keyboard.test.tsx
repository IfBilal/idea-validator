import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { VerdictCard } from "@/components/VerdictCard";
import go from "./fixtures/m11_go.json";
import insufficientLowConfidence from "./fixtures/m11_insufficient_low_confidence.json";
import nogoFeasibility from "./fixtures/m11_nogo_gate_feasibility.json";
import pivot from "./fixtures/m11_pivot_with_what_if.json";

// NFR-15: keyboard navigable, the verdict is text and not only colour, semantic HTML.
// These tests drive the verdict card with the keyboard only (Tab, Enter, Space) on a card of each kind.

const FOCUSABLE = "a[href], button, summary, input, select, textarea, [tabindex]";
type Card = Record<string, unknown>;
const claims = [
  { claim_id: "cl_competition", text: "Two tools already export Notion pages.", evidence_ids: ["card_1a2b3c00#c0"], dimension: "competition" },
];
const evidence = { "card_1a2b3c00#c0": { url: "https://news.ycombinator.com/item?id=1", quote: "a quote" } };
const changes = [{ change_id: "ch1", text: "Narrow to students who use Obsidian.", target_dimension: "competition" }];
const withExtras = (base: unknown): Card => ({ ...(base as Card), claims, evidence, changes });
const cards: [string, unknown][] = [
  ["GO", withExtras(go)],
  ["PIVOT with what-if changes", withExtras(pivot)],
  ["NO-GO on a failed gate", withExtras(nogoFeasibility)],
  ["INSUFFICIENT EVIDENCE", withExtras(insufficientLowConfidence)],
];

function nameOf(el: Element): string {
  return (el.getAttribute("aria-label") ?? el.textContent ?? "").trim();
}

describe("verdict card, keyboard and semantics (NFR-15)", () => {
  it.each(cards)("%s: no positive tabindex, every control has an accessible name, one landmark", (_label, raw) => {
    const { container } = render(<VerdictCard raw={raw} onChallenge={vi.fn()} onApplyChange={vi.fn()} />);
    expect(screen.getAllByRole("region", { name: "Verdict" })).toHaveLength(1);
    for (const el of Array.from(container.querySelectorAll(FOCUSABLE))) {
      const tabindex = el.getAttribute("tabindex");
      expect(tabindex === null || Number(tabindex) <= 0, `tabindex on <${el.tagName.toLowerCase()}>`).toBe(true);
      expect(nameOf(el), `<${el.tagName.toLowerCase()}> has no accessible name`).not.toBe("");
    }
  });

  it.each(cards)("%s: the verdict is text (not colour alone) and Tab visits every control in order", async (_label, raw) => {
    const user = userEvent.setup();
    const { container } = render(<VerdictCard raw={raw} onChallenge={vi.fn()} onApplyChange={vi.fn()} />);
    const region = screen.getByRole("region", { name: "Verdict" });
    expect(within(region).getByText(/^(GO|PIVOT|NO-GO|NOT ENOUGH EVIDENCE)$/)).toBeInTheDocument();
    const tabbable = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
      (el) => !el.hasAttribute("disabled") && el.getAttribute("tabindex") !== "-1",
    );
    const visited: Element[] = [];
    for (let i = 0; i < tabbable.length; i += 1) {
      await user.tab();
      visited.push(document.activeElement as Element);
    }
    expect(visited).toEqual(tabbable);
  });

  it("a claim can be challenged with Enter and with Space", async () => {
    const user = userEvent.setup();
    const onChallenge = vi.fn();
    render(<VerdictCard raw={withExtras(go)} onChallenge={onChallenge} />);
    const challenge = screen.getAllByRole("button", { name: "Challenge" });
    expect(challenge.length).toBeGreaterThan(0);
    (challenge[0] as HTMLElement).focus();
    await user.keyboard("{Enter}");
    expect(onChallenge).toHaveBeenCalledTimes(1);
    await user.keyboard(" ");
    expect(onChallenge).toHaveBeenCalledTimes(2);
  });

  it("a suggested what-if change can be applied from the keyboard", async () => {
    const user = userEvent.setup();
    const onApplyChange = vi.fn();
    render(<VerdictCard raw={withExtras(pivot)} onApplyChange={onApplyChange} />);
    const apply = screen.getAllByRole("button", { name: "Try this change" });
    expect(apply.length).toBeGreaterThan(0);
    (apply[0] as HTMLElement).focus();
    await user.keyboard("{Enter}");
    expect(onApplyChange).toHaveBeenCalledTimes(1);
  });

  it("evidence quotes use native details/summary, which browsers open from the keyboard", () => {
    // jsdom does not emulate Enter/Space on <summary>, so this checks the semantics the browser relies on.
    const { container } = render(<VerdictCard raw={withExtras(go)} />);
    const summary = container.querySelector("details > summary");
    expect(summary).not.toBeNull();
    expect(summary?.textContent).toBe("Quote");
    expect(summary?.hasAttribute("tabindex")).toBe(false);
  });
});
