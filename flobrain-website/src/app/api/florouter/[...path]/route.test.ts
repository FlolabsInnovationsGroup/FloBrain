import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { GET, POST } from "./route";

const ctx = (path: string[]) => ({ params: Promise.resolve({ path }) });

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("/api/florouter proxy", () => {
  it("rejects paths outside the allowlist", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const res = await GET(
      new NextRequest("http://localhost/api/florouter/v1/models"),
      ctx(["v1", "models"])
    );
    expect(res.status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("forwards to FLOROUTER_URL with the server-side key and passes routing headers back", async () => {
    vi.stubEnv("FLOROUTER_URL", "http://router.test:9000/");
    vi.stubEnv("FLOROUTER_API_KEY", "test-key");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response('{"ok":true}', {
        status: 200,
        headers: {
          "content-type": "application/json",
          "x-florouter-model": "m1",
          "set-cookie": "a=b",
        },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    const req = new NextRequest("http://localhost/api/florouter/v1/chat/completions", {
      method: "POST",
      body: '{"model":"auto"}',
    });
    const res = await POST(req, ctx(["v1", "chat", "completions"]));

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://router.test:9000/v1/chat/completions");
    expect(init.headers.authorization).toBe("Bearer test-key");
    expect(init.body).toBe('{"model":"auto"}');
    expect(res.status).toBe(200);
    expect(res.headers.get("x-florouter-model")).toBe("m1");
    expect(res.headers.get("set-cookie")).toBeNull();
    expect(await res.json()).toEqual({ ok: true });
  });

  it("returns 502 when FloRouter is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("ECONNREFUSED")));
    const res = await GET(
      new NextRequest("http://localhost/api/florouter/health"),
      ctx(["health"])
    );
    expect(res.status).toBe(502);
  });
});
