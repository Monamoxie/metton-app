import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import SearchPage from "./SearchPage";
import * as CalendarService from "@/services/calendar-service";
import * as EventService from "@/services/event-service";
import { BookingSearchResult } from "@/types/event";

vi.mock("@/services/calendar-service");
vi.mock("@/services/event-service");

const booking = (overrides: Partial<BookingSearchResult>): BookingSearchResult => ({
  id: "b1",
  title: "Roadmap review",
  note: "",
  start: "2030-07-01T09:00:00Z",
  end: "2030-07-01T09:30:00Z",
  timezone: "UTC",
  status: "confirmed",
  is_recurring: false,
  attendees: ["guest@example.com"],
  host: "Host",
  calendar: { id: "cal-1", name: "My calendar", kind: "personal", workspace: null },
  ...overrides,
});

const page = (bookings: BookingSearchResult[], total = bookings.length, offset = 0) =>
  ({ code: 200, message: "", errors: null, data: { total, limit: 20, offset, bookings } }) as any;

const calendarsResponse = {
  code: 200,
  message: "",
  errors: null,
  data: {
    calendars: [
      { id: "cal-1", name: "My calendar", workspace: null },
      { id: "cal-2", name: "Coaching", workspace: null },
    ],
  },
} as any;

describe("SearchPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(calendarsResponse);
  });

  it("waits for at least two letters before searching", async () => {
    render(<SearchPage />);
    const user = userEvent.setup();
    expect(screen.getByText(/type at least 2 letters/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Search"), "r");
    await new Promise((resolve) => setTimeout(resolve, 500));

    expect(EventService.searchBookings).not.toHaveBeenCalled();
  });

  it("searches after typing stops and shows each booking with its calendar", async () => {
    vi.mocked(EventService.searchBookings).mockResolvedValue(
      page([
        booking({}),
        booking({
          id: "b2",
          title: "",
          status: "pending",
          is_recurring: true,
          attendees: ["pat@client.io"],
          calendar: { id: "cal-2", name: "Coaching", kind: "personal", workspace: null },
        }),
      ])
    );

    render(<SearchPage />);
    await userEvent.setup().type(screen.getByLabelText("Search"), "review");

    expect(await screen.findByText("Roadmap review")).toBeInTheDocument();
    expect(screen.getByText("2 bookings found")).toBeInTheDocument();
    expect(screen.getByText("Coaching")).toBeInTheDocument();
    expect(screen.getByText("Pending approval")).toBeInTheDocument();
    expect(screen.getByText("Repeats")).toBeInTheDocument();
    // A booking with no title is named after its first guest
    expect(screen.getByText("pat@client.io", { selector: "h6, .MuiTypography-subtitle1" })).toBeInTheDocument();
    expect(EventService.searchBookings).toHaveBeenCalledTimes(1);
    expect(EventService.searchBookings).toHaveBeenCalledWith(
      "review",
      expect.objectContaining({ limit: 20, offset: 0, calendarId: undefined, status: undefined })
    );
  });

  it("says so when nothing matches", async () => {
    vi.mocked(EventService.searchBookings).mockResolvedValue(page([]));

    render(<SearchPage />);
    await userEvent.setup().type(screen.getByLabelText("Search"), "zzz");

    expect(await screen.findByText(/no bookings match/i)).toBeInTheDocument();
  });

  it("searches again with the chosen calendar and status", async () => {
    vi.mocked(EventService.searchBookings).mockResolvedValue(page([booking({})]));

    render(<SearchPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Search"), "review");
    await screen.findByText("Roadmap review");

    await user.click(screen.getByRole("combobox", { name: /calendar/i }));
    await user.click(await screen.findByRole("option", { name: "Coaching" }));
    await user.click(screen.getByRole("combobox", { name: /status/i }));
    await user.click(await screen.findByRole("option", { name: "Pending approval" }));

    await waitFor(() =>
      expect(EventService.searchBookings).toHaveBeenLastCalledWith(
        "review",
        expect.objectContaining({ calendarId: "cal-2", status: "pending", offset: 0 })
      )
    );
  });

  it("loads the next page when asked and stops when everything is shown", async () => {
    vi.mocked(EventService.searchBookings)
      .mockResolvedValueOnce(page([booking({ id: "b1", title: "First one" })], 2))
      .mockResolvedValueOnce(page([booking({ id: "b2", title: "Second one" })], 2, 1));

    render(<SearchPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Search"), "one");
    await screen.findByText("First one");

    await user.click(screen.getByRole("button", { name: /show more/i }));

    expect(await screen.findByText("Second one")).toBeInTheDocument();
    expect(screen.getByText("First one")).toBeInTheDocument();
    expect(EventService.searchBookings).toHaveBeenLastCalledWith("one", expect.objectContaining({ offset: 1 }));
    expect(screen.queryByRole("button", { name: /show more/i })).not.toBeInTheDocument();
  });

  it("shows the problem when the search fails", async () => {
    vi.mocked(EventService.searchBookings).mockResolvedValue({
      code: 422,
      message: "The q is invalid",
      errors: null,
      data: null,
    } as any);

    render(<SearchPage />);
    await userEvent.setup().type(screen.getByLabelText("Search"), "review");

    expect(await screen.findByText("The q is invalid")).toBeInTheDocument();
  });

  it("ignores a slow older search that finishes after a newer one", async () => {
    let finishOld: (value: any) => void = () => {};
    vi.mocked(EventService.searchBookings)
      .mockImplementationOnce(() => new Promise((resolve) => (finishOld = resolve)))
      .mockResolvedValueOnce(page([booking({ id: "new", title: "Newer answer" })]));

    render(<SearchPage />);
    const user = userEvent.setup();
    const box = screen.getByLabelText("Search");
    await user.type(box, "ab");
    await waitFor(() => expect(EventService.searchBookings).toHaveBeenCalledTimes(1));
    await user.type(box, "c");
    expect(await screen.findByText("Newer answer")).toBeInTheDocument();

    finishOld(page([booking({ id: "old", title: "Older answer" })]));
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(screen.queryByText("Older answer")).not.toBeInTheDocument();
    expect(screen.getByText("Newer answer")).toBeInTheDocument();
  });
});
