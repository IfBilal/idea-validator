/** Plain-language names for what the run is doing. Unknown names fall back to the raw name, never to nothing. */
const TOOLS: Record<string, string> = {
  "m2.get_profile": "Reading your profile",
  "m2.cache_get": "Looking for a saved result",
  "m2.cache_put": "Saving the result",
  "m6.search": "Searching the evidence",
  "m7.features": "Measuring the evidence",
  "m9.score_all": "Scoring the six dimensions",
  "m11.config": "Loading the decision rules",
  "m11.verdict": "Computing the verdict",
  "m11.value_of_information": "Checking whether a question would change the verdict",
  "m12.check": "Checking every claim against its sources",
  "m8.suggest_changes": "Suggesting changes",
  "m8.skeptic": "Challenging the idea",
  "m2.get_idea_version": "Loading the saved idea",
  "m7.match_niches": "Matching niches to your profile",
  "m7.gaps": "Reading gaps in the evidence",
  "m8.ideate": "Proposing ideas from the gaps",
  "m8.gap_analyst": "Analysing complaints and missing features",
  "m8.rewrite": "Rewriting the idea with your change",
  "m12.objections_filter": "Keeping only objections backed by evidence",
  "m12.approval_evaluate": "Checking the cost against your budget",
  "m4.scout": "Searching more sources",
  "m2.put_idea_version": "Saving the new version",
};

const AGENTS: Record<string, string> = {
  orchestrator: "Coordinating the run",
  scorer: "Scoring",
  critic: "Checking claims",
  change_suggester: "Suggesting changes",
  skeptic: "Challenging the idea",
};

/** A known tool gets its label; an unknown one is named after the agent that called it (raw name only if there is no agent). */
export function toolLabel(tool: string, agent?: string): string {
  return TOOLS[tool] ?? (agent ? agentLabel(agent) : tool);
}

export const NO_PROFILE_TEXT = "You have not saved a profile yet. Open Profile, add your skills and hours, save it, then validate again.";

/** The profile service answered "not found": the student has no saved profile (seen live on 2026-12-06 as "INTAKE: http://profile:8000 returned HTTP 404"). */
export function isMissingProfile(reason: string | null | undefined): boolean {
  return /profile[^\n]{0,40}\b404\b|\b404\b[^\n]{0,40}profile/i.test(reason ?? "");
}

/** Why a run did not finish, in a sentence a student can act on. Never shows the raw reason. */
export function failureText(reason: string | undefined, phase: "failed" | "stopped"): string {
  if (isMissingProfile(reason)) return NO_PROFILE_TEXT;
  if (/rate.?limit|quota|\b429\b|resource.?exhausted|too many requests/i.test(reason ?? "")) {
    return "The free model quota is used up for now. Try again in a few minutes.";
  }
  if (phase === "stopped" || /budget/i.test(reason ?? "")) {
    return "The run stopped because it reached its budget. Try again with a smaller request.";
  }
  return "The run could not finish. Please try again.";
}

export function agentLabel(agent: string): string {
  return AGENTS[agent] ?? agent;
}
