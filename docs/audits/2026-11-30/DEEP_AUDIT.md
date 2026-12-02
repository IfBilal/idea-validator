# Deep audit of `main` against the instructor's two PDFs (2026-11-30)

Audited tree: `main` at `9ddcabd` (PR #228 merged, no open PRs). Sources: `docs/source/Project.pdf` (what to build) and
`docs/source/Project_Guide.pdf` (how). This is the second full audit of the day; the first ran on `d387198` and its findings
are folded in here. Earlier audits are in `docs/audits/2026-11-29/`.

## 0. Handover: what is left, in order, and when the project is done

All the remaining work is Taimoor's (T1 to T11 below). Bilal's part is three things that cannot be handed over: reviewing
Taimoor's pull requests (the branch rule needs the other member), the oral, and the GCR submission. Do the steps in order; each
says what to run, what proves it is done, and which files to update. When every box in "Definition of done" at the end of this section is ticked, nothing in this audit is open and the project is
complete. Everything else in this file is the evidence behind these steps.

### Step 0. Merge the two pull requests (Taimoor reviews, Bilal merges)

1. Merge PR #229 first (this audit, keyboard tests, report fixes, screenshots, branch-protection script).
2. Then PR #230 (Bilal's review records). Both rebuild `docs/report/REPORT.pdf`, so the second one will conflict on that file:
   take either side of the PDF, then run `python3 scripts/build_report_pdf.py` (needs Chrome) and commit the rebuilt PDF.
3. `main` now requires 24 status checks and 1 approving review from the other member, so every pull request needs the other
   member's review.

### Taimoor's steps

| # | Do | Closes | Run | Done when | Update afterwards |
|---|---|---|---|---|---|
| T1 (done 2026-12-02) | Revisit your 24 review records. Bilal's verdicts differ from your accepts on these 24 examples (table in section 8). Decide each one yourself; if you agree with Bilal, enter his value. | G14, matrix M10-03 | build a drafts file with just those 24 rows, then `uv run python -m finetune.review --reviewer taimoor --drafts <that file> --reviews-dir <scratch dir>`, and replace those 24 lines in `jobs/finetune/data/reviews/taimoor.jsonl` with the new records | the merge check in section 9 prints **0 conflicts and 60 hand-checked** | matrix M10-03, the report's review-records paragraphs (section 5), `PROGRESS.md`, G14 |
| T2 | Export a fresh card snapshot from the live KB. | G3 | `uv run --package idea-validator-ingestion python -m ingestion snapshot` against the cluster database | the manifest in `data/snapshots/` says **total >= 1,500** from **3 sources**; the old snapshot is kept | **DONE (2026-12-01)**: `cards-20261201` exported from the live KB: 2,836 cards, 3 sources; retrieval evaluation stays pinned to `cards-20261127` (labels were pooled on it). |
| T3 | Measure requests and limits for every workload. | G6, matrix M10-13 | `scripts/measure_resources.sh 90 > eval/results/resources-<date>.json` with the stack deployed and metrics-server running | the file covers all 14 services, `scripts/gen_k8s.py` carries the measured values, and `python scripts/gen_k8s.py --check` passes | **DONE (2026-12-01)**: PR #239, `eval/results/resources-2026-12-01.json` (19 workloads, measured limits stated); kb CPU request raised to 1 core. |
| T4 | Show 2 replicas for gateway and verdict on the deployed cluster (the dev overlay forces 1 for memory). | G8, matrix NFR-04 | remove the `replicas: 1` entries for gateway and verdict in `k8s/overlays/dev/kustomization.yaml` (or document a bigger machine), `make deploy`, then `kubectl -n idea-validator get deploy` | both deployments show 2/2 ready; screenshot saved in `docs/screenshots/` | **DONE (2026-12-01)**: PR #240, `docs/report/evidence/replicas-2026-12-01.txt` (gateway and verdict 2/2, 60 of 60 requests answered with one pod deleted). |
| T5 | Run replay on a real stored run. | G7, matrix M13-02 | do one real Validate in the UI, note its run id, then `make replay RUN=<run_id>` | the replay output matches the stored verdict; the output is saved in `docs/report/evidence/` | **DONE (2026-12-01)**: PR #232, `docs/report/evidence/replay-2026-12-01.txt`. |
| T6 | Bring reranked search under 500 ms p95, or state plainly why it cannot be. | G9, matrix NFR-05 | measure with `scripts/measure_search_latency.py` exactly as its header says, before and after the change | p95 for hybrid+rerank is under 500 ms in a new `eval/results/search-latency-<date>.json` and `make test-retrieval` still passes; or the report says the target is missed and by how much | **PARTLY DONE (2026-12-02)**: PR #238 cut hybrid+rerank p95 from 2.7 s to about 0.66 s (`eval/results/search-latency-2026-12-01.json`); the 0.5 s target is still missed. Left: fewer rerank candidates (needs a retrieval re-baseline) or a smaller reranker, or state the shortfall as final in the report. |
| T7 | Run the full verdict tuning. | G13, matrix M14-06 | follow `docs/TUNING_RUNBOOK.md` (choose a paid key, at most about $3.70 by the per-run cap in `config/budgets.yaml`, and tell Bilal before spending; or the free tier over about 6 days, Option B), then `make tune` | `eval/results/<ts>.json` and `<ts>.cases.jsonl` exist for all 74 labelled ideas, and the before matrix is in report section 3 | thresholds stay T_go 70 / T_no 50 unless the run recommends a change; if it does, follow ADR-013 (bump versions, ADR, `verdict-guardian`, regenerate golden vectors and UI fixtures, rerun for the "after" matrix) |
| T8 | Publish the fine-tune training data. | G2 | download the Kaggle dataset `timi0x/idea-validator-ft-bundle` and the kernel output; commit the train and held-out files if small, otherwise attach them as a GitHub release asset | the files (946 train rows, 177 held-out rows) can be opened from the repository or a linked release | **DONE (2026-12-01)**: the teacher rows (946 train, 177 held-out, 430 on the labelled ideas, plus unparsed ones) are in `jobs/finetune/data/teacher_labels.jsonl.gz`. |
| T9 | Export the real fine-tuned model and serve it locally. | G11, G15, matrix M10-07, M10-08, M10-01 | `python -m finetune.export --run scorer-lora-v1 --llama-src ... --quantize-bin ...`, then `python -m finetune.bench --gguf ... --server llama-server --prompts data/val.jsonl`, then serve it behind `POST /score` | a Q4_K_M GGUF of the Kaggle-trained adapter exists (not committed: release asset or registry), the benchmark JSON is in `jobs/finetune/runs/`, and `/score` answers from it | **DONE (2026-12-02)**: PR #243 (export, release `scorer-lora-v1-provisional`, `jobs/finetune/runs/real_serving.json`) and PR #244 (3 s connect timeout so the hosted fallback is quick when the local server is down). |
| T10 | Compare base, fine-tuned and hosted models against the hand-checked set. | G12, matrix M10-11 | `finetune.compare.compare_models` on the hand-checked test rows (needs T1 and T9) | one table with MAE, share within 1 point, valid-JSON rate, share of real evidence ids, latency and cost per score for all three models, plus the existing "did not help" case | report section 5, matrix M10-11 |
| T11 | One full clean-clone run on your laptop. | G10, matrix NFR-10 | `git clone https://github.com/IfBilal/idea-validator.git fresh`, then `scripts/fresh_clone_check.sh https://github.com/IfBilal/idea-validator.git main`, then in the clone `cp .env.example .env && make k8s-up && make images TAG=dev && make deploy TAG=dev && make smoke && make netpol-test` | every command passes, and a row is added to `docs/FRESH_CLONE_TEST.md` with the date, the machine and the result (say it is the author's second machine) | matrix NFR-10 |

### Bilal's steps (the only ones that are not Taimoor's)

| # | Do | Closes |
|---|---|---|
| B1 | Review Taimoor's pull requests for T1 to T11 (the branch rule needs a review from the other member), and merge #229 then #230 in Step 0. | |
| B2 | Both members can explain the whole system in the oral. | matrix R-03 |
| B3 | Submit through GCR, last: repository link, `docs/report/REPORT.pdf`, the screenshots, the AI-usage log and ADRs, the contribution table. | G18 |

Taimoor updates the matrix, the report, `PROGRESS.md` and the finding status himself as he finishes each step (the "Update
afterwards" column), so no separate documentation step is left for Bilal.

### Definition of done

Tick each when it is true on `main`. The project is complete when all are ticked.

- [x] PR #229 and PR #230 are merged (Step 0).
- [x] T1: the merge check shows 0 conflicts and 60 hand-checked (2026-12-02: Taimoor accepted Bilal's 24 verdicts; the records carry `applied_by`); M10-03 stays partial because the checks are attestations (G14).
- [x] T2: the snapshot has at least 1,500 cards from 3 sources (G3).
- [x] T3, T4: requests and limits measured for every workload, 2 replicas shown (G6, G8).
- [x] T5: replay run on a real stored run (G7).
- [ ] T6: reranked search under 500 ms p95, or the shortfall stated in the report (G9).
- [ ] T7: full tuning run done on all 74 items, before matrix in the report, thresholds changed only if it recommends it (G13).
- [ ] T8 (done), T9 (done), T10: the comparison ran but on training rows (G12 partly done): needs a hand-checked set outside the training data.
- [ ] T11: clean-clone run logged (G10).
- [ ] Matrix: every row the tasks above name is moved to done; the only row allowed to stay partial is R-03, which is the oral.
- [ ] `DEEP_AUDIT.md` section 3 and `PROGRESS.md` show no open finding.
- [ ] B1 to B3: Taimoor's pull requests reviewed, the oral prepared, the GCR submission made.

## 1. How it was done, and what it could not check

| Done | How |
|---|---|
| Verdict engine against the PDF | `pytest services/verdict`: all pass, including the PDF worked example (70.5 GO BORDERLINE, competition 3.0 gives 73.5 stable GO) in unit, component and golden-vector tests |
| Whole non-integration suite | `pytest -m "not integration and not retrieval"` on a clean checkout: 5,761 passed, 4 skipped, 0 failed, 0 errors (warnings only, Pydantic serialiser) |
| Config against the PDF tables | `config/verdict.yaml`: weights, T_go 70, T_no 50, floor 1.5, confidence 0.7/0.3, 3 sources on 2 platforms, duplicate override at 3 |
| Prompts | no prompt asks for or returns a verdict; the critic prompts say they never change scores or verdicts |
| Containers and cluster files | 16 Dockerfiles (multi-stage, non-root, pinned, no `latest`); 14 deployments with probes, requests, limits, `runAsNonRoot`; default-deny plus a single egress policy for the tool layer (443, private ranges excluded) |
| Endpoints | every public endpoint of Guide section 3 and every internal one; all 14 services expose `/health`, `/ready`, `/metrics` |
| UI | code for sign-up, profile, Discover, live events, approval, Validate, verdict card, what-if, challenge, compare, history, INSUFFICIENT EVIDENCE |
| M5 | allow-list, SSRF guard, cache, run budget, robots.txt, per-domain rate limit, sanitiser; no other service makes outbound HTTP calls |
| Data and docs | 27 retrieval queries, 74 labelled verdicts, 6 rubrics x 6 anchors x 6 examples, 15 ADRs, 22 numbered screenshots, 7-page report with all 8 required sections, AI-usage log, contribution table |
| Report numbers against result files | retrieval 0.606 / 0.837, fine-tune 946 train and 177 held-out rows, MAE 1.608 to 0.455, valid output 57.6 to 100 percent: all match `eval/results/` and `jobs/finetune/runs/` |
| GitHub settings | read through the API |

**Not checked (no tool on the audit laptop):** anything on the live cluster (`kubectl`, `kind` and Docker are not installed), the
integration tests (testcontainers), the retrieval gate, ruff and mypy, the UI test suite. Statements about pods, live card counts and
Jenkins runs come from committed evidence files, not from a run during this audit.

## 2. Verdict

The code and the platform match both PDFs. What is missing is evidence, measurements and two settings. 161 of 167 matrix rows are
done and 6 are partial; none is open (NFR-15 moved to done with G16, M13-02 with G7).

## 3. Findings, with status

Status values: **DONE** fixed in the PR that adds this file; **PARTLY DONE** what could be done from the audit laptop is done and the rest is
named; **OPEN** needs something the audit laptop does not have (who is named); **DECISION** needs the members to choose;
**DOCUMENTED** a limit that is now stated plainly and is not a defect.

| # | Finding | PDF reference | Status |
|---|---|---|---|
| G1 | `main` had no required status checks (API: `required_status_checks` was null); only 1 approving review and conversation resolution were set. | Project 4 (M14), Guide 4.2 and 8.1: required checks on `main` | **DONE**: `scripts/set_branch_protection.sh` was run on 2026-11-30 and the rule was read back from the API: 24 required checks (the list in section 5), strict off, 1 approving review, stale reviews dismissed, conversation resolution on, admins not enforced, no force pushes. Every pull request now needs all 24 checks green before it can merge. |
| G2 | The fine-tune training and held-out data (946 and 177 rows) are not in the repository. Only the 60 drafts and the review records are. The data sits in a private Kaggle dataset (`timi0x/idea-validator-ft-bundle`). | Project 6 item 1, Guide 6.1: fine-tuning data in the repository | **DONE (2026-12-01)**: the teacher rows are in `jobs/finetune/data/teacher_labels.jsonl.gz` (946 train, 177 held-out), described in `TEACHER_DATA.md` and linked from `jobs/finetune/README.md` (PR #233). |
| G3 | Committed card snapshot has 1,387 cards; the minimum is 1,500. The live KB reportedly has 2,836. | Project M6i: at least 1,500 cards from 3 sources | **DONE (2026-12-01)**: `data/snapshots/cards-20261201.jsonl.gz` holds 2,836 cards from 3 sources, user names in home paths masked (PR #236). Retrieval is still evaluated on `cards-20261127` because the new cards are not labelled; the report gives both sets of numbers. |
| G4 | The report said "cross-encoder rerank of top 50" and then, in the same paragraph, "reranks only 12 chunks". The code constant is 12 (`RERANK_CANDIDATES`), changed on 2026-11-28, and the baseline was re-baselined on 2026-11-29, so the numbers were measured with 12. | report accuracy | **DONE**: the opening phrase now says the top 12 fused chunks. |
| G5 | The report said Jenkins runs the evaluation nightly, but the `Eval` stage also needs `EVAL_NIGHTLY=true` on the job (about 15k tokens per labelled item), which is off. The PDF says the nightly full evaluation runs from Jenkins. | Guide 8.2 | **DONE (documented)**: the report now says the nightly evaluation is off by default and why. Turning it on is a **DECISION** (paid key or a smaller set). |
| G6 | Requests and limits were measured for gateway and profile only. | Guide 6.2, 9: requests and limits from measurements | **DONE (2026-12-01)**: all 19 workloads measured (`eval/results/resources-2026-12-01.json`); the kb CPU request is now 1 core; the others stay (use far below them). Limits of the run are in the file (Validate reached the scorer stage; Discover failed at the LLM provider). |
| G7 | The replay command has never been run on a real stored run. | Guide 7 tracing: replay | **DONE (2026-12-01)**: `make replay` on two real stored runs reproduced every recorded verdict step; evidence in `docs/report/evidence/replay-2026-12-01.txt`. |
| G8 | The dev overlay forced 1 replica for gateway and verdict (memory); the base runs 2. | Guide 9, matrix NFR-04 | **DONE (2026-12-02)**: the dev overlay now keeps both at 2 (generator, regenerated manifests, a test); shown 2/2 on the cluster and 60 of 60 requests answered while a gateway pod was deleted (`docs/report/evidence/replicas-2026-12-01.txt`). |
| G9 | Reranked search p95 was 2.7 s against a 500 ms target. | matrix NFR-05 | **PARTLY DONE (2026-12-01)**: p95 is now about 0.66 s (`eval/results/search-latency-2026-12-01.json`): the query embedders run on one thread so their thread pools do not spend the CPU quota. Still above 500 ms; a higher CPU limit did not help. Open: fewer rerank candidates (needs a retrieval re-baseline) or a smaller reranker. |
| G10 | The fresh-clone run existed only from Bilal's laptop (section A). Section B (Kubernetes from a clean machine) and a second person's machine were not done. | Project 1.3, Guide 4.3: README starts the system | **OPEN**: needs one full run (section A and section B) on a second person's machine; Taimoor's cluster laptop has the tools. Evidence so far, which does not close it: section A was run again from the GitHub URL on current `main` (`9ddcabd`): clone, sync, lint, mypy, unit tests, verdict tests, schema drift, generated manifests and the dev `.env` all pass (`scripts/fresh_clone_check.sh`, exit 0). Skipped by the script because the tools are missing on this laptop: compose config, kustomize, kubeconform, kube-linter. Not done and not doable by the audit: section B, and a run on a second person's machine (it is the same laptop as the earlier runs). Matrix NFR-10 stays partial until that run is logged in `docs/FRESH_CLONE_TEST.md`. |
| G11 | The merge, GGUF and Q4_K_M export ran on the smoke-trained model only, not on the Kaggle-trained adapter. | Guide 6.2 | **DONE (2026-12-02)**: the Kaggle adapter was merged on the CPU, quantised to Q4_K_M (935 MiB), sha256 b2ee8ee4..., attached to the release `scorer-lora-v1-provisional`; `jobs/finetune/runs/real_serving.json`. |
| G12 | The fine-tune comparison was against the AI teacher only. | Guide 6.3 | **PARTLY DONE (2026-12-02)**: base, fine-tuned and hosted were scored on the 60 hand-checked rows (`jobs/finetune/runs/comparison-2026-12-02.json`, screenshot 22b), but all 60 are training rows of the fine-tuned model (found by Bilal in the review of #248), so the fine-tuned column is not an evaluation. Open: a hand-checked set outside the training data (at least 60 held-out rows checked by a person, or a retrain without those 44 ideas). |
| G13 | Verdict tuning is a PROXY run (ADR-013): the six scores came from a 7B teacher on BM25 evidence, not from the real pipeline. The PDF asks to run the system on every labelled idea and show before and after confusion matrices. | Guide 10, Project 6 (report, verdict design) | **OPEN, decided**: the members decided (2026-11-30) not to apply the proxy values (T_go 80, T_no 55) and to do the full tuning run, because the PDF asks for it and the proxy scores are not the production scorer's. Live thresholds stay T_go 70, T_no 50 until that run recommends a change. Taimoor runs it on the cluster (`docs/TUNING_RUNBOOK.md`, step T7) with a paid LLM key or the free tier: 74 items at about 15k tokens is about 1.1M tokens, at most about $3.70 by the `$0.05` per-run cap in `config/budgets.yaml`; the free tier alone would take about 6 days. Afterwards follow the steps in ADR-013 (bump versions, regenerate golden vectors and UI fixtures, `verdict-guardian`, real before and after matrices in the report). |
| G14 | The 60 hand-checks were first all accepts from both members while the AI check disagreed on 39. Bilal then gave his verdict on all 60 (Qwen kept on 36, 24 changed, PR #230) and Taimoor accepted those 24 (PR #245). | Guide 6.1 item 2 | **DONE (2026-12-02)**: the repo's merge check shows 0 conflicts and 60 hand-checked. The 60 remain the members' own attestation, not independent verification, so matrix M10-03 stays partial; the 24 changed records on each side were written by Claude Code from the member's decision in chat and say so (`applied_by`). |
| G15 | Local llama.cpp serving of the real model was untested. | Guide 6.2 | **DONE (2026-12-02)**: served in the llm-local pod; `/score` answered from it (33 s) and from the hosted fallback with the pod stopped. On CPU a score takes 25.6 s p50 and 33.8 s p95 with real prompts, so it is not the Validate path. |
| G16 | Keyboard navigation of the UI was untested. | matrix NFR-15 | **DONE**: 23 keyboard tests (`services/ui/tests/keyboard.test.tsx`, `keyboard_screens.test.tsx`, `keyboard_pages.test.tsx`) cover the verdict card on four kinds of card and login, register, profile, validate, discover, compare, history, the actions under a verdict card and the trace page: every control has a name, no tabindex is positive, Tab reaches every control in order, Enter and Space start Challenge, Try this change and the single-line forms. A manual pass in real Chrome against the built UI (mock gateway, keyboard only) logged in with Tab, Enter and typing, filled and submitted Validate, reached the evidence link, the Quote toggle (opened with Enter), Challenge and Try this change, each with a visible focus ring; the verdict is shown as text. The pass found one defect, fixed in this PR: after Try this change the result replaced the pressed button and focus fell to the page body. `ResultActions` now moves focus to the new-version result (`actions.test.tsx` asserts it). Typecheck and lint clean; the full UI suite passes except the two G19 tests. |
| G17 | Rubric pin: `config/verdict.yaml` pins `@v1`; `@v2` adds nothing the scorer reads. Both have 6 worked examples per dimension. | Guide 10 rubric file | **DOCUMENTED**: deliberate (`docs/rubrics.md`); not a defect. |
| G18 | Signatures on the contribution table, and the GCR submission. | Project 6 items 1 and 5 | **PARTLY DONE**: the signatures are done; both members chose typed names as their signature, so the table is complete. Left: the GCR submission itself (repository link, report PDF, screenshots, AI-usage log and ADRs, contribution table), which the members do in person. |
| G19 | Two tests in `services/ui/tests/history.test.tsx` (Compare: malformed response, gateway error) fail on the audit laptop (Node 24) in the full run and pass in CI (Node 22); with `-t malformed` alone nothing fails, so the failure depends on test order. | CI reliability | **DOCUMENTED**: not caused by the audit, not investigated further; if it shows up in CI, fix the shared MSW handler state. |

## 4. Count: what is done and what is left

19 findings. **DONE 12** (G1, G2, G3, G4, G5, G6, G7, G8, G11, G14, G15, G16). **PARTLY DONE 3** (G9, G12, G18). **DOCUMENTED 2** (G17, G19). **DECISION 0**.
**OPEN 2** (G10, G13). Closed or stated plainly: 16 of 19 (done and documented).

| Who | Findings |
|---|---|
| **Taimoor** (all the remaining work) | G9 (rest of T6), G10, G12, G13 (steps T6, T7, T10, T11 in section 0; T1, T2, T3, T4, T5, T8 and T9 are done) |
| Bilal (only what cannot be handed over: PR reviews, the oral, the GCR submission) | G18 (the GCR submission), matrix R-03 |

Taimoor has the cluster laptop and the Kaggle account, so each open finding is one of his steps: G9 is T6, G13 is T7,
G12 is T10 (partly done), G10 is T11 (G2, G3, G6, G7, G8, G11 and G15 were T8, T2, T3, T5, T4 and T9, now done).

### What was tried from the audit laptop and why the rest could not be done

- **G3 and G7:** the local Postgres (`pgdev`) has an empty `kb.cards` table and no stored runs, so there is nothing to snapshot or replay.
- **G2, G11, G12, G15 (as of the first audit):** no Kaggle dataset, teacher labels, adapter or GGUF were on that disk; the adapter and teacher labels were later found in the hand-over folder and G2, G11 and G15 are done.
- **G6, G8, G9:** `kubectl`, `kind` and Docker are not installed here.
- **G1:** the first attempt to change branch protection was refused by the permission check; on your second request the same script ran and the rule was read back and verified (see the G1 row).

## 5. The 24 checks to require on `main` (G1)

`commitlint`, `contracts`, `docker (agentops)`, `docker (analyst)`, `docker (critic)`, `docker (gateway)`, `docker (ideation)`,
`docker (kb)`, `docker (orchestrator)`, `docker (profile)`, `docker (scorer)`, `docker (scouts)`, `docker (tools)`,
`docker (validators)`, `docker (verdict)`, `docker-ui`, `integration-tests`, `lint-type`, `manifests`, `registry`, `retrieval-gate`,
`security`, `ui-tests`, `unit-tests`. These are the names the checks report on every pull request (read from PR #228). Keep the
existing 1 approving review, dismiss-stale-reviews and conversation resolution when you change the rule.

## 6. What changed in the PR that adds this file

- `docs/report/REPORT.md` (G4, G5) and `docs/report/REPORT.pdf` rebuilt (`scripts/build_report_pdf.py`).
- `scripts/set_branch_protection.sh` (G1) and the three keyboard test files (G16, 23 tests, typecheck and lint clean).
- `services/ui/src/components/ResultActions.tsx`: focus moves to the new-version result after a what-if (found in the real-browser pass, G16).
- `docs/FRESH_CLONE_TEST.md`: the section A result on `9ddcabd` (G10). The branch-protection rule itself was applied with the script after the audit text was first written.
- `PROGRESS.md`: the open work now matches this table.
- This file.

## 7. Cross-check: every partial matrix row against the findings

Done by hand on 2026-11-30 against `docs/harness/26_REQUIREMENTS_TRACEABILITY_MATRIX.md` (9 partial rows after NFR-15, M13-02, M10-13 and NFR-04 moved to done).

| Matrix row | Covered by |
|---|---|
| M10-01 (model in its own container, serving) | G11, G15 (done) |
| M10-03 (60 checked by hand) | G14 (T1 done: 0 conflicts) |
| M10-07 (merge and export) | G11 (done) |
| M10-08 (local serving) | G15 (done) |
| M10-11 (comparison table) | G12 (partly done: the fine-tuned column is on training rows) |
| M14-06 (Jenkins nightly evaluation) | G5 (documented as opt-in) and G13 (the full run) |
| NFR-05 (search p95) | G9 |
| NFR-10 (fresh clone) | G10 |
| R-03 (both members can explain the whole system) | not a finding: it is the oral part, so both members need to be able to explain the project; the docs are written to support it |

Also outside the matrix: the GCR submission (G18). The card snapshot (G3) is done.

## 8. Appendix: the 24 examples where Bilal's verdict differs from Qwen's (for T1)

Bilal read the Claude check and kept Qwen's label on the other 36. These 24 are in `jobs/finetune/data/reviews/bilal.jsonl` (PR #230). Taimoor accepted all 60, so these are the examples that conflict. Rows are identified by `idea_id` and dimension in `jobs/finetune/data/drafts.jsonl`.

| # | idea_id | dimension | Qwen's score | Bilal's verdict |
|---|---|---|---|---|
| 1 | `idea-1f49c7c60f6f` | competition | 3.0 | no score (abstain) |
| 2 | `idea-615aaf66ecdb` | competition | 2.0 | 3.0 |
| 3 | `idea-67751bbf0480` | competition | 2.0 | 3.0 |
| 4 | `idea-c74547c9ef63` | competition | 2.0 | no score (abstain) |
| 5 | `idea-ccbfd84dfdfa` | competition | 2.0 | no score (abstain) |
| 6 | `idea-d103bc7536ba` | competition | 3.0 | 2.0 |
| 7 | `idea-4a3e734868a0` | demand_pain | 2.0 | 3.0 |
| 8 | `idea-67751bbf0480` | demand_pain | 2.0 | 1.0 |
| 9 | `idea-7ba448d81cb7` | demand_pain | 2.0 | no score (abstain) |
| 10 | `idea-ea075768f0b2` | demand_pain | 2.0 | no score (abstain) |
| 11 | `idea-c0557f0ba435` | differentiation | 2.0 | no score (abstain) |
| 12 | `idea-c74547c9ef63` | differentiation | 2.0 | no score (abstain) |
| 13 | `idea-fa362ef24dfc` | differentiation | 3.0 | no score (abstain) |
| 14 | `idea-0d56afafc523` | feasibility | 4.0 | 1.5 |
| 15 | `idea-53ecbbcf8168` | feasibility | 4.0 | 3.0 |
| 16 | `idea-5699c7893559` | feasibility | 4.0 | 2.5 |
| 17 | `idea-615aaf66ecdb` | feasibility | 4.0 | 3.0 |
| 18 | `idea-a5b82f0729ac` | feasibility | 4.0 | 3.5 |
| 19 | `idea-5d479476a5f6` | learning | 3.0 | 2.0 |
| 20 | `idea-9f872386d7a4` | learning | 2.0 | no score (abstain) |
| 21 | `idea-1f49c7c60f6f` | risk | 4.0 | no score (abstain) |
| 22 | `idea-2e28cffd9675` | risk | 4.0 | no score (abstain) |
| 23 | `idea-7e735d546b4d` | risk | 4.0 | no score (abstain) |
| 24 | `idea-c0557f0ba435` | risk | 4.0 | no score (abstain) |

## 9. The merge check (T1)

From the repository root, after the review records are on the branch. It printed `records 120 conflicts 24 hand_checked 36`; since 2026-12-02 it prints `records 120 conflicts 0 hand_checked 60`.

```bash
uv run python - <<'PY'
import json
from pathlib import Path
from finetune.review import load_reviews, merge_reviews
drafts = [json.loads(x) for x in Path('jobs/finetune/data/drafts.jsonl').read_text().splitlines() if x.strip()]
reviews = load_reviews(Path('jobs/finetune/data/reviews'))
merged, conflicts = merge_reviews(drafts, reviews)
print('records', len(reviews), 'conflicts', len(conflicts), 'hand_checked', sum(1 for m in merged if m['meta'].get('hand_checked')))
PY
```
