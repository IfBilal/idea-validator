# Deep audit of `main` against the instructor's two PDFs (2026-11-30)

Audited tree: `main` at `9ddcabd` (PR #228 merged, no open PRs). Sources: `docs/source/Project.pdf` (what to build) and
`docs/source/Project_Guide.pdf` (how). This is the second full audit of the day; the first ran on `d387198` and its findings
are folded in here. Earlier audits are in `docs/audits/2026-11-29/`.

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

The code and the platform match both PDFs. What is missing is evidence, measurements and two settings. 155 of 167 matrix rows are
done and 12 are partial; none is open (NFR-15 moved to done with G16).

## 3. Findings, with status

Status values: **DONE** fixed in the PR that adds this file; **PARTLY DONE** what could be done from the audit laptop is done and the rest is
named; **OPEN** needs something the audit laptop does not have (who is named); **DECISION** needs the members to choose;
**DOCUMENTED** a limit that is now stated plainly and is not a defect.

| # | Finding | PDF reference | Status |
|---|---|---|---|
| G1 | `main` had no required status checks (API: `required_status_checks` was null); only 1 approving review and conversation resolution were set. | Project 4 (M14), Guide 4.2 and 8.1: required checks on `main` | **DONE**: `scripts/set_branch_protection.sh` was run on 2026-11-30 and the rule was read back from the API: 24 required checks (the list in section 5), strict off, 1 approving review, stale reviews dismissed, conversation resolution on, admins not enforced, no force pushes. Every pull request now needs all 24 checks green before it can merge. |
| G2 | The fine-tune training and held-out data (946 and 177 rows) are not in the repository. Only the 60 drafts and the review records are. The data sits in a private Kaggle dataset (`timi0x/idea-validator-ft-bundle`). | Project 6 item 1, Guide 6.1: fine-tuning data in the repository | **OPEN**: needs Kaggle access (Taimoor). Commit it, or publish it as a release asset and link it from `jobs/finetune/README.md`. |
| G3 | Committed card snapshot has 1,387 cards; the minimum is 1,500. The live KB reportedly has 2,836. | Project M6i: at least 1,500 cards from 3 sources | **OPEN**: needs an export from the live KB (cluster laptop). |
| G4 | The report said "cross-encoder rerank of top 50" and then, in the same paragraph, "reranks only 12 chunks". The code constant is 12 (`RERANK_CANDIDATES`), changed on 2026-11-28, and the baseline was re-baselined on 2026-11-29, so the numbers were measured with 12. | report accuracy | **DONE**: the opening phrase now says the top 12 fused chunks. |
| G5 | The report said Jenkins runs the evaluation nightly, but the `Eval` stage also needs `EVAL_NIGHTLY=true` on the job (about 15k tokens per labelled item), which is off. The PDF says the nightly full evaluation runs from Jenkins. | Guide 8.2 | **DONE (documented)**: the report now says the nightly evaluation is off by default and why. Turning it on is a **DECISION** (paid key or a smaller set). |
| G6 | Requests and limits are measured for gateway and profile only. | Guide 6.2, 9: requests and limits from measurements | **OPEN**: cluster laptop (`kubectl top`). Matrix M10-13. |
| G7 | The replay command has never been run on a real stored run. | Guide 7 tracing: replay | **OPEN**: cluster laptop. Matrix M13-02. |
| G8 | The dev overlay forces 1 replica for gateway and verdict (memory); the base runs 2. | Guide 9, matrix NFR-04 | **OPEN**: cluster laptop. |
| G9 | Reranked search p95 is 2.7 s against a 500 ms target. | matrix NFR-05 | **OPEN**: needs a change plus a measurement on the cluster (GPU, smaller reranker, or caching). |
| G10 | The fresh-clone run existed only from Bilal's laptop (section A). Section B (Kubernetes from a clean machine) and a second person's machine were not done. | Project 1.3, Guide 4.3: README starts the system | **OPEN**: needs one full run (section A and section B) on a second person's machine; Taimoor's cluster laptop has the tools. Evidence so far, which does not close it: section A was run again from the GitHub URL on current `main` (`9ddcabd`): clone, sync, lint, mypy, unit tests, verdict tests, schema drift, generated manifests and the dev `.env` all pass (`scripts/fresh_clone_check.sh`, exit 0). Skipped by the script because the tools are missing on this laptop: compose config, kustomize, kubeconform, kube-linter. Not done and not doable by the audit: section B, and a run on a second person's machine (it is the same laptop as the earlier runs). Matrix NFR-10 stays partial until that run is logged in `docs/FRESH_CLONE_TEST.md`. |
| G11 | The merge, GGUF and Q4_K_M export ran on the smoke-trained model only (`jobs/finetune/runs/smoke_serving.json`), not on the Kaggle-trained adapter, which is not in the repository. | Guide 6.2 | **OPEN**: needs the Kaggle adapter. Matrix M10-07 partial. |
| G12 | The fine-tune comparison is against the AI teacher only. No base, fine-tuned and hosted comparison against human scores; latency and cost columns empty. | Guide 6.3 | **OPEN**: needs G11 first. Matrix M10-11 partial. |
| G13 | Verdict tuning is a PROXY run (ADR-013): the six scores came from a 7B teacher on BM25 evidence, not from the real pipeline. The PDF asks to run the system on every labelled idea and show before and after confusion matrices. | Guide 10, Project 6 (report, verdict design) | **OPEN, decided**: the members decided (2026-11-30) not to apply the proxy values (T_go 80, T_no 55) and to do the full tuning run, because the PDF asks for it and the proxy scores are not the production scorer's. Live thresholds stay T_go 70, T_no 50 until that run recommends a change. Needs Taimoor on the cluster (`docs/TUNING_RUNBOOK.md`) and approval to spend on a paid LLM key: 74 items at about 15k tokens is about 1.1M tokens, at most about $3.70 by the `$0.05` per-run cap in `config/budgets.yaml`; the free tier alone would take about 6 days. Afterwards follow the steps in ADR-013 (bump versions, regenerate golden vectors and UI fixtures, `verdict-guardian`, real before and after matrices in the report). |
| G14 | The 60 hand-checks are the members' own attestation; the record timestamps are not review times, and the AI check found 35 percent of the examples hold up. | Guide 6.1 item 2 | **DOCUMENTED**: matrix M10-03 is partial, the report says so. Nothing more can be done from files. |
| G15 | Local llama.cpp serving of the real model is untested (the smoke GGUF served live in P8-T07). | Guide 6.2 | **OPEN**: with G11. Matrix M10-08 partial. |
| G16 | Keyboard navigation of the UI was untested. | matrix NFR-15 | **DONE**: 23 keyboard tests (`services/ui/tests/keyboard.test.tsx`, `keyboard_screens.test.tsx`, `keyboard_pages.test.tsx`) cover the verdict card on four kinds of card and login, register, profile, validate, discover, compare, history, the actions under a verdict card and the trace page: every control has a name, no tabindex is positive, Tab reaches every control in order, Enter and Space start Challenge, Try this change and the single-line forms. A manual pass in real Chrome against the built UI (mock gateway, keyboard only) logged in with Tab, Enter and typing, filled and submitted Validate, reached the evidence link, the Quote toggle (opened with Enter), Challenge and Try this change, each with a visible focus ring; the verdict is shown as text. The pass found one defect, fixed in this PR: after Try this change the result replaced the pressed button and focus fell to the page body. `ResultActions` now moves focus to the new-version result (`actions.test.tsx` asserts it). Typecheck and lint clean; the full UI suite passes except the two G19 tests. |
| G17 | Rubric pin: `config/verdict.yaml` pins `@v1`; `@v2` adds nothing the scorer reads. Both have 6 worked examples per dimension. | Guide 10 rubric file | **DOCUMENTED**: deliberate (`docs/rubrics.md`); not a defect. |
| G18 | Signatures on the contribution table, and the GCR submission. | Project 6 items 1 and 5 | **PARTLY DONE**: the signatures are done; both members chose typed names as their signature, so the table is complete. Left: the GCR submission itself (repository link, report PDF, screenshots, AI-usage log and ADRs, contribution table), which the members do in person. |
| G19 | Two tests in `services/ui/tests/history.test.tsx` (Compare: malformed response, gateway error) fail on the audit laptop (Node 24) in the full run and pass in CI (Node 22); with `-t malformed` alone nothing fails, so the failure depends on test order. | CI reliability | **DOCUMENTED**: not caused by the audit, not investigated further; if it shows up in CI, fix the shared MSW handler state. |

## 4. Count: what is done and what is left

19 findings. **DONE 4** (G1, G4, G5, G16). **PARTLY DONE 1** (G18). **DOCUMENTED 3** (G14, G17, G19). **DECISION 0** (G13 was decided and is now an open task).
**OPEN 11** (G2, G3, G6, G7, G8, G9, G10, G11, G12, G13, G15). Closed or stated plainly: 7 of 19 (done and documented).

| Needs | Findings |
|---|---|
| Taimoor, who holds the Kaggle account and the adapter | G2, G11, G12, G15 |
| Taimoor, who holds the cluster laptop | G3, G6, G7, G8, G9 |
| One full run (sections A and B) on a second person's machine; Taimoor's cluster laptop has the tools | G10 |
| The members in person: the GCR submission | G18 (rest) |
| Taimoor on the cluster plus approval to spend on a paid key (decision already made: full run, proxy values not applied) | G13 |

### What was tried from the audit laptop and why the rest could not be done

- **G3 and G7:** the local Postgres (`pgdev`) has an empty `kb.cards` table and no stored runs, so there is nothing to snapshot or replay.
- **G2, G11, G12, G15:** no Kaggle dataset, teacher labels, adapter or GGUF of the fine-tuned model exist on this disk (searched the whole filesystem).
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

Done by hand on 2026-11-30 against `docs/harness/26_REQUIREMENTS_TRACEABILITY_MATRIX.md` (12 partial rows after NFR-15 moved to done).

| Matrix row | Covered by |
|---|---|
| M10-01 (model in its own container, serving) | G11, G15 |
| M10-03 (60 checked by hand) | G14, and Taimoor revisiting his 24 records |
| M10-07 (merge and export) | G11 |
| M10-08 (local serving) | G15 |
| M10-11 (comparison table) | G12 |
| M10-13 (requests and limits) | G6 |
| M13-02 (replay on a real run) | G7 |
| M14-06 (Jenkins nightly evaluation) | G5 (documented as opt-in) and G13 (the full run) |
| NFR-04 (2 replicas) | G8 |
| NFR-05 (search p95) | G9 |
| NFR-10 (fresh clone) | G10 |
| R-03 (both members can explain the whole system) | not a finding: it is the oral part, so both members need to be able to explain the project; the docs are written to support it |

Also outside the matrix: the card snapshot (G3, 1,387 of 1,500) and the GCR submission (G18).
