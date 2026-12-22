import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TypingIndicator, typingText } from "./TypingIndicator";

const u = (name: string) => ({ id: name, name });

describe("TypingIndicator", () => {
  it("phrases one, two, three and more typists", () => {
    expect(typingText([])).toBe("");
    expect(typingText([u("Ana")])).toBe("Ana is typing…");
    expect(typingText([u("Ana"), u("Ben")])).toBe("Ana and Ben are typing…");
    expect(typingText([u("Ana"), u("Ben"), u("Cy")])).toBe("Ana, Ben and Cy are typing…");
    expect(typingText([u("Ana"), u("Ben"), u("Cy"), u("Di")])).toBe("Ana, Ben and 2 others are typing…");
  });

  it("renders names as text in a polite live region", () => {
    const { container } = render(<TypingIndicator users={[u("<b>Eve</b>")]} />);
    expect(screen.getByText("<b>Eve</b> is typing…")).toHaveAttribute("aria-live", "polite");
    expect(container.querySelector("b")).toBeNull();
  });
});
