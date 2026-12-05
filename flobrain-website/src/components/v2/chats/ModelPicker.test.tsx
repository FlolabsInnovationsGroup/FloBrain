import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ModelPicker } from "./ModelPicker";

const options = [
  { value: "one", label: "Model one", description: "First source" },
  { value: "two", label: "Model two", description: "Second source" },
];

describe("ModelPicker", () => {
  it("stays closed until opened, then marks the current model", () => {
    render(<ModelPicker options={options} value="one" onChange={vi.fn()} />);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Model: Model one" }));
    expect(screen.getByRole("listbox", { name: "Choose a model" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /Model one/ })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(screen.getByRole("option", { name: /Model two/ })).toHaveAttribute(
      "aria-selected",
      "false"
    );
  });

  it("picks a model on click and closes", () => {
    const onChange = vi.fn();
    render(<ModelPicker options={options} value="one" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Model: Model one" }));
    fireEvent.click(screen.getByRole("option", { name: /Model two/ }));
    expect(onChange).toHaveBeenCalledWith("two");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("works from the keyboard", () => {
    const onChange = vi.fn();
    render(<ModelPicker options={options} value="one" onChange={onChange} />);
    const button = screen.getByRole("button", { name: "Model: Model one" });
    fireEvent.keyDown(button, { key: "ArrowDown" });
    const list = screen.getByRole("listbox");
    fireEvent.keyDown(list, { key: "ArrowDown" });
    fireEvent.keyDown(list, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith("two");
    expect(button).toHaveFocus();
  });

  it("closes on Escape and on a press outside without changing the model", () => {
    const onChange = vi.fn();
    render(<ModelPicker options={options} value="one" onChange={onChange} />);
    const button = screen.getByRole("button", { name: "Model: Model one" });

    fireEvent.click(button);
    fireEvent.keyDown(screen.getByRole("listbox"), { key: "Escape" });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    fireEvent.click(button);
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });
});
