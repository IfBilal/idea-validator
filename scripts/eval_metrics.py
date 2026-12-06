"""Metrics for one labelled-set evaluation file, regenerated from eval/results (issue #371).

    python3 scripts/eval_metrics.py eval/results/run74-flashlite-2026-12-06/20261206T052154Z.json \
        [--repeat eval/results/repeat-pivots-2026-12-06/20261206T052955Z.json] > docs/report/evidence/final/eval-metrics-2026-12-06.md

Standard library only. "Never GO, 0 false GO" is not a result by itself: a system that never says GO has no false GO.
This script reports GO recall and precision instead, plus a coverage diagnostic for every human GO and PIVOT item.
"""

import argparse
import json
import math
from collections import Counter
from pathlib import Path

LABELS = ["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]
REQUIRED_FOR_GO = ["demand_pain", "competition", "differentiation", "feasibility", "risk"]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact p for the discordant pairs b (system right, baseline wrong) and c (the reverse)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / 2**n
    return min(1.0, 2 * tail)


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def ci(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {pct(k / n if n else 0)} (95% {pct(lo)} to {pct(hi)})"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("result")
    ap.add_argument("--repeat")
    args = ap.parse_args()
    data = json.loads(Path(args.result).read_text())
    rows = [r for r in data["rows"] if r["status"] == "ok"]
    n = len(rows)
    out: list[str] = []
    w = out.append
    w(f"# Evaluation metrics, regenerated from `{args.result}`\n")
    w(
        f"Items: {n} valid of {data['n_total']} ({data['n_errors']} errors). Scorer calls: {data['scorer_calls_by_model']}. "
        f"Tag {data['image_tag']}. Dimensions scored: {data['scored_dimensions']}. Labels: {data['label_provenance']['human_reviewed']} human-reviewed.\n"
    )

    cm = {h: Counter() for h in LABELS}
    for r in rows:
        cm[r["human"]][r["system"]] += 1
    w("## Confusion matrix (rows human, columns system)\n")
    w("| human \\ system | " + " | ".join(LABELS) + " | total |")
    w("|---|" + "---|" * (len(LABELS) + 1))
    for h in LABELS:
        w(f"| {h} | " + " | ".join(str(cm[h][s]) for s in LABELS) + f" | {sum(cm[h].values())} |")

    w("\n## Per class\n")
    w("| class | support | predicted | recall | precision | F1 |")
    w("|---|---|---|---|---|---|")
    f1s, recalls = [], []
    for c in LABELS:
        sup = sum(cm[c].values())
        pred = sum(cm[h][c] for h in LABELS)
        tp = cm[c][c]
        rec = tp / sup if sup else float("nan")
        prec = tp / pred if pred else float("nan")
        f1 = 2 * prec * rec / (prec + rec) if pred and sup and (prec + rec) else 0.0
        if sup:
            f1s.append(f1)
            recalls.append(rec)
        rec_s = f"{tp}/{sup} ({pct(rec)})" if sup else "n/a"
        prec_s = f"{tp}/{pred} ({pct(prec)})" if pred else "no predictions"
        w(f"| {c} | {sup} | {pred} | {rec_s} | {prec_s} | {f1:.2f} |")
    w(
        f"\nBalanced accuracy (mean recall over classes with support): {pct(sum(recalls) / len(recalls))}. Macro-F1: {sum(f1s) / len(f1s):.2f}."
    )

    go = cm["GO"]
    go_sup = sum(go.values())
    go_pred = sum(cm[h]["GO"] for h in LABELS)
    w(
        f"\n**GO recall {go['GO']} of {go_sup}; GO precision {cm['GO']['GO']} of {go_pred} predictions"
        f"{' (the system never said GO, so precision is undefined and "0 false GO" is vacuous)' if go_pred == 0 else ''}.**"
    )

    agree = sum(r["human"] == r["system"] for r in rows)
    w("\n## Against the constant answer\n")
    w(f"- Agreement: {ci(agree, n)}.")
    nogo = sum(r["human"] == "NO-GO" for r in rows)
    w(f"- Always NO-GO: {ci(nogo, n)}.")
    b = sum(r["human"] == r["system"] and r["human"] != "NO-GO" for r in rows)
    c = sum(r["human"] != r["system"] and r["human"] == "NO-GO" for r in rows)
    w(
        f"- McNemar exact, system versus always-NO-GO: system right and constant wrong {b}, constant right and system wrong {c}, two-sided p = {mcnemar_exact(b, c):.3f}."
    )
    w(
        f"- Kappa system versus human: {kappa([r['human'] for r in rows], [r['system'] for r in rows]):.3f}."
    )

    answered = [r for r in rows if r["system"] != "INSUFFICIENT_EVIDENCE"]
    w("\n## Coverage and selective accuracy\n")
    w(f"- Coverage (verdict other than INSUFFICIENT_EVIDENCE): {ci(len(answered), n)}.")
    sel = sum(r["human"] == r["system"] for r in answered)
    w(f"- Accuracy on the answered subset: {ci(sel, len(answered))}.")
    scored = Counter(r["scored_dimensions"] for r in rows)
    w(
        f"- Items by number of scored dimensions (0 to 6): {[scored.get(i, 0) for i in range(7)]}; mean {sum(r['scored_dimensions'] for r in rows) / n:.2f}."
    )

    w("\n## Risk-coverage curve (answered items ranked by confidence, most confident first)\n")
    conf = sorted(
        [r for r in answered if r.get("confidence") is not None], key=lambda r: -r["confidence"]
    )
    w("| coverage of answered items | items | accuracy |")
    w("|---|---|---|")
    for frac in (0.25, 0.5, 0.75, 1.0):
        k = max(1, round(frac * len(conf)))
        top = conf[:k]
        w(f"| {int(frac * 100)}% | {k} | {pct(sum(r['human'] == r['system'] for r in top) / k)} |")

    w("\n## Coverage diagnostic: human GO and PIVOT items\n")
    w(
        "Why did the item not reach a verdict that could be GO? Causes come from the card's abstention reasons.\n"
    )
    w("| item | human | system | scored dims | missing of the five GO dimensions: cause |")
    w("|---|---|---|---|---|")
    causes: Counter[str] = Counter()
    for r in sorted(rows, key=lambda x: x["id"]):
        if r["human"] not in ("GO", "PIVOT"):
            continue
        ab = r.get("abstentions") or {}
        miss = {d: ab.get(d, "not in the abstention list") for d in REQUIRED_FOR_GO if d in ab}
        for v in miss.values():
            causes[v] += 1
        w(
            f"| {r['id']} | {r['human']} | {r['system']} | {r['scored_dimensions']} | "
            + ("; ".join(f"{d}: {v}" for d, v in miss.items()) or "none missing")
            + " |"
        )
    w(
        "\nCauses summed over those items: "
        + ", ".join(f"{k} {v}" for k, v in causes.most_common())
        + "."
    )
    gp = [r for r in rows if r["human"] in ("GO", "PIVOT")]
    total_missing = sum(causes.values())
    top = causes.most_common(1)[0] if causes else ("none", 0)
    w(
        f"\nOf the {len(gp)} human GO or PIVOT items, {sum(r['system'] == 'INSUFFICIENT_EVIDENCE' for r in gp)} are answered INSUFFICIENT_EVIDENCE and "
        f"{sum(r['system'] == 'NO-GO' for r in gp)} NO-GO. The most common cause of a missing dimension is `{top[0]}` ({top[1]} of {total_missing}). "
        "`claim_removed` means the critic (M12) deleted a score whose quote did not support it; `invalid_evidence_ids` means the scorer cited ids that are not in the evidence it was shown; "
        "`model_or_gate_no_evidence` means the model said there was no evidence. So the bottleneck is split between the scorer model, the critic and the corpus. "
        "This script cannot say how many removals were right (the earlier hand reads found both right and wrong removals), so it cannot separate those three."
    )

    if args.repeat:
        rep = json.loads(Path(args.repeat).read_text())
        first = {r["id"]: r for r in data["rows"]}
        pairs = [
            (first[r["id"]]["system"], r["system"])
            for r in rep["rows"]
            if r["status"] == "ok" and r["id"] in first
        ]
        same = sum(a == b for a, b in pairs)
        w("\n## Stability: first run versus repeat (same model, same configuration)\n")
        w(
            f"- Items repeated: {len(pairs)} (only items that were PIVOT in the first run, so this is a selected sample and overstates instability)."
        )
        w(f"- Same verdict: {ci(same, len(pairs))}; verdict changed: {len(pairs) - same}.")
        w(f"- Transitions: {dict(Counter(f'{a}->{b}' for a, b in pairs))}.")
        w(
            "- GO appeared in the repeat for: "
            + (
                ", ".join(
                    r["id"] + f" (human {r['human']})"
                    for r in rep["rows"]
                    if r["status"] == "ok" and r["system"] == "GO"
                )
                or "no item"
            )
            + "."
        )
        w(
            "- Not done: temperature-0 comparison, median-of-three self-consistency, oracle-evidence ablation (issue #371 items 3 and 4); they need new runs."
        )
    print("\n".join(out))


if __name__ == "__main__":
    main()
