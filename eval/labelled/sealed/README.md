# Sealed independent labels (so the two human labels stay independent)

Bilal finished his column on 2026-11-28 (74 rows, GO 10, PIVOT 16, NO-GO 36, INSUFFICIENT_EVIDENCE 12).
His file is **not** in the repository yet; only its fingerprint is, so nobody can say it changed after Taimoor started:

```
sha256  d3451ae262fdb453d3b2a79dc67799be9ddc2360e25ca98c8ccc08013fca0f4c  bilal_labels.csv
```

Taimoor: fill the last column of `taimoor_labels_blank.csv` (one of GO, PIVOT, NO-GO, INSUFFICIENT_EVIDENCE per row)
using only the idea and the profile. Do not open the `ai_*` columns of REVIEW_WORKSHEET.md and do not ask Bilal.
Rules and the convention to settle first: eval/labelled/REVIEW_WORKSHEET.md.

When Taimoor is done, Bilal reveals his file (`sha256sum bilal_labels.csv` must equal the line above), both columns are merged
into REVIEW_WORKSHEET.md, differences are resolved by discussion, and `make_labelled_set.py` builds labelled_set.jsonl.
