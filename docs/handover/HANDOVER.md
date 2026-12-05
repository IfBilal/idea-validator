# HANDOVER: Idea Validator, from Taimoor (T361, Dev A) to Bilal (IfBilal, Dev B)

Written 2026-12-05 (about 23:00 PKT, at the dev freeze) by Claude Code working for Taimoor. Audience: **Bilal and his Claude Code session**.
From 2026-12-06 Taimoor's machine and accounts cannot carry this project any further (section 5 says exactly why, with dates and
evidence), so the remaining work, the decisions and the submission are on Bilal.

This file is long on purpose. It is meant to be read top to bottom once, then used as a reference. Every claim is tagged:

| Tag | Meaning |
|---|---|
| **VERIFIED** | I ran it or read the file/log in this session; the path or command is given |
| **REPORTED** | A person said so (Taimoor or Bilal), no receipt in the repository |
| **UNTESTED** | Written from code and docs, never run; treat as a hypothesis |
| **ESTIMATE** | My arithmetic, labelled with its inputs; not a measurement |

If a statement has no tag and matters, assume it is UNTESTED and check it.

**Contents**

- 0. The ten-line version
- 1. First 60 minutes (do these in order)
- 2. What the product is, what the course demands, and where everything lives
- 3. Exact state at hand-over
- 4. The open issues, one by one (all ten are still assigned to T361; reassign them to yourself)
- 5. The blockers, with dates and evidence, and why the rest moves to Bilal
- 6. The fine-tuned model, end to end, on Bilal's Legion LOQ (RTX 4050 6 GB, 16 GB RAM, i7)
- 7. The proof run (what turns "unconfirmed" into a result), step by step
- 8. Submission checklist (assumed 2026-12-06; confirm the real deadline in the course portal)
- 9. Credentials, exposure and data hygiene (names only; no value is in this PR)
- 10. The contrarian audit: what a strict grader, or I, would attack
- 11. Working agreements and tooling gotchas (each one cost hours)
- 12. Appendices
- 13. Hosting the whole cluster yourself on the Legion

**Companion documents (same folder):** `COMPLETION_PLAN.md` (phased plan from today to submission and beyond, with commands, acceptance evidence, effort and stop conditions), `OPERATIONS_AND_TROUBLESHOOTING.md` (service reference, configuration map, daily operations, a symptom/cause/fix playbook where every row happened in this project), `KICKOFF_PROMPT.md` (first message for your Claude Code), `scratch/` (run scripts).

## 0. The ten-line version

1. The product is **built, merged and deployed** (14 services on a local kind cluster, 22 screenshots, report PDF at 10 pages). It is **not finished**.
2. The weakest link, by far: **on main's tag no validation has produced a GO or PIVOT from live data**; the live runs end `INSUFFICIENT_EVIDENCE`
   or `NO-GO` (section 3.4). The engine itself is correct (it gives GO 70.5 and PIVOT 80 on worked examples). The gap is **evidence**, not arithmetic.
3. On branch builds of the policy and softwarerecs sources, 26 dev ideas gave 1 GO, 2 PIVOT, 12 NO-GO, 11 INSUFFICIENT. Those are **unconfirmed**
   under your own rule (two repeat runs on one pinned model plus a hand read of every quote); the repeats never ran because every hosted LLM quota was exhausted.
