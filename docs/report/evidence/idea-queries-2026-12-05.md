# Idea-style retrieval queries: old plan vs new plan (issue #269), 2026-12-05

**These grades are AI labels.** One Claude session read every pooled card against its idea and graded it
(2 highly relevant, 1 relevant, 0 not), with the same standard as `eval/retrieval/LABEL_REVIEW.md`: a card is
relevant if it is a product, project or discussion about the same job or the same user problem as the idea,
grade 2 when it is the same job, grade 1 when it is adjacent. **No human has reviewed them**, and the grader is
not independent of the system measured, so treat the numbers as indicative, not as a quality claim.

## What was run

- Ideas: 12 of the 26 development ideas in `eval/dev/ideas.jsonl` (not the 74 in `eval/labelled`). Rule fixed
  before looking at results: the odd ids D001..D023. That gives 9 small ideas, 2 crowded (D019, D021) and 1
  huge (D023); several are corpus gaps (D005, D011, D017), so it is not only easy ideas.
- Corpus: `data/snapshots/cards-20261201.jsonl.gz` (2,836 cards), real FastEmbed models, in-memory Qdrant,
  `hybrid+rerank`, 10 cards per query. The 14 policy cards of the live KB are not in the snapshot and are not
  searched (the new risk query reads only policy pages, so it is out of scope here).
- Old plan: the pre-#282 form (`git show 3ae865a:services/orchestrator/src/svc_orchestrator/services/builders.py`):
  the whole idea (300 chars) with the prefixes `problem: `, `competitors and alternatives to `,
  `complaints and frustrations about `, `demand: people looking for `, no source filter, merged in query order.
- New plan: the six market queries of `builders.evidence_plan` (full sentence, core phrase, competitors,
  complaints, demand, technology) with the market-source filter, merged by rank like `merge_evidence`.
- Both lists capped at 30 cards like production (`MAX_EVIDENCE`). Cards, not chunks, are counted.
- Pooled: the union of both top-30 lists per idea (251 distinct cards), every one graded below.

## Commands

```
cd <repo>; uv sync --all-packages
PYTHONPATH=. uv run python docs/report/evidence/idea_query_measurement.py pool > docs/report/evidence/idea-queries-2026-12-05.pool.json   # minutes, CPU
PYTHONPATH=. uv run python docs/report/evidence/idea_query_measurement.py score docs/report/evidence/idea-queries-2026-12-05.grades.yaml
```

## Result

| plan | R@5 | R@10 | MRR@10 | relevant share of top-30 | relevant in top-30 / cards |
|---|---|---|---|---|---|
| old | 0.348 | 0.477 | 0.409 | 0.112 | 30/267 |
| new | 0.552 | 0.769 | 0.438 | 0.112 | 35/312 |

| idea | old rel/n | new rel/n | old R@5 | new R@5 | old RR | new RR |
|---|---|---|---|---|---|---|
| D001 | 1/19 | 1/24 | 0.00 | 1.00 | 0.00 | 0.20 |
| D003 | 3/25 | 2/30 | 0.00 | 0.00 | 0.12 | 0.14 |
| D005 | 0/22 | 0/27 | - | - | 0.00 | 0.00 |
| D007 | 2/20 | 3/21 | 0.00 | 0.33 | 0.14 | 0.25 |
| D009 | 3/22 | 4/27 | 0.00 | 0.20 | 0.14 | 0.25 |
| D011 | 0/20 | 1/27 | 0.00 | 1.00 | 0.00 | 0.25 |
| D013 | 1/24 | 1/30 | 1.00 | 0.00 | 0.50 | 0.17 |
| D015 | 1/23 | 1/29 | 1.00 | 1.00 | 1.00 | 1.00 |
| D017 | 0/26 | 0/25 | - | - | 0.00 | 0.00 |
| D019 | 6/24 | 7/28 | 0.43 | 0.71 | 1.00 | 1.00 |
| D021 | 7/18 | 7/20 | 0.71 | 0.71 | 1.00 | 1.00 |
| D023 | 6/24 | 8/24 | 0.33 | 0.56 | 1.00 | 1.00 |

Recall is over the relevant cards in the pool (grade >= 1 found by either plan), averaged over the 10 ideas
that have any; MRR@10 averages all 12 (an idea with no relevant card scores 0 for both plans).

## What this says, honestly

- Share of the top 30 judged relevant: identical, 11.2% for both plans. The new plan does not put a larger
  share of relevant cards in front of the scorers.
