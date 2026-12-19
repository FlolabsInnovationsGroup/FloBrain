import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";

import { toCreateProjectPayload } from "@/lib/projects";
import { CreateProjectForm, type CreateProjectOptions } from "./CreateProjectForm";

const options: CreateProjectOptions = {
  teams: [
    { id: "1", label: "Design Team" },
    { id: "2", label: "Flo-Brain backend" },
  ],
  people: [
    { id: "8f0c6a52-0000-4000-8000-000000000001", label: "Amara Okafor" },
    { id: "8f0c6a52-0000-4000-8000-000000000002", label: "Ben Lewis" },
  ],
};

function setup(props: Partial<Parameters<typeof CreateProjectForm>[0]> = {}) {
  const onSubmit = vi.fn();
  const onCancel = vi.fn();
  render(
    <CreateProjectForm options={options} onSubmit={onSubmit} onCancel={onCancel} {...props} />,
  );
  return { onSubmit, onCancel };
}

function change(label: string | RegExp, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Create Project" }));
}

describe("CreateProjectForm", () => {
  it("renders every field from the design", () => {
    setup();
    for (const label of [
      "Project name",
      "Team",
      /Description/,
      "Project manager",
      "Target due date",
      "Status",
    ]) {
      expect(screen.getByLabelText(label)).toBeInTheDocument();
    }
    const priority = screen.getByRole("group", { name: "Priority" });
    expect(within(priority).getByRole("radio", { name: "High" })).toBeChecked();
    expect(screen.getByRole("combobox", { name: "Add members" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
  });

  it("requires a name and a team, and focuses the first problem", () => {
    const { onSubmit } = setup();
    submit();

    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText("Enter a project name.")).toBeInTheDocument();
    expect(screen.getByText("Choose a team.")).toBeInTheDocument();
    expect(screen.getByLabelText("Project name")).toHaveFocus();
    expect(screen.getByLabelText("Project name")).toHaveAttribute("aria-invalid", "true");

    change("Project name", "Flohealth");
    expect(screen.queryByText("Enter a project name.")).not.toBeInTheDocument();
  });

  it("rejects a target date in the past", () => {
    const { onSubmit } = setup();
    change("Project name", "Flohealth");
    change("Team", "1");
    change("Target due date", "2000-01-01");
    submit();

    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText("Choose today or a later date.")).toBeInTheDocument();
  });

  it("submits the filled form and maps it to the API body", () => {
    const { onSubmit } = setup();
    change("Project name", "  Flohealth  ");
    change("Team", "2");
    change("Project manager", options.people[0].id);
    change("Target due date", "2099-06-30");
    change("Status", "at_risk");
    fireEvent.click(screen.getByRole("radio", { name: "Low" }));
    submit();

    expect(onSubmit).toHaveBeenCalledTimes(1);
    const form = onSubmit.mock.calls[0][0];
    expect(form.priority).toBe("low");
    expect(toCreateProjectPayload(form)).toEqual({
      name: "Flohealth",
      team_id: 2,
      team_lead_id: options.people[0].id,
      status: "at_risk",
      target_date: "2099-06-30",
      description: "",
      priority: "low",
      member_ids: [],
    });
  });

  it("sends nulls for the optional manager and date", () => {
    const { onSubmit } = setup();
    change("Project name", "Flohealth");
    change("Team", "1");
    submit();

    expect(toCreateProjectPayload(onSubmit.mock.calls[0][0])).toMatchObject({
      team_lead_id: null,
      target_date: null,
      status: "on_track",
    });
  });

  it("cancels, and blocks double submits while saving", () => {
    const { onSubmit, onCancel } = setup({ submitting: true });
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalled();

    const button = screen.getByRole("button", { name: "Creating…" });
    expect(button).toBeDisabled();
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
