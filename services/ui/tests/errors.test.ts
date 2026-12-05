import { describe, expect, it } from "vitest";
import { ApiError } from "../src/lib/api";
import { errorMessage } from "../src/lib/errors";

describe("errorMessage for a busy answer", () => {
  it("shows the service's own sentence for an admission refusal", () => {
    const busy = "The service is busy: other validations are running right now. Please try again in a minute.";
    expect(errorMessage(new ApiError(429, "RATE_LIMITED", busy, "r1", 30))).toBe(busy);
  });
  it("keeps the generic text for an ordinary rate limit", () => {
    expect(errorMessage(new ApiError(429, "RATE_LIMITED", "too many requests", "r1", 20))).toMatch(/wait 20 seconds/);
  });
});
