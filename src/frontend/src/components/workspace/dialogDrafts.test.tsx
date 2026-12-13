import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import CreateWorkspaceDialog from "./CreateWorkspaceDialog";
import CreateTeamDialog from "./CreateTeamDialog";
import InviteMemberDialog from "./InviteMemberDialog";

// Like the real pages: the dialog stays mounted and a button reopens it
function Reopenable({ children }: { children: (p: { open: boolean; onClose: () => void }) => React.ReactNode }) {
  const [open, setOpen] = useState(true);
  return (
    <>
      <button onClick={() => setOpen(true)}>reopen</button>
      {children({ open, onClose: () => setOpen(false) })}
    </>
  );
}

describe("dialogs keep an unsent draft (METTON-411)", () => {
  it("workspace name survives closing with the X and reopening", async () => {
    const user = userEvent.setup();
    render(<Reopenable>{(p) => <CreateWorkspaceDialog {...p} />}</Reopenable>);

    await user.type(screen.getByLabelText(/workspace name/i), "Acme");
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    await user.click(screen.getByText("reopen"));

    expect(await screen.findByLabelText(/workspace name/i)).toHaveValue("Acme");
  });

  it("workspace name is thrown away by Cancel", async () => {
    const user = userEvent.setup();
    render(<Reopenable>{(p) => <CreateWorkspaceDialog {...p} />}</Reopenable>);

    await user.type(screen.getByLabelText(/workspace name/i), "Acme");
    await user.click(screen.getByRole("button", { name: /cancel/i }));
    await user.click(screen.getByText("reopen"));

    expect(await screen.findByLabelText(/workspace name/i)).toHaveValue("");
  });

  it("team name and description survive closing, and Cancel discards them", async () => {
    const user = userEvent.setup();
    render(
      <Reopenable>{(p) => <CreateTeamDialog {...p} existingMembers={[]} />}</Reopenable>
    );

    await user.type(screen.getByLabelText(/team name/i), "Design");
    await user.type(screen.getByLabelText(/description/i), "Pixels");
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    await user.click(screen.getByText("reopen"));
    expect(await screen.findByLabelText(/team name/i)).toHaveValue("Design");
    expect(screen.getByLabelText(/description/i)).toHaveValue("Pixels");

    await user.click(screen.getByRole("button", { name: /^cancel$/i }));
    await user.click(screen.getByText("reopen"));
    expect(await screen.findByLabelText(/team name/i)).toHaveValue("");
  });

  it("invitations still waiting to be sent survive closing, and Cancel discards them", async () => {
    const user = userEvent.setup();
    render(
      <Reopenable>
        {(p) => <InviteMemberDialog {...p} slug="acme" teams={[]} />}
      </Reopenable>
    );

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: "friend@example.com" },
    });
    await user.click(screen.getByRole("button", { name: /^add$/i }));
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    await user.click(screen.getByText("reopen"));
    expect(await screen.findByText("friend@example.com")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^cancel$/i }));
    await user.click(screen.getByText("reopen"));
    await screen.findByLabelText(/email address/i);
    expect(screen.queryByText("friend@example.com")).toBeNull();
  }, 15000);
});
