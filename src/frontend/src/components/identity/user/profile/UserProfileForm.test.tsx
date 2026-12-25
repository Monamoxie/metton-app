import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import UserProfileForm from "./UserProfileForm";
import * as UserService from "@/services/user-service";
import { UserProfile } from "@/types/identity";

vi.mock("@/services/user-service");
vi.mock("next-intl", () => ({ useTranslations: () => (key: string) => key }));

const user: UserProfile = {
  public_id: "abc123",
  email: "alex@example.com",
  name: "Alex Morgan",
  is_active: true,
  position: null,
  company: null,
  profile_summary: null,
  profile_photo: null,
  date_joined: new Date(),
  email_verified: true,
};

const saved = () => {
  const sent = vi.mocked(UserService.updateProfile).mock.calls[0][0] as FormData;
  return { enabled: sent.get("thank_you_enabled"), delay: sent.get("thank_you_delay_minutes") };
};

describe("UserProfileForm thank-you emails", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(UserService.updateProfile).mockResolvedValue({
      code: 200, message: "", errors: null, data: user,
    } as any);
  });

  const show = (overrides: Partial<UserProfile> = {}) =>
    render(<UserProfileForm user={{ ...user, ...overrides }} setUser={vi.fn()} />);

  it("starts off, with the wait time disabled", () => {
    show();
    expect(screen.getByRole("checkbox", { name: "Send thank-you emails" })).not.toBeChecked();
    expect(screen.getByLabelText("Send after (minutes)")).toBeDisabled();
  });

  it("saves the switch and the wait time with the profile", async () => {
    show();
    await userEvent.click(screen.getByRole("checkbox", { name: "Send thank-you emails" }));
    const delay = screen.getByLabelText("Send after (minutes)");
    await userEvent.clear(delay);
    await userEvent.type(delay, "45");
    await userEvent.click(screen.getByRole("button", { name: /Update Profile/ }));

    await waitFor(() => expect(UserService.updateProfile).toHaveBeenCalled());
    expect(saved()).toEqual({ enabled: "true", delay: "45" });
  });

  it("shows what is already saved", () => {
    show({ thank_you_enabled: true, thank_you_delay_minutes: 15 });
    expect(screen.getByRole("checkbox", { name: "Send thank-you emails" })).toBeChecked();
    expect(screen.getByLabelText("Send after (minutes)")).toHaveValue(15);
  });

  it.each(["4", "61", "", "7.5"])("refuses a wait of '%s' while the emails are on", async (value) => {
    show({ thank_you_enabled: true, thank_you_delay_minutes: 30 });
    const delay = screen.getByLabelText("Send after (minutes)");
    await userEvent.clear(delay);
    if (value) await userEvent.type(delay, value);
    expect(screen.getByText("Enter a whole number from 5 to 60")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Update Profile/ }));
    expect(UserService.updateProfile).not.toHaveBeenCalled();
  });

  it("does not block saving a profile with the emails off, and keeps the old wait", async () => {
    show({ thank_you_enabled: false, thank_you_delay_minutes: 20 });
    await userEvent.click(screen.getByRole("button", { name: /Update Profile/ }));
    await waitFor(() => expect(UserService.updateProfile).toHaveBeenCalled());
    expect(saved()).toEqual({ enabled: "false", delay: "20" });
  });
});
