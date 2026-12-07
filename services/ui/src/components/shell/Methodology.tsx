import { Modal } from "@/components/ui/modal";

const STEPS: Array<[string, string]> = [
  ["Evidence", "Public posts and repositories (Hacker News, GitHub, Stack Exchange) plus official policy pages are searched and cited by passage. Fewer than 3 sources on 2 platforms ends the run as NOT ENOUGH EVIDENCE."],
  ["Scores", "A language model reads only the cited passages and proposes a 0 to 5 score per dimension, with word-for-word quotes. With no usable passage it leaves the dimension unscored: a missing score is never replaced by a guess."],
  ["Claim check", "Plain code checks every quote is in the cited card, every product name is a known card, every number is in the evidence or your profile. Claims that fail are removed."],
  ["Verdict", "A deterministic program (rules m11) combines the scores. No model sees or changes the verdict. The same input always gives the same output."],
  ["Stability", "The rules are rerun 14 times with each weight moved 20 percent and the least confident score moved by 1. If any run changes the verdict the card says BORDERLINE."],
];

const RULES: Array<[string, string]> = [
  ["Gates, in order", "Evidence, feasibility (estimated hours against yours), risk blocker, duplicate. The first failing gate decides."],
  ["GO", "Score at least 70, no first-five dimension under 1.5, and demand, competition, differentiation, feasibility and risk all scored."],
  ["PIVOT", "Score from 50 to below 70, a floor breach, or a GO score with a required dimension unscored. The weakest dimension is named."],
  ["NO-GO", "Score under 50, or a failed gate."],
  ["Not enough evidence", "Fewer than 4 of 6 dimensions scored, or overall confidence under 0.5."],
];

/** A short technical reference for the engine, as a side drawer. */
export function Methodology({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Modal open={open} onClose={onClose} title="How the verdict is decided" placement="right">
      <div className="space-y-5 p-4 text-sm">
        <ol className="space-y-3">
          {STEPS.map(([name, text], i) => (
            <li key={name} className="grid grid-cols-[1.5rem_1fr] gap-2">
              <span className="mono text-[var(--muted)]">{i + 1}</span>
              <span>
                <strong>{name}.</strong> <span className="text-[var(--muted)]">{text}</span>
              </span>
            </li>
          ))}
        </ol>
        <div className="space-y-2">
          <h3 className="font-medium">Rules (version m11@v2)</h3>
          <dl className="space-y-2">
            {RULES.map(([term, def]) => (
              <div key={term}>
                <dt className="font-medium">{term}</dt>
                <dd className="text-[var(--muted)]">{def}</dd>
              </div>
            ))}
          </dl>
        </div>
        <p className="text-xs text-[var(--muted)]">Decision support, not a prediction of success. Weights depend on your goal (startup, portfolio, course project).</p>
      </div>
    </Modal>
  );
}
