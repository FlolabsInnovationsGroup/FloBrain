import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  fetchQuickPrompts,
  type QuickPromptApi,
} from "@/lib/v2-api";

import {
  QuickPromptsScreen,
  filterQuickPrompts,
} from "./QuickPromptsScreen";

// Mock the API function.
vi.mock("@/lib/v2-api", () => ({
  fetchQuickPrompts: vi.fn(),
  v2Keys: {
    quickPrompts: ["v2", "brain", "prompts"],
  },
}));

// Keep these tests focused on the Quick Prompts screen.
vi.mock("./ChatScreen", () => ({
  ChatScreen: ({
    renderWelcome,
  }: {
    renderWelcome: () => ReactNode;
  }) => <div>{renderWelcome()}</div>,
}));

vi.mock("./useChatSession", () => ({
  useChatSession: () => ({}),
}));

const mockFetchQuickPrompts = vi.mocked(fetchQuickPrompts);

const mockPrompts: QuickPromptApi[] = [
  {
    id: 1,
    category: "summarize",
    title: "Summarize a document",
    description: "Get the important points from a document.",
    prompt: "Summarize this document",
  },
  {
    id: 2,
    category: "ideas",
    title: "Explore a design idea",
    description: "Explore creative ideas for your next project.",
    prompt: "Help me explore a design idea",
  },
  {
    id: 3,
    category: "writing",
    title: "Write a case study",
    description: "Create a detailed case study.",
    prompt: "Help me write a case study",
  },
  {
    id: 4,
    category: "planning",
    title: "Plan a project",
    description: "Organize tasks, goals, and milestones.",
    prompt: "Help me plan a project",
  },
];

function renderWithQuery(ui: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      {ui}
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  mockFetchQuickPrompts.mockResolvedValue(mockPrompts);
});

describe("filterQuickPrompts", () => {
  it("returns all prompts when no filter or search is applied", () => {
    expect(filterQuickPrompts(mockPrompts, "all", "")).toHaveLength(4);
  });

  it("filters prompts by category", () => {
    expect(
      filterQuickPrompts(mockPrompts, "writing", "").map((p) => p.title),
    ).toEqual(["Write a case study"]);
  });

  it("filters prompts by search text", () => {
    expect(
      filterQuickPrompts(mockPrompts, "all", "milestones").map(
        (p) => p.title,
      ),
    ).toEqual(["Plan a project"]);
  });

  it("combines category and search filters", () => {
    expect(
      filterQuickPrompts(mockPrompts, "planning", "milestones"),
    ).toHaveLength(1);

    expect(
      filterQuickPrompts(mockPrompts, "writing", "milestones"),
    ).toHaveLength(0);
  });
});

describe("QuickPromptsScreen", () => {
  it("fetches and renders prompts from the API", async () => {
    renderWithQuery(<QuickPromptsScreen />);

    expect(await screen.findByText("Write a case study")).toBeInTheDocument();
    expect(screen.getByText("Summarize a document")).toBeInTheDocument();
    expect(screen.getByText("Explore a design idea")).toBeInTheDocument();
    expect(screen.getByText("Plan a project")).toBeInTheDocument();

    expect(mockFetchQuickPrompts).toHaveBeenCalledTimes(1);
  });

  it("filters API prompts using the category chips", async () => {
    renderWithQuery(<QuickPromptsScreen />);

    await screen.findByText("Write a case study");

    fireEvent.click(screen.getByRole("button", { name: "Planning" }));

    expect(screen.getByRole("button", { name: "Planning" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    expect(screen.getAllByRole("link")).toHaveLength(1);

    expect(
      screen.getByRole("link", { name: /Plan a project/ }),
    ).toHaveAttribute(
      "href",
      expect.stringContaining("/ai-buddies?prompt="),
    );
  });

  it("filters API prompts using the search input", async () => {
    renderWithQuery(<QuickPromptsScreen />);

    await screen.findByText("Write a case study");

    fireEvent.change(screen.getByLabelText("Search prompts"), {
      target: { value: "milestones" },
    });

    expect(
      screen.getByRole("link", { name: /Plan a project/ }),
    ).toBeInTheDocument();

    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("shows a message when no prompts match the search", async () => {
    renderWithQuery(<QuickPromptsScreen />);

    await screen.findByText("Write a case study");

    fireEvent.change(screen.getByLabelText("Search prompts"), {
      target: { value: "zzz" },
    });

    expect(
      screen.getByText("No prompts match your search."),
    ).toBeInTheDocument();
  });

  it("shows a loading message while the API request is pending", () => {
    mockFetchQuickPrompts.mockImplementation(
      () => new Promise<QuickPromptApi[]>(() => {}),
    );

    renderWithQuery(<QuickPromptsScreen />);

    expect(screen.getByRole("status")).toHaveTextContent(
      "Loading prompts...",
    );
  });

  it("shows an error message when the API request fails", async () => {
    mockFetchQuickPrompts.mockRejectedValue(
      new Error("Failed to fetch prompts"),
    );

    renderWithQuery(<QuickPromptsScreen />);

    expect(
      await screen.findByText(
        "Unable to load prompts. Please try again.",
      ),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Try again" }),
    ).toBeInTheDocument();
  });

  it("shows an empty message when the API returns no prompts", async () => {
    mockFetchQuickPrompts.mockResolvedValue([]);

    renderWithQuery(<QuickPromptsScreen />);

    expect(
      await screen.findByText("No quick prompts are available yet."),
    ).toBeInTheDocument();
  });
});