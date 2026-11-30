import { screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { WorkflowEngine } from ".";
import { api } from "@/lib/api";
import { renderWithProviders } from "@/test/render";

vi.mock("@/lib/api", () => ({
  api: {
    getDashboardErrorLogs: vi.fn(),
  },
}));

const mockGetErrorLogs = vi.mocked(api.getDashboardErrorLogs);

const logs = {
  "error-logs": [
    {
      level: "error" as const,
      message: "Sentiment Analysis - API rate limit exceeded",
      timestamp: "2 min ago",
    },
    { level: "error" as const, message: "Memory Retrieval Timeout", timestamp: "5 min ago" },
    { level: "warning" as const, message: "High Memory Usage Detected", timestamp: "12 min ago" },
  ],
};

describe("WorkflowEngine Component", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetErrorLogs.mockResolvedValue({ data: logs, status: 200 });
  });

  it("should render the title and subtitle", async () => {
    renderWithProviders(<WorkflowEngine />);
    expect(screen.getByText("WORKFLOW ENGINE")).toBeInTheDocument();
    expect(await screen.findByText("Recent errors & warnings")).toBeInTheDocument();
  });

  it("should count critical errors and warnings in the badges", async () => {
    renderWithProviders(<WorkflowEngine />);
    expect(await screen.findByText("2 Critical")).toBeInTheDocument();
    expect(screen.getByText("1 Warnings")).toBeInTheDocument();
  });

  it("should render each alert with its timestamp", async () => {
    renderWithProviders(<WorkflowEngine />);
    for (const { message, timestamp } of logs["error-logs"]) {
      expect(await screen.findByText(message)).toBeInTheDocument();
      expect(screen.getAllByText(timestamp).length).toBeGreaterThan(0);
    }
  });

  it("should show an empty message when there are no alerts", async () => {
    mockGetErrorLogs.mockResolvedValue({ data: { "error-logs": [] }, status: 200 });
    renderWithProviders(<WorkflowEngine />);
    expect(await screen.findByText("No recent errors or warnings.")).toBeInTheDocument();
  });

  it("should show an error message when the request fails", async () => {
    mockGetErrorLogs.mockResolvedValue({ error: "Unauthorized", status: 401 });
    renderWithProviders(<WorkflowEngine />);
    expect(
      await screen.findByText("Failed to load error logs. Sign in may be required.")
    ).toBeInTheDocument();
  });
});
