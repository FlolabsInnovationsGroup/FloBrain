import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { MeetingsHomeScreen } from "./MeetingsHomeScreen";

describe("MeetingsHomeScreen", () => {
  it("renders the meetings list from the Figma home frame", () => {
    render(<MeetingsHomeScreen />);

    expect(screen.getByRole("tab", { name: "Meetings" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getAllByText("Multi-Modal Perception").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: "Join Now" })).toHaveAttribute(
      "href",
      "/meetings/multi-modal-perception/join"
    );
    expect(screen.getAllByRole("button", { name: "Remind Me" }).length).toBeGreaterThan(0);
    expect(screen.getByText("December 2026")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Join" })[0]).toHaveAttribute(
      "href",
      "/meetings/multi-modal-perception/join"
    );
  });

  it("filters the list by team and sets a reminder", () => {
    render(<MeetingsHomeScreen />);

    fireEvent.click(screen.getByRole("button", { name: "Robotics" }));
    expect(screen.getAllByText("Multi-Modal Perception").length).toBeGreaterThan(0);
    expect(
      [...document.querySelectorAll(".fb-meeting-home-title")].map((node) => node.textContent)
    ).toEqual(["Multi-Modal Perception"]);

    fireEvent.click(screen.getByRole("button", { name: "All teams" }));
    fireEvent.click(screen.getAllByRole("button", { name: "Remind Me" })[0]);
    expect(screen.getByRole("button", { name: "Reminder set" })).toBeInTheDocument();
  });

  it("renders the recordings table and selected recording", () => {
    render(<MeetingsHomeScreen tab="recordings" />);

    expect(screen.getByRole("tab", { name: "Recordings" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByPlaceholderText("Search recordings, people or topics...")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Last 30 days" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getAllByText("Front End Weekly").length).toBeGreaterThan(0);
    expect(screen.getAllByText("48:13").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Watch recording" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Transcript" })).toBeInTheDocument();
  });
});
