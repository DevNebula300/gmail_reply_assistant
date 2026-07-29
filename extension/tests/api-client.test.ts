import { describe, expect, it } from "vitest";
import { api, GenerateRepliesRequest } from "../src/lib/api-client";

describe("api client mock mode", () => {
  it("returns three suggestions from mock generate (required fields only)", async () => {
    const result = await api.generateReplies({
      thread_id: "thread_test",
      tone: "professional",
      length: "medium",
    });

    expect(result.suggestions).toHaveLength(3);
  });

  it("accepts the full OpenAPI GenerateRepliesRequest schema without type error", async () => {
    // Type-level verification: all fields from the contract must be assignable.
    const fullPayload: GenerateRepliesRequest = {
      thread_id: "thread_full_schema",
      tone: "friendly",
      length: "short",
      language: "en",
      instruction: "Decline politely",
      thread_fingerprint: "fp_abc123",
    };

    const result = await api.generateReplies(fullPayload);
    expect(result.suggestions).toHaveLength(3);
    expect(result.request_id).toBeTruthy();
  });

  it("passes thread_fingerprint through to the mock response", async () => {
    const result = await api.generateReplies({
      thread_id: "thread_fp_test",
      tone: "concise",
      length: "detailed",
      language: "en",
      thread_fingerprint: "fp_sentinel_value",
    });

    expect(result.thread_fingerprint).toBe("fp_sentinel_value");
  });
});
