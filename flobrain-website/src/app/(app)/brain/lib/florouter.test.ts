import { afterEach, describe, expect, it, vi } from "vitest";
import type { Message } from "@/types/chat";
import {
  checkFloRouterHealth,
  describeRouting,
  formatCost,
  formatPassRate,
  routeChat,
  suggestModels,
  toRouterMessages,
} from "./florouter";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("toRouterMessages", () => {
  it("drops the welcome message and appends the prompt", () => {
    const history: Message[] = [
      { id: "msg-welcome", type: "assistant", text: "Hello!" },
      { id: "1", type: "user", text: "hi" },
      { id: "2", type: "assistant", text: "hey" },
      { id: "3", type: "user", image: "data:x" },
    ];
    expect(toRouterMessages(history, "next")).toEqual([
      { role: "user", content: "hi" },
      { role: "assistant", content: "hey" },
      { role: "user", content: "next" },
    ]);
  });
});

describe("formatting", () => {
  it("formats pass rate and cost", () => {
    expect(formatPassRate(0.8125)).toBe("81%");
    expect(formatPassRate(null)).toBe("–");
    expect(formatCost(6.761e-5)).toBe("$0.000068");
    expect(formatCost(0.25)).toBe("$0.250");
    expect(formatCost(null)).toBe("–");
  });

  it("describes an auto-pilot pick with task, difficulty and mode", () => {
    expect(
      describeRouting({
        model: "m1",
        auto: true,
        mode: "eco",
        taskType: "qa",
        difficulty: "easy",
        cause: "routed",
      })
    ).toBe("Auto-pilot picked m1 · qa, easy · Eco mode");
    expect(describeRouting({ model: "m2", auto: false, mode: "max" })).toBe(
      "You picked m2 · Max mode"
    );
  });
});

describe("API calls", () => {
  it("routeChat posts to the proxy and reads the x-florouter headers", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          model: "m1",
          choices: [{ message: { content: "answer" } }],
          usage: { prompt_tokens: 3, completion_tokens: 4 },
        }),
        {
          status: 200,
          headers: {
            "x-florouter-model": "groq/x",
            "x-florouter-task-type": "qa",
            "x-florouter-difficulty": "easy",
            "x-florouter-cause": "routed",
          },
        }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const reply = await routeChat([{ role: "user", content: "hi" }], "auto", "eco");

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/florouter/v1/chat/completions");
    expect(JSON.parse(init.body)).toMatchObject({
      model: "auto",
      metadata: { mode: "eco", app: "flobrain" },
    });
    expect(reply).toEqual({
      text: "answer",
      promptTokens: 3,
      completionTokens: 4,
      routing: {
        model: "groq/x",
        auto: true,
        mode: "eco",
        taskType: "qa",
        difficulty: "easy",
        cause: "routed",
      },
    });
  });

  it("suggestModels returns at most the limit", async () => {
    const suggestions = Array.from({ length: 7 }, (_, i) => ({ position: i + 1, model: `m${i}` }));
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify({ task_type: "qa", suggestions }), { status: 200 })
        )
    );
    const result = await suggestModels([{ role: "user", content: "hi" }], "normal", 5);
    expect(result.suggestions).toHaveLength(5);
  });

  it("throws on an error status and reports health as false when unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 502 })));
    await expect(routeChat([], "auto", "normal")).rejects.toThrow("502");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("down")));
    await expect(checkFloRouterHealth()).resolves.toBe(false);
  });
});
