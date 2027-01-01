import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import GuestsPage from "./GuestsPage";
import * as GuestService from "@/services/guest-service";
import { Guest } from "@/types/guest";

vi.mock("@/services/guest-service");

const guest = (overrides: Partial<Guest>): Guest => ({
  id: "g1",
  email: "ada@example.com",
  name: "Ada",
  phone: "",
  company: "",
  tags: [],
  booking_count: 2,
  cancelled_count: 0,
  upcoming_count: 0,
  no_show_count: 0,
  no_show_rate: null,
  last_booking_at: "2030-07-01T09:00:00Z",
  created_at: "2030-01-01T09:00:00Z",
  ...overrides,
});

const ok = (data: unknown, code = 200) => ({ code, message: "", errors: null, data }) as any;

describe("GuestsPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(GuestService.listGuests).mockResolvedValue(
      ok({ total: 1, guests: [guest({ tags: ["VIP"] })], tags: ["VIP"] })
    );
  });

  it("lists guests with their tags and a link to the profile", async () => {
    render(<GuestsPage />);

    expect(await screen.findByText("Ada")).toBeInTheDocument();
    expect(screen.getByText("2 bookings")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /ada/i })).toHaveAttribute("href", "/guests/g1");
  });

  it("asks the server to search", async () => {
    render(<GuestsPage />);
    const user = userEvent.setup();
    await screen.findByText("Ada");

    await user.type(screen.getByLabelText("Search"), "ad");

    await waitFor(() =>
      expect(GuestService.listGuests).toHaveBeenLastCalledWith(
        expect.objectContaining({ q: "ad", offset: 0 })
      )
    );
  });

  it("adds a guest", async () => {
    vi.mocked(GuestService.addGuest).mockResolvedValue(ok({ guest: guest({}) }, 201));
    render(<GuestsPage />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Add guest" }));
    await user.type(screen.getByLabelText(/email/i), "new@example.com");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(GuestService.addGuest).toHaveBeenCalledWith(
      expect.objectContaining({ email: "new@example.com", tags: [] })
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });
});
