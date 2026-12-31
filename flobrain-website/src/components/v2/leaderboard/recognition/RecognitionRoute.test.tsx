import { fireEvent, screen, waitFor } from "@testing-library/react";
import { AxiosError, type AxiosResponse } from "axios";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { fetchRecognitions, submitNomination } from "@/lib/api/rewards";
import { fetchProfile } from "@/lib/api/settings";
import { fetchUserDirectory } from "@/lib/api/users";
import { renderWithProviders } from "@/test/render";

import { RecognitionRoute } from "./RecognitionRoute";
import { RECOGNITION_DATA } from "./mockData";

vi.mock("@/lib/api/rewards", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/rewards")>()),
  fetchRecognitions: vi.fn(),
  submitNomination: vi.fn(),
}));
vi.mock("@/lib/api/users", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/users")>()),
  fetchUserDirectory: vi.fn(),
}));
vi.mock("@/lib/api/settings", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/settings")>()),
  fetchProfile: vi.fn(),
}));

const person = (id: string, name: string) => ({ id, name, teams: [] });

async function openForm() {
  fireEvent.click(await screen.findByRole("button", { name: "Nominate a Teammate" }));
  await screen.findByRole("option", { name: "Dina Tarek" });
}

function fillAndSubmit() {
  const set = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  set("Teammate", "u-dina");
  set("What for", "guidance");
  set("Headline", "Design hero");
  set("What did they do?", "Shipped the tokens.");
  fireEvent.click(screen.getByRole("button", { name: "Submit Nomination" }));
}

describe("RecognitionRoute", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/leaderboard/recognition");
    vi.mocked(fetchRecognitions).mockReset().mockResolvedValue(RECOGNITION_DATA);
    vi.mocked(submitNomination).mockReset();
    vi.mocked(fetchProfile).mockResolvedValue({ id: "u-me" } as never);
    vi.mocked(fetchUserDirectory).mockResolvedValue({
      results: [person("u-me", "Claudia Lopez"), person("u-dina", "Dina Tarek")],
    } as never);
  });

  it("sends a nomination, says it awaits approval and reloads the totals", async () => {
    vi.mocked(submitNomination).mockResolvedValue({
      status: "pending",
      nominationsLeftThisWeek: 2,
    });
    renderWithProviders(<RecognitionRoute />);
    await openForm();

    // You can't nominate yourself, so you aren't offered.
    await waitFor(() =>
      expect(screen.queryByRole("option", { name: "Claudia Lopez" })).not.toBeInTheDocument()
    );
    expect(screen.getByText(/An approved nomination earns/)).toHaveTextContent("ƒ50");
    fillAndSubmit();

    expect(await screen.findByRole("dialog", { name: "Nomination sent" })).toHaveTextContent(
      "once it is approved"
    );
    expect(vi.mocked(submitNomination).mock.calls[0][0]).toEqual({
      nominee_id: "u-dina",
      category: "guidance",
      title: "Design hero",
      message: "Shipped the tokens.",
    });
    expect(fetchRecognitions).toHaveBeenCalledTimes(2);

    fireEvent.click(screen.getByRole("button", { name: "Nominate someone else" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Headline")).toHaveValue("");
  });

  it("sends once on a double click", async () => {
    vi.mocked(submitNomination).mockResolvedValue({
      status: "pending",
      nominationsLeftThisWeek: 2,
    });
    renderWithProviders(<RecognitionRoute />);
    await openForm();
    fillAndSubmit();
    fireEvent.click(screen.getByRole("button", { name: "Submit Nomination" }));
    await screen.findByRole("dialog", { name: "Nomination sent" });
    expect(submitNomination).toHaveBeenCalledTimes(1);
  });

  it("confirms only after the API succeeds", async () => {
    let succeed = () => {};
    vi.mocked(submitNomination).mockReturnValue(
      new Promise((resolve) => {
        succeed = () => resolve({ status: "pending", nominationsLeftThisWeek: 2 });
      })
    );
    renderWithProviders(<RecognitionRoute />);
    await openForm();
    fillAndSubmit();
    expect(await screen.findByRole("button", { name: "Sending..." })).toBeDisabled();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    succeed();
    expect(await screen.findByRole("dialog", { name: "Nomination sent" })).toBeInTheDocument();
  });

  it("names the field the API refused, and lets you try again", async () => {
    const response = { status: 400, data: { title: ["This field may not be blank."] } };
    vi.mocked(submitNomination).mockRejectedValue(
      new AxiosError("Bad request", undefined, undefined, undefined, response as AxiosResponse)
    );
    renderWithProviders(<RecognitionRoute />);
    await openForm();
    fillAndSubmit();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Headline: This field may not be blank."
    );
    fireEvent.click(screen.getByRole("button", { name: "Submit Nomination" }));
    await waitFor(() => expect(submitNomination).toHaveBeenCalledTimes(2));
  });

  it("keeps what you typed when the nomination is refused", async () => {
    vi.mocked(submitNomination).mockRejectedValue(new Error("You can send 5 nominations a week."));
    renderWithProviders(<RecognitionRoute />);
    await openForm();
    fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "You can send 5 nominations a week."
    );
    expect(screen.getByLabelText("Headline")).toHaveValue("Design hero");
  });

  it("disables Nominate once the weekly limit is used", async () => {
    vi.mocked(fetchRecognitions).mockResolvedValue({
      ...RECOGNITION_DATA,
      you: { ...RECOGNITION_DATA.you, nominationsLeftThisWeek: 0 },
    });
    renderWithProviders(<RecognitionRoute />);
    expect(await screen.findByRole("button", { name: "Nominate a Teammate" })).toBeDisabled();
  });

  it("stays usable when the backend has not been deployed yet", async () => {
    const response = { status: 404, data: "<!doctype html><title>Not Found</title>" };
    vi.mocked(fetchRecognitions).mockRejectedValue(
      new AxiosError("Not found", undefined, undefined, undefined, response as AxiosResponse)
    );
    renderWithProviders(<RecognitionRoute />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Not found.");
    expect(screen.getByRole("navigation", { name: "Leaderboard views" })).toBeInTheDocument();
  });

  it("offers a retry when the wall can't be loaded", async () => {
    vi.mocked(fetchRecognitions).mockRejectedValueOnce(new Error("Network down"));
    renderWithProviders(<RecognitionRoute />);
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("list", { name: "Recognitions" })).toBeInTheDocument();
  });
});
