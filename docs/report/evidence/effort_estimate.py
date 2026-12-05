# ruff: noqa: E501, SIM115
"""Effort estimate: expected size vs the current M7 estimate (issue #272). Read-only, no model.

Usage: uv run python docs/report/evidence/effort_estimate.py
"""

import json

from svc_analyst.services import features as f

# (idea, rough hours a student team needs, one-line reason)
TABLE = [
    ("A script that renames files in a folder by date.", 8, "one file, no UI"),
    ("A command-line tool that converts CSV files to JSON.", 12, "one parser, one flag set"),
    ("A to-do list app with reminders and tags.", 40, "CRUD, one screen, local storage"),
    ("A personal portfolio website with a contact form.", 30, "static pages plus one form"),
    ("A calculator app that converts between currencies using a public API.", 25, "one API call"),
    ("A Telegram bot that answers questions from a fixed FAQ.", 30, "bot framework, a lookup"),
    ("A habit tracker with streaks and daily notifications.", 80, "accounts, scheduler, push"),
    ("A shared grocery list for flatmates that splits the bill.", 100, "multi-user, sync, maths"),
    ("A chat app with rooms and message history.", 120, "websockets, auth, storage"),
    ("A mobile app that scans receipts and tracks monthly spending.", 160, "OCR, mobile, storage"),
    (
        "An online quiz platform for schools with teacher and student accounts.",
        200,
        "roles, content",
    ),
    ("A browser extension that blocks distracting sites on a schedule.", 40, "one extension"),
    ("A recommendation engine for movies using a public ratings dataset.", 120, "model plus UI"),
    (
        "Fine-tune a small language model to answer questions about our university rules.",
        160,
        "data prep, one GPU run",
    ),
    (
        "Train a neural network to classify plant diseases from leaf photos.",
        140,
        "dataset, training",
    ),
    (
        "A marketplace where students sell used textbooks, with payments.",
        300,
        "two sides, payments",
    ),
    ("A hospital appointment booking system for one clinic.", 250, "scheduling, roles, privacy"),
    ("A web browser with its own rendering engine.", 20000, "decades of work for teams"),
    ("Train a large language model from scratch.", 50000, "months of GPU cluster time"),
    ("A global ride sharing platform in 50 countries.", 30000, "multi-sided, payments, law"),
    ("Build a new operating system with its own kernel.", 20000, "drivers, file system, apps"),
    ("A full electronic health record system for hospitals.", 20000, "regulated, huge domain"),
    (
        "A self-driving car software stack that works on every road in the world.",
        50000,
        "safety-critical autonomy",
    ),
    ("A search engine that indexes the whole web.", 30000, "crawler, index, ranking"),
    ("A new programming language with a compiler and standard library.", 8000, "compiler, tools"),
]
PROFILE = {"skills": ["python", "react", "sql"], "compute": "laptop", "team": 2, "h": 10, "w": 12}


def estimate(text: str, skills: list[str], compute: str, floor: bool) -> tuple[float, bool]:
    req = f.extract_required_skills(text, skills)
    base = f.estimated_effort_hours(
        f.infer_scope(text), f.skill_overlap(skills, req), f.needs_gpu(text), compute
    )
    return (max(base, f.HUGE_EFFORT_HOURS) if floor and f.is_huge(text) else base), f.needs_gpu(
        text
    )


def main() -> None:
    print("| idea | expected h | before #295 | now | gpu |")
    for text, exp, _ in TABLE:
        old, gpu = estimate(text, PROFILE["skills"], "laptop", False)
        new, _ = estimate(text, PROFILE["skills"], "laptop", True)
        print(f"| {text[:60]} | {exp} | {old:g} | {new:g} | {gpu} |")
    print("\n| dev | author h | available | before | now | flips |")
    for line in open("eval/dev/ideas.jsonl"):
        d = json.loads(line)
        p = d["profile"]
        avail = p["hours_per_week"] * p["weeks_available"] * p["team_size"]
        old, _ = estimate(d["idea_text"], p["skills"], p["compute"], False)
        new, _ = estimate(d["idea_text"], p["skills"], p["compute"], True)
        flip = (new > avail) != (old > avail)
        print(
            f"| {d['id']} | {d['estimated_effort_hours']} | {avail} | {old:g} | {new:g} | "
            f"{'GATE FLIPS' if flip else ('gate fires' if new > avail else '')} |"
        )


main()