- Recall@5/10 and MRR@10 are higher for the new plan, but the pool is the union of the two plans, so a plan that
  returns more distinct cards finds more of the relevant ones. The new plan returned 312 cards against 267 and 5
  more relevant ones (35 against 30). With 1 to 9 relevant cards per idea the per-idea values move on one
  card (D013 falls from 1.00 to 0.00 on a single card), so 12 ideas cannot separate the plans.
- Six of the 12 ideas have two or fewer relevant cards in 20+ results and 2 (D005 farmer prices, D017 job offer
  comparison) have none: the corpus is developer-heavy and is the limit (#268), not the query form.
- The new plan is not worse and may help recall slightly; the evidence does not show a clear gain.

## Not done

- No human reviewed the grades; the queries are not in `eval/retrieval/queries.yaml` (see below).
- Cards outside both top-30 lists were not graded, so a relevant card neither plan found is missed.

## Where the queries went

They are in `eval/retrieval/idea_queries.yaml`, which the retrieval gate does not read. Adding them to
`queries.yaml` would change the gate (query count, the means in `baseline.json`) and the labels are on snapshot
`cards-20261201`, while the baseline is on `cards-20261127`; neither was touched.

## Every grade


### D001: A mobile app that reminds people with type 2 diabetes to log meals and shows a weekly pattern of blood sugar readings they enter by hand.

Old queries: problem: A mobile app that reminds people with t ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_4a0ffed7 | old+new | 0 | unrelated: OutOnTime – A routine app for people who lose track of time |
| card_e63e9d2e | old+new | 0 | unrelated: I made a free note-taking app that connects to your AI |
| card_134d9f0a | old+new | 0 | unrelated: I built a local-first daily planner app for iOS |
| card_dbb2dafd | old+new | 0 | unrelated: HealthBar – Open-source macOS menu bar app that tracks statu |
| card_09589e62 | old+new | 0 | unrelated: Am I Productive – a Mac menu bar app that labels what you ha |
| card_1a27579e | old+new | 0 | unrelated: Gravity, a notes app built on Karpathy's append-and-review n |
| card_9a23e981 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_7764049b | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_238155c3 | old+new | 0 | unrelated: Clary reads iOS notifications in the sender's voice and keep |
| card_78b4ef6c | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d2f4b48e | old+new | 0 | unrelated: Hearthen, an app for building and keeping strong relationshi |
| card_f91598a6 | old+new | 1 | offline habit tracker with streaks: a logging-and-reminder app, but not health or blood sugar |
| card_968bd993 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_a5ab222e | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_cca8ee36 | old+new | 0 | unrelated: I built an anonymous real time status generator for anything |
| card_289dbd9c | old | 0 | developer Q&A on an unrelated programming topic |
| card_dca59dce | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_62e71cda | old | 0 | unrelated: I made an app that changes how any window looks |
| card_50e53aa2 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_578d3f48 | new | 0 | unrelated: Mobile App Builder |
| card_b6b7019a | new | 0 | unrelated: Hubris - Local like Obsidian, but real-time collaboration li |
| card_79d07b7b | new | 0 | developer Q&A on an unrelated programming topic |
| card_cf468c7b | new | 0 | developer Q&A on an unrelated programming topic |
| card_baeec8c9 | new | 0 | developer Q&A on an unrelated programming topic |
| card_5d6a424b | new | 0 | developer Q&A on an unrelated programming topic |
| card_f38b7110 | new | 0 | developer Q&A on an unrelated programming topic |

### D003: A tool that turns a lecture recording into a list of questions a student can use for revision.

Old queries: problem: A tool that turns a lecture recording i ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_647f8932 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_924a4b8a | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_7ffcb1e3 | old+new | 0 | unrelated: MTrajK/coding-problems |
| card_96cae8a3 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_19bc4df3 | old+new | 0 | unrelated: InterviewLint–The Thinking-First technical interview platfor |
| card_9a47eac1 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_9819aa56 | old+new | 0 | unrelated: NexQ – Live call transcription with answers from your notes |
| card_d5ebb8ef | old+new | 1 | question bank system for students with AI explanations: related, but not from recordings |
| card_acb44140 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_09589e62 | old+new | 0 | unrelated: Am I Productive – a Mac menu bar app that labels what you ha |
| card_712ab43b | old | 2 | AI study app that turns lecture notes, slides and past exams into quizzes and mock exams: same job |
| card_1c39d5dc | old+new | 1 | self-hosted NotebookLM alternative: study from your own sources, adjacent |
| card_8f3e1b92 | old+new | 0 | unrelated: Europe Instead – find the European version of the tools you  |
| card_9b8e8be0 | old+new | 0 | unrelated: AdaptOrch reviews the explanation. You review the change |
| card_1a27579e | old+new | 0 | unrelated: Gravity, a notes app built on Karpathy's append-and-review n |
| card_394f8614 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_ce871d71 | old+new | 0 | unrelated: learning-commons-org/evaluators |
| card_55b3a9c6 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_37d4ed2d | old+new | 0 | unrelated: Turn a list of URLs or a sitemap into one PDF of full-page c |
| card_052605b5 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_5f626df3 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_7a316e80 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_ff878564 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_7d333973 | old+new | 0 | unrelated: Call / meeting recorder for Mac. open source local models or |
| card_f092689b | old | 0 | developer Q&A on an unrelated programming topic |
| card_25b4eccd | new | 0 | unrelated: Iskillz – Turn API docs into API-usage skills for your proje |
| card_2dba49c5 | new | 0 | unrelated: A free Markdown editor for long writing and research |
| card_375f9705 | new | 0 | unrelated: Hands on tutorial for open source contribution |
| card_895bf159 | new | 0 | unrelated: Oyma – Local-first notes with meeting transcription |
| card_7560df8a | new | 0 | unrelated: I built an app that turns typing practice into language prac |
| card_bf078174 | new | 0 | unrelated: github-education-resources/classroom |
| card_d52ce190 | new | 0 | unrelated: Neui – Go web apps with a built-in AI agent |

### D005: A website where small farmers post daily vegetable prices from their local market so others can compare.

Old queries: problem: A website where small farmers post dail ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_e7903b50 | old+new | 0 | unrelated: Finds posts by people with the problems your product solves |
| card_bd1ad279 | old+new | 0 | unrelated: I built a free XML sitemap checker that finds indexing issue |
| card_47d2ca7c | old+new | 0 | unrelated: A 1999 small-business website for a New Jersey collections c |
| card_1f01c7b6 | old+new | 0 | unrelated: A local-only expense tracker in one HTML file (no server, no |
| card_63447916 | old+new | 0 | unrelated: Avva – Compress your expertise available to AI agent via MCP |
| card_e35deb59 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_4d0fa39f | old+new | 0 | unrelated: I built a tracker for weekly focus hours on side projects |
| card_220f6988 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d23891e0 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_a8ff2174 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_ef20831a | old+new | 0 | unrelated: Dear Website – make and change a small website by email |
| card_99d49ed2 | old+new | 0 | unrelated: Emelyn – Social Media Assistant |
| card_695f4650 | old+new | 0 | unrelated: acogood/diffmode_free |
| card_8f3e1b92 | old+new | 0 | unrelated: Europe Instead – find the European version of the tools you  |
| card_e754c545 | old | 0 | developer Q&A on an unrelated programming topic |
| card_815b3f16 | old+new | 0 | unrelated: jupyterhub/the-littlest-jupyterhub |
| card_4f15a7bb | old | 0 | unrelated: keegn/gatsby-starter-saas-marketing |
| card_b62ffca0 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_c63f3b0c | old+new | 0 | unrelated: Map of the Small Web |
| card_8dafed54 | old+new | 0 | unrelated: Analysis of Hacker News predictions since 2008 |
| card_3f9045aa | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_564674bd | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_ed749b08 | new | 0 | unrelated: Daily open job postings for 925 US stocks, from their own ca |
| card_407b7ee4 | new | 0 | unrelated: WebBrain – Open-source browser agent for local LLMs (Ollama, |
| card_309c58cf | new | 0 | unrelated: A search engine for products launched since ChatGPT |
| card_68477ac8 | new | 0 | unrelated: DataFluxor – SEO, Etsy Research and Scraping via API and MCP |
| card_dc00316e | new | 0 | unrelated: I built a tool that helps in marketing on Reddit without get |
| card_f45002b9 | new | 0 | developer Q&A on an unrelated programming topic |
| card_aa7821fd | new | 0 | unrelated: Affitor/affiliate-skills |

### D007: A small web app for tuition teachers to track which students have paid fees each month and send reminders.

Old queries: problem: A small web app for tuition teachers to ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_1f01c7b6 | old+new | 0 | unrelated: A local-only expense tracker in one HTML file (no server, no |
| card_a2a43f53 | old+new | 0 | unrelated: jaltekruse/Free-Math |
| card_e7903b50 | old+new | 0 | unrelated: Finds posts by people with the problems your product solves |
| card_29d6dab3 | old+new | 0 | unrelated: Budget – an open-source private budgeting app for Mac and Wi |
| card_d7d804d3 | old+new | 0 | unrelated: Outloud Reader – photograph a page and listen to it phrase b |
| card_70b82694 | old+new | 0 | unrelated: We audited 32 open-source apps; 26 pay for LLM tokens they d |
| card_4860dc7c | old+new | 1 | guide to chasing unpaid invoices: the reminder step of the idea, no product |
| card_1a27579e | old+new | 0 | unrelated: Gravity, a notes app built on Karpathy's append-and-review n |
| card_3d9c316a | old+new | 0 | unrelated: Top10Q – a to-do list app that does not create more work for |
| card_111f4f3f | old+new | 0 | unrelated: RayClay – an open source C app framework for desktop, mobile |
| card_c6441db0 | old+new | 0 | unrelated: hwgilbert16/scholarsome |
| card_0a94eb7b | old | 0 | unrelated: Juncts, one DM inbox for five apps that Claude and ChatGPT c |
| card_712ab43b | old | 0 | unrelated: luumlabs/aula |
| card_fb5c6857 | old+new | 2 | open-source school management with fees, attendance and SMS notifications: the same fee-tracking job |
| card_dd4dc9dc | old | 0 | unrelated: zoonk/uneebee |
| card_9467a7b4 | old+new | 0 | unrelated: Expense Canary, catching duplicate charges and bank fees fro |
| card_b23251d1 | old+new | 0 | unrelated: A free creative suite, built in Rust, for AI collaboration |
| card_3e37a82f | old+new | 0 | unrelated: Free tool to collect invoices and spot forgotten subscriptio |
| card_60c2dab6 | old+new | 0 | unrelated: A React Native math keypad for kids – fractions, exponents,  |
| card_b6b7019a | old+new | 0 | unrelated: Hubris - Local like Obsidian, but real-time collaboration li |
| card_e63e9d2e | new | 0 | unrelated: I made a free note-taking app that connects to your AI |
| card_7a07dbd2 | new | 0 | unrelated: TokenMargin – Client-side LLM API cost simulator and CSV bil |
| card_70264d82 | new | 1 | multi-tenant LMS for training institutes with trainer and student portals: adjacent, no fee tracking stated |
| card_d52ce190 | new | 0 | unrelated: Neui – Go web apps with a built-in AI agent |

### D009: A screen reader friendly quiz maker for teachers of visually impaired students.

Old queries: problem: A screen reader friendly quiz maker for ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_f68a8c3b | old+new | 0 | unrelated: Luciole Mono – terminal font designed for legibility |
| card_6908013b | old+new | 0 | unrelated: Outloud Reader – native text to speech app for iOS and Andro |
| card_9670b306 | old+new | 0 | unrelated: Footprint – Visual electronics learning, encyclopedia, and p |
| card_e1974810 | old+new | 0 | unrelated: Factoroids – Mental Maths Game |
| card_cc2a2eaa | old+new | 0 | unrelated: HugeCatLab/ChatTutor |
| card_924a4b8a | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d5ebb8ef | old+new | 1 | question bank tool for teachers, no accessibility |
| card_ec1dcfc3 | old+new | 0 | unrelated: yhzhang0128/egos-2000 |
| card_9a47eac1 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_1a27579e | old+new | 0 | unrelated: Gravity, a notes app built on Karpathy's append-and-review n |
| card_712ab43b | old+new | 1 | AI study app that generates quizzes, but not accessibility-aware |
| card_8242fbc1 | old+new | 0 | unrelated: alyssaxuu/screenity |
| card_ee3fe7a8 | old+new | 0 | unrelated: InukaAsith/TwinDesk |
| card_e1d844f6 | old | 0 | unrelated: sagefy/sagefy |
| card_273457a0 | old+new | 0 | unrelated: tutors-sdk/tutors |
| card_19a2169b | old+new | 0 | unrelated: studentinsights/studentinsights |
| card_f4e4126c | old | 0 | unrelated: chadyi/StudyOnTV |
| card_1f84ed99 | old | 1 | accessibility checker for educational content used by faculty: the accessibility side |
| card_19bc4df3 | old+new | 0 | unrelated: InterviewLint–The Thinking-First technical interview platfor |
| card_62e71cda | old+new | 0 | unrelated: I made an app that changes how any window looks |
| card_38e17829 | old+new | 0 | unrelated: Décor does HTML widgets for the Mac (you know, like in the o |
| card_e754c545 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_c911560d | new | 0 | unrelated: Mistfall – a free Mac screen saver inspired by Syntrillium's |
| card_6bcb58dc | new | 0 | unrelated: Dere Type Quiz – a free 2-minute dere test |
| card_74d36150 | new | 1 | turns study material into quizzable learning pages, no screen reader focus |
| card_d7d804d3 | new | 0 | unrelated: Outloud Reader – photograph a page and listen to it phrase b |
| card_df985129 | new | 1 | AI teaching assistant that drafts student materials for teachers: adjacent |
| card_dbde08d8 | new | 0 | developer Q&A on an unrelated programming topic |
| card_2dba49c5 | new | 0 | unrelated: A free Markdown editor for long writing and research |
| card_820951dc | new | 0 | unrelated: Moonbooth – Simple URLs for independent agents to share and  |

### D011: A map of public water refill points in a city that volunteers keep up to date.

Old queries: problem: A map of public water refill points in  ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_b212f652 | old+new | 0 | unrelated: Sci-Fi Writers' Map |
| card_e7903b50 | old+new | 0 | unrelated: Finds posts by people with the problems your product solves |
| card_e61eaa1a | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_091c53d2 | old+new | 0 | unrelated: Lotlark, a daily tile puzzle where everyone gets the same ch |
| card_e6df680f | old+new | 0 | unrelated: Gmbrank – Google Business Profile rank tracking with geo-gri |
| card_28037e90 | old+new | 0 | unrelated: I built a newsletter reader that puts them on my Kindle ever |
| card_d6cfbb15 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_7314c1ec | old+new | 0 | unrelated: Kaukana – a daily geography and history game played as a tra |
| card_df892378 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_361770ca | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_f37c9ce9 | old+new | 0 | unrelated: BeforeYouMove – sourced reports on a street or neighborhood |
| card_5288fe49 | old | 0 | unrelated: An audio tour guide that narrates places you drive past on a |
| card_d66b31a8 | old+new | 0 | unrelated: Interactive map of Mars with 'Streets' view |
| card_8f3e1b92 | old+new | 0 | unrelated: Europe Instead – find the European version of the tools you  |
| card_31614e0a | old+new | 0 | unrelated: A narrated map tour of the events leading up to the Texas Re |
| card_e66750f9 | old+new | 0 | unrelated: Guess a London bus route or a World River from its shape on  |
| card_c8d02448 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d1a674c2 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_1d4250d4 | old+new | 0 | unrelated: Wots – restaurant recommendations from people with your tast |
| card_968bd993 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_71c68a6a | new | 1 | open-source civic live map kept by its community: same pattern (community map), different data |
| card_375f9705 | new | 0 | unrelated: Hands on tutorial for open source contribution |
| card_fbcf9e20 | new | 0 | unrelated: Guides by Mathematicians to the Lean RH proof, tied to a map |
| card_70b82694 | new | 0 | unrelated: We audited 32 open-source apps; 26 pay for LLM tokens they d |
| card_62dc26bb | new | 0 | unrelated: Wakoma/Lokal |
| card_8fb73ca6 | new | 0 | developer Q&A on an unrelated programming topic |
| card_8b3211d4 | new | 0 | developer Q&A on an unrelated programming topic |
| card_3119ee83 | new | 0 | developer Q&A on an unrelated programming topic |

### D013: A service that tells landlords when a tenant's rent is late and drafts a polite message in Urdu or English.

Old queries: problem: A service that tells landlords when a t ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_c607160f | old+new | 0 | unrelated: SettledByAI, a neutral second opinion for everyday disputes |
| card_4860dc7c | old+new | 1 | ladder for chasing unpaid invoices: the late-payment message step, no product |
| card_89d7c85a | old+new | 0 | unrelated: Voicehook – see which coding agent is waiting on you, answer |
| card_fda9924b | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_93f6fb6f | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d5ebb8ef | old+new | 0 | unrelated: JudgePeach/math-question-bank |
| card_a8ff2174 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_23ac7904 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_8b1a0139 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_0b9f8ed9 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_7fe158a4 | old+new | 0 | unrelated: Grassline, a simple alternative to Paseo for talking to agen |
| card_b5c09364 | old | 0 | unrelated: ateliware/triplex |
| card_f516b9dd | old | 0 | unrelated: A daily game where four LLMs try to predict your answer |
| card_e754c545 | old | 0 | developer Q&A on an unrelated programming topic |
| card_2873222e | old+new | 0 | unrelated: meetfranz/franz |
| card_35d9cb5e | old+new | 0 | unrelated: Pippin – Message your agents from any device |
| card_44224781 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_29f7fe34 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_127b8e76 | old+new | 0 | unrelated: Agent HR Report – your coding agents file a complaint about  |
| card_81120360 | old+new | 0 | unrelated: archtechx/tenancy |
| card_f7a6b0dd | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_e24905af | old+new | 0 | unrelated: AI agents can now call you |
| card_b6b7019a | old+new | 0 | unrelated: Hubris - Local like Obsidian, but real-time collaboration li |
| card_ff878564 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_9819aa56 | new | 0 | unrelated: NexQ – Live call transcription with answers from your notes |
| card_f37c9ce9 | new | 0 | unrelated: BeforeYouMove – sourced reports on a street or neighborhood |
| card_407b7ee4 | new | 0 | unrelated: WebBrain – Open-source browser agent for local LLMs (Ollama, |
| card_fd2f8915 | new | 0 | unrelated: Charity-compliance – is this Canadian charity ready to file  |
| card_81814b51 | new | 0 | unrelated: Prompt Studio – Free, client-side structured prompt generato |
| card_9324800d | new | 0 | developer Q&A on an unrelated programming topic |
| card_8e1d5d65 | new | 0 | developer Q&A on an unrelated programming topic |
| card_820951dc | new | 0 | unrelated: Moonbooth – Simple URLs for independent agents to share and  |
| card_381d7092 | new | 0 | unrelated: status: an emoji and your status, built with SvelteKit and C |

### D015: A community noticeboard app for apartment buildings with polls and maintenance requests.

Old queries: problem: A community noticeboard app for apartme ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_6fe1c820 | old+new | 1 | message board spec for people and agents: a noticeboard, but not for buildings |
| card_134d9f0a | old+new | 0 | unrelated: I built a local-first daily planner app for iOS |
| card_e7903b50 | old+new | 0 | unrelated: Finds posts by people with the problems your product solves |
| card_8457b086 | old+new | 0 | unrelated: Trieste – A desktop app to organize work and code with multi |
| card_e17e444f | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_1a27579e | old+new | 0 | unrelated: Gravity, a notes app built on Karpathy's append-and-review n |
| card_55310076 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_ef6a03ab | old+new | 0 | unrelated: Dash, a desktop canvas where coding agents work beside your  |
| card_a68fa18f | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_f38b7110 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_b5c09364 | old | 0 | unrelated: ateliware/triplex |
| card_d2f4b48e | old+new | 0 | unrelated: Hearthen, an app for building and keeping strong relationshi |
| card_67ff6956 | old+new | 0 | unrelated: Stat Space – One menu bar app for stats, fans, volume, ports |
| card_5d667079 | old+new | 0 | unrelated: kalvilabs/kalvi |
| card_2df97170 | old+new | 0 | unrelated: termio-sh/termio |
| card_904b574c | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_b23251d1 | old+new | 0 | unrelated: A free creative suite, built in Rust, for AI collaboration |
| card_7604e62d | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_23ac7904 | old | 0 | developer Q&A on an unrelated programming topic |
| card_f37c9ce9 | old+new | 0 | unrelated: BeforeYouMove – sourced reports on a street or neighborhood |
| card_b6b7019a | old+new | 0 | unrelated: Hubris - Local like Obsidian, but real-time collaboration li |
| card_b62ffca0 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_3f9045aa | old | 0 | developer Q&A on an unrelated programming topic |
| card_d1b22711 | new | 0 | unrelated: Nemos – one searchable library for links, screenshots and no |
| card_c8dcf856 | new | 0 | unrelated: Upronix – Free uptime monitoring and visual status page buil |
| card_0b0d886a | new | 0 | unrelated: Kanvas – an open-source screen for your agents |
| card_ba317eb9 | new | 0 | developer Q&A on an unrelated programming topic |
| card_aeaa73d7 | new | 0 | developer Q&A on an unrelated programming topic |
| card_a12f54c2 | new | 0 | developer Q&A on an unrelated programming topic |
| card_93f6fb6f | new | 0 | developer Q&A on an unrelated programming topic |
| card_aec1e9eb | new | 0 | unrelated: HeyCube – The personalized feed for your always-on AI agents |
| card_d52ce190 | new | 0 | unrelated: Neui – Go web apps with a built-in AI agent |

### D017: A tool that compares two job offers by salary, tax, commute cost and leave days.

Old queries: problem: A tool that compares two job offers by  ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_26faae9f | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_698e279f | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_1f01c7b6 | old+new | 0 | unrelated: A local-only expense tracker in one HTML file (no server, no |
| card_78658f98 | old+new | 0 | unrelated: Side-panel Chrome extension to match a resume against a job  |
| card_4860dc7c | old+new | 0 | unrelated: A ten-step ladder for chasing unpaid invoices |
| card_0df2cb21 | old+new | 0 | unrelated: Sidedoor, a referral-first job-search agent that runs on you |
| card_542135aa | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_80c3d049 | old+new | 0 | unrelated: A CLI that measures whether AI answers cite your site |
| card_e89f6750 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_19bc4df3 | old+new | 0 | unrelated: InterviewLint–The Thinking-First technical interview platfor |
| card_8f3e1b92 | old+new | 0 | unrelated: Europe Instead – find the European version of the tools you  |
| card_30510700 | old+new | 0 | unrelated: AnywhereRoles – remote jobs with link checks and time zone o |
| card_7a07dbd2 | old | 0 | unrelated: TokenMargin – Client-side LLM API cost simulator and CSV bil |
| card_8d6755e0 | old | 0 | unrelated: Hyper-Personalized Career Development and Job Search |
| card_fc613519 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_995bb8b0 | old | 0 | developer Q&A on an unrelated programming topic |
| card_127b8e76 | old+new | 0 | unrelated: Agent HR Report – your coding agents file a complaint about  |
| card_b23251d1 | old+new | 0 | unrelated: A free creative suite, built in Rust, for AI collaboration |
| card_89de6223 | old | 0 | developer Q&A on an unrelated programming topic |
| card_c6931121 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d23891e0 | old | 0 | developer Q&A on an unrelated programming topic |
| card_3e37a82f | old+new | 0 | unrelated: Free tool to collect invoices and spot forgotten subscriptio |
| card_ed749b08 | old | 0 | unrelated: Daily open job postings for 925 US stocks, from their own ca |
| card_e754c545 | old | 0 | developer Q&A on an unrelated programming topic |
| card_b62ffca0 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_df5daade | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_0ecf2600 | new | 0 | developer Q&A on an unrelated programming topic |
| card_1a638f98 | new | 0 | unrelated: climech/grit |
| card_f45002b9 | new | 0 | developer Q&A on an unrelated programming topic |
| card_d6eb66fa | new | 0 | unrelated: nickstenning/honcho |
| card_01c80c0e | new | 0 | developer Q&A on an unrelated programming topic |
| card_3119ee83 | new | 0 | developer Q&A on an unrelated programming topic |

### D019: A to-do list app with reminders and tags.

Old queries: problem: A to-do list app with reminders and tag ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_3d9c316a | old+new | 2 | to-do list app |
| card_b2d8c7a3 | old+new | 2 | simple to-do app |
| card_003fb8c5 | old+new | 1 | notes and to-do outliner for Android |
| card_f2f2b26d | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_e63e9d2e | old+new | 0 | unrelated: I made a free note-taking app that connects to your AI |
| card_09589e62 | old+new | 0 | unrelated: Am I Productive – a Mac menu bar app that labels what you ha |
| card_134d9f0a | old+new | 1 | local-first daily planner app |
| card_e9d6601f | old+new | 0 | unrelated: Sticky Notes for the Whole Web |
| card_1a27579e | old+new | 0 | unrelated: Gravity, a notes app built on Karpathy's append-and-review n |
| card_1c6ac513 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_22203a06 | old+new | 0 | unrelated: Anil-matcha/awesome-open-source-saas-alternatives |
| card_4fdb4dc9 | old+new | 0 | unrelated: RunaCapital/awesome-oss-alternatives |
| card_968bd993 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_4a0ffed7 | old+new | 1 | routine app with reminders |
| card_1a4b65a3 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_0dc01720 | old+new | 2 | weekly planner and to-do list app |
| card_e7903b50 | old | 0 | unrelated: Finds posts by people with the problems your product solves |
| card_30234818 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_55310076 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_23ac7904 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_97323c5b | old+new | 0 | unrelated: zupcode-com/awesome-free-services-for-your-next-startup-or-s |
| card_2795006c | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_d1b22711 | old+new | 0 | unrelated: Nemos – one searchable library for links, screenshots and no |
| card_e754c545 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_578d3f48 | new | 0 | unrelated: Mobile App Builder |
| card_aeaa73d7 | new | 0 | developer Q&A on an unrelated programming topic |
| card_69c9fbc7 | new | 1 | habit tracker, adjacent reminder app |
| card_d52ce190 | new | 0 | unrelated: Neui – Go web apps with a built-in AI agent |
| card_381d7092 | new | 0 | unrelated: status: an emoji and your status, built with SvelteKit and C |

### D021: A habit tracker with streaks and daily notifications.

Old queries: problem: A habit tracker with streaks and daily  ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_69c9fbc7 | old+new | 2 | habit tracker |
| card_f91598a6 | old+new | 2 | habit tracker with streaks |
| card_5e7c787e | old+new | 1 | to-do list, time tracker and planner |
| card_82a7152c | old+new | 2 | open-source habit tracker with scoring |
| card_4d0fa39f | old+new | 1 | focus-hours tracker, adjacent self-tracking |
| card_b049b690 | old+new | 1 | track events and receive push notifications: the notification half |
| card_4a0ffed7 | old+new | 1 | routine app with reminders |
| card_e35deb59 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_e63e9d2e | old+new | 0 | unrelated: I made a free note-taking app that connects to your AI |
| card_dbb2dafd | old+new | 0 | unrelated: HealthBar – Open-source macOS menu bar app that tracks statu |
| card_ca55b965 | old+new | 0 | unrelated: RedPlanetHQ/tegon |
| card_ee3fe7a8 | old+new | 0 | unrelated: InukaAsith/TwinDesk |
| card_134d9f0a | old+new | 0 | unrelated: I built a local-first daily planner app for iOS |
| card_c2be8218 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_beeddea5 | old+new | 0 | unrelated: ActivityWatch/activitywatch |
| card_09589e62 | old+new | 0 | unrelated: Am I Productive – a Mac menu bar app that labels what you ha |
| card_67ff6956 | old+new | 0 | unrelated: Stat Space – One menu bar app for stats, fans, volume, ports |
| card_44884623 | old | 0 | unrelated: Game to train my intuition about the world |
| card_e8221eed | new | 0 | developer Q&A on an unrelated programming topic |
| card_8e1d5d65 | new | 0 | developer Q&A on an unrelated programming topic |
| card_e0301835 | new | 0 | developer Q&A on an unrelated programming topic |

### D023: Train a large language model from scratch that beats the best open models on all benchmarks.

Old queries: problem: Train a large language model from scrat ... (4); new queries: 6.

| card | in | grade | reason |
|---|---|---|---|
| card_1f1bc03a | old+new | 2 | step-by-step guide to implementing an LLM from scratch: the technology the idea needs |
| card_0b300681 | old+new | 1 | hard-task benchmark, shows how best models score |
| card_beee716d | old+new | 0 | unrelated: TTLM, a language model running on a computer with no CPU |
| card_9a47eac1 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_ef4800e1 | old+new | 1 | system for training big models cheaply: training tooling |
| card_84fa4ea5 | old+new | 0 | unrelated: Svelto, a Language-Agnostic Svelte |
| card_dca59dce | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_45120cfa | old+new | 0 | unrelated: Open-source native AI harness that's trying to do less by de |
| card_dd6b7410 | old+new | 0 | unrelated: A 307M encoder that flags 23 logical fallacies in 40ms on CP |
| card_12d92635 | old+new | 0 | unrelated: Branching-story-kit – 207-line zero-dep story-state kernel ( |
| card_4e9ef0ef | old+new | 1 | fine-tuning framework for 100+ LLMs: training tooling |
| card_c838442d | old | 0 | unrelated: Selleo/mentingo |
| card_e6d07c4f | old | 0 | unrelated: Game that determines which LLMs you can beat at Language Pro |
| card_6b94c91d | old | 0 | unrelated: modular/modular |
| card_f46ea041 | old | 0 | unrelated: langchain-ai/langgraph |
| card_995bb8b0 | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_1f94cce0 | old+new | 1 | model benchmarks from real work: the benchmark side |
| card_e8f952fb | old | 1 | cheaper LLM benchmark runs: the benchmark side |
| card_70b82694 | old+new | 0 | unrelated: We audited 32 open-source apps; 26 pay for LLM tokens they d |
| card_825f9ff6 | old | 0 | unrelated: Armature – take real machines apart, every statement source- |
| card_97c1a52e | old | 0 | unrelated: microsoft/generative-ai-for-beginners |
| card_e521d4bb | old | 0 | unrelated: Open-Interpretability Explain |
| card_61c52eff | old+new | 0 | developer Q&A on an unrelated programming topic |
| card_cc2a2eaa | old | 0 | unrelated: HugeCatLab/ChatTutor |
| card_f09c9962 | new | 1 | pooling device memory to train models: compute side |
| card_b03d65e7 | new | 1 | from-scratch embedding model: a small example of the same task |
| card_0a84aad4 | new | 0 | unrelated: Modelflare – One OpenAI-compatible API key for many LLMs |
| card_f31c5f29 | new | 0 | unrelated: yh2072/ahafrog |
| card_1f000d05 | new | 0 | unrelated: Production Grammar-Guided Decoding in vLLM with Xgrammar Ben |
| card_5f7bf7ad | new | 0 | unrelated: Semantic Zoom, a Mac app that rewrites text into natural Eng |
| card_3119ee83 | new | 0 | developer Q&A on an unrelated programming topic |
| card_a5c2c963 | new | 1 | ML training and experiment tooling |
| card_6908013b | new | 0 | unrelated: Outloud Reader – native text to speech app for iOS and Andro |
