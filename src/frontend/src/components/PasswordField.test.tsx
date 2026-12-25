import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import PasswordField from "./PasswordField";

describe("PasswordField", () => {
  it("starts masked and toggles between hidden and visible", async () => {
    render(<PasswordField label="Password" />);
    const input = screen.getByLabelText("Password");
    expect(input).toHaveAttribute("type", "password");

    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(input).toHaveAttribute("type", "text");

    await userEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(input).toHaveAttribute("type", "password");
  });

  it("keeps what was typed when toggling", async () => {
    render(<PasswordField label="Password" />);
    await userEvent.type(screen.getByLabelText("Password"), "typed text");
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByLabelText("Password")).toHaveValue("typed text");
  });

  it("passes the usual TextField props through", () => {
    render(<PasswordField label="Password" error helperText="Too short" placeholder="••••" />);
    expect(screen.getByText("Too short")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("••••")).toBeInTheDocument();
  });
});
