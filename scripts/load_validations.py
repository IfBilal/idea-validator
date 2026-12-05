#!/usr/bin/env python3
"""Load test for admission (issue #275): N simultaneous validations through the gateway.

    GATEWAY_URL=http://127.0.0.1/api uv run python scripts/load_validations.py --count 5

It checks STATUS and MESSAGE shape only, never a verdict, and never decides whether a model was
right. Every submission must end as one of:
  completed  the run finished with a card
  failed     the run ended as failed / budget_stopped / degraded WITH a plain message
  waiting    the run asks the person something (a question or an approval): not stuck, not silent
  busy       refused at admission: HTTP 429 + a plain sentence + busy/quota flag + Retry-After
Anything else (a 2xx with no run id, a failed run with no message, a refusal with no sentence, a
run still going after --timeout) is "silent" and makes the exit code 1. With --expect-busy N the
number of busy answers must also be exactly N, and each must arrive within --busy-within seconds.

Each submission uses its own throwaway account (registered on first use), so the per-user limit
does not hide the global one. Use --one-user to test the per-user limit instead.
Model quota is spent only by the runs that are admitted: with --count 5 and a cap of 2, three
are refused without a model call.
"""

import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from typing import Any

import httpx

TERMINAL = {"succeeded", "failed", "budget_stopped", "cancelled"}
WAITING = {"awaiting_input", "awaiting_approval"}
PROFILE = {
    "skills": ["python", "react", "sql"],
    "hours_per_week": 10,
    "weeks_available": 12,
    "team_size": 2,
    "compute": "laptop",
    "goal": "portfolio",
    "interests": ["devtools"],
}
IDEA = "A browser extension that shows the real price history of a product on online shops."


def sentence(text: Any) -> bool:
    return isinstance(text, str) and len(text.split()) >= 4 and text.rstrip().endswith((".", "?"))


async def sign_in(client: httpx.AsyncClient, email: str, password: str) -> str:
    creds = {"email": email, "password": password}
    login = await client.post("/auth/login", json=creds)
    if login.status_code == 401:
        reg = await client.post("/auth/register", json=creds)
        if reg.status_code not in (200, 201, 409):
            raise RuntimeError(f"register failed: HTTP {reg.status_code}")
        login = await client.post("/auth/login", json=creds)
    login.raise_for_status()
    return str(login.json()["access_token"])


def failure_message(view: dict[str, Any]) -> str | None:
    """The plain message a failed or degraded run shows, or None when there is none."""
    if isinstance(view.get("error"), str) and view["error"].strip():
        return str(view["error"])
    card = view.get("result")
    if isinstance(card, dict) and card.get("degraded"):
        notes = [n for n in card.get("notes") or [] if isinstance(n, str) and n.strip()]
        return notes[0] if notes else None
    return None


def classify_run(view: dict[str, Any]) -> tuple[str, str]:
    state = view.get("state")
    card = view.get("result")
    if state in WAITING:
        return "waiting", str(state)
    if (
        state == "succeeded"
        and isinstance(card, dict)
        and card.get("verdict") is not None
        and not card.get("degraded")
    ):
        return "completed", str(card["verdict"])
    message = failure_message(view)
    if state in TERMINAL and message:
        return "failed", message
    return "silent", f"state={state!r} with no message"


def classify_refusal(response: httpx.Response, seconds: float) -> tuple[str, str]:
    try:
        error = response.json()["error"]
    except (ValueError, KeyError, TypeError):
        return "silent", f"HTTP {response.status_code} without an error envelope"
    details = error.get("details") or {}
    ok = (
        response.status_code == 429
        and error.get("code") == "RATE_LIMITED"
        and sentence(error.get("message"))
        and (details.get("busy") is True or details.get("quota") is True)
        and "Retry-After" in response.headers
    )
    return ("busy", error["message"]) if ok else ("silent", f"HTTP {response.status_code} {error}")


async def submit(base: str, token: str, i: int, limit_s: float, poll_s: float) -> dict[str, Any]:
    async with httpx.AsyncClient(base_url=base, timeout=httpx.Timeout(30.0)) as client:
        headers = {"Authorization": f"Bearer {token}"}
        await client.put("/profile", json=PROFILE, headers=headers)
        started = time.monotonic()
        body = {"idea_text": f"{IDEA} (load test {i})", "title": f"load {i}"}
        response = await client.post("/validate", json=body, headers=headers)
        answered = time.monotonic() - started
        row: dict[str, Any] = {
            "n": i,
            "http": response.status_code,
            "answered_s": round(answered, 2),
        }
        if response.status_code != 202:
            row["outcome"], row["message"] = classify_refusal(response, answered)
            return row
        run_id = response.json().get("run_id")
        if not isinstance(run_id, str):
            row["outcome"], row["message"] = "silent", "202 without a run id"
            return row
        row["run_id"] = run_id
        while True:
            view = (await client.get(f"/runs/{run_id}", headers=headers)).json()
            if view.get("state") in TERMINAL | WAITING:
                row["outcome"], row["message"] = classify_run(view)
                break
            if time.monotonic() - started > limit_s:
                row["outcome"], row["message"] = (
                    "silent",
                    f"still {view.get('state')} after {limit_s}s",
                )
                break
            await asyncio.sleep(poll_s)
        row["finished_s"] = round(time.monotonic() - started, 1)
        return row


async def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--base-url", default=os.environ.get("GATEWAY_URL", "http://127.0.0.1/api"))
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument(
        "--timeout", type=float, default=600, help="seconds to wait for an admitted run"
    )
    ap.add_argument("--poll", type=float, default=2.0)
    ap.add_argument("--expect-busy", type=int, default=None, help="exact number of busy answers")
    ap.add_argument(
        "--busy-within", type=float, default=1.0, help="a busy answer must be this fast"
    )
    ap.add_argument("--one-user", action="store_true", help="all submissions from one account")
    ap.add_argument("--password", default=os.environ.get("LOAD_PASSWORD", "load-test-" + "x" * 12))
    args = ap.parse_args(argv)
    tag = uuid.uuid4().hex[:8]
    async with httpx.AsyncClient(base_url=args.base_url, timeout=httpx.Timeout(30.0)) as client:
        emails = [f"load-{tag}{'' if args.one_user else i}@example.com" for i in range(args.count)]
        tokens = {}
        for email in dict.fromkeys(emails):
            tokens[email] = await sign_in(client, email, args.password)
    rows = await asyncio.gather(
        *(
            submit(args.base_url, tokens[emails[i]], i, args.timeout, args.poll)
            for i in range(args.count)
        )
    )
    for row in sorted(rows, key=lambda r: r["n"]):
        print(json.dumps(row))
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
    print("summary:", json.dumps(counts))
    problems = []
    if counts.get("silent"):
        problems.append(f"{counts['silent']} silent result(s)")
    slow = [r for r in rows if r["outcome"] == "busy" and r["answered_s"] > args.busy_within]
    if slow:
        problems.append(f"{len(slow)} busy answer(s) slower than {args.busy_within}s")
    if args.expect_busy is not None and counts.get("busy", 0) != args.expect_busy:
        problems.append(f"expected {args.expect_busy} busy, got {counts.get('busy', 0)}")
    print("RESULT:", "FAIL: " + "; ".join(problems) if problems else "PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
