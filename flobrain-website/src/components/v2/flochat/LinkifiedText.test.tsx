import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LinkifiedText, splitLinks } from "./LinkifiedText";

describe("LinkifiedText", () => {
  it("links only http(s) URLs with safe rel", () => {
    render(
      <p>
        <LinkifiedText text={"See https://example.com/a?b=1. and javascript:alert(1) or ftp://x.y"} />
      </p>
    );
    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute("href", "https://example.com/a?b=1");
    expect(links[0]).toHaveAttribute("rel", "noopener noreferrer");
    expect(links[0]).toHaveAttribute("target", "_blank");
    expect(screen.getByText(/javascript:alert\(1\)/)).toBeInTheDocument();
  });

  it("renders HTML as plain text", () => {
    const { container } = render(<LinkifiedText text={'<img src=x onerror="alert(1)"><b>hi</b>'} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
    expect(container.textContent).toBe('<img src=x onerror="alert(1)"><b>hi</b>');
  });

  it("keeps trailing punctuation out of links", () => {
    expect(splitLinks("(http://a.test/x),")).toEqual([
      { type: "text", value: "(" },
      { type: "link", value: "http://a.test/x", href: "http://a.test/x" },
      { type: "text", value: ")," },
    ]);
  });
});
