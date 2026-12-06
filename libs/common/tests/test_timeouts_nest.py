"""The scoring layers must give up from the inside out, never all at the same instant.

Seen live on 2026-12-06: M10 fell back to the hosted model 0.2 s after M9 had already given up, so the answer
was thrown away, and equal timeouts upstream repeated the wait three times (12 minutes).
"""

import importlib.util
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]


def _gen_k8s() -> Any:
    spec = importlib.util.spec_from_file_location(
        "gen_k8s_for_test", ROOT / "scripts" / "gen_k8s.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_scorer_timeouts_nest_from_the_inside_out() -> None:
    services = _gen_k8s().SERVICES
    scorer_env = services["scorer"]["extra_env"]
    local_s = float(
        scorer_env["LOCAL_TIMEOUT_S"]
    )  # git default: local-first is off, but a switch must stay safe
    hosted_chain_s = 150.0  # M5 CHAIN_BUDGET_S (services/tools/.../llm.py)
    validators_s = float(services["validators"]["extra_env"]["SCORER_TIMEOUT_S"])
    orchestrator_s = float(
        yaml.safe_load((ROOT / "config" / "budgets.yaml").read_text())["defaults"]["timeouts_s"][
            "scorer"
        ]
    )
    assert local_s + hosted_chain_s < validators_s < orchestrator_s
