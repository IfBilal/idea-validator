import { ApiError } from "./api";
import { sentence } from "./verdict";

/** Plain-language text for a failed call. Never shows server internals; keeps the request id for support. */
export function errorMessage(error: unknown, overrides: { conflict?: string; lookup?: boolean } = {}): string {
  if (!(error instanceof ApiError)) return "Something went wrong. Please try again.";
  // a page opened by id (idea, versions, trace): a missing or malformed id is a missing page, not a form mistake
  if (error.code === "NOT_FOUND" || error.status === 404 || (overrides.lookup && error.code === "VALIDATION_ERROR")) {
    return "We could not find that page. It may have been removed, or the link is wrong.";
  }
  switch (error.code) {
    case "NETWORK":
      return error.message;
    case "RATE_LIMITED":
      // an admission refusal (issue #275) already carries a plain sentence from the service
      if (error.message.endsWith(".")) return error.message; // the generic limiter message has no full stop
      return error.retryAfterSeconds !== undefined
        ? `Too many attempts. Please wait ${error.retryAfterSeconds} seconds and try again.`
        : "Too many attempts. Please wait a moment and try again.";
    case "UNAUTHORIZED":
      return "Email or password is incorrect.";
    case "CONFLICT":
      return overrides.conflict ?? "This idea changed in the meantime. Reload it and try again.";
    case "VALIDATION_ERROR":
      return `Please check what you entered. ${sentence(error.message)}`;
    default:
      return error.requestId
        ? `Something went wrong on our side (reference ${error.requestId}). Please try again.`
        : "Something went wrong on our side. Please try again.";
  }
}
