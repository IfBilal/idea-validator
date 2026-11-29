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
};

const AGENTS: Record<string, string> = {
  orchestrator: "Coordinating the run",
  scorer: "Scoring",
  critic: "Checking claims",
  change_suggester: "Suggesting changes",
};

export function toolLabel(tool: string): string {
  return TOOLS[tool] ?? tool;
}

export function agentLabel(agent: string): string {
  return AGENTS[agent] ?? agent;
}
