import { describe, expect, it } from "vitest";
import { agentLabel, toolLabel } from "@/lib/runLabels";

describe("run labels", () => {
  it("names the tool calls a person sees in the live panel", () => {
    expect(toolLabel("m6.search")).toBe("Searching the evidence");
    expect(toolLabel("m12.check")).toBe("Checking every claim against its sources");
  });
  it("never hides an unknown name", () => {
    expect(toolLabel("m99.new_tool")).toBe("m99.new_tool");
    expect(agentLabel("brand_new_agent")).toBe("brand_new_agent");
  });
  it("names the orchestrator in words", () => {
    expect(agentLabel("orchestrator")).toBe("Coordinating the run");
  });
});
