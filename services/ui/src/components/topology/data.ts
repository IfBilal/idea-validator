/**
 * The sample the topology explains. Every number and quote below comes from one real validation made on the
 * running system on 2026-12-06 (idea "a browser extension that turns highlights into spaced-repetition
 * flashcards", portfolio goal, weights 15/15/15/25/10/20). Demand and differentiation had no usable evidence
 * and abstained: the engine scores the four that exist, renormalising their weights to 100.
 */
export type Dim = "demand_pain" | "competition" | "differentiation" | "feasibility" | "risk" | "learning";

export interface SampleDimension {
  id: Dim;
  label: string;
  weight: number;
  score: number | null;
  source?: string;
  quote?: string;
}

export const SAMPLE_DIMENSIONS: SampleDimension[] = [
  { id: "demand_pain", label: "Demand and pain", weight: 15, score: null },
  {
    id: "competition",
    label: "Competition",
    weight: 15,
    score: 3.5,
    source: "GitHub · luumlabs/aula",
    quote: "Turns your notes, slides and past exams into lessons, quizzes, flashcards and mock exams.",
  },
  { id: "differentiation", label: "Differentiation", weight: 15, score: null },
  {
    id: "feasibility",
    label: "Feasibility",
    weight: 25,
    score: 3.5,
    source: "GitHub · open-spaced-repetition/free-spaced-repetition-scheduler",
    quote: "A spaced repetition algorithm based on DSR model",
  },
  {
    id: "risk",
    label: "Risk",
    weight: 10,
    score: 3,
    source: "US Code · FERPA, 20 USC 1232g",
    quote:
      "personal information shall only be transferred to a third party on the condition that such party will not permit any other party to have access to such information without the written consent of the parents of the student.",
  },
  {
    id: "learning",
    label: "Learning value",
    weight: 20,
    score: 2,
    source: "GitHub · open-spaced-repetition/free-spaced-repetition-scheduler",
    quote: "A spaced repetition algorithm based on DSR model active-recall anki education flashcards",
  },
];

export const SOURCES = [
  { id: "github", label: "GitHub", cards: 1007 },
  { id: "hackernews", label: "Hacker News", cards: 1039 },
  { id: "stackexchange", label: "Stack Exchange", cards: 790 },
] as const;

/** Weighted score over the scored dimensions, weights renormalised to 100 (engine m11@v2). Shown for the sample only. */
export function sampleScore(): number {
  const scored = SAMPLE_DIMENSIONS.filter((d) => d.score !== null);
  const total = scored.reduce((a, d) => a + d.weight, 0);
  return Math.round((scored.reduce((a, d) => a + (100 * d.weight * (d.score as number)) / total, 0) / 5) * 100) / 100;
}

export const STAGES = [
  {
    id: "ingest",
    title: "1. Evidence plane",
    body: "Public posts, repositories and official policy pages are searched with seven queries and cited by passage. The evidence gate needs 3 different sources on 2 platforms; fewer ends the run as NOT ENOUGH EVIDENCE.",
  },
  {
    id: "score",
    title: "2. Scoring matrix",
    body: "A language model reads the cited passages and proposes a 0 to 5 score per dimension with word-for-word quotes. Select a node to read its quote. With no usable passage a dimension abstains instead of guessing.",
  },
  {
    id: "verdict",
    title: "3. Deterministic verdict core",
    body: "Plain code turns the scores into a verdict: gates first, then the weighted score against fixed thresholds. No model sees or changes the verdict, and the same input always gives the same output.",
  },
] as const;
