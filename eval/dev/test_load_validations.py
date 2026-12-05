import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import load_validations as lv


def refusal(status: int = 429, **error: object) -> httpx.Response:
    body = {
        "error": {"code": "RATE_LIMITED", "message": "The service is busy. Try again.", **error}
    }
    return httpx.Response(status, json=body, headers={"Retry-After": "30"})


def test_a_plain_busy_answer_is_busy_and_anything_else_is_silent() -> None:
    assert lv.classify_refusal(refusal(details={"busy": True}), 0.1)[0] == "busy"
    assert lv.classify_refusal(refusal(details={}), 0.1)[0] == "silent"  # a plain rate limit
    assert lv.classify_refusal(httpx.Response(500, text="boom"), 0.1)[0] == "silent"


def test_runs_end_completed_failed_or_silent() -> None:
    done = {"state": "succeeded", "result": {"verdict": "GO"}}
    assert lv.classify_run(done)[0] == "completed"
    assert lv.classify_run({"state": "failed", "error": "the run failed"})[0] == "failed"
    degraded = {"state": "succeeded", "result": {"verdict": "X", "degraded": True, "notes": ["n"]}}
    assert lv.classify_run(degraded)[0] == "failed"
    assert lv.classify_run({"state": "failed"})[0] == "silent"
    assert lv.classify_run({"state": "succeeded", "result": {"degraded": True}})[0] == "silent"
