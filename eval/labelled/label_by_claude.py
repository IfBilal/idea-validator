# ruff: noqa: E501
"""Build labelled_set.ai.jsonl from candidates.jsonl + the AI first pass, after Claude's second, adversarial pass.

HONESTY NOTE: these labels were written by Claude (an AI), not by Bilal or Taimoor, at Taimoor's explicit
instruction ("label them yourself end to end and document that you've done it"). They are therefore
AI-labelled: every row carries labelled_by="claude-ai" and human_reviewed=false, and any number computed from
this set must be reported as agreement with an AI-labelled set, not with human judgement. Bilal and Taimoor can
still label independently with REVIEW_WORKSHEET.md and replace this file (make_labelled_set.py).

Method (see LABELLING_RECORD.md): the verdict is what the rules in docs/harness/08_VERDICT_ENGINE_SPEC.md and the
evidence in data/snapshots/cards-20261127.jsonl.gz support, applying the gates in order (evidence, feasibility,
risk, duplicate), then score bands. Pass 1 was the AI draft (labelled_set.draft.jsonl). Pass 2 re-read every row
against its cited cards and the gate order and recorded each change in OVERRIDES with the reason.

Run: python eval/labelled/label_by_claude.py
"""

import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
DERIVED = {
    "GO": "clear_go",
    "NO-GO": "clear_nogo",
    "PIVOT": "borderline",
    "INSUFFICIENT_EVIDENCE": "thin_evidence",
}
MIN_PER_CATEGORY = 10

# id -> (verdict, reason). Only rows where pass 2 disagreed with the AI draft; all other rows keep the draft verdict
# after being re-read (confirmed) in pass 2.
OVERRIDES = {
    "L010": (
        "PIVOT",
        "Evidence is adjacent only (a new-tab blocker and Pomodoro apps, none about typed-reflection exits) and the "
        "profile lists Python while a browser extension needs JavaScript, so confidence would be low; a GO needs more.",
    ),
    "L054": (
        "NO-GO",
        "Feasibility gate (spec 2b): a desktop git wrapper with sync and conflict handling is well over 20 team-hours; "
        "the gate returns NO-GO with the hours gap, not PIVOT. A cut-down scope is a what-if, not the verdict.",
    ),
    "L061": (
        "NO-GO",
        "Duplicate gate (spec 2d): card_4d0fa39f is a Hacker News tracker for weekly focus hours, the same core feature "
        "for a near-identical user, and the idea names no differentiator, so differentiation is below 3.",
    ),
    "L063": (
        "NO-GO",
        "Duplicate gate: card_2e09e22d (openapi-autospec) is a proxy that generates OpenAPI specs from localhost "
        "traffic, the same core feature for the same user; differentiation is below 3.",
    ),
}


def main() -> None:
    drafts = {
        r["id"]: r
        for r in map(json.loads, (HERE / "labelled_set.draft.jsonl").read_text().splitlines())
    }
    cands = [json.loads(line) for line in (HERE / "candidates.jsonl").read_text().splitlines()]
    out = []
    for c in cands:
        d = drafts[c["id"]]
        verdict, why = OVERRIDES.get(c["id"], (d["draft_verdict"], d["rationale"]))
        out.append(
            {
                "id": c["id"],
                "idea_text": c["idea_text"],
                "profile": c["profile"],
                "human_verdict": verdict,  # field name kept for the evaluation harness; see labelled_by
                "category": DERIVED[verdict],
                "labels": {"ai_draft": d["draft_verdict"], "claude": verdict},
                "resolved_by": "claude-second-pass"
                if c["id"] in OVERRIDES
                else "claude-confirmed-draft",
                "labelled_by": "claude-ai",
                "human_reviewed": False,
                "notes": why,
                "evidence_card_ids": d["evidence_card_ids"],
            }
        )
    counts = Counter(r["category"] for r in out)
    short = {k: n for k, n in counts.items() if n < MIN_PER_CATEGORY}
    assert len(out) == len(cands) and not short and len(counts) == 4, (counts, short)
    (HERE / "labelled_set.ai.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out)
    )
    print(len(out), dict(counts), "overrides:", sorted(OVERRIDES))


if __name__ == "__main__":
    main()
