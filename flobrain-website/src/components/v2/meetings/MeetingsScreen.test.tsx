import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MeetingsScreen } from "./MeetingsScreen";

describe("MeetingsScreen", () => {
  it("renders the active meeting state by default", () => {
    render(<MeetingsScreen />);

    expect(screen.getByRole("heading", { level: 1, name: "UX/UI Design" })).toBeInTheDocument();
    expect(screen.getByText("6/12/2026 11:00 A.M")).toBeInTheDocument();
    expect(screen.getByText("24:01:45")).toBeInTheDocument();
    expect(screen.getByText("Mohamed A.")).toBeInTheDocument();
    expect(screen.getByText("Good afternoon, everyone.")).toBeInTheDocument();
    expect(screen.getByText("We will start this meeting")).toBeInTheDocument();
    expect(screen.queryByText("No messages yet")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Leave" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enter Rooms" })).toBeInTheDocument();
    expect(screen.getAllByLabelText("Muted")).toHaveLength(4);
    expect(screen.getAllByLabelText("Microphone on")).toHaveLength(1);
  });

  it("switches to the waiting state on Leave and back to active on Enter Rooms", () => {
    render(<MeetingsScreen />);

    fireEvent.click(screen.getByRole("button", { name: "Leave" }));

    expect(
      screen.getByRole("heading", { level: 1, name: "UX/UI Design Meeting" })
    ).toBeInTheDocument();
    expect(screen.getByText("Fri, Dec 4, 2026 | 11:00 AM")).toBeInTheDocument();
    expect(screen.getByText("Waiting to start")).toBeInTheDocument();
    expect(screen.getByText("Waiting for participants to join")).toBeInTheDocument();
    expect(
      screen.getByText(
        "The meeting is scheduled for 11:00 AM. People will appear here as they join."
      )
    ).toBeInTheDocument();
    expect(screen.getByText("No messages yet")).toBeInTheDocument();
    expect(screen.getAllByLabelText("Waiting participant")).toHaveLength(5);
    expect(screen.getAllByText("Waiting...")).toHaveLength(5);
    expect(screen.queryByText("Good afternoon, everyone.")).not.toBeInTheDocument();
    expect(screen.queryByText("Mohamed A.")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Enter Rooms" }));

    expect(screen.getByRole("heading", { level: 1, name: "UX/UI Design" })).toBeInTheDocument();
    expect(screen.getByText("Mohamed A.")).toBeInTheDocument();
    expect(screen.getByText("Good afternoon, everyone.")).toBeInTheDocument();
    expect(screen.queryByText("Waiting to start")).not.toBeInTheDocument();
  });

  it("supports the chat channel toggle and local chat composer", () => {
    render(<MeetingsScreen />);

    const personal = screen.getByRole("button", { name: "Personal" });
    const group = screen.getByRole("button", { name: "Group" });
    expect(group).toHaveAttribute("aria-pressed", "true");
    expect(personal).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(personal);
    expect(personal).toHaveAttribute("aria-pressed", "true");
    expect(group).toHaveAttribute("aria-pressed", "false");

    const input = screen.getByRole("textbox", { name: "Type a message" });
    fireEvent.change(input, { target: { value: "Sounds good!" } });
    fireEvent.submit(input.closest("form") as HTMLFormElement);

    expect(screen.getByText("Sounds good!")).toBeInTheDocument();
    expect(input).toHaveValue("");
  });

  it("copies an upcoming meeting link", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    render(<MeetingsScreen />);

    fireEvent.click(screen.getByRole("button", { name: "Copy link for Multi-Modal Perception" }));

    expect(writeText).toHaveBeenCalledWith("https://zoom.us/j/1234");
  });

  it("toggles the microphone and camera controls", () => {
    render(<MeetingsScreen />);

    fireEvent.click(screen.getByRole("button", { name: "Mute microphone" }));
    expect(screen.getByRole("button", { name: "Unmute microphone" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );

    fireEvent.click(screen.getByRole("button", { name: "Turn off camera" }));
    expect(screen.getByRole("button", { name: "Turn on camera" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
  });

  it("renders the waiting screen directly when initialState is waiting", () => {
    render(<MeetingsScreen initialState="waiting" />);
    expect(
      screen.getByRole("heading", { level: 1, name: "UX/UI Design Meeting" })
    ).toBeInTheDocument();
    expect(screen.getByText("No messages yet")).toBeInTheDocument();
    const chat = screen.getByRole("complementary", { name: "Meeting chat" });
    expect(within(chat).getByRole("button", { name: "Group" })).toBeInTheDocument();
  });
});
