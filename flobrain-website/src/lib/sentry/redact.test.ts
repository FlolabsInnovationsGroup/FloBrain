import { describe, expect, it } from "vitest";

import { redactAccessTokens } from "./redact";

describe("redactAccessTokens", () => {
  it("removes LiveKit tokens anywhere in an event and keeps the rest", () => {
    const event = {
      spans: [{ description: "GET https://lk.test/rtc/validate?access_token=abc.def&sdk=js", start: 1 }],
      data: { url: "wss://lk.test/rtc?access_token=abc.def" },
    };
    expect(redactAccessTokens(event)).toEqual({
      spans: [{ description: "GET https://lk.test/rtc/validate?access_token=[redacted]&sdk=js", start: 1 }],
      data: { url: "wss://lk.test/rtc?access_token=[redacted]" },
    });
  });
});
