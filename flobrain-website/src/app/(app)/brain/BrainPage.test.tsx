import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import BrainPage from "./page";
import * as florouter from "./lib/florouter";

vi.mock("./lib/florouter", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./lib/florouter")>()),
  checkFloRouterHealth: vi.fn(),
  routeChat: vi.fn(),
  suggestModels: vi.fn(),
}));

// The page renders SettingsDialog, which uses TanStack Query (the app's
// root layout provides the client; tests must too).
function renderBrainPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <BrainPage />
    </QueryClientProvider>
  );
}

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({ isAuthenticated: false, isLoading: false }),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/app/home/components/left-panel", () => ({
  LeftPanel: () => <div data-testid="left-panel">LeftPanel</div>,
}));

vi.mock("./components/ChatArea/index", () => ({
  default: () => <div data-testid="chat-area">ChatArea</div>,
}));

vi.mock("./components/MessageInput/index", () => ({
  default: ({ onSendMessage, disabled }: { onSendMessage: (text: string) => void; disabled?: boolean }) => (
    <div data-testid="message-input">
      <button type="button" disabled={disabled} onClick={() => onSendMessage("hello router")}>
        Mock send
      </button>
    </div>
  ),
}));

vi.mock("jspdf", () => ({ __esModule: true, default: vi.fn() }));

beforeEach(() => {
  vi.mocked(florouter.checkFloRouterHealth).mockResolvedValue(false);
  vi.mocked(florouter.routeChat).mockReset();
  vi.mocked(florouter.suggestModels).mockReset();
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

describe("BrainPage", () => {
  it("renders welcome content and left panel", () => {
    renderBrainPage();
    expect(screen.getByTestId("left-panel")).toBeInTheDocument();
    expect(screen.getByText("Welcome to FLOBRAIN")).toBeInTheDocument();
    expect(screen.getByText(/Start a new conversation/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Start New Chat/i })).toBeInTheDocument();
  });

  it("starts new chat when Start New Chat is clicked", () => {
    renderBrainPage();
    fireEvent.click(screen.getByRole("button", { name: /Start New Chat/i }));
    expect(screen.getByTestId("chat-area")).toBeInTheDocument();
    expect(screen.getByTestId("message-input")).toBeInTheDocument();
  });

  it("auto-pilot sends the message through FloRouter with model auto", async () => {
    vi.mocked(florouter.checkFloRouterHealth).mockResolvedValue(true);
    vi.mocked(florouter.routeChat).mockResolvedValue({
      text: "routed answer",
      routing: { model: "groq/x", auto: true, mode: "normal", taskType: "qa", difficulty: "easy" },
    });
    renderBrainPage();
    fireEvent.click(screen.getByRole("button", { name: /Start New Chat/i }));
    await screen.findByRole("switch", { name: "Auto-pilot" });
    fireEvent.click(screen.getByRole("button", { name: "Mock send" }));
    await waitFor(() => expect(florouter.routeChat).toHaveBeenCalled());
    const [messages, model, mode] = vi.mocked(florouter.routeChat).mock.calls[0];
    expect(model).toBe("auto");
    expect(mode).toBe("normal");
    expect(messages.at(-1)).toEqual({ role: "user", content: "hello router" });
  });

  it("auto-pilot off shows suggestions and sends to the picked model", async () => {
    vi.mocked(florouter.checkFloRouterHealth).mockResolvedValue(true);
    vi.mocked(florouter.suggestModels).mockResolvedValue({
      task_type: "qa",
      difficulty: "easy",
      pick: "groq/a",
      note: null,
      suggestions: [
        { position: 1, model: "groq/a", status: "eligible", reason: "Cheapest.", pass_rate: 1, cost_per_request_usd: 0.0001 },
        { position: 2, model: "groq/b", status: "eligible", reason: "Runner-up.", pass_rate: 1, cost_per_request_usd: 0.0002 },
      ],
    });
    vi.mocked(florouter.routeChat).mockResolvedValue({
      text: "answer",
      routing: { model: "groq/b", auto: false, mode: "max" },
    });
    renderBrainPage();
    fireEvent.click(screen.getByRole("button", { name: /Start New Chat/i }));
    fireEvent.click(await screen.findByRole("switch", { name: "Auto-pilot" }));
    fireEvent.click(screen.getByRole("radio", { name: "Max" }));
    fireEvent.click(screen.getByRole("button", { name: "Mock send" }));

    fireEvent.click(await screen.findByRole("button", { name: "Send to groq/b" }));
    expect(florouter.suggestModels).toHaveBeenCalledWith([{ role: "user", content: "hello router" }], "max", 5);
    await waitFor(() => expect(florouter.routeChat).toHaveBeenCalled());
    expect(vi.mocked(florouter.routeChat).mock.calls[0].slice(1)).toEqual(["groq/b", "max"]);
  });

  it("shows a quiet notice and keeps the demo flow when FloRouter is offline", async () => {
    renderBrainPage();
    fireEvent.click(screen.getByRole("button", { name: /Start New Chat/i }));
    expect(await screen.findByText(/FloRouter is offline/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Mock send" }));
    expect(florouter.routeChat).not.toHaveBeenCalled();
  });
});
