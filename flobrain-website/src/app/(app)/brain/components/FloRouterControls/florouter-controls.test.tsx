import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import FloRouterControls, { type ModelPickerState } from "./index";

function renderControls(overrides: Partial<React.ComponentProps<typeof FloRouterControls>> = {}) {
  const props = {
    available: true,
    mode: "normal" as const,
    onModeChange: vi.fn(),
    autoPilot: true,
    onAutoPilotChange: vi.fn(),
    picker: null,
    onPick: vi.fn(),
    onCancelPick: vi.fn(),
    ...overrides,
  };
  render(<FloRouterControls {...props} />);
  return props;
}

const picker: ModelPickerState = {
  prompt: "merge two lists",
  loading: false,
  result: {
    task_type: "code_generation",
    difficulty: "easy",
    pick: "groq/a",
    note: null,
    suggestions: [
      {
        position: 1,
        model: "groq/a",
        status: "eligible",
        reason: "Cheapest.",
        pass_rate: 1,
        cost_per_request_usd: 0.00007,
      },
      {
        position: 2,
        model: "groq/b",
        status: "below_bar",
        reason: "Under the bar.",
        pass_rate: 0.62,
        cost_per_request_usd: 0.002,
      },
    ],
  },
};

describe("FloRouterControls", () => {
  it("renders nothing while the health check runs", () => {
    const { container } = render(
      <FloRouterControls
        available={undefined}
        mode="normal"
        onModeChange={vi.fn()}
        autoPilot
        onAutoPilotChange={vi.fn()}
        picker={null}
        onPick={vi.fn()}
        onCancelPick={vi.fn()}
      />
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("shows a quiet notice when FloRouter is offline", () => {
    renderControls({ available: false });
    expect(screen.getByRole("status")).toHaveTextContent("FloRouter is offline");
    expect(screen.queryByRole("radiogroup")).not.toBeInTheDocument();
  });

  it("changes mode and toggles auto-pilot", () => {
    const props = renderControls();
    expect(screen.getByRole("radio", { name: "Normal" })).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByRole("radio", { name: "Max" }));
    expect(props.onModeChange).toHaveBeenCalledWith("max");
    fireEvent.click(screen.getByRole("switch", { name: "Auto-pilot" }));
    expect(props.onAutoPilotChange).toHaveBeenCalledWith(false);
  });

  it("lists suggestions and sends to the picked model", () => {
    const props = renderControls({ autoPilot: false, picker });
    expect(screen.getByText("100% pass · $0.000070/req")).toBeInTheDocument();
    expect(screen.getByText("router's pick")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Send to groq/b" }));
    expect(props.onPick).toHaveBeenCalledWith("groq/b");
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(props.onCancelPick).toHaveBeenCalled();
  });
});
