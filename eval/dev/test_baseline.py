import asyncio
import json
from pathlib import Path

import baseline
import pytest

DIMS = baseline.DIMS
IDEAS = str(Path(__file__).parent / "ideas.jsonl")


def row(i: str, scored: int, status: str = "ok", error: str | None = None) -> dict:
    scores = {
        d: {"score": 3.0 if n < scored else None, "why": None if n < scored else "claim_removed"}
        for n, d in enumerate(DIMS)
    }
    return {
        "id": i, "status": status, "error": error, "scores": scores, "claims_removed": [],
        "claims_total": 0, "verdict": "INSUFFICIENT_EVIDENCE", "seconds": 10, "tokens": 100,
        "cost_usd": 0.001, "scorer_models": {"m": 6},
    }  # fmt: skip


def test_summary_shows_how_far_the_run_got_and_keeps_errors_out_of_the_shares() -> None:
    rows = [row("D1", 2), row("D2", 0), row("D3", 0, "error", "scorer_error")]
    s = baseline.summarise(rows, planned=26)
    assert (s["ideas_planned"], s["ideas_run"], s["ideas_ok"], s["ideas_not_run"]) == (26, 3, 2, 23)
    assert s["errors"] == {"scorer_error": 1}
    assert s["error_rows"] == [{"id": "D3", "error": "scorer_error"}]
    assert s["share_scored"] == round(2 / 12, 4)  # the error row is not in the denominator


def test_resume_refuses_a_rows_file_from_another_image_or_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "b.json"
    header = {"ideas_sha256": "x", "image_tag": "old", "scorer_model": "m"}
    out.with_suffix(".rows.jsonl").write_text(json.dumps({"header": header}) + "\n")
    monkeypatch.setenv("EVAL_IMAGE_TAG", "new")
    monkeypatch.setenv("EVAL_SCORER_MODEL", "m")
    assert asyncio.run(baseline.main(["--ideas", IDEAS, "--out", str(out)])) == 2


def test_an_empty_image_tag_or_model_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("EVAL_IMAGE_TAG", raising=False)
    monkeypatch.setenv("EVAL_SCORER_MODEL", "m")
    assert asyncio.run(baseline.main(["--ideas", IDEAS, "--out", str(tmp_path / "b.json")])) == 2
