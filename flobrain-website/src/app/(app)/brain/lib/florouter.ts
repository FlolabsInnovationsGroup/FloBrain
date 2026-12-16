import type { Message, MessageRouting, RouterMode } from "@/types/chat";

/**
 * Browser-side client for FloRouter, the FloLabs AI router. Every call goes
 * through the Next.js proxy at /api/florouter, which holds any API key.
 */

const BASE = "/api/florouter";
const APP = "flobrain";

export const ROUTER_MODES: { value: RouterMode; label: string }[] = [
  { value: "eco", label: "Eco" },
  { value: "normal", label: "Normal" },
  { value: "max", label: "Max" },
];

export function modeLabel(mode: RouterMode): string {
  return ROUTER_MODES.find((m) => m.value === mode)?.label ?? mode;
}

export type ModelSuggestion = {
  position: number;
  model: string;
  status: string;
  reason: string;
  pass_rate: number | null;
  cost_per_request_usd: number | null;
};

export type SuggestResult = {
  task_type: string;
  difficulty: string;
  pick: string | null;
  note: string | null;
  suggestions: ModelSuggestion[];
};

export type RoutedReply = {
  text: string;
  routing: MessageRouting;
  promptTokens?: number;
  completionTokens?: number;
};

type ChatMessage = { role: "user" | "assistant"; content: string };

async function post(path: string, body: unknown): Promise<Response> {
  const res = await fetch(`${BASE}/${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`FloRouter returned ${res.status}`);
  return res;
}

/** True when the proxy can reach FloRouter. Never throws. */
export async function checkFloRouterHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${BASE}/health`, { cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

/** The conversation in OpenAI shape: text turns only, welcome message dropped. */
export function toRouterMessages(history: Message[], prompt: string): ChatMessage[] {
  const turns: ChatMessage[] = history
    .filter((m) => m.id !== "msg-welcome" && m.text)
    .map((m) => ({ role: m.type, content: m.text as string }));
  return [...turns, { role: "user", content: prompt }];
}

export async function suggestModels(
  messages: ChatMessage[],
  mode: RouterMode,
  limit = 5
): Promise<SuggestResult> {
  const res = await post("v1/route/suggest", { messages, metadata: { mode, app: APP }, limit });
  const data = (await res.json()) as SuggestResult;
  return { ...data, suggestions: (data.suggestions ?? []).slice(0, limit) };
}

/** Sends the chat through FloRouter. model "auto" lets the router pick. */
export async function routeChat(
  messages: ChatMessage[],
  model: string,
  mode: RouterMode
): Promise<RoutedReply> {
  const res = await post("v1/chat/completions", {
    model,
    messages,
    stream: false,
    metadata: { mode, app: APP },
  });
  const data = (await res.json()) as {
    model?: string;
    choices?: { message?: { content?: string } }[];
    usage?: { prompt_tokens?: number; completion_tokens?: number };
  };
  const header = (name: string) => res.headers.get(`x-florouter-${name}`) || undefined;
  return {
    text: data.choices?.[0]?.message?.content ?? "",
    promptTokens: data.usage?.prompt_tokens,
    completionTokens: data.usage?.completion_tokens,
    routing: {
      model: header("model") ?? data.model ?? model,
      auto: model === "auto",
      mode,
      taskType: header("task-type"),
      difficulty: header("difficulty"),
      cause: header("cause"),
    },
  };
}

export function formatPassRate(rate: number | null): string {
  return rate == null ? "–" : `${Math.round(rate * 100)}%`;
}

export function formatCost(usd: number | null): string {
  if (usd == null) return "–";
  if (usd === 0) return "$0";
  return usd < 0.01 ? `$${usd.toPrecision(2)}` : `$${usd.toFixed(3)}`;
}

/** One line saying which model answered and why. */
export function describeRouting(routing: MessageRouting): string {
  const parts = [routing.model];
  if (routing.auto) {
    const label = [routing.taskType?.replace(/_/g, " "), routing.difficulty]
      .filter(Boolean)
      .join(", ");
    if (label) parts.push(label);
    parts.push(`${modeLabel(routing.mode)} mode`);
    if (routing.cause && routing.cause !== "routed") parts.push(routing.cause.replace(/_/g, " "));
    return `Auto-pilot picked ${parts.join(" · ")}`;
  }
  parts.push(`${modeLabel(routing.mode)} mode`);
  return `You picked ${parts.join(" · ")}`;
}
