import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: http }));

import PreferencesSettings from "./index";

const preset = { id: "p1", name: "Focus", description: "Fewer interruptions", settings: {} };

function renderPrefs(preferences: unknown[]) {
  http.get.mockImplementation((url: string) =>
    Promise.resolve({ data: url === "/api/settings/presets/" ? [preset] : preferences })
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <PreferencesSettings />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe("PreferencesSettings", () => {
  it("names the current preset from preset_detail", async () => {
    renderPrefs([{ id: "u1", preset: "p1", preset_detail: preset, overrides: {}, updated_at: "" }]);
    expect(await screen.findByTestId("current-preset")).toHaveTextContent("Current preset: Focus");
  });

  it("shows no current preset line without one", async () => {
    renderPrefs([{ id: "u1", preset: null, preset_detail: null, overrides: {}, updated_at: "" }]);
    expect(await screen.findByText("Focus")).toBeInTheDocument();
    expect(screen.queryByTestId("current-preset")).not.toBeInTheDocument();
  });
});
