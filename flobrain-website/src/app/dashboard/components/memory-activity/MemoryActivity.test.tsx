import { screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { MemoryActivity } from ".";
import { api } from "@/lib/api";
import { renderWithProviders } from "@/test/render";

vi.mock("@/lib/api", () => ({
  api: {
    getDashboardMemoryActivity: vi.fn(),
  },
}));

const mockGetMemoryActivity = vi.mocked(api.getDashboardMemoryActivity);

const activity = {
  today_count: 1247,
  week_count: 8942,
  total_count: 127_400,
  week_percentage: "+2.3%",
  week_positive: true,
  heatmap: Array.from({ length: 7 }, () => Array.from({ length: 24 }, () => 0.5)),
};

describe("MemoryActivity Component", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetMemoryActivity.mockResolvedValue({ data: activity, status: 200 });
  });

  it("should render the Memory Activity title and subtitle", async () => {
    renderWithProviders(<MemoryActivity />);
    expect(screen.getByText("MEMORY ACTIVITY")).toBeInTheDocument();
    expect(await screen.findByText("Last 7 days")).toBeInTheDocument();
  });

  it("should render the stat cards from the API data", async () => {
    renderWithProviders(<MemoryActivity />);
    expect(await screen.findByText("1.2K")).toBeInTheDocument();
    expect(screen.getByText("TODAY")).toBeInTheDocument();
    expect(screen.getByText("chunks created")).toBeInTheDocument();
    expect(screen.getByText("THIS WEEK")).toBeInTheDocument();
    expect(screen.getByText("8.9K")).toBeInTheDocument();
    expect(screen.getByText("+2.3% trend")).toBeInTheDocument();
    expect(screen.getByText("TOTAL")).toBeInTheDocument();
    expect(screen.getByText("127.4K")).toBeInTheDocument();
  });

  it("should render the usage heatmap with days, time labels and legend", async () => {
    renderWithProviders(<MemoryActivity />);
    expect(await screen.findByText("Usage Heatmap")).toBeInTheDocument();
    for (const day of ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) {
      expect(screen.getAllByText(day).length).toBeGreaterThan(0);
    }
    for (const label of ["12 am", "6 am", "12 pm", "6 pm", "11 pm"]) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    expect(screen.getByText("Less")).toBeInTheDocument();
    expect(screen.getByText("More")).toBeInTheDocument();
  });

  it("should show an error message when the request fails", async () => {
    mockGetMemoryActivity.mockResolvedValue({ error: "Unauthorized", status: 401 });
    renderWithProviders(<MemoryActivity />);
    expect(
      await screen.findByText("Failed to load memory activity. Sign in may be required.")
    ).toBeInTheDocument();
  });
});
