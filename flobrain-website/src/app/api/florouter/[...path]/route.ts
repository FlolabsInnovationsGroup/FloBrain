import { NextRequest, NextResponse } from "next/server";

/**
 * Server-side proxy to FloRouter, the FloLabs AI router.
 *
 * The browser calls /api/florouter/<path>; this route forwards the call to
 * FLOROUTER_URL and adds FLOROUTER_API_KEY when set, so the key never reaches
 * the browser and there is no CORS setup. Only the paths the Brain chat needs
 * are forwarded.
 */

const DEFAULT_FLOROUTER_URL = "http://127.0.0.1:8300";
const ALLOWED_PATHS = new Set(["health", "v1/route/suggest", "v1/chat/completions"]);
const TIMEOUT_MS = 60_000;

type RouteContext = { params: Promise<{ path: string[] }> };

function upstreamUrl(path: string): string {
  const base = (process.env.FLOROUTER_URL || DEFAULT_FLOROUTER_URL).replace(/\/+$/, "");
  return `${base}/${path}`;
}

async function forward(request: NextRequest, context: RouteContext, method: "GET" | "POST") {
  const { path } = await context.params;
  const target = (path ?? []).join("/");
  if (!ALLOWED_PATHS.has(target)) {
    return NextResponse.json({ error: "Not found" }, { status: 404 });
  }

  const headers: Record<string, string> = { "content-type": "application/json" };
  const apiKey = process.env.FLOROUTER_API_KEY;
  if (apiKey) headers.authorization = `Bearer ${apiKey}`;

  try {
    const upstream = await fetch(upstreamUrl(target), {
      method,
      headers,
      body: method === "POST" ? await request.text() : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    const out = new Headers({
      "content-type": upstream.headers.get("content-type") ?? "application/json",
    });
    // The routing decision travels in x-florouter-* headers; pass those through.
    upstream.headers.forEach((value, name) => {
      if (name.toLowerCase().startsWith("x-florouter-")) out.set(name, value);
    });
    return new NextResponse(await upstream.text(), { status: upstream.status, headers: out });
  } catch {
    return NextResponse.json({ error: "FloRouter is unreachable" }, { status: 502 });
  }
}

export function GET(request: NextRequest, context: RouteContext) {
  return forward(request, context, "GET");
}

export function POST(request: NextRequest, context: RouteContext) {
  return forward(request, context, "POST");
}
