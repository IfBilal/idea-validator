"""Choose the repos whose bug and feature-request issues are read (#268, plan v3 Phase 3).

Rule, fixed before any issue was read: repo cards of snapshot cards-20261201 (each has at least
50 stars, the scout's own floor) whose niche tags fall in the most of six student and developer
tool categories (notes, study, planning, money, documents, developer tools), then the most tags;
the first 40, less repos that are not tools. Not chosen from the development ideas.
Run: python select_issue_repos.py
"""

import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CATEGORIES = {
    "notes": {
        "notes",
        "note",
        "markdown",
        "notetaking",
        "note-taking",
        "obsidian",
        "zettelkasten",
        "wiki",
    },
    "study": {
        "education",
        "edtech",
        "learning",
        "flashcards",
        "anki",
        "study",
        "spaced-repetition",
        "school",
        "students",
        "course",
    },
    "planning": {
        "productivity",
        "todo",
        "task",
        "tasks",
        "planner",
        "calendar",
        "kanban",
        "habit",
        "habits",
        "pomodoro",
        "time-tracking",
        "timetracker",
    },
    "money": {
        "expense",
        "expenses",
        "budget",
        "finance",
        "invoice",
        "invoicing",
        "accounting",
        "money",
    },
    "documents": {"pdf", "ocr", "resume", "cv", "documents"},
    "developer": {
        "cli",
        "developer-tools",
        "devtools",
        "linter",
        "debugging",
        "api",
        "testing",
        "documentation",
    },
}
NOT_TOOLS = {
    "DigitalPlatDev/FreeDomain"
}  # a free-domain giveaway, not a tool people file feature requests for
LIMIT = 40


def main() -> None:
    path = ROOT / "data" / "snapshots" / "cards-20261201.jsonl.gz"
    with gzip.open(path, "rt") as handle:
        rows = [json.loads(line) for line in handle]
    every = {t for tags in CATEGORIES.values() for t in tags}
    scored = []
    for row in rows:
        if row["source"] != "github" or row["kind"] != "repo" or row["name"] in NOT_TOOLS:
            continue
        tags = set(row["niche_tags"])
        hit = sum(1 for tags_of in CATEGORIES.values() if tags & tags_of)
        if tags & every:
            scored.append((-hit, -len(tags & every), row["name"]))
    chosen = [name for _, _, name in sorted(scored)[:LIMIT]]
    print(json.dumps(chosen))


if __name__ == "__main__":
    main()
