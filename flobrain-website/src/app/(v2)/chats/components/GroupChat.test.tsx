import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GroupChat } from "./GroupChat";

vi.mock("next/image", () => ({
  default: ({
    alt,
    src,
    width,
    height,
  }: {
    alt?: string;
    src?: string;
    width?: number;
    height?: number;
  }) => <img alt={alt ?? ""} src={src} width={width} height={height} />,
}));

describe("GroupChat", () => {
  beforeEach(() => {
    HTMLDialogElement.prototype.showModal = function () {
      this.setAttribute("open", "");
    };
    HTMLDialogElement.prototype.close = function (value?: string) {
      if (value !== undefined) this.returnValue = value;
      this.removeAttribute("open");
      this.dispatchEvent(new Event("close"));
    };
  });

  it("renders the group chat with the group action selected", () => {
    render(<GroupChat />);

    expect(screen.getByRole("heading", { name: "Welcome - group chat" })).toBeInTheDocument();
    expect(screen.getByText("12 members, 3 online")).toBeInTheDocument();
    expect(screen.getByText("Claudia Lopez")).toBeInTheDocument();
    expect(screen.getAllByText(/consectetur adipiscing elit/)).toHaveLength(5);
    expect(screen.getByRole("button", { name: "Group chat" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByRole("button", { name: "Direct messages" })).toHaveAttribute(
      "aria-pressed",
      "false"
    );
    expect(screen.getByRole("button", { name: "Add people" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Print conversation" })).toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: "Search group messages" })).toHaveAttribute(
      "placeholder",
      "Search Group Messages"
    );
    expect(screen.getByRole("textbox", { name: "Message" })).toHaveAttribute(
      "placeholder",
      "Message Welcome - chat..."
    );
  });

  it("filters messages and shows an empty state", () => {
    render(<GroupChat />);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search group messages" }), {
      target: { value: "SF -" },
    });

    expect(screen.getByText("SF - 04-5-2026")).toBeInTheDocument();
    expect(screen.queryByText("CG - 04-5-2026")).not.toBeInTheDocument();
    expect(screen.getAllByText(/consectetur adipiscing elit/)).toHaveLength(1);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search group messages" }), {
      target: { value: "zzzz" },
    });

    expect(screen.getByText("No messages match your search.")).toBeInTheDocument();
  });

  it("sends a message from Claudia Lopez and clears the composer", () => {
    render(<GroupChat />);

    const composer = screen.getByRole("textbox", { name: "Message" });
    fireEvent.change(composer, { target: { value: "Hello group" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(screen.getByText("Hello group")).toBeInTheDocument();
    expect(composer).toHaveValue("");
    expect(screen.getByText("Message sent.")).toBeInTheDocument();
  });

  it("keeps a new line on Shift+Enter and sends on Enter", () => {
    render(<GroupChat />);

    const composer = screen.getByRole("textbox", { name: "Message" });
    fireEvent.change(composer, { target: { value: "Hello" } });
    fireEvent.keyDown(composer, { key: "Enter", shiftKey: true });

    expect(screen.queryByRole("listitem", { name: /Hello/ })).not.toBeInTheDocument();
    expect(composer).toHaveValue("Hello");

    fireEvent.change(composer, { target: { value: "Hello\nthere" } });
    fireEvent.keyDown(composer, { key: "Enter" });

    expect(
      screen.getByText((_, element) => {
        return element?.classList.contains("fb-v2-chat-bubble") === true && element.textContent === "Hello\nthere";
      })
    ).toBeInTheDocument();
    expect(composer).toHaveValue("");
  });

  it("opens the direct conversation with Claudia C. Lopez", () => {
    render(<GroupChat />);

    fireEvent.click(screen.getByRole("button", { name: "Direct messages" }));

    expect(screen.getByRole("heading", { name: "Claudia C. Lopez" })).toBeInTheDocument();
    expect(screen.getByText("@clopez - online")).toBeInTheDocument();
    expect(screen.queryByText("12 members, 3 online")).not.toBeInTheDocument();
    expect(screen.queryByText("CG - 04-5-2026")).not.toBeInTheDocument();
    expect(screen.queryByText("MA - 04-6-2026")).not.toBeInTheDocument();
    expect(screen.getAllByText("CL - 04-6-2026")).toHaveLength(3);
    expect(screen.getByText("SF - 04-5-2026")).toBeInTheDocument();
    expect(screen.getByText("WD - 04-6-2026")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Direct messages" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByRole("button", { name: "Group chat" })).toHaveAttribute(
      "aria-pressed",
      "false"
    );
    expect(screen.getByRole("searchbox", { name: "Search direct messages" })).toHaveAttribute(
      "placeholder",
      "Search Direct Messages"
    );

    fireEvent.click(screen.getByRole("button", { name: "Group chat" }));

    expect(screen.getByRole("heading", { name: "Welcome - group chat" })).toBeInTheDocument();
    expect(screen.getByText("CG - 04-5-2026")).toBeInTheDocument();
  });

  it("opens the add-people dialog from the third action", () => {
    render(<GroupChat />);

    fireEvent.click(screen.getByRole("button", { name: "Add people" }));

    const dialog = screen.getByRole("dialog", { name: "Add People" });
    expect(dialog).toHaveAttribute("open");
    expect(screen.getByRole("heading", { name: "Add People" })).toBeInTheDocument();
    expect(screen.getByText("Start a direct message or create a group chat.")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Direct message" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "Group chat" })).toHaveAttribute("aria-checked", "false");
    expect(screen.getByRole("checkbox", { name: /Ceren Genc/ })).toBeChecked();
    expect(screen.getByRole("button", { name: "Start direct message" })).toBeEnabled();

    fireEvent.change(screen.getByRole("searchbox", { name: "Search people" }), {
      target: { value: "dina" },
    });
    expect(screen.getByRole("checkbox", { name: /Dina Tarek/ })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: /Ceren Genc/ })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("checkbox", { name: /Dina Tarek/ }));
    expect(screen.getByRole("button", { name: "Remove Dina Tarek" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove Ceren Genc" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("radio", { name: "Group chat" }));
    expect(screen.getByRole("button", { name: "Start group chat" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Start group chat" }));
    expect(screen.getByText("Group chat started with Dina Tarek.")).toBeInTheDocument();
    expect(dialog).not.toHaveAttribute("open");
  });

  it("opens the print dialog and prints from the Print button", () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
    render(<GroupChat />);

    fireEvent.click(screen.getByRole("button", { name: "Print conversation" }));

    const dialog = screen.getByRole("dialog", { name: "Print Conversation" });
    expect(print).not.toHaveBeenCalled();
    expect(screen.getByRole("combobox", { name: "Conversation" })).toHaveValue("group");
    expect(screen.getByRole("combobox", { name: "Start date" })).toHaveValue("04-1-2026");
    expect(screen.getByRole("combobox", { name: "End date" })).toHaveValue("04-6-2026");
    expect(screen.getByRole("checkbox", { name: "Timestamps" })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Participant list" })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Attachments" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "PDF" })).toBeChecked();
    expect(screen.getByText("42 messages, 6 pages")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("radio", { name: "Send to printer" }));
    fireEvent.click(screen.getByRole("button", { name: /^Print$/ }));

    expect(print).toHaveBeenCalledOnce();
    expect(screen.getByText("Opening the print dialog.")).toBeInTheDocument();
    expect(dialog).not.toHaveAttribute("open");
    print.mockRestore();
  });
});
