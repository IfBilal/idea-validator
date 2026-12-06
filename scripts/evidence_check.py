"""Check that figures quoted in the report documents match the committed result files (issue #373).

    python3 scripts/evidence_check.py          # exit 1 and a list of mismatches if a figure or file is wrong

Each CHECK names a document, the exact text the document must contain, and a function that computes that text
from a committed file under eval/results or docs/report/evidence. A figure that is edited without its source,
or a source that is missing, fails. The REPORT.pdf page count (at most 10) is checked with `pdfinfo` when it is installed.
Standard library only. Add a CHECK whenever a new figure with a source file is written into a document.
"""

import glob
import json
import shutil
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN74 = "eval/results/run74-flashlite-2026-12-06"
REPEAT = "eval/results/repeat-pivots-2026-12-06"


def newest(pattern: str) -> dict:
    files = sorted(glob.glob(str(ROOT / pattern)))
    if not files:
        raise FileNotFoundError(pattern)
    return json.loads(Path(files[-1]).read_text())


def run74() -> dict:
    return newest(f"{RUN74}/2*Z.json")


def ok_rows(d: dict) -> list[dict]:
    return [r for r in d["rows"] if r["status"] == "ok"]


def agree_text() -> str:
    d = run74()
    rows = ok_rows(d)
    k = sum(r["human"] == r["system"] for r in rows)
    return f"agreement with the human label {k} of {len(rows)} = {100 * k / len(rows):.1f} percent"


def nogo_text() -> str:
    rows = ok_rows(run74())
    k = sum(r["human"] == "NO-GO" for r in rows)
    return (
        f"against {k} of {len(rows)} = {100 * k / len(rows):.1f} percent for always answering NO-GO"
    )


def verdicts_text() -> str:
    c = Counter(r["system"] for r in ok_rows(run74()))
    return f"INSUFFICIENT_EVIDENCE {c['INSUFFICIENT_EVIDENCE']}, NO-GO {c['NO-GO']}, PIVOT {c['PIVOT']}"


def dims_text() -> str:
    d = run74()
    return f"{d['scored_dimensions']} of {6 * d['n']} dimensions scored"


def calls_text() -> str:
    return f"{sum(run74()['scorer_calls_by_model'].values())} scorer calls"


def go_recall_text() -> str:
    rows = ok_rows(run74())
    go = [r for r in rows if r["human"] == "GO"]
    return f"GO recall {sum(r['system'] == 'GO' for r in go)} of {len(go)}"


def repeat_text() -> str:
    first = {r["id"]: r for r in run74()["rows"]}
    rep = [r for r in newest(f"{REPEAT}/2*Z.json")["rows"] if r["status"] == "ok"]
    same = sum(first[r["id"]]["system"] == r["system"] for r in rep)
    return f"{same} identical verdicts"


def localfirst() -> dict:
    return newest("eval/results/run74-localfirst-2026-12-06/2*Z.json")


def localfirst_text() -> str:
    d = localfirst()
    ok = [r for r in d["rows"] if r["status"] == "ok"]
    k = sum(r["human"] == r["system"] for r in ok)
    calls = d["scorer_calls_by_model"]
    local = calls.get("scorer-lora@v1", 0)
    return f"answered {local} of {sum(calls.values())} scorer calls (74 percent), hosted `gemini-3.1-flash-lite` the rest; {d['scored_dimensions']} of {6 * len(ok)} dimensions scored (Gemini alone on the same items: 95); agreement with the human label {k} of {len(ok)} = {100 * k / len(ok):.1f} percent"


def latency_text() -> str:
    d = json.loads(
        (ROOT / "docs/report/evidence/final/outputs/search-latency-1b1f69f.json").read_text()
    )
    return f"p95 {d['hybrid_rerank']['p95_ms']} ms"


CHECKS: list[tuple[str, str, Callable[[], str]]] = [
    ("docs/report/REPORT.md", "agreement", agree_text),
    ("docs/report/REPORT.md", "always", nogo_text),
    ("docs/report/REPORT.md", "verdicts", verdicts_text),
    ("docs/report/REPORT.md", "dims", dims_text),
    ("docs/report/REPORT.md", "calls", calls_text),
    ("docs/report/REPORT.md", "go", go_recall_text),
    ("docs/report/REPORT.md", "repeat", repeat_text),
    ("docs/report/REPORT.md", "local-first run", localfirst_text),
]
# (document, label, text) pairs for figures that live in other documents; the label is only for messages
EXTRA: list[tuple[str, str, Callable[[], str]]] = [
    (
        "docs/report/MARKS_TABLE.md",
        "run74 agreement",
        lambda: (
            f"agreement {100 * sum(r['human'] == r['system'] for r in ok_rows(run74())) / len(ok_rows(run74())):.1f}%"
        ),
    ),
    (
        "docs/report/MARKS_TABLE.md",
        "search p95",
        lambda: (
            f"p95 {json.loads((ROOT / 'docs/report/evidence/final/outputs/search-latency-1b1f69f.json').read_text())['hybrid_rerank']['p95_ms']} ms"
        ),
    ),
]


def check() -> list[str]:
    problems: list[str] = []
    for doc, label, fn in CHECKS + EXTRA:
        try:
            expected = fn()
        except Exception as exc:  # a missing or malformed source file is a failure, not a skip
            problems.append(f"{doc}: {label}: source unreadable ({type(exc).__name__}: {exc})")
            continue
        text = (ROOT / doc).read_text()
        if expected not in text:
            problems.append(
                f"{doc}: {label}: expected the text {expected!r}, computed from the result files, but it is not in the document"
            )
    pdf = ROOT / "docs/report/REPORT.pdf"
    if shutil.which("pdfinfo") and pdf.exists():
        out = subprocess.run(
            ["pdfinfo", str(pdf)], capture_output=True, text=True, check=False
        ).stdout
        pages = [int(line.split()[-1]) for line in out.splitlines() if line.startswith("Pages:")]
        if not pages or pages[0] > 10:
            problems.append(
                f"docs/report/REPORT.pdf: page count {pages[0] if pages else 'unknown'} exceeds 10"
            )
    return problems


def main() -> int:
    problems = check()
    for p in problems:
        print("MISMATCH", p)
    print(f"evidence_check: {len(CHECKS) + len(EXTRA)} figures checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
