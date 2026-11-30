"""Draw docs/report/architecture.svg from the call table that generates the NetworkPolicies (scripts/gen_k8s.py).

usage: python scripts/gen_architecture_diagram.py [--out docs/report/architecture.svg]

Every arrow is one allowed call (CALLS in scripts/gen_k8s.py), so the picture cannot drift from the deployed policy.
Only M5 (`tools`) has an arrow to the internet. Every service also posts trace records to M13 (agentops): drawn as
a note, not as 14 more arrows.
"""

from __future__ import annotations

import argparse
import importlib.util
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# column, row for each node (kept by hand so the picture reads left to right: user to datastores)
POS: dict[str, tuple[int, float]] = {
    "browser": (0, 2.0),
    "ui": (0, 3.2),
    "gateway": (1, 2.0),
    "orchestrator": (2, 2.2),
    "profile": (2, 0.4),
    "ideation": (3, 0.0),
    "analyst": (3, 1.0),
    "validators": (3, 2.0),
    "critic": (3, 3.0),
    "verdict": (3, 4.0),
    "scouts": (3, 5.0),
    "scorer": (4, 1.2),
    "kb": (4, 2.6),
    "tools": (4, 4.4),
    "agentops": (2, 4.6),
    "postgres": (5, 0.2),
    "redis": (5, 1.2),
    "qdrant": (5, 2.2),
    "llm-local": (5, 3.2),
    "redis-tools": (5, 4.2),
    "internet": (5, 5.2),
}
LABEL = {
    "browser": "Browser",
    "ui": "M1 UI (nginx)",
    "gateway": "M1 Gateway",
    "orchestrator": "M3 Orchestrator",
    "profile": "M2 Profile/Cache",
    "ideation": "M8 Ideation",
    "analyst": "M7 Analyst",
    "validators": "M9 Validators",
    "critic": "M12 Critic",
    "verdict": "M11 Verdict (no LLM)",
    "scouts": "M4 Scouts",
    "scorer": "M10 Scorer",
    "kb": "M6 Knowledge Base",
    "tools": "M5 Tool Layer",
    "agentops": "M13 AgenticOps",
    "postgres": "Postgres",
    "redis": "Redis",
    "qdrant": "Qdrant",
    "llm-local": "llama.cpp (local model)",
    "redis-tools": "Redis (M5 only)",
    "internet": "Internet (only via M5)",
}
DATASTORES = {"postgres", "redis", "qdrant", "llm-local", "redis-tools"}
W, H, BOX_W, BOX_H = 1180, 560, 150, 34
X0, DX, Y0, DY = 20, 195, 28, 82


def load_calls() -> dict[str, list[str]]:
    spec = importlib.util.spec_from_file_location("gen_k8s", ROOT / "scripts" / "gen_k8s.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(module.CALLS)


def centre(name: str) -> tuple[float, float]:
    col, row = POS[name]
    return X0 + col * DX + BOX_W / 2, Y0 + row * DY + BOX_H / 2


def edge(src: str, dst: str, colour: str) -> str:
    (x1, y1), (x2, y2) = centre(src), centre(dst)
    cols = POS[src][0], POS[dst][0]
    if cols[0] == cols[1]:  # same column: loop out to the side
        x1 += BOX_W / 2
        x2 += BOX_W / 2
        bend = 38
        d = f"M{x1:.0f},{y1:.0f} C{x1 + bend:.0f},{y1:.0f} {x2 + bend:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"
    elif cols[0] < cols[1]:
        x1 += BOX_W / 2
        x2 -= BOX_W / 2
        mid = (x1 + x2) / 2
        d = f"M{x1:.0f},{y1:.0f} C{mid:.0f},{y1:.0f} {mid:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"
    else:  # a call that goes back to an earlier column (rare)
        x1 -= BOX_W / 2
        x2 += BOX_W / 2
        mid = (x1 + x2) / 2
        d = f"M{x1:.0f},{y1:.0f} C{mid:.0f},{y1:.0f} {mid:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="1.1" marker-end="url(#a{colour[1:]})"/>'


def node(name: str) -> str:
    col, row = POS[name]
    x, y = X0 + col * DX, Y0 + row * DY
    fill = "#e8f0fe"
    if name in DATASTORES:
        fill = "#f3efe0"
    if name in ("internet", "browser"):
        fill = "#f6dede" if name == "internet" else "#e6f4e6"
    if name == "verdict":
        fill = "#d9efd9"
    if name == "tools":
        fill = "#fbe3cf"
    return (
        f'<rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="5" fill="{fill}" stroke="#555"/>'
        f'<text x="{x + BOX_W / 2}" y="{y + BOX_H / 2 + 4}" text-anchor="middle" font-size="11.5">'
        f"{escape(LABEL[name])}</text>"
    )


def build() -> str:
    calls = load_calls()
    unknown = {n for src, dsts in calls.items() for n in [src, *dsts]} - set(POS)
    if unknown:
        raise SystemExit(f"nodes in CALLS without a position: {sorted(unknown)}")
    edges = [edge("browser", "ui", "#2d7d2d"), edge("browser", "gateway", "#2d7d2d")]
    for src, dsts in calls.items():
        for dst in dsts:
            colour = "#9a4b00" if src == "tools" or dst == "internet" else "#44546a"
            edges.append(edge(src, dst, colour))
    edges.append(edge("tools", "internet", "#b00020"))
    markers = "".join(
        f'<marker id="a{c}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">'
        f'<path d="M0,0 L8,4 L0,8 z" fill="#{c}"/></marker>'
        for c in ("2d7d2d", "9a4b00", "44546a", "b00020")
    )
    note = (
        f'<text font-size="11" fill="#333"><tspan x="{X0}" y="{H - 34}">Every service also posts trace records to '
        "M13 (AgenticOps). Only M5 reaches the internet (NetworkPolicy, red arrow).</tspan>"
        f'<tspan x="{X0}" y="{H - 18}">Every arrow is one allowed call from scripts/gen_k8s.py. '
        "M11 is plain code: it alone decides the verdict.</tspan></text>"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'font-family="DejaVu Sans, Arial, sans-serif"><defs>{markers}</defs>'
        f'<rect width="{W}" height="{H}" fill="white"/>'
        + "".join(edges)
        + "".join(node(n) for n in POS)
        + note
        + "</svg>"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "docs/report/architecture.svg")
    args = parser.parse_args()
    args.out.write_text(build(), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
