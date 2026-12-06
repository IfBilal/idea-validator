"""scripts/evidence_check.py passes on the repository and fails on an altered figure (#373)."""

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "evidence_check", ROOT / "scripts" / "evidence_check.py"
)
assert spec and spec.loader
ec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ec)

FILES = [
    "docs/report/REPORT.md",
    "docs/report/MARKS_TABLE.md",
    "docs/report/evidence/final/outputs/search-latency-1b1f69f.json",
]
DIRS = [ec.RUN74, ec.REPEAT, "eval/results/run74-localfirst-2026-12-06"]


def copy_repo(dst: Path) -> None:
    for f in FILES:
        (dst / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, dst / f)
    for d in DIRS:
        shutil.copytree(ROOT / d, dst / d)


def test_the_repository_passes() -> None:
    assert ec.check() == []


def test_an_altered_figure_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_repo(tmp_path)
    report = tmp_path / "docs/report/REPORT.md"
    report.write_text(
        report.read_text().replace("25 of 74 = 33.8 percent", "30 of 74 = 40.5 percent")
    )
    monkeypatch.setattr(ec, "ROOT", tmp_path)
    problems = ec.check()
    assert any("agreement" in p for p in problems)


def test_a_missing_source_file_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_repo(tmp_path)
    shutil.rmtree(tmp_path / ec.REPEAT)
    monkeypatch.setattr(ec, "ROOT", tmp_path)
    assert any("source unreadable" in p for p in ec.check())
