import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import DeveloperTabs from "./DeveloperTabs";

vi.mock("next/navigation", () => ({ usePathname: () => "/developer/widgets" }));

describe("DeveloperTabs", () => {
  it("marks the current section", () => {
    render(<DeveloperTabs />);
    const tab = screen.getByRole("tab", { name: "Widgets" });
    expect(tab).toHaveAttribute("aria-selected", "true");
    expect(tab).toHaveAttribute("href", "/developer/widgets");
  });
});
