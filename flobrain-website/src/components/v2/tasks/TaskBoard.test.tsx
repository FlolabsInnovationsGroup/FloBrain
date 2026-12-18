import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { renderWithProviders } from "@/test/render";
import { TaskBoard } from "./TaskBoard";
import { boardTask, emptyBoard } from "./taskFixtures";

const api = vi.hoisted(() => ({
  fetchTaskBoard: vi.fn(),
  updateBoardTask: vi.fn(),
  createBoardTask: vi.fn(),
  deleteBoardTask: vi.fn(),
}));
vi.mock("@/lib/api/tasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/tasks")>()),
  ...api,
}));

const board = emptyBoard({
  tasks: { ...emptyBoard().tasks, todo: [boardTask({ id: 4, title: "Write spec", status: "todo" })] },
});

function column(name: RegExp) {
  return screen.getByRole("region", { name });
}

beforeEach(() => {
  for (const fn of Object.values(api)) fn.mockReset();
  api.fetchTaskBoard.mockResolvedValue(board);
});

describe("TaskBoard", () => {
  it("renders the board columns with their tasks", async () => {
    renderWithProviders(<TaskBoard scope={{ kind: "personal" }} linkBase="/tasks" />);

    expect(await screen.findByRole("link", { name: "Write spec" })).toHaveAttribute("href", "/tasks/4");
    expect(column(/^To Do \(1\)/)).toBeInTheDocument();
    expect(column(/^Done \(0\)/)).toBeInTheDocument();
    expect(api.fetchTaskBoard).toHaveBeenCalledWith({ kind: "personal" });
  });

  it("moves a task optimistically and keeps it after the server agrees", async () => {
    let resolve: (value: unknown) => void = () => {};
    api.updateBoardTask.mockReturnValue(new Promise((r) => (resolve = r)));
    renderWithProviders(<TaskBoard scope={{ kind: "team", teamId: 7 }} linkBase="/leadership/tasks" />);

    fireEvent.change(await screen.findByLabelText("Move Write spec"), { target: { value: "done" } });

    await waitFor(() => expect(within(column(/^Done/)).getByText("Write spec")).toBeInTheDocument());
    expect(api.updateBoardTask).toHaveBeenCalledWith({ kind: "team", teamId: 7 }, 4, { status: "done" });

    api.fetchTaskBoard.mockResolvedValue(
      emptyBoard({ tasks: { ...emptyBoard().tasks, done: [boardTask({ id: 4, title: "Write spec", status: "done" })] } })
    );
    resolve(boardTask({ id: 4, status: "done" }));
    await waitFor(() => expect(within(column(/^Done/)).getByText("Write spec")).toBeInTheDocument());
  });

  it("rolls the move back and shows the error when the server refuses", async () => {
    api.updateBoardTask.mockRejectedValue(new Error("Not allowed"));
    renderWithProviders(<TaskBoard scope={{ kind: "personal" }} linkBase="/tasks" />);

    fireEvent.change(await screen.findByLabelText("Move Write spec"), { target: { value: "blocked" } });

    expect(await screen.findByText("Not allowed")).toBeInTheDocument();
    await waitFor(() => expect(within(column(/^To Do/)).getByText("Write spec")).toBeInTheDocument());
    expect(within(column(/^Blocked/)).queryByText("Write spec")).not.toBeInTheDocument();
  });

  it("supports drag and drop between columns", async () => {
    api.updateBoardTask.mockResolvedValue(boardTask({ id: 4, status: "in_review" }));
    renderWithProviders(<TaskBoard scope={{ kind: "personal" }} linkBase="/tasks" />);
    const card = (await screen.findByText("Write spec")).closest("li") as HTMLElement;
    const data = new Map<string, string>();
    const dataTransfer = {
      setData: (type: string, value: string) => data.set(type, value),
      getData: (type: string) => data.get(type) ?? "",
      get types() {
        return Array.from(data.keys());
      },
      effectAllowed: "",
      dropEffect: "",
    };

    fireEvent.dragStart(card, { dataTransfer });
    fireEvent.dragOver(column(/^In Review/), { dataTransfer });
    fireEvent.drop(column(/^In Review/), { dataTransfer });

    await waitFor(() =>
      expect(api.updateBoardTask).toHaveBeenCalledWith({ kind: "personal" }, 4, { status: "in_review" })
    );
  });

  it("adds a task to To Do and validates the title", async () => {
    api.createBoardTask.mockResolvedValue(boardTask({ id: 9 }));
    renderWithProviders(<TaskBoard scope={{ kind: "personal" }} linkBase="/tasks" />);
    await screen.findByText("Write spec");

    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(await screen.findByText("Enter a task title.")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("New task title"), { target: { value: " New one " } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    await waitFor(() =>
      expect(api.createBoardTask).toHaveBeenCalledWith({ kind: "personal" }, { title: "New one", status: "todo" })
    );
  });

  it("shows an error state when the board fails to load", async () => {
    api.fetchTaskBoard.mockRejectedValue(new Error("You are not a member of this team."));
    renderWithProviders(<TaskBoard scope={{ kind: "team", teamId: 3 }} linkBase="/leadership/tasks" />);
    expect(await screen.findByText("You are not a member of this team.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