4. The **fine-tuned model is not the live scorer** (issue #281, requirement M10). Kaggle's queue never started our GPU job (8+ hours), Colab's free T4
   recycled the VM twice, and this laptop has no GPU. The only fine-tuned artifact that exists is the old **v1** model, which in an earlier test had every claim removed by the critic.
5. **Hosted LLM capacity** is the daily limiter: Groq per-model caps (reset 05:00 PKT), Gemini flash daily cap, Z.ai 429, OpenRouter 50/day. A validation costs about 15k tokens.
6. **Live cluster state has one deliberate, unvalidated experiment in it** (scorer set to local-first with the v1 GGUF). Revert or run it: section 3.3, first thing.
7. A **real key leaked**: an OpenRouter key was pasted into the chat on 2026-12-05. Rotate it (section 9).
8. Open issues: 10 (#259, #268, #269, #272, #274, #277, #279, #281, #285, #287), all still assigned to T361; section 4 gives the state of each and what "done" means.
9. Your hardware (Legion LOQ, RTX 4050 **6 GB VRAM**, 16 GB RAM, i7) can do the GPU work only if you split it from the cluster; section 6 does the arithmetic and gives a phased plan with go/no-go gates.
10. Submission was assumed for 2026-12-06. Section 8 is the checklist; section 10 is the contrarian audit of what a strict grader will attack.

## 1. First 60 minutes (do these in order)

1. Read sections 0, 3, 4 and 9 of this file. Read `docs/report/MARKS_TABLE.md` and `docs/report/evidence/final/INDEX.md`; they are the honest scorecard.
2. **Decide the live scorer config** (section 3.3). The cluster currently sends scores to a CPU llama.cpp server holding the old v1 model, with hosted as fallback.
   Default recommendation: revert to hosted-only until the new model passes the section 6.8 gate.
3. **Rotate the leaked OpenRouter key** (section 9) and check that no other key in `.env`/`app-secrets` is one that was pasted into chat on 2026-12-03 (Groq, Z.ai, Mistral, Gemini): Taimoor reports he rotated them, there is no receipt.
4. After **05:00 PKT** (hosted quotas reset): run the proof described in section 7 (two repeat runs on one pinned model, hand read every quote) on the final main image,
   or label the GO/PIVOT results "unconfirmed" in the report. Do not ship an unconfirmed GO as a result.
5. Fix the stale documents listed in section 3.6 (they contradict the code; a grader will find them).
6. Decide whether the fine-tuned model is a **submission requirement you will still try to meet** or a **stated, measured limit** (section 6.1 gives the cost of each).
## 2. What the product is, what the course demands, and where everything lives

### 2.1 The product in one paragraph
A student types a project idea. A multi-agent pipeline (gateway, profile, orchestrator/LangGraph, scouts, M5 tool layer, KB with hybrid search,
analyst, ideation, validators, scorer, **verdict engine M11**, critic M12, agentops/M13) gathers public evidence from a local knowledge base,
scores six dimensions (demand/pain, competition, differentiation, feasibility, risk, learning) with quotes, and a **deterministic** engine
turns the scores into `GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE`. Discover finds ideas from gaps in the KB. Challenge lets the student contest a claim;
What-if changes the profile and produces version 2. Everything runs on a local **kind** cluster (namespace `idea-validator`).
Authoritative text: the two course PDFs in `docs/source/` (`Project.pdf`, `Project_Guide.pdf`); the harness in `docs/harness/` (29 files) turns them into specs.

### 2.2 Non-negotiable rules (from `CLAUDE.md` section 4 and 5; read the originals)
1. **The model never outputs or adjusts a verdict.** M11 is plain Python: no LLM, no network, no clock, no randomness.
2. **Evidence or abstain.** Every score/claim carries `evidence_ids` that exist in the KB; no evidence means `score: null`. A competitor may only be named if it is a KB card (Bilal confirmed this on #279: option (a), keep as is).
3. **Only M5 reaches the internet** (NetworkPolicy), including every hosted-LLM call.
4. Schemas first, versions in every cache key, everything traced, budgets enforced, no secrets in git, no force-push, conventional commits.
5. MUST NOT use `eval/labelled/` for training; MUST NOT split fine-tune data by row (split by idea).
6. **Bilal's binding decisions on #279 (these override any plan in this file):** freeze 2026-12-05 23:00 PKT (no new rule, threshold, gate or prompt change);
   options B (looser relevance judge) and E (per-dimension evidence slice) are **NO**; D (softwarerecs corpus) was tried and rejected (closed #338, report says so);
   GO/PIVOT only counts as a result after two repeat runs on one pinned model and a hand read of every quote, otherwise it is labelled **unconfirmed**;
   #345 (provider chain) was allowed for exactly one provider with a real key, one live call, one forced fallback (done, merged as #358).

### 2.3 Repository map (main = `ce4eaa1` at the time of writing, **VERIFIED**)
| Path | What it is |
|---|---|
| `CLAUDE.md`, `AGENTS.md` | operating manual (identical but for one comment); read first |
| `PROGRESS.md` | live state; **stale in places** (section 3.6) |
| `docs/source/` | the two course PDFs, verbatim |
| `docs/harness/` | 29 spec files: PRD, requirements, architecture, data model, API contracts, verdict spec (08), RAG (10), fine-tuning (11), AgenticOps (12), security (13), tests (14), CI/CD (15), K8s (16), plan (17), gates (19), report (23), risks (24), don'ts (25), RTM (26) |
| `docs/report/` | `REPORT.md` -> `REPORT.pdf` (max 10 pages, `scripts/build_report_pdf.py`), `MARKS_TABLE.md` (honest scorecard), `evidence/` (measurements), `evidence/final/INDEX.md` (proof index, tag a92f244) |
| `docs/decisions/` | ADRs (ADR-017 policy source is the newest) |
| `docs/screenshots/` | 22 numbered screenshots + extras; `CHECKLIST.md` |
| `docs/data-sources.md` | per-host licence/robots record (a condition of Bilal's approval of the policy source) |
| `docs/provider-keys.md` | which LLM keys exist, where to type them (never in chat) |
| `docs/GPU_LAPTOP_RUNBOOK.md` | the earlier, **UNTESTED** plan for exactly your laptop (RTX 4050, 6 GB); section 6 below supersedes and corrects it |
| `docs/TUNING_RUNBOOK.md` | how to run the 74-idea tuning (Option A cluster Job, Option B resumable host run) |
| `docs/HANDOFF_2026-11-29.md`, `docs/HANDOVER_FINAL.md`, `docs/HANDOVER_DEV_B_2026-11-30.md` | earlier handovers; HANDOVER_FINAL is from 2026-11-30 and **partly out of date** |
| `services/*` | agentops, analyst, critic, gateway, ideation, kb, orchestrator, profile, scorer, scouts, tools (M5), ui (React/Vite/vitest), validators, verdict (M11) |
| `jobs/` | `ingestion` (cards), `finetune` (LoRA pipeline, `v5/` = new scorer@v5 data+train scripts, **added by this PR**), `evaluation` (74-idea runner) |
| `libs/common/` | schemas, budget ledger, tracing, registry |
| `config/` | `llm.yaml` (aliases l15), `verdict.yaml` (m11@v2, t1, w1), `budgets.yaml` (b3), `sources.yaml` (egress allow-list), `prompts.yaml` |
| `prompts/`, `rubrics/` | versioned prompts and rubrics (scorer@v5 is the facts+assessment format, merged in #342) |
| `eval/` | `labelled/` (74 human-labelled ideas), `retrieval/` (queries + baseline), `verdict/` (golden vectors), `dev/` (26 dev ideas, baseline runner), `results/` |
| `data/snapshots/` | `cards-20261201` (2,836 cards, committed) and `data/policy/` (14 policy pages, 46 passages) |
| `k8s/`, `scripts/gen_k8s.py` | manifests are **generated** from `gen_k8s.py`; a drift test fails if they diverge |
| `registry.lock.json`, `scripts/check_registry.py` | prompt/rubric/config versions are immutable once registered (`--update` registers new ones, never rewrites) |
| `Jenkinsfile`, `jenkins/`, `.github/` | CD and CI |

### 2.4 How to run it (known on Taimoor's laptop; UNTESTED on yours; see section 6.2 for the RAM problem)
```
make setup                       # uv sync + hooks
make dev-env                     # creates missing dev credentials in the git-ignored .env (random)
make k8s-up                      # kind + calico + registry + ingress + metrics (needs sysctl fs.inotify.max_user_instances=512)
make images TAG=$(git rev-parse --short HEAD)   # builds every image (slow, ~25 GB disk; watch docker build cache)
make secrets                     # app-secrets from .env (keeps existing random values; never prints)
make deploy TAG=<sha>            # scripts/deploy.sh: secrets, kustomize at tag, migrate Job, rollouts
make seed                        # restores data/snapshots/cards-20261201.jsonl.gz into the cluster via a Job
make smoke                       # register/login/profile through the ingress
make test-verdict                # M11 unit + 27 golden vectors
make test-retrieval              # indexes the snapshot with the real models, several minutes
make eval                        # evaluation Job on the 74 labelled ideas (needs LLM budget)
```
Kubeconfig: `kind get kubeconfig --name idea-validator > /tmp/kc-iv; export KUBECONFIG=/tmp/kc-iv`. **Never run `kubectl` without it**: `/usr/local/bin/kubectl` on Taimoor's machine is k3s' binary and
targets a different cluster; `scripts/lib/kube_guard.sh` exists for this reason. After every `scripts/deploy.sh` run, re-suspend the ingestion CronJob:
`kubectl -n idea-validator patch cronjob ingest-raw -p '{"spec":{"suspend":true}}'` (deploy resets it; unsuspended it adds cards that are not in the committed snapshot).
## 3. Exact state at hand-over

### 3.1 Git
- `origin/main` = `ce4eaa1` (merge of PR #358) when this was written. **VERIFIED** (`git log`).
- Merged this week (each has CI green and Bilal's approval): #325 stack names not competitors; #327 dev-set evidence; #330 related items on cards (V1-V4);
  #333 docs polish; #334 proof folder (GO/PIVOT shown only as *unconfirmed*); #336 policy source for the risk dimension (ADR-017); #337 UI accessibility;
  #339 UI demo defects; #340 ADR-017 accepted, report limits, PDF; #341 critic name rule (narrow); #342 scorer@v5 local schema; #343 option D recorded as tried and rejected;
  #347 confidence-scale analysis; #348 admission limit (`config/budgets.yaml` b3: 3 concurrent runs, 2 per user) with M5 `GET /llm/availability`; #349 search latency
  re-measured (hybrid+rerank p95 383 ms on an idle cluster); #350 classify-kind measurement (docs only); #351 four INSUFFICIENT_EVIDENCE causes tested and shown;
  #352 report and marks table truthfulness; #354 idea-style retrieval evidence; #355 Bilal's audit tick; #357 gate wording (#353); #358 OpenRouter as the one extra provider (#285).
- Closed by decision (not merged): #338, #344, #346, #335, #332, #331 (replaced by #336), #329, #328.
- **No open PR of mine.** Local-only branches on Taimoor's laptop are irrelevant; everything useful is on main or in this PR.
- **This PR** (`docs/handover-2026-12-05`) adds: this handover, `docs/handover/scratch/` (run scripts and the Kaggle/Colab teacher used), and `jobs/finetune/v5/` (the scorer@v5
  data and training scripts). **Those v5 scripts were never on main**: they lived only on the pushed branch `feat/policy-source` of the closed PR #331. They are provisional and untested end to end (section 6).

### 3.2 Cluster (Taimoor's laptop, kind cluster `idea-validator`) **VERIFIED 2026-12-05 about 22:50 PKT**
- All 14 deployments ready. Images: **everything on tag `e2833c3`** (main after the 2026-12-05 merges) **except `tools` on `93c694f`** (a branch build of what became #358; it lacks the later
  `config/sources.yaml` trim and the PDF, so the live egress allow-list still names `api.cerebras.ai`, `api.mistral.ai`, `models.github.ai`: harmless, fixed by any redeploy from main).
- `ingest-raw` CronJob: **suspended** (must stay so; `scripts/deploy.sh` resets it).
- KB: **2,850 cards** (the committed 2,836-card snapshot plus 14 policy pages), 3,230 chunks in Postgres, 3,221 Qdrant points. (Count not re-read at hand-over time; last read this session.)
- Disk 7.4 GB free of ~192 GB after pruning 4.6 GB of Docker build cache and removing scratch worktrees. The docker build cache is the thing that fills the disk.
- A smoke test passed on `e2833c3` (earlier today). One validation on `e2833c3` ended `scorer_error` because every hosted quota was spent.
- Secrets live only in the cluster Secret `app-secrets` and in the git-ignored `.env` on Taimoor's laptop; **none of it moves with this PR** (section 9).

### 3.3 The one live experiment that is NOT clean (decide first)
At about 22:50 PKT, after the user said "use cpu and local model or fine tuned model", Claude switched the scorer to **local-first**:
- `llm-local` StatefulSet now serves `/models/model.gguf` = the old **fine-tuned v1** model (`model-scorer-lora-v1.gguf`, 986 MB, a hard link). The previous Qwen2.5-3B file is still there as `model-qwen2.5-3b.gguf` and `model-prev.gguf` (2.1 GB each).
- `deploy/scorer` env: `LOCAL_LLM_URL=http://llm-local:8080`, `LOCAL_MODEL_NAME=scorer-lora@v1`, `LOCAL_TIMEOUT_S=240` (set with `kubectl set env`, so **not in git**).
- A one-idea validation through it was started and then killed when the user said "pause everything". **No result exists.** Expectations, from earlier measurements (**REPORTED/VERIFIED in `docs/report/REPORT.md` and the 2026-12-03 runs**): CPU decoding takes tens of seconds per score; the v1 model was trained on the old answer format and an earlier test with it had the critic remove all six claims. A call that times out falls back to hosted, which is quota-limited until 05:00 PKT.
- **Revert to hosted-only (recommended until section 6.8 passes):**
```
export KUBECONFIG=/tmp/kc-iv
kubectl -n idea-validator set env deploy/scorer LOCAL_LLM_URL=
kubectl -n idea-validator exec llm-local-0 -- sh -c 'ln -f /models/model-qwen2.5-3b.gguf /models/model.gguf'
kubectl -n idea-validator delete pod llm-local-0        # StatefulSet recreates it
```
  Any `scripts/deploy.sh` run also resets the scorer env to the git value (`LOCAL_LLM_URL: ''`), which reverts it automatically.

### 3.4 What the live system actually does today (the number that matters)
- **VERIFIED, `docs/report/evidence/final/INDEX.md` and `docs/report/evidence/dev-freeze-audit-2026-12-05.md`**: on main's tag, **no validation gave a GO or a PIVOT from live data**.
  Verdicts are `INSUFFICIENT_EVIDENCE` or `NO-GO`. The last 10-idea back-to-back run on tag a92f244 (`/tmp/claude-1000/demo10.rows.jsonl` on Taimoor's laptop, copied nowhere) gave 5 `ok` rows and 5 `error: other_model` rows (a fallback model answered, which breaks the proof); **all 10 verdicts were `INSUFFICIENT_EVIDENCE`**.
- Three measured builds of the 26-idea dev set (Qwen2.5-14B on the free Kaggle GPU through M5, base model, **not fine-tuned**): dimensions scored 12%, 14%, 17% of all dimension slots; verdicts on valid rows only INSUFFICIENT and NO-GO.
- On the *branch builds* of the policy source (#331) and softwarerecs (#332): one pass over the 26 ideas gave **1 GO (D021), 2 PIVOT (D008, D022), 12 NO-GO, 11 INSUFFICIENT**. These are **unconfirmed**: no second pass on one pinned model, quotes not all hand-read.
  The engine itself is fine: the worked example gives GO 70.5 and a what-if 73.5 STABLE, PIVOT 80 live (`docs/report/evidence/final/outputs/worked-example.txt`).
- Why: (1) `m11@v2` needs `risk` scored for a GO and risk had no citable evidence (0 of 41 ok idea-rows); the policy source (#336) gives risk something to quote; (2) demand evidence exists for 0 of 26 dev ideas
  (the KB is programming Q&A and HN titles; 6 complaint-type cards of 2,836, issue #268); (3) the critic had a 17% false-negative rate on names (fixed narrowly in #341); (4) a free-tier model sometimes answers "no evidence" on prompts that contain evidence.
- Free-tier cost: one validation is about 10-20k tokens; Groq's cap is 200k/day **per model**; so about 10 validations a day on the primary model.

### 3.5 Data and models that exist
| Thing | Where | Status |
|---|---|---|
| KB snapshot `cards-20261201` (2,836 cards: HN 1,039, GitHub 1,007, Stack Exchange 790) | `data/snapshots/` in git | **VERIFIED**; masked; hygiene tests in CI |
| Policy corpus (14 pages, 46 passages), fetched by hand, per-host licence recorded | `data/policy/`, `docs/data-sources.md`, ADR-017 | **VERIFIED**; Bilal's conditions A met |
| 74 labelled ideas (Bilal's human labels; second labeller is a blind AI; agreement 0.446, kappa 0.268) | `eval/labelled/` | **VERIFIED**; never used for training |
| 26 dev ideas | `eval/dev/ideas.jsonl` | **VERIFIED**; the set used for all measured builds |
| Retrieval baseline Recall@5 0.606, MRR 0.837 (hybrid+rerank, 27 AI-reviewed queries; no human spot-check) | `eval/retrieval/`, `PROGRESS.md` | **VERIFIED**; floor -0.02 in CI |
| Fine-tune v1 (Qwen2.5-1.5B LoRA, 946 train / 177 held-out AI-teacher rows, only 35% of 60 AI-checked examples hold up) | GGUF in the `llm-local` PVC and GitHub release `scorer-lora-v1-provisional` | provisional, **not** a good scorer (#277) |
| **scorer@v5 data (new format: verbatim facts + assessment)**: 1,020 real prompts = 170 ideas x 6 dimensions, rendered by the scorer's own `PromptBuilder` (the file queued for the teacher; larger `prompts_train_all.jsonl` 1,854 rows and `prompts_heldout.jsonl` 732 rows also exist locally) | `/tmp/claude-1000/v5/` and `/tmp/claude-1000/kg/prompts/` on Taimoor's laptop, **not in git** | **regeneratable** with `jobs/finetune/v5/*` against a running cluster; also in a local 3.2 MB `~/Desktop/colab-upload/p.jsonl.gz` |
| Teacher output for v5 | **does not exist** | the Kaggle job never started; the Colab run died twice (section 5) |

**Provenance warning for v5 (hygiene decision for Bilal):** the 170 training *ideas* were written by an LLM (`hosted-cheap`) from Stack Exchange *softwarerecs* request cards ("turn this request into one student-project sentence").
Those softwarerecs cards were the corpus you rejected (option D, #338). The ideas are one-sentence paraphrases and the evidence in the prompts comes from the accepted 2,836-card KB, but decide whether that provenance is acceptable
(Stack Exchange content is CC BY-SA; `docs/data-sources.md` records the per-host terms) or regenerate ideas from another source. Script: `/tmp/claude-1000/v5/gen_ideas.py` (not committed; section 6.4 says how to recreate it).

### 3.6 Stale or wrong documents to fix before anyone grades the repository
1. `docs/report/MARKS_TABLE.md` row 10 still says the OpenRouter wiring "is not merged and no key exists". It is merged (#358) and a key was used live. (A string replace in #358 did not match; this PR fixes it.)
2. `PROGRESS.md`: "Last green main commit `0e3ce2d`" and the "State on 2026-12-05" paragraph predate #331-#358. Update it (this PR adds a pointer, not a rewrite).
3. `docs/report/evidence/final/INDEX.md` is for tag `a92f244`; the deployed tag is `e2833c3`. Re-run the proof on the final tag (section 7) or say so at the top of the index.
4. `docs/HANDOVER_FINAL.md` (2026-11-30) lists #200-#204 as open and calls Reddit/Product Hunt undecided; superseded by this file.
5. `docs/harness/26_REQUIREMENTS_TRACEABILITY_MATRIX.md` marks 161 of 167 rows done on 2026-11-30; **not all re-proven** (its own note says so). `MARKS_TABLE.md` is the honest summary: 9 DONE, 10 PARTIAL, 0 OPEN.
## 4. The open issues, one by one (all ten are still assigned to T361; reassign them to yourself)

For each: what it asks, what was done (with PR numbers), what is left, what "done" means, effort, and my honest recommendation. Effort numbers are **ESTIMATE**s.

### #279 [MASTER] Working, accurate product end to end
- **Asks:** requirements from `docs/source`, an accuracy bar, proof. Your 2026-12-04 plan v3 (steps 0-6) and your decisions of 2026-12-04/05 are in its comments.
- **Done:** A (policy source, #336), C (narrow name rule, #341), D tried and rejected (#343), B and E refused, admission limit (#348), latency (#349), confidence analysis (#347), insufficient-evidence causes shown (#351), truthfulness of report and matrix (#352), gate wording (#357), provider chain (#358).
- **Left:** the **proof on the final main image after the quota reset** (section 7); the "unconfirmed" labels turned into results or kept; refresh of `INDEX.md` and `PROGRESS.md` (section 3.6); closing or re-scoping the sub-issues below.
- **Done means:** a table of GO/PIVOT results each backed by two repeat runs on one pinned model and a hand-read of every quote, or an honest "unconfirmed" label in the report. Effort: 1 day of wall-clock quota-limited runs plus 2-3 hours of hand reading.

### #259 Both tuning runs scored nothing (root cause, fixes, rerun gates)
- **Asks:** after the fixes, rerun the 74 labelled ideas with a valid model and report the before/after matrices.
- **Done:** root cause (model failures were stored as abstentions, cached as real verdicts, harness said ok), repair retry (#317), `other_model` rows now count as errors in the dev harness, an admission limit.
- **Left:** a **valid 74-of-74 run**. Cost ESTIMATE: 74 x ~15k tokens = 1.1M tokens = about 6 days on one free Groq model, or minutes on a local model, or a few dollars on a paid key. `docs/TUNING_RUNBOOK.md` Option B (resumable, `--concurrency 1`) is the recipe; `--concurrency` above 1 makes every dimension abstain on the free tier (found 2026-12-02).
- **Done means:** `eval/results/<ts>.json` with agreement, kappa, false-GO count and confusion matrix, then `make tune`. Note: the labels used for tuning must be human (the job refuses AI labels). Effort: 1-2 days of wall clock, little of it hands-on.
- **Recommendation:** buy one paid Groq key for a day if you can (a few dollars); it removes the quota problem for #259, #279 proof and #269 in one go. Never put the key in chat.

### #268 The corpus has 6 complaint cards out of 2,836
- **Asks:** a corpus where demand and competition can be scored for non-developer ideas.
- **Done:** measured (`docs/report/evidence/complaint-measurement-2026-12-03.md`, `classify-kind-2026-12-05.md`); a classifier change was tried and rejected; option D (softwarerecs) tried and rejected by you.
- **Left:** the target is **not met**. Reddit and Product Hunt are off for terms reasons (`docs/data-sources.md`), Lobsters off (robots). Candidates not yet tried: HN "Ask HN: what do you wish existed" style threads with a stricter filter, Stack Exchange sites other than softwarerecs with complaint-shaped questions (each needs a licence and robots record per host and a hand read of 30 cards), GitHub issue cards (needs a GitHub token in the cluster; there is none).
- **Done means:** your own D condition list: 26-idea support, 30 cards read, hygiene, a new committed snapshot, and a re-measured retrieval baseline. This is a multi-day data task, not a night task. Recommendation: state it as a measured limit in the report unless you have a day.

### #269 Evidence retrieval: four long templated queries, none aimed at feasibility, risk or learning
- **Done:** idea-style retrieval evidence (#354: modest gain; relevant share unchanged at 0.112), risk now has its own policy-filtered query (#336).
- **Left:** feasibility and learning queries (not done); any change to the query plan is a new rule under your freeze, so it is a **post-submission** item unless you lift the freeze.

### #272 Effort estimate: "train a large language model from scratch" is 90 hours; the feasibility gate almost never fires
- **Done:** the floor (#295); a proposed fix (#344) was closed by you. The limit is stated in the report.
- **Left:** nothing without a rule change. Leave as a stated limit.

### #274 INSUFFICIENT EVIDENCE does not tell the student why
- **Done:** four causes shown (no evidence, claim removed, scoring failed, run could not start) with screenshots rendered from fixtures (#351) and the gate wording fix (#353/#357). **Ready for you to close.**
- **Not verified:** the three card causes were shown only from fixtures, not from live runs (the live card showed only the first two).

### #277 The fine-tuned scorer learned the teacher's defects and cannot serve as the live scorer
- **Done:** diagnosis (only 35% of 60 AI-checked training examples held up; the v1 student reproduced teacher abstentions and unsupported claims); the scorer@v5 format (verbatim facts + assessment, merged #342); the v5 data scripts (this PR).
- **Left:** the entire v5 pipeline: teacher data, verification, training, export, evaluation, wiring. Section 6 is the plan and the gates.

### #281 [M10] The live app does not score with the fine-tuned model
- **Done:** the **code** for local-first exists and is tested: `services/scorer/src/svc_scorer/services/scoring.py` asks the local GGUF first, retries once on invalid output, falls back to hosted, **and** re-asks hosted when a local answer's reason is not grounded in its quotes (so M12 does not delete it). The env switch is `LOCAL_LLM_URL`.
- **Left:** a model good enough to be worth switching on (section 6) and a measured comparison against hosted on the held-out set. Today the live scorer is hosted (or, see 3.3, the unvalidated v1 experiment).
- **Done means:** the live app's card shows `scorer-lora@v5` (or whatever you name it) as the model for most dimensions, with the comparison table in the report. Effort: 2-4 days if the GPU work goes well; there is real probability it does not (section 6.9).

### #285 Free-tier keys at several providers; fallback chain
- **Done:** OpenRouter is wired as the last hosted fallback (`hosted-openrouter`, `nvidia/nemotron-3.5-super-vl:free`; key limit 50 and about 20 requests a minute on the account, **a reserve, not a main road**); live pinned call and a forced fallback (hosted-gemini-flash -> hosted-default) recorded in `docs/report/evidence/final/outputs/openrouter-live-2026-12-05.txt`; data statement updated. Cerebras (needs a payment method), Mistral (the free plan trains on prompts, and the 2026-12-03 key answered 402) and GitHub Models were **deliberately not wired**.
- **Left:** a fallback onto OpenRouter as the *answering* model was covered by a component test but not forced live (Groq was answering). **Rotate the OpenRouter key** (section 9). The `tools` image on the cluster is a branch build: redeploy from main.
- **Ready for you to close** once the key is rotated.

### #287 Redo the held-out hand check: items 31 to 60
- **Asks:** a human decides items 31-60 of the held-out draft set, then the comparison reruns.
- **Command:** `uv run python -m finetune.review --reviewer taimoor --drafts jobs/finetune/data/drafts_heldout.jsonl --reviews-dir jobs/finetune/data/reviews_heldout`.
- **Left:** it needs a **person**. The reviewer name is recorded; Claude cannot sign as Taimoor and you should not attest for him. Either Taimoor does it, or you use `--reviewer bilal` and say so. The report must say whose judgement it is. Effort: about 90 minutes of reading.
## 5. The blockers, with dates and evidence, and why the rest moves to Bilal

This section answers one question honestly: **why can the remaining work not be finished from Taimoor's side?** Short answer: it needs a GPU and LLM capacity that
Taimoor's machine and free-tier accounts do not have, and every workaround that was tried failed for a reason outside the code. Taimoor asked on 2026-12-05 that the
project, the decisions and the submission pass to Bilal. Nothing here is a claim that Bilal's side is at fault, and nothing here hides that the product is incomplete.

### 5.1 No GPU on Taimoor's machine (VERIFIED)
12 cores, about 30 GB RAM, 192 GB disk, **no NVIDIA GPU** (`nvidia-smi` not found, 2026-12-05). The same machine hosts the whole kind cluster. CPU inference of small models was measured
and is unusable as a scorer: Qwen2.5-3B 42-74 s per score and it answered "no evidence" on prompts that contained evidence; Llama-3.2-3B 42 s; Qwen2.5-7B Q4 gave a sensible answer
but at 0.86 tokens/s under load (425 s for one score). A local timeout falls back to hosted, which worked as designed but means the fine-tuned model was never the one answering.

### 5.2 Kaggle GPU never started (VERIFIED, with an unexplained cause)
- Account `timi0x`. Phone verification and identity verification show **Verified** (screenshot of `kaggle.com/settings/account`, 2026-12-05 19:57 PKT), so the earlier "needs phone verification" theory is ruled out.
- Kernels ran on GPU until 2026-12-04 (`iv-serve` 2026-12-04 16:32, `idea-validator-finetune*` on 11-29). On 2026-12-05 the teacher kernel `timi0x/iv-v5-teacher` (T4 x2, dataset `timi0x/iv-v5-prompts`, 1,020 prompts)
  sat in `QUEUED` for **more than 8 hours** with 0 B output and no banner. **Even a trivial CPU-only script and a trivial notebook queued forever**, so it was not a T4 shortage.
  An earlier "Maximum batch GPU session count of 2 reached" was fixed by deleting stale kernels; that was not the cause this time.
- Not ruled out (never checked by a human): the weekly GPU quota (30 h), a hung session at `kaggle.com/work/sessions`, a platform incident. Taimoor was asked to look at `kaggle.com/work/sessions` and the Compute usage bar; no answer came back.
- The kernel is still queued as of this file. Kernel metadata: `docs/handover/scratch/kaggle_kernel-metadata.json`; its script is `jobs/finetune/v5/kaggle_teacher.py`. Nothing in the repository depends on it.

### 5.3 Colab free T4 is not a substitute (VERIFIED in this session)
The Colab tool was first denied by Claude's permission classifier, then allowed by Taimoor. The runtime attached (Tesla T4, 15 GB) and `vllm` + `Qwen/Qwen2.5-14B-Instruct-AWQ` loaded. Findings:
1. **The VM was recycled twice** at about the one-hour mark (uptime read 7 min and 15 min after the resets). Every reset deletes `/content`: uploads, the vLLM install and the teacher output. A Colab dialog ("You are connected to a GPU runtime, but not utilizing the GPU ... Change to a standard runtime") appears while vLLM is still installing; accepting it drops the GPU and the files. Always click "Continue with GPU".
2. **Throughput is too low:** the first batch (48 prompts x 4 outputs of up to 700 tokens, plus a relevance-judge pass) had not logged as finished about 30 minutes after the model loaded on the first VM (and not 7 minutes after on the second). At that rate 1,020 prompts is many hours, longer than a session lives.
3. **Getting data in is manual:** a public tunnel to serve the prompts was blocked by the classifier (it would expose a local folder) and Taimoor's Kaggle token was deliberately not pasted into a notebook cell. The files had to be dragged into Colab's Files panel by hand each time.
4. Net result: **no teacher data exists**. Conclusion: the free T4 can run a 7B teacher on a few hundred prompts, not the 14B plan, and a human must babysit it.

### 5.4 Hosted LLM quota is the daily limiter (VERIFIED by logs and 429s; limits as read 2026-12-03..05)
- **Groq:** 200k tokens/day **per model** (gpt-oss-120b, gpt-oss-20b, qwen3.8-27b), 8k tokens/min, qwen also 1k output tokens/min; three keys share one quota (adding keys adds nothing). Resets **05:00 PKT**.
- **Gemini:** a new key was 403 (free tier unavailable for that project); the old key: flash-lite 20 requests/day, 2.5-flash roughly 366 calls/day.
- **Z.ai:** only `glm-4.5-flash` works; one parallel call (HTTP 429 code 1302 beyond that); it spends 1.2-2.7k tokens thinking.
- **OpenRouter:** free `:free` models only, 50/day on the account here (the key endpoint says `limit 50`), about 20/min; the gemma-4 free ids answered 429 from a shared upstream pool, the nemotron id answered.
- **Mistral:** the free plan answered 402 and opts into training on prompts; **Cerebras:** needs a payment method for a $5 credit; **GitHub Models:** not tried. None of the three is wired, by your decision on #285.
- All of the above were **exhausted on the evening of 2026-12-05**, which is why the 10-validation back-to-back run, the two repeat runs, Discover, challenge (U8), approval (U4) and clarifying questions (U5) have no proof on the final tag.

### 5.5 The shape of the loss, in hours (ESTIMATE from the logs)
About 8 h of Kaggle queue, about 3 h of Colab setup/resets, repeated 10-20 min polling of quota and PR state, and several quota-exhausted validation attempts. None produced a model or a valid proof run.
The remaining GPU work (section 6) is a 1-3 day job even with a working 6 GB card; it cannot be started from a machine without one.

### 5.6 Process friction worth knowing (so you do not repeat it)
- **commitlint** enforces a 100-character header and 100-character body lines and a lower-case subject; merge-commit subjects must also be conventional. A push cannot be amended (no force-push), so a violation means a **new branch and a new PR** (this happened to #329, #335, #345 (-> #358) and #356 (-> #357)).
- The harness classifier blocked, correctly: self-approving PRs, force-push, pushing to another person's branch, a public tunnel to a local folder. Do not try to route around those; ask a human.
- Stale approvals are dismissed by every push; re-approval is needed after a sync.
- **Reported as done by Taimoor (no receipt in the repository):** the independent fresh-clone run on another machine, the GCR submission (by him and Bilal), rotation of the keys pasted into chat on 2026-12-03. Docs say "reported done", not "verified".
- **Not done by anyone:** the human spot-check of retrieval labels (waived by Taimoor, so the baseline is AI-reviewed), Taimoor's independent human label column, and a real screen-reader run (accessibility is asserted by tests only).
## 6. The fine-tuned model, end to end, on Bilal's Legion LOQ (RTX 4050 6 GB, 16 GB RAM, i7)

This is the work that could not be done from Taimoor's side (section 5). It is a plan with go/no-go gates, **not a promise**: nothing in 6.2 to 6.8 has been run on that laptop. Numbers are **ESTIMATE**s with their inputs shown.
It supersedes the earlier `docs/GPU_LAPTOP_RUNBOOK.md` where they differ (that file assumed the 1.5B student on the old v1 format and a 7B teacher already on Kaggle; neither survived).

### 6.1 Decide first: try, or state the limit
| Option | What it costs | What the report can say |
|---|---|---|
| **A. State the limit** (the report already does) | 0 hours | "Implemented, trained, compared and servable; not the live scorer; reasons: no GPU, free-tier GPU queues, v1 learned teacher defects (#277)". Row 9 of `MARKS_TABLE.md` stays PARTIAL. |
| **B. v5 pipeline, no live switch** | 1-2 days | Adds a fair held-out comparison on the new format with machine-verified labels; still PARTIAL unless it is served live. |
| **C. v5 pipeline and live local-first** | 2-4 days, with a real chance it fails the gate (6.9) | Row 9 and requirement M10 become DONE. |
Recommendation: **A for submission, B/C afterwards** unless you can give it two uninterrupted days now. A fine-tuned model that is worse than hosted behind the demo is worse than an honest limit.

### 6.2 Hardware reality (the part earlier plans glossed over)
- RTX 4050 **Laptop** GPU = **6 GB VRAM**, 192 GB/s memory bandwidth. Everything below is sized to 6 GB, not to a 16 GB T4.
- 16 GB RAM. Taimoor's cluster idled at about 10 GB used on a 30 GB machine with a browser and an IDE open. **The cluster alone can fit in 16 GB** (section 13: memory requests in the dev overlay sum to about 3.3 GB, so roughly 6-7 GB with kind, Calico and ingress, ESTIMATE) **if `llm-local` is scaled to 0**; **the cluster plus a training or teacher process will not fit** (WSL2's default cap is 50% of RAM, about 8 GB, unless you edit `.wslconfig`).
  Per-service memory is small (measured peaks 44-113 MiB; `kb` 1.27 GiB; `eval/results/resources-2026-12-01.json`), but Postgres, Redis, Qdrant, the reranker and Docker/kind overhead are not.
- **Therefore split the work (recommended):** the Legion is a **GPU workbench** (teacher generation, QLoRA training, GGUF export, held-out benchmark) with the cluster **stopped** (`kind delete cluster` or just not started). The cluster, the KB and the validation proof stay on Taimoor's machine
  (or on yours, in a separate session, sequentially). Move artifacts as files: prompts in, adapter/GGUF out (GitHub release assets worked before: `scorer-lora-v1-provisional`).
- On Windows use **WSL2 Ubuntu** with the NVIDIA CUDA-on-WSL driver (`nvidia-smi` must work inside WSL). Docker Desktop with the WSL2 backend only if you also run the cluster. **UNTESTED** on your machine.

### 6.3 Inputs you need (and where they are)
| Input | Status |
|---|---|
| `jobs/finetune/v5/{build_prompts,collect_v5,verify_v5,kaggle_teacher,kaggle_train}.py` | in this PR (they were never on main) |
| `prompts/scorer@v5.md` (the facts+assessment prompt, merged #342) | on main |
| The 1,020 teacher prompts (170 ideas x 6 dimensions) and `judge.json` (relevance@v2 templates) | **not in git**; ask Taimoor for `~/Desktop/colab-upload/p.jsonl.gz` (3.2 MB, sha256 `c1b59689cedea91260558161ad4086074fe9ca03f86223536ad77ea7e41ec20f`) or regenerate (6.4). `judge.json` is in `docs/handover/scratch/`. |
| Idea texts for training | **regenerate or reconsider** (provenance warning in 3.5). Must not include the 74 labelled ideas or the 26 dev ideas. |
| A running KB (only to regenerate prompts) | the cluster with `make seed`; `collect_v5.py` runs *inside* the orchestrator pod and calls the real query plan |

### 6.4 Phase 1: data (hours, mostly waiting)
1. Ideas: 150-250 one-sentence student-project ideas, split by idea into train and held-out (about 80/20). Do **not** reuse `eval/labelled/` or `eval/dev/`. The earlier generator (not committed) asked `hosted-cheap` to rewrite a request card into one sentence starting with "A"/"An", 25-260 chars. Recreate it, or write ideas by hand from KB gaps.
2. `kubectl -n idea-validator exec -i deploy/orchestrator -- sh -c 'cat > /tmp/ideas_all.json' < ideas.json` then `kubectl ... exec -i deploy/orchestrator -- python - < jobs/finetune/v5/collect_v5.py` (set `OUT=` to choose the output path; the one-line change is in this PR). It runs the production query plan over the live KB and the analyst features; **no model is called**.
3. `uv run python jobs/finetune/v5/build_prompts.py collected.jsonl prompts.jsonl` renders the **exact** prompts the live scorer sends, using the scorer's own `PromptBuilder`. A dimension with no evidence is skipped (the validators abstain without a model call).
Gate G1: at least 150 ideas, each dimension with evidence in a sensible share of ideas (risk will be the thinnest: only 14 policy pages feed it).

### 6.5 Phase 2: teacher data (the slow, quality-limiting step)
The 14B-AWQ teacher of the Kaggle plan **does not fit** a 6 GB card (about 9-10 GB for weights plus KV). Options, best first:
1. **A paid hosted teacher for one day** (`hosted-default` = gpt-oss-120b through M5, or `hosted-gemini-flash`): 1,020 prompts x about 3.5k input tokens = 3.6M input tokens plus about 0.3M output tokens per sample. At the list prices in `config/llm.yaml` (0.15 / 0.60 USD per million) that is about **1 USD per pass** (ESTIMATE). The free tiers cannot carry it (200k tokens/day per Groq model). Best quality, 1-2 hours.
2. **Local Qwen2.5-7B-Instruct Q4_K_M on the 4050** with llama.cpp: weights about 4.7 GB, KV at 4.6k context about 0.26 GB (28 layers, 4 KV heads, 128 dim: 57 KB/token), so it fits with `-c 4608 --parallel 1` and nothing else on the GPU. Decode about 25-40 tokens/s (ESTIMATE from 192 GB/s / 4.7 GB), prefill 3.5k tokens a few seconds. One greedy answer plus one sample plus the relevance-judge pass per prompt is about 40 s, so **600 prompts take about 7 hours** (ESTIMATE). Unattended overnight is fine; a 7B teacher is the same class that produced the old 65%-failing labels, so expect a low yield at the verifier.
3. The Kaggle/Colab 14B plan: only if a GPU session actually starts (section 5).
Run the teacher logic in `jobs/finetune/v5/kaggle_teacher.py` (vLLM) or a thin llama.cpp/OpenAI-client loop; the output contract is `{pid, cands:[{text, answer, judge}]}` per prompt and is what `verify_v5.py` reads.
```
# local teacher server (UNTESTED on this card)
./build/bin/llama-server -m Qwen2.5-7B-Instruct-Q4_K_M.gguf --host 127.0.0.1 --port 8080 -ngl 99 -c 4608 --parallel 1 --jinja
```
Gate G2: at least 60% of prompts return parseable JSON. If not, change teacher, not threshold.

### 6.6 Phase 3: verify (minutes) - the step that protects you from #277
`uv run python jobs/finetune/v5/verify_v5.py prompts.jsonl teacher_out.jsonl out_dir --max-rows N`. A sampled answer becomes a label only if it passes the critic's own checks (quotes are exact substrings of the cited card, names/numbers grounded, relevance judge accepted every quote) **and** has the shape the live scorer expects; among passing answers the one closest to the others' mean is kept; an abstention is kept only if most samples abstain; splits are **by idea**. Labels are machine-verified, **not human**.
Gate G3: at least **500 verified rows**, abstentions at most about 40% (a student trained on mostly abstentions learns to abstain), and a **hand check of at least 60 rows by a person** before any claim says "hand-checked". Record who checked (`python -m finetune.review --reviewer bilal`).

### 6.7 Phase 4: train (QLoRA on 6 GB)
Start from `jobs/finetune/v5/kaggle_train.py` (fp16 LoRA r16/alpha32 on all attention and MLP projections, 2 epochs, lr 2e-4, loss on assistant tokens only, `MAX_LEN 4608`, `torchao` uninstalled because it crashed the first Kaggle run) and change for 6 GB:
- Load the base `Qwen/Qwen2.5-1.5B-Instruct` in **4-bit NF4 (bitsandbytes)** with fp16 compute; `per_device_train_batch_size=1`, `gradient_accumulation_steps=8`, gradient checkpointing on.
- **The silent killer is the logits tensor**: vocabulary 151,936 x 4,608 tokens x 2 bytes is 1.4 GB, 2.8 GB when the loss upcasts to fp32. Only the answer tokens (about 300 at the end of the sequence) need logits: pass `logits_to_keep=<answer_len+1>` (transformers 4.45+) or apply `lm_head` yourself to the sliced hidden states. This is the difference between fitting and OOM (ESTIMATE; verify by watching `nvidia-smi`).
- If it still OOMs: cut `MAX_LEN` to 3,584 by lowering the number of quotes per dimension in `build_prompts.py` (that changes the prompt, which is a **rule change under your freeze**, so only for a model you intend to evaluate separately).
- Time ESTIMATE: about 600 verified rows x 2 epochs x 3.8k tokens = 4.6M tokens; at 1.5-2.5k tokens/s that is **35-50 minutes**.
- Pin versions: `transformers>=4.56,<5`, `peft>=0.17`, `accelerate>=1.10`, `bitsandbytes`, CUDA torch; `pip uninstall -y torchao`.
Gate G4: training loss falls, no NaNs, adapter saved; a 20-row smoke inference returns valid JSON for at least 90%.

### 6.8 Phase 5: export, evaluate, decide
1. `jobs/finetune/README.md`: `finetune.export` (merge, convert, quantise to Q4_K_M with llama.cpp), `finetune.bench`, `finetune.compare`. The earlier export (`jobs/finetune/runs/real_serving.json`) gave a 986 MB Q4_K_M GGUF; CPU 4-thread latency p50 25.6 s, p95 33.8 s, RSS about 2 GB **on the old short prompts**. v5 prompts are about 3.5k tokens, so CPU prefill dominates: expect **40-90 s per score on 4 CPU threads** (ESTIMATE; measure it).
2. Compare **three models on the held-out ideas**: base Qwen2.5-1.5B, fine-tuned v5, hosted (`hosted-default` on a paid or fresh quota). Metrics: valid JSON, real evidence ids, **claim survival through M12** (the critic), relevance-judge acceptance, scored share, agreement with the verified consensus, **agreement with a human hand-check**, latency.
   **Contrarian warning:** the v1 "win" in `REPORT.md` (MAE 0.55 vs hosted 1.12 on 60 held-out rows) is agreement with the *teacher's drafts that Taimoor accepted unchanged*; it measures imitation, not correctness. Do not repeat that claim for v5 without a human column.
3. **Gate G5 (my proposal, change it if you disagree):** valid JSON and real-id rates at least 0.98; claim survival at least that of hosted on the same prompts; scored share within 5 points of hosted; human-agreement MAE not worse than hosted; at most 20% of calls falling back to hosted in 10 back-to-back local-first validations; one validation under 3 minutes on the serving hardware. Fail any, and the live scorer stays hosted.

### 6.9 Serving it live (only if G5 passes; this is issue #281)
- The code path exists (`services/scorer/.../scoring.py`): local first, retry once on invalid output, hosted fallback, and a hosted re-ask when a local answer's reason is not grounded in its own quotes. Env: `LOCAL_LLM_URL`, `LOCAL_MODEL_NAME` (the name stored on every score), `LOCAL_TIMEOUT_S`.
- Where to host it: **in-cluster CPU `llm-local`** is the spec's "own container" and is what the report describes; at 40-90 s per score and `-np 6` a validation takes roughly 1-2 minutes (ESTIMATE). **Or on the host GPU** (`llama-server -ngl 99`), pointed at by an `llm-local` Service/Endpoints with a NetworkPolicy egress rule; separate overlay `k8s/overlays/gpu-host/` so `gen_k8s.py` drift tests stay green (design in the old runbook, UNTESTED).
- Changing which model is live is **not** a rule/threshold/gate/prompt change, but it changes every verdict, so it needs your explicit decision and a re-run of the proof (section 7).

### 6.10 Honest odds and failure modes
1. Teacher yield: the old 7B teacher's labels were 35% usable on a hand check. If verify_v5 keeps under about 300 rows, there is not enough to train on; change teacher (6.5 option 1) before anything else.
2. A 1.5B student may not reproduce verbatim quotes reliably; the verifier and G5 exist to catch that.
3. The binding constraint on the *product* is evidence (section 3.4), not the scorer's model. A perfect local scorer on evidence-poor ideas still abstains. Do not let the fine-tune consume the days that the proof needs.
4. Time: the proof run (section 7) needs hosted quota (after 05:00 PKT) or a local model; the GPU work competes with it for the same days.
## 7. The proof run (what turns "unconfirmed" into a result), step by step

Your rule (#279, binding): **a GO or PIVOT counts as a result only after two repeat runs on one pinned model and a hand read of every quote; otherwise it is labelled unconfirmed.** None of this has been run on the final image.
Nothing here changes a rule, threshold, gate or prompt.

### 7.1 Preconditions
1. **Quota.** Hosted capacity returns at **05:00 PKT** (Groq per-model daily caps). One validation is about 15k tokens, so one pinned Groq model carries about 10 validations a day; plan **one model per run** (below) and spread over models, or use a paid key for a day (a few dollars; never in chat; `.env` then `make secrets` then restart `tools`).
2. **Final image.** The cluster runs a mixed tag (section 3.2). Build and deploy a clean main tip: `make images TAG=$(git rev-parse --short origin/main)` then `scripts/deploy.sh <tag>` then **re-suspend `ingest-raw`**. The docker build cache was pruned on 2026-12-05, so the first build is slow (budget about an hour and 25 GB). Revert the experimental local scorer first (section 3.3).
3. **Health:** `make smoke`, `kubectl -n idea-validator get deploy` (14 ready), KB count (about 2,850), `curl http://127.0.0.1/api/health`.

### 7.2 Pin one model for a run
A run is only valid if every dimension was answered by the model you name. The dev harness (`eval/dev/baseline.py`) marks a row `error: other_model` when any dimension was answered by a fallback and **excludes it from every count**; keep that.
- Pin: `kubectl -n idea-validator set env deploy/scorer MODEL_NAME=<alias>` and stop it falling back (the setting is `allow_fallback` in `services/scorer/src/svc_scorer/config.py`; confirm the env name before relying on it), and set the critic judge the same way (`LLM_JUDGE_MODEL` on `critic`; default `hosted-cheap`).
  Aliases: `hosted-default` (gpt-oss-120b), `hosted-cheap` (gpt-oss-20b), `hosted-qwen` (qwen3.8-27b), `hosted-gemini-flash`, `hosted-openrouter`, `hosted-zai`. **Restore the env afterwards** (`MODEL_NAME=hosted-default`), or a redeploy does it.
- Name the pin in the harness header: `EVAL_SCORER_MODEL=<alias>` (the scripts in `docs/handover/scratch/` show the whole environment: `EVAL_USER`, `EVAL_PASSWORD` read from `app-secrets`, `EVAL_IMAGE_TAG`, `GATEWAY_URL=http://127.0.0.1/api`).
- Run: `uv run python eval/dev/baseline.py --ideas <file.jsonl> --out <name>.json` (writes `<name>.rows.jsonl` as it goes and resumes after a quota stop). The harness signs in per idea because the token expires after 3,600 s.

### 7.3 Which ideas, in which order
1. **The 10 back-to-back validations:** `docs/handover/scratch/ideas10.jsonl` = D001, D003, D005, D006, D008, D010, D013, D016, D021, D022 of `eval/dev/ideas.jsonl`. Script `run10_back_to_back.sh`. Success = 10 `ok` rows, zero `other_model`.
2. **The candidates for a GO/PIVOT:** D021 (GO on a branch build), D008 and D022 (PIVOT). Run each **twice on one pinned model** (`run_pinned_repeat_template.sh`), then compare: same verdict, same scored dimensions, similar scores.
3. **Hand read every quote** behind every scored dimension of any GO/PIVOT: open the card JSON, for each score read the quote and the claim, and mark supported / not supported. The earlier hand read found 20 of 28 supported; the failures were **absence claims** (D002, D024 competition 4.5 "no direct competitor" with an unrelated or similar-tool quote; D019 risk 5.0) and low-information quotes ("Hey gang, Moe here."). Keep a table: idea, dimension, score, quote, verdict, reason.
4. **Features with no live proof yet** (each needs a card and a browser; screenshots into `docs/report/evidence/final/screens/`): Discover (U2; it failed on a92f244 with HTTP 429 and a 250k-token budget overrun at 300k, budget `discover.max_tokens` is in `config/budgets.yaml`), approval of an expensive deep search (U4), clarifying questions (U5), challenge a claim (U8: the button exists only on a settled card with a scored claim).
5. **Record** a pass/fail row per item in `docs/report/evidence/final/INDEX.md` and fix the tag at its top.

### 7.4 What to write when it does not work
If the repeat disagrees (a GO becomes a PIVOT or INSUFFICIENT), that is the finding: write it. The report already says "unconfirmed, likely over-generous" and lists absence claims as a **known limit decided with you** (accepted with any quote; no new rule before submission). Do not remove that sentence unless the proof removes the cause.

### 7.5 The 74-idea tuning run (#259)
Separate and larger: 74 x about 15k tokens = 1.1M tokens. `docs/TUNING_RUNBOOK.md` Option B (`--concurrency 1`, `--resume`, one batch a day) or a paid key for a day. `make tune` refuses AI labels. The thresholds proposal in ADR-013 (T_go 80 / T_no 55) is **not applied** and stays unapplied under your freeze.
## 8. Submission checklist (assumed 2026-12-06; confirm the real deadline in the course portal)

Tick against the repository, not against memory. Items marked R are **reported done by Taimoor** with no receipt.

| # | Item | State | What to do |
|---|---|---|---|
| 1 | Repository with README that starts the system | PARTIAL | `README.md`, `docs/FRESH_CLONE_TEST.md`, `scripts/fresh_clone_check.sh`; fresh clone of the #330 branch passed (`docs/report/evidence/final/outputs/fresh-clone-pr330-branch.txt`); an independent run on another machine is **R**. Re-run on the final main. |
| 2 | Report, at most 10 pages | DONE | `docs/report/REPORT.pdf` 10 pages (rebuilt by `scripts/build_report_pdf.py`; it exits 1 over 10 pages). Rebuild after **any** `REPORT.md` change and recheck `pdfinfo`. Figures not re-measured on the final system are labelled. |
| 3 | 22 screenshots with captions | DONE | `docs/screenshots/`, `CHECKLIST.md`. Some show abstention under load (13, 16, 17); a signed-in Jenkins page capture is open (6, 7 are console summaries). |
| 4 | AI-usage log | DONE | `docs/ai-usage-log.md`, one row per AI-assisted change; add a row for this PR. |
| 5 | At least 3 ADRs | DONE | `docs/decisions/` (ADR-017 newest). |
| 6 | Signed contribution table | PARTIAL | `docs/contribution.md` regenerated 2026-12-05; **typed names, real signatures still to be added by the members**. |
| 7 | GCR submission | R | reported done by Taimoor and Bilal |
| 8 | Key rotation | R | reported done for the 2026-12-03 keys; **the 2026-12-05 OpenRouter key is not rotated** (section 9) |
| 9 | CI green on main | VERIFY | GitHub Actions required checks: commitlint, lint-type, unit, integration, ui, manifests, retrieval-gate, registry |
| 10 | Jenkins run on the final tag | NOT DONE | last green run 44 (2026-11-29) on a local deploy branch; Eval stage skipped by its `when`. Not required if you state it. |
| 11 | Honest numbers in the report | CHECK | every figure has a date and a tag; GO/PIVOT "unconfirmed" unless section 7 passed |

### 8.1 The grading rubric is not in the repository
`docs/source/Project.pdf` and `Project_Guide.pdf` give requirements but **no mark weights**; `MARKS_TABLE.md` therefore invents none. If the course publishes a rubric, map it to `MARKS_TABLE.md` rows. The weakest rows, in order: **3** (a real GO/PIVOT on live data), **9** (fine-tuned model live), **8** (valid before/after tuning on 74 labelled ideas), **5/7** (AI-assisted labels, no human spot-check), **14** (accessibility asserted by tests, no screen reader).

### 8.2 If you have only a few hours
In order of value per hour: (1) revert the experimental scorer (3.3); (2) after 05:00 PKT run the 10 back-to-back validations on a clean tag; (3) the two repeat runs and hand read for D021/D008/D022; (4) refresh `INDEX.md`, `PROGRESS.md`, `MARKS_TABLE.md` row 10 and rebuild the PDF; (5) rotate the OpenRouter key; (6) sign `docs/contribution.md`. Skip the fine-tune; the report already states it as a limit.
## 9. Credentials, exposure and data hygiene (names only; no value is in this PR)

### 9.1 Where secrets live
- **Cluster Secret `app-secrets`** (namespace `idea-validator`), created by `make secrets` from the git-ignored `.env`. Key names present: `ADMIN_TOKEN`, `DATABASE_URL`, `EVAL_USER`, `EVAL_PASSWORD`, `GEMINI_API_KEY`, `GITHUB_TOKEN` (the 2026-12-05 audits say the cluster has no working GitHub token), `GROQ_API_KEY`, `INGEST_TOKEN`, `INTERNAL_TOKEN`, `JWT_SECRET`, `PRODUCTHUNT_TOKEN`, `ZAI_API_KEY`, `OPENROUTER_API_KEY` (added 2026-12-05), Postgres and Redis credentials. Check names only: `kubectl -n idea-validator get secret app-secrets -o json | jq -r '.data|keys[]'`.
- **`.env`** at `~/Desktop/idea-validator/.env` on Taimoor's laptop (mode 600, git-ignored). **It does not move with this PR.** You create your own with `make dev-env` and your own provider keys; `docs/provider-keys.md` says which are optional (an empty key switches that alias off).
- Kaggle credentials (`timi0x`) and GitHub CLI auth for `T361` are on Taimoor's machine only. Create your own Kaggle/Colab accounts if you use them; do not ask for his tokens.

### 9.2 What is exposed and must be rotated (the first item is new today)
| Secret | Where it leaked | State |
|---|---|---|
| **OpenRouter API key (created 2026-12-05)** | pasted in the chat with Claude (and its prefix/suffix visible in a screenshot of the provider's key page); also in `app-secrets` and `.env` | **NOT rotated. Rotate now** at `openrouter.ai/workspaces/default/keys`, then `.env`, `make secrets`, `kubectl -n idea-validator rollout restart deploy/tools`. |
| Groq x3, Z.ai, Mistral, Gemini keys | pasted in chat 2026-12-03 | **R**: rotated by Taimoor; the cluster Secret may still hold the old values; if a hosted call answers 401, that is why |
| Kaggle token, GitHub token | pasted in chat 2026-11-27/28 | rotate if not already (no receipt) |
Rules that held through the whole project: never write a key into git, an issue, a PR, a log or a screenshot; one account per provider; no second accounts to dodge a limit.

### 9.3 Data hygiene
- Cards are masked (home paths, phones, e-mails): `data/snapshots/README.md`, hygiene tests in CI. A new snapshot failed hygiene once and had to be re-scrubbed (17 cards, 1 policy passage dropped): any corpus change needs the hygiene tests green.
- Third parties receive idea text and public evidence quotes (Groq, Z.ai/Zhipu, Google, OpenRouter's free-model hosts); user id and e-mail are never put in a prompt; free-tier providers may log or train on prompts. The data statement is in `docs/report/REPORT.md` (updated for OpenRouter in #358).
- Per-host licence and robots record: `docs/data-sources.md`. Reddit (forbids scraping and AI training use), Product Hunt (Cloudflare challenge), Lobsters (robots) are **off**. Stack Exchange content is CC BY-SA; attribution is carried in the card records.
- Scratch left on Taimoor's machine: the Colab notebook "scratchpad" holds the uploaded teacher prompts (public-source evidence text); Kaggle dataset `timi0x/iv-v5-prompts` (private) holds the same. Delete them if you do not want them.

### 9.4 Security posture of the deployed system
`docs/harness/13_SECURITY.md` and `ADR-015` (accepted dev-cluster limits: no TLS on the dev ingress, a shared internal token, a lockout trade-off, no per-user quota beyond the new admission limit). Verified: only M5 reaches the internet (`make netpol-test` with a negative control), SSRF and ReDoS review rounds merged, injection rails on input and claims. Known gap kept honest in the report: the sanitiser handled letter-spaced injection only after a late fix (#278 closed), and **no one has run a penetration test**.
## 10. The contrarian audit: what a strict grader, or I, would attack

Written to be unfair on purpose. Each item says what is true, what is only claimed, and what would close it.

1. **The product mostly refuses to decide.** On main's tag the visible outputs are `INSUFFICIENT_EVIDENCE` and `NO-GO`. A grader who types three ideas will probably see abstentions. Hard rule 2 (evidence or abstain) is correct, and it makes the product safe and, today, close to inert on non-developer ideas. *Close it:* the proof run (7); in the report keep the one-sentence honest framing.
2. **The corpus cannot support the headline dimensions.** 6 complaint cards of 2,836; demand evidence for 0 of 26 dev ideas; 65% of Hacker News cards are title-only; Stack Exchange cards are programming Q&A. Rejecting softwarerecs (D) was defensible and left this unsolved. *Close it:* a data task (#268), not a code task.
3. **"Unconfirmed GO/PIVOT" may be a false GO.** Absence claims ("no competitor", "no concern") pass with any quote. Whether D021's GO is real is exactly what the hand read must decide: its risk 5.0 cites a policy passage, and the earlier hand read found other absence-type scores unsupported (D002, D024 competition; D019 risk). A tool that says GO to a student on a non-claim is the worst failure mode of the product, worse than abstaining. *Close it:* the hand read in section 7; a rule change is excluded by your freeze, so say "known limit".
4. **Metrics rest on weak labels.** The 74 verdict labels are Bilal's alone; the second labeller is an AI (agreement 0.446, kappa 0.268); the retrieval labels are AI-reviewed with no human spot-check; the held-out comparison's labels were teacher drafts accepted in one go (60 accepts recorded seconds apart: an attestation, not a review). Any "agreement" or "MAE" is agreement with those. *Close it:* #287 plus honest wording everywhere.
5. **The fine-tune "win" is circular.** v1 beat hosted on held-out rows because it imitates the teacher's drafts. It also learned the teacher's defects (#277). It is not the live scorer. The report says so; keep it that way unless v5 passes G5 with a human column.
6. **The system depends on free tiers.** A validation is 15k tokens against 200k/day per model; admission limit 3; OpenRouter is a 50/day reserve. A live demo can fail on quota, and did all evening of 2026-12-05. There is no paid fallback. *Close it:* a paid key for demo day (a few dollars) is the cheapest reliability you can buy.
7. **The deployed system is not main.** Mixed image tags (`e2833c3` plus `tools` `93c694f`), a ConfigMap built from a branch, and a local-first scorer set by `kubectl set env` that is in no file. Jenkins polls a **local** branch, not main; the last green Jenkins run is from 2026-11-29. A grader comparing the repo with the cluster will find drift. *Close it:* redeploy one clean tag (7.1) and record it.
8. **Documentation drift.** Section 3.6 lists five contradictions I found in an hour. There are probably more. Method to find them: for every number or status word in `MARKS_TABLE.md`, `PROGRESS.md`, `REPORT.md` and `INDEX.md`, grep the code or rerun the command.
9. **The 10-page limit is at its ceiling** ("no room left" in the report). Any added sentence pushes it to 11 pages; `build_report_pdf.py` exits 1. Cut before you add (this happened twice in #358).
10. **Accessibility and UX are asserted by tests, not by users.** 314 UI tests, no screen reader run, no real layman session since 2026-11-29. Three of four INSUFFICIENT_EVIDENCE cause screenshots are rendered from fixtures, not from live cards.
11. **Scope versus team size.** 14 services, a kind cluster, Jenkins, GitHub Actions, a fine-tuning pipeline: for two students. The operational surface (disk fills, build caches, Calico, inotify limits) cost many hours. Do not add services.
12. **Process hygiene.** Approvals are dismissed on every push; commitlint failures forced four replacement PRs; Taimoor's PRs were reviewed only by Bilal and vice versa; AI wrote most code (the log is per PR, not per line). The contribution table is generated from git and still lacks real signatures.
13. **Privacy and licence exposure:** Stack Exchange CC BY-SA, GitHub and HN terms are recorded per host, but the v5 training ideas were derived from softwarerecs cards you rejected (3.5). Decide, do not discover it at the viva.
14. **A leaked key today** (section 9) in a project whose security section claims "no secrets in chat".

### What I would do in your position
1. Revert the experimental scorer, rotate the key, redeploy a clean tag. 2. Buy one day of paid LLM capacity. 3. Run the proof and hand read. 4. Fix the five stale documents and rebuild the PDF. 5. Only then touch the fine-tune, as a documented experiment with gates, not as a promise.
## 11. Working agreements and tooling gotchas (each one cost hours)

### Git and GitHub
- Conventional commits; **subject lower-case, header at most 100 characters, every body line at most 100** (commitlint also rejects a subject that begins with an acronym like "M5" and a merge-commit subject that is not conventional). Check before pushing: `git log -1 --format=%B | awk 'length>100'`. A pushed bad commit cannot be amended (no force-push): new branch, new PR.
- Merge commits only (no rebase: a rebase silently dropped a hand-resolved merge once). Never `--admin`. Never push to `main`. Sync a PR branch with `git merge origin/main`.
- Every push dismisses approvals; say so in the PR. Trailer on commits and PR bodies as the repository's `.github/pull_request_template.md` and `docs/ai-usage-log.md` expect; add a log row per AI-assisted PR.
- `gh`: Taimoor's account is `T361`, yours is `IfBilal`. `unset GH_TOKEN` before `gh auth switch`. Never print a token. PR bodies with backticks: write the body to a file and use `--body-file` (shell quoting mangled them).
- A Claude subagent finding is a hypothesis: reproduce it before acting (3 of 14 were overstated and 1 refuted in the 2026-11-29 audit). Verify every PR in a clean worktree with real exit codes (`make lint; echo $?`; a pipe to `tail` hides failures).

### The cluster
- `export KUBECONFIG=...` first (`kind get kubeconfig --name idea-validator`); on Taimoor's machine plain `kubectl` hits k3s.
- **Disk:** Docker build cache is the thing that fills it (7.8 GB cache, 66 GB of volumes seen). `docker builder prune -af` and remove old worktrees. Below about 2 GB free, Jenkins builds and image builds fail in confusing ways.
- `scripts/deploy.sh <tag>` applies config **from your working tree**: a branch with a different `config/` silently changes the live cluster. Always deploy from a clean main checkout. After it: re-suspend `ingest-raw`, and re-apply any env you set by hand (it resets them).
- Images are tagged by commit SHA; an all-digit short SHA once broke a tag (fixed in #123). Mixed tags across services caused "verdict not saved (422)" through profile image drift; deploy all services at one tag.
- Never `pkill -f` (it kills your own shell): `fuser -k PORT/tcp` or kill by PID. Vite preview/dev servers auto-increment ports when one is taken, so check which build you are really looking at (a stale preview on the same port gave me an old UI twice).
- Calico and kind need `sysctl fs.inotify.max_user_instances=512` (runtime only unless written to `/etc/sysctl.d/`).

### Evaluation
- Never run the dev harness on the 74 labelled ideas and never train on them. One run on one pinned model; `other_model` rows are errors. The sign-in token expires after 3,600 s (the harness signs in per idea).
- A free-tier validation at `--concurrency` above 1 makes the scorers wait on token pacing, time out and abstain, and spends the day's tokens for nothing.
- Playwright screenshots through the MCP tool can only be saved under its allowed root (the project directory on Taimoor's machine); save there, then move into `docs/report/evidence/final/screens/`.
- Reasoning models spend `max_tokens` on thinking (gpt-oss needs at least 400, the scorer asks 800; Z.ai `glm-4.5-flash` needs 4096).

### Things the harness will refuse (and you should not try to route around)
Self-approval, force-push or deleting remote branches, pushing to a colleague's branch, a public tunnel to a local folder, pasting credentials into a third-party notebook, running the Colab connection without an explicit human allow. Ask a human instead.
## 12. Appendices

### A. Decisions only you can make (checklist)
1. Live scorer today: revert the v1 local-first experiment (recommended) or evaluate it? (3.3)
2. Fine-tune: A, B or C? (6.1)
3. Pay for one day of LLM capacity? (7.1, 10.6)
4. Provenance of the v5 training ideas (softwarerecs-derived): accept, or regenerate? (3.5)
5. Who does the hand checks (#287, the 60-row v5 check, the quote reading): Taimoor, you, or both, with names recorded.
6. Close #274 and #285 (ready); re-scope #268, #269, #272 as measured limits; keep #259, #277, #281, #287, #279 open until the proof and the model decision.
7. Lift the freeze for any rule change (#269 queries, #272 effort), or keep it through submission.
8. Reassign all ten open issues to yourself (they are still assigned to T361).

### B. What is in `docs/handover/scratch/`
| File | What it is |
|---|---|
| `run_baseline_template.sh` | harness runner template (reads `EVAL_USER/PASSWORD` from `app-secrets`; paths are Taimoor's: edit `cd` and `--ideas/--out`) |
| `run10_back_to_back.sh`, `ideas10.jsonl` | the 10-idea back-to-back run (D001, D003, D005, D006, D008, D010, D013, D016, D021, D022) |
| `run_pinned_repeat_template.sh` | one pinned-model repeat run |
| `llm_proxy_call_check.py` | one call through M5 `/llm` inside the `tools` pod: `python call.py <alias> <allow_fallback 0|1>`; prints `alias, provider, model, fallback_from`; used for the OpenRouter live call and the forced fallback |
| `judge.json` | the relevance@v2 templates the teacher script needs |
| `kaggle_kernel-metadata.json` | metadata of the Kaggle job that never started (its script is `jobs/finetune/v5/kaggle_teacher.py`) |
Not saved here (volatile, on Taimoor's `/tmp/claude-1000`, deliberately not committed): collected evidence (`v5/collected_*.jsonl`, 70 MB), `prompts.jsonl` (22 MB), the Colab teacher variant (the Kaggle script with `/content` paths), screenshots from the Colab session.

### C. Timeline of the last 24 hours (PKT, 2026-12-05 unless stated)
- Morning: free-tier quotas (reset 05:00 PKT) are spent again within hours; a validation on the final tag ends `scorer_error`; Groq, Gemini and Z.ai exhausted by evening.
- Day: Bilal merges #330-#357 in a stream (policy source, accessibility, critic rule, confidence analysis, admission limit, latency, truthfulness); #353 filed and fixed (#357, merged 14:27 UTC).
- ~11:30: Kaggle teacher kernel queued (re-pushed at 17:31 with the final dataset); never starts. Extra ping kernels (GPU, CPU script, CPU notebook) queue too and are deleted.
- ~19:30: OpenRouter key created; #345 trimmed to one provider and re-submitted (#358); Bilal approves at 15:07 UTC after two fixes (sources allow-list, PDF).
- ~20:00-22:00: Colab T4 attached; teacher launched twice; VM recycled twice; stopped.
- ~22:50: scorer switched to local-first on the v1 GGUF as an experiment; run killed on "pause everything".
- ~23:00: freeze. This handover is written.

### D. Command cheat sheet
```
export KUBECONFIG=/tmp/kc-iv; kind get kubeconfig --name idea-validator > $KUBECONFIG
kubectl -n idea-validator get deploy                                          # 14 ready?
kubectl -n idea-validator get cronjob ingest-raw -o jsonpath='{.spec.suspend}' # must be true
kubectl -n idea-validator patch cronjob ingest-raw -p '{"spec":{"suspend":true}}'
kubectl -n idea-validator exec deploy/tools -- python /tmp/call.py hosted-openrouter 0   # after copying llm_proxy_call_check.py
make test-verdict && make test-retrieval && make smoke && make netpol-test
python3 scripts/check_registry.py            # registry ok?  (--update registers new versions)
python3 scripts/build_report_pdf.py          # exit 1 if over 10 pages
```

### E. Glossary of issue and PR numbers used above
#279 master plan; #259 invalid tuning runs; #268 corpus; #269 queries; #272 effort estimate; #274 why insufficient; #277 teacher defects; #281 local-first scorer; #285 provider keys; #287 held-out hand check;
#331 policy source (closed) -> #336; #332 softwarerecs (closed, tried and rejected) -> #338, #343; #345 provider chain (closed) -> #358; #348 admission; #353 gate wording -> #357.

## 13. Hosting the whole cluster yourself on the Legion (Taimoor's laptop does not have to stay on)

Everything the system needs is in the repository. **Nothing about the cluster is unique to Taimoor's machine except secrets, the live LLM quota state and the one hand-set scorer env (3.3).** You can rebuild it from a clean clone.
Status of this section: the 3-node recipe is **VERIFIED** on Taimoor's laptop (Linux, 30 GB RAM, Docker, kind); everything specific to your machine (WSL2, one node, 16 GB) is **UNTESTED**.

### 13.1 Will it fit in 16 GB? (ESTIMATE from `kubectl kustomize k8s/overlays/dev`, computed 2026-12-05)
| Item | Number |
|---|---|
| Pods in the dev overlay | one replica each; memory **requests sum to about 3.3 GB**, CPU requests about 3.4 cores |
| Memory **limits** sum (worst case) | about 13.2 GB, of which `llm-local` 4 GB and `kb` 2 GB |
| Measured peaks (`eval/results/resources-2026-12-01.json`) | most services 44-113 MiB; `kb` 1.27 GiB while reranking (it uses its whole 4-CPU quota then); Postgres, Redis, Qdrant not in that file |
| kind node(s), Calico, ingress-nginx, metrics-server, registry | roughly 1.5-2.5 GB more (UNMEASURED) |
| **Working set, `llm-local` scaled to 0** | about **6-7 GB** |
So the cluster fits in 16 GB if you give WSL2 about 11 GB (`%UserProfile%\.wslconfig`: `[wsl2]` `memory=11GB` `swap=8GB` `processors=8`) and **scale `llm-local` to 0** (it is a CPU llama.cpp server that only matters if you test the local model).
It will **not** share the machine with a training or teacher job: stop the cluster first (`docker stop $(docker ps -q)` or `kind delete cluster`) when you use the GPU, and vice versa.

### 13.2 Prerequisites (pinned by `scripts/k8s_up.sh`)
Windows 11 + **WSL2 Ubuntu 22.04/24.04** (cluster commands run inside WSL), Docker (Docker Desktop with the WSL2 backend, or Docker Engine inside WSL), `kind`, `kubectl`, `kustomize`, `uv`, Python 3.12, Node 20+, `git`, `gh`.
Pinned versions: kind node `kindest/node:v1.31.4`, Calico `v3.29.1`, ingress-nginx `controller-v1.12.0`, metrics-server `v0.7.2`, registry `registry:2.8.3`. Free host ports **80, 443 and 5001** (a Windows service on port 80, such as IIS, will break the ingress).
Do not install the k3s `kubectl`; always `export KUBECONFIG=` for this project (`scripts/lib/kube_guard.sh` refuses to run against another cluster).

### 13.3 Step by step
```
git clone https://github.com/IfBilal/idea-validator.git && cd idea-validator
make setup                                  # uv sync, hooks, npm ci
cp .env.example .env && make dev-env        # random dev secrets; then add ONE LLM key you own, e.g. GROQ_API_KEY (never in chat)
# 3-node (verified on Linux): needs `sudo sysctl -w fs.inotify.max_user_instances=512`. One node for 16 GB (UNTESTED):
KIND_CONFIG=k8s/kind-config-1node.yaml make k8s-up      # kind + Calico + registry + ingress + metrics (this PR adds the 1-node file)
make images TAG=$(git rev-parse --short HEAD)           # builds 14 service images + ui + ingestion; the first build downloads the KB models into the image
make deploy TAG=$(git rev-parse --short HEAD)           # secrets from .env, kustomize, migrate Job, rollouts
kubectl -n idea-validator patch cronjob ingest-raw -p '{"spec":{"suspend":true}}'
kubectl -n idea-validator scale statefulset llm-local --replicas=0       # saves 4 GB limit; only for the 16 GB host
# (its image localhost:5001/llm-local:server is never pushed by `make images`; with 0 replicas that does not matter, otherwise see OPERATIONS_AND_TROUBLESHOOTING.md 3.2)
make seed                                   # restores data/snapshots/cards-20261201.jsonl.gz (2,836 cards) through M6
# policy pages (risk evidence, 14 cards, ADR-017) are NOT in the snapshot restore; run the three commands under "Run the whole system" in README.md once
make smoke                                  # register/login/profile through the ingress
make test-verdict && make netpol-test
```
- Time (ESTIMATE; the first build was not timed on any machine): image builds are the long pole, plan about an hour and 25 GB of disk; `make seed` embeds 2,836 cards on CPU, several minutes to tens of minutes.
- `scripts/verify_cluster.sh` asserts **3 nodes Ready**; on the 1-node config it will report FAIL for that line only; the other checks (registry pull, ingress, metrics, Calico enforcement) still mean something.
- Open `http://127.0.0.1` in a browser on Windows (Docker Desktop publishes the ports to Windows localhost; with Docker Engine in WSL you may need the WSL IP). UNTESTED.
- Count after seed plus policy pages: 2,850 cards. If the count differs, stop and find out why before running anything.

### 13.4 Make the model path work for you
- **Hosted scorer (default):** needs at least one key in `.env` and `make secrets`; aliases and fallback order are in `config/llm.yaml` (l15). With only Groq, a validation uses about 15k tokens against 200k/day per model.
- **Local model:** `scripts/load_local_model.sh` loads a GGUF into the `llm-local` PVC; the v1 file is on the GitHub release `scorer-lora-v1-provisional`. Then scale `llm-local` back to 1 and set the scorer env as in 3.3. Expect CPU latency of tens of seconds per score; the 4050 can serve the same GGUF through a host `llama-server` instead (6.9).
- **Sizes to expect:** Docker data 30-70 GB over a working week (volumes plus build cache); `docker builder prune -af` is the safe relief valve, never prune volumes while the cluster runs.

### 13.5 What you do not get from the repository
- Taimoor's secrets, Kaggle/Colab accounts and the contents of his `app-secrets` (use your own keys).
- The teacher prompts `p.jsonl.gz` (ask Taimoor, or regenerate with `jobs/finetune/v5/*` against your own seeded KB).
- Live LLM quota: yours resets on its own schedule; the per-provider numbers in section 5.4 apply per account.
- The mixed-tag state and hand-set env on his cluster (3.2, 3.3): a fresh deploy from a clean main checkout replaces them, which is the point.

### 13.6 Cut-over checklist (do this once, in this order)
1. Host the cluster yourself (13.3) and run the smoke test. 2. Rotate the leaked OpenRouter key and put your own keys in your `.env`. 3. Run the proof of section 7 on **your** cluster at a clean tag, so the evidence in `INDEX.md` is yours and its tag is the one you demo.
4. Tell Taimoor he can delete his cluster and volumes (nothing needed from it is lost once you have `p.jsonl.gz`).
