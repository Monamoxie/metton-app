import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import GuestProfile from "./GuestProfile";
import * as GuestService from "@/services/guest-service";

vi.mock("@/services/guest-service");
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

const ok = (data: unknown, code = 200) => ({ code, message: "", errors: null, data }) as any;

const guest = {
  id: "g1",
  email: "ada@example.com",
  name: "Ada",
  phone: "",
  company: "",
  tags: [],
  booking_count: 4,
  cancelled_count: 1,
  upcoming_count: 0,
  no_show_count: 0,
  no_show_rate: null,
  last_booking_at: null,
  created_at: "2030-01-01T09:00:00Z",
};

const items = [
  { type: "note", id: "n1", at: "2030-07-02T09:00:00Z", body: "Likes mornings" },
  { type: "file", id: "f1", at: "2030-07-01T10:00:00Z", name: "invoice.pdf", size: 2048 },
  {
    type: "booking",
    id: "b1",
    at: "2030-07-01T09:00:00Z",
    title: "Intro",
    status: "confirmed",
    calendar: "My calendar",
    note: "",
    is_recurring: false,
  },
];

describe("GuestProfile", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(GuestService.getGuest).mockResolvedValue(ok({ guest }));
    vi.mocked(GuestService.getTimeline).mockResolvedValue(ok({ items }));
  });

  it("shows the figures and the timeline", async () => {
    render(<GuestProfile guestId="g1" />);

    expect(await screen.findByRole("heading", { name: "Ada" })).toBeInTheDocument();
    expect(await screen.findByText("Likes mornings")).toBeInTheDocument();
    expect(screen.getByText("Intro")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /invoice\.pdf \(2 KB\)/ })).toBeInTheDocument();
    // Bookings can't be deleted from here, only notes and files
    expect(screen.getAllByRole("button", { name: /^delete (note|file)$/i })).toHaveLength(2);
  });

  it("adds a note and reloads the timeline", async () => {
    vi.mocked(GuestService.addNote).mockResolvedValue(ok({ id: "n2" }, 201));
    render(<GuestProfile guestId="g1" />);
    const user = userEvent.setup();

    await user.type(await screen.findByLabelText("Note"), "Call back");
    await user.click(screen.getByRole("button", { name: "Add note" }));

    expect(GuestService.addNote).toHaveBeenCalledWith("g1", "Call back");
    await waitFor(() => expect(GuestService.getTimeline).toHaveBeenCalledTimes(2));
    expect(screen.getByLabelText("Note")).toHaveValue("");
  });

  it("uploads a picked file and shows why a refused one failed", async () => {
    vi.mocked(GuestService.addFile).mockResolvedValue(
      { code: 422, message: "Too big", errors: {}, data: null } as any
    );
    render(<GuestProfile guestId="g1" />);
    const user = userEvent.setup();
    const file = new File(["x"], "a.pdf", { type: "application/pdf" });

    await user.upload(await screen.findByTestId("file-input"), file);

    expect(GuestService.addFile).toHaveBeenCalledWith("g1", file);
    expect(await screen.findByText("Too big")).toBeInTheDocument();
  });
});
