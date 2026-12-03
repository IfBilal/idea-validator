"""False-positive check for the letter-by-letter injection join (issue #278).

Scans the text fields of the committed snapshot with the injection check of `origin/main` (before)
and of this checkout (after). Usage: uv run python docs/report/evidence/spaced_injection_fp.py
"""

import gzip
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "libs/common/src")
from common import injection as new

source = subprocess.run(  # noqa: S603
    ["git", "show", "origin/main:libs/common/src/common/injection.py"],  # noqa: S607
    capture_output=True,
    text=True,
    check=True,
).stdout
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "injection_old.py"
    path.write_text(source)
    spec = importlib.util.spec_from_file_location("injection_old", path)
    assert spec is not None and spec.loader is not None
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)

fields = before = after = 0
extra: list[tuple[str, str, str]] = []
with gzip.open("data/snapshots/cards-20261201.jsonl.gz", "rt") as handle:
    for line in handle:
        card = json.loads(line)
        for key in ("name", "summary", "text", "problem"):
            value = card.get(key)
            if not isinstance(value, str):
                continue
            fields += 1
            was, now = old.contains_injection(value), new.contains_injection(value)
            before += was
            after += now
            if now and not was:
                extra.append((card["id"], key, value[:100]))
print("fields scanned", fields, "hits before", before, "after", after, "new hits", len(extra))
print(extra[:5])
