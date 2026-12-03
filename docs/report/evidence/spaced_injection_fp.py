import gzip
import importlib.util
import json
import sys

sys.path.insert(0, "libs/common/src")
spec = importlib.util.spec_from_file_location("inj_old", "/tmp/jd/injection_old.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
from common import injection as new

n = a = b = 0
extra = []
for l in gzip.open("data/snapshots/cards-20261201.jsonl.gz", "rt"):
    c = json.loads(l)
    for k in ("name", "summary", "text", "problem"):
        v = c.get(k)
        if not isinstance(v, str):
            continue
        n += 1
        o = old.contains_injection(v)
        w = new.contains_injection(v)
        a += o
        b += w
        if w and not o:
            extra.append((c["id"], k, v[:100]))
print("fields scanned", n, "hits before", a, "after", b, "new hits", len(extra))
print(extra[:5])
