import dayjs from "dayjs";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import EventCard, {
  calendarRangeParams,
  toCalendarEvents,
  toWorkingHourEvents,
} from "./EventCard";
import * as EventService from "@/services/event-service";
import * as CalendarService from "@/services/calendar-service";
import { CalendarBooking } from "@/types/event";
import { describeRepeat } from "./bookingDisplay";

vi.mock("@/services/event-service", async (importOriginal) => {
  const actual = await importOriginal<typeof EventService>();
  return {
    ...actual,
    getCalendar: vi.fn(),
    getUpcomingBookings: vi.fn(),
    acceptBooking: vi.fn(),
    declineBooking: vi.fn(),
    cancelBooking: vi.fn(),
  };
});

vi.mock("@/services/calendar-service", () => ({
  listCalendars: vi.fn().mockResolvedValue({
    code: 200,
    message: "",
    errors: null,
    data: { calendars: [] },
  }),
}));

const booking: CalendarBooking = {
  id: "b1_20300108T1000",
  booking_id: "b1",
  title: "Intro call",
  start: new Date().toISOString(),
  end: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
  attendees: ["guest@example.com"],
  note: "",
  timezone: "UTC",
  is_recurring: false,
  status: "confirmed",
};

const pendingBooking: CalendarBooking = {
  ...booking,
  id: "p1_20300109T1000",
  booking_id: "p1",
  title: "Pricing chat",
  attendees: ["sam@example.com"],
  note: "Would love to talk pricing",
  status: "pending",
};

const okResponse = (data: object) =>
  ({ code: 200, message: "", errors: null, data }) as any;

describe("calendarRangeParams", () => {
  it("turns FullCalendar's exclusive end into an inclusive date", () => {
    expect(
      calendarRangeParams({
        start: new Date(2030, 0, 6),
        end: new Date(2030, 0, 13),
      })
    ).toEqual({ start: "2030-01-06", end: "2030-01-12" });
  });
});

describe("toCalendarEvents", () => {
  it("keeps the booking details on each calendar event", () => {
    const [event] = toCalendarEvents([booking]);

    expect(event.id).toBe("b1_20300108T1000");
    expect(event.title).toBe("Intro call");
    expect(event.start).toBe(booking.start);
    expect(event.extendedProps).toMatchObject({
      bookingId: "b1",
      attendees: ["guest@example.com"],
    });
  });

  it("falls back to the guest's email when a booking has no title", () => {
    const [event] = toCalendarEvents([{ ...booking, title: "" }]);

    expect(event.title).toBe("guest@example.com");
  });
});

describe("toWorkingHourEvents", () => {
  it("turns each working window into a shaded background event", () => {
    const events = toWorkingHourEvents([
      { start: "2030-01-07T09:00:00Z", end: "2030-01-07T17:00:00Z" },
      { start: "2030-01-08T09:00:00Z", end: "2030-01-08T17:00:00Z" },
    ]);

    expect(events).toHaveLength(2);
    expect(events[0]).toMatchObject({
      start: "2030-01-07T09:00:00Z",
      end: "2030-01-07T17:00:00Z",
      display: "background",
      classNames: ["fc-working-hours"],
    });
    expect(new Set(events.map((e) => e.id)).size).toBe(2);
  });
});

describe("EventCard", () => {
  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [] })
    );
  });

  it("loads the visible range and shows the bookings", async () => {
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [booking], unavailable: [], working_hours: [] })
    );

    render(<EventCard />);

    await waitFor(() => expect(EventService.getCalendar).toHaveBeenCalled());
    const [start, end] = vi.mocked(EventService.getCalendar).mock.calls[0];
    expect(start).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(end >= start).toBe(true);
    expect((await screen.findAllByText("Intro call")).length).toBeGreaterThan(0);
  });

  it("fetches a range once, not on every re-render", async () => {
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [booking], unavailable: [], working_hours: [] })
    );

    render(<EventCard />);
    await screen.findAllByText("Intro call");
    await new Promise((resolve) => setTimeout(resolve, 300));

    expect(EventService.getCalendar).toHaveBeenCalledTimes(1);
  });

  it("no longer shows the hardcoded sample events", async () => {
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [], unavailable: [], working_hours: [] })
    );

    render(<EventCard />);

    await waitFor(() => expect(EventService.getCalendar).toHaveBeenCalled());
    expect(screen.queryByText("Design onboarding")).not.toBeInTheDocument();
  });

  it("shows an error when the calendar can't be loaded", async () => {
    vi.mocked(EventService.getCalendar).mockResolvedValue({
      code: 500,
      message: "An error occurred while processing your request",
      errors: null,
      data: null,
    } as any);

    render(<EventCard />);

    expect(
      await screen.findByText("An error occurred while processing your request")
    ).toBeInTheDocument();
  });
});

describe("booking requests", () => {
  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [] })
    );
    vi.mocked(EventService.acceptBooking).mockReset();
    vi.mocked(EventService.declineBooking).mockReset();
  });

  const loadWith = (bookings: CalendarBooking[]) =>
    vi
      .mocked(EventService.getCalendar)
      .mockResolvedValue(okResponse({ bookings, unavailable: [], working_hours: [] }));

  it("lists pending bookings in the requests panel, not confirmed ones", async () => {
    loadWith([booking, pendingBooking]);

    render(<EventCard />);

    const [card] = await screen.findAllByTestId("booking-request");
    expect(within(card).getByText("Pricing chat")).toBeInTheDocument();
    expect(within(card).getByText(/Would love to talk pricing/)).toBeInTheDocument();
    expect(screen.getAllByTestId("booking-request")).toHaveLength(1);
    expect(screen.getByText("1 pending")).toBeInTheDocument();
  });

  it("shows one card for a repeating request, however many occurrences", async () => {
    loadWith([
      { ...pendingBooking, id: "p1_a", is_recurring: true },
      { ...pendingBooking, id: "p1_b", is_recurring: true },
    ]);

    render(<EventCard />);

    expect(await screen.findAllByTestId("booking-request")).toHaveLength(1);
  });

  it("accepts a request and reloads the calendar", async () => {
    loadWith([pendingBooking]);
    vi.mocked(EventService.acceptBooking).mockResolvedValue(
      okResponse({ booking: {} })
    );

    render(<EventCard />);
    await userEvent.click(await screen.findByRole("button", { name: "Accept" }));

    expect(EventService.acceptBooking).toHaveBeenCalledWith("p1");
    await waitFor(() =>
      expect(EventService.getCalendar).toHaveBeenCalledTimes(2)
    );
  });

  it("declines a request", async () => {
    loadWith([pendingBooking]);
    vi.mocked(EventService.declineBooking).mockResolvedValue(
      okResponse({ booking: {} })
    );

    render(<EventCard />);
    await userEvent.click(await screen.findByRole("button", { name: "Decline" }));

    expect(EventService.declineBooking).toHaveBeenCalledWith("p1");
  });

  it("shows the server's message when a request can't be accepted", async () => {
    loadWith([pendingBooking]);
    vi.mocked(EventService.acceptBooking).mockResolvedValue({
      code: 422,
      message: "This time now clashes with another booking, so it can't be accepted.",
      errors: null,
      data: null,
    } as any);

    render(<EventCard />);
    await userEvent.click(await screen.findByRole("button", { name: "Accept" }));

    expect(
      await screen.findByText(/now clashes with another booking/)
    ).toBeInTheDocument();
    // The request is still there to decide on
    expect(screen.getAllByTestId("booking-request")).toHaveLength(1);
  });
});

describe("EventCard cancelling", () => {
  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [] })
    );
    vi.mocked(EventService.cancelBooking).mockReset();
  });

  const clickConfirmedBooking = async () => {
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [booking], unavailable: [], working_hours: [] })
    );
    render(<EventCard />);
    const [chip] = await screen.findAllByText("Intro call");
    await userEvent.click(chip);
  };

  it("opens a booking's details with a cancel button when it is clicked", async () => {
    await clickConfirmedBooking();

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Cancel booking" })).toBeInTheDocument();
    expect(within(dialog).getByText("guest@example.com")).toBeInTheDocument();
  });

  it("cancels only after the host confirms, then reloads the calendar", async () => {
    vi.mocked(EventService.cancelBooking).mockResolvedValue(okResponse({ booking: {} }));
    await clickConfirmedBooking();

    await userEvent.click(await screen.findByRole("button", { name: "Cancel booking" }));
    expect(EventService.cancelBooking).not.toHaveBeenCalled();
    await userEvent.click(await screen.findByRole("button", { name: "Yes, cancel it" }));

    expect(EventService.cancelBooking).toHaveBeenCalledWith("b1");
    await waitFor(() => expect(EventService.getCalendar).toHaveBeenCalledTimes(2));
  });

  it("shows the server's reason when the cancel is refused", async () => {
    vi.mocked(EventService.cancelBooking).mockResolvedValue({
      code: 409,
      message: "This booking has already been cancelled or declined.",
      errors: null,
      data: null,
    } as any);
    await clickConfirmedBooking();

    await userEvent.click(await screen.findByRole("button", { name: "Cancel booking" }));
    await userEvent.click(await screen.findByRole("button", { name: "Yes, cancel it" }));

    expect(
      await screen.findByText("This booking has already been cancelled or declined.")
    ).toBeInTheDocument();
  });
});

describe("toCalendarEvents status", () => {
  it("carries the booking status so pending ones can be styled", () => {
    const [event] = toCalendarEvents([pendingBooking]);

    expect(event.extendedProps).toMatchObject({ status: "pending", bookingId: "p1" });
  });
});

describe("EventCard upcoming bookings", () => {
  const nextWeek: CalendarBooking = {
    ...booking,
    id: "n1_20300115T1000",
    booking_id: "n1",
    title: "Next week's call",
    start: dayjs().add(8, "day").toISOString(),
    end: dayjs().add(8, "day").add(30, "minute").toISOString(),
  };

  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [], unavailable: [], working_hours: [] })
    );
    vi.mocked(EventService.getUpcomingBookings).mockReset();
  });

  it("lists a booking outside the visible week without changing the calendar range", async () => {
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [nextWeek, { ...pendingBooking, status: "pending" }] })
    );

    render(<EventCard />);

    const rows = await screen.findAllByTestId("upcoming-booking");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByText("Next week's call")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Pending")).toBeInTheDocument();
    // The list has no accept/decline: those stay in the requests panel
    expect(within(rows[1]).queryByRole("button", { name: /accept|decline/i })).toBeNull();
  });

  it("says so when nothing is booked", async () => {
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [] })
    );

    render(<EventCard />);

    expect(await screen.findByText(/Nothing booked yet/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Next booking" })).toBeNull();
  });

  it("offers a Next booking button once something is upcoming", async () => {
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [nextWeek] })
    );

    render(<EventCard />);

    expect(await screen.findByRole("button", { name: "Next booking" })).toBeInTheDocument();
  });

  it("jumps the calendar to the booking's week when its row is clicked", async () => {
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [nextWeek] })
    );

    render(<EventCard />);
    const initialCalls = vi.mocked(EventService.getCalendar).mock.calls.length;
    await userEvent.click(await screen.findByTestId("upcoming-booking"));

    await waitFor(() =>
      expect(vi.mocked(EventService.getCalendar).mock.calls.length).toBeGreaterThan(
        initialCalls
      )
    );
    const [start, end] = vi.mocked(EventService.getCalendar).mock.calls.at(-1)!;
    const day = dayjs(nextWeek.start).format("YYYY-MM-DD");
    expect(start <= day && day <= end).toBe(true);
  });
});

describe("booking details dialog", () => {
  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(okResponse({ bookings: [] }));
    vi.mocked(EventService.acceptBooking).mockReset();
    vi.mocked(EventService.declineBooking).mockReset();
  });

  const openFirstChip = async (bookings: CalendarBooking[]) => {
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings, unavailable: [], working_hours: [] })
    );
    render(<EventCard />);
    const [chip] = await screen.findAllByTestId("calendar-booking");
    await userEvent.click(chip);
    return screen.findByRole("dialog");
  };

  it("shows a confirmed booking's details, with the guest's time and note", async () => {
    const dialog = await openFirstChip([
      { ...booking, timezone: "Asia/Tokyo", note: "Bring the budget" },
    ]);

    expect(within(dialog).getByText("Intro call")).toBeInTheDocument();
    expect(within(dialog).getByText("Confirmed")).toBeInTheDocument();
    expect(within(dialog).getByText("guest@example.com")).toBeInTheDocument();
    expect(within(dialog).getByText(/Bring the budget/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Asia\/Tokyo/)).toBeInTheDocument();
    expect(within(dialog).queryByText("Repeats")).toBeNull();
    expect(within(dialog).queryByRole("button", { name: "Accept" })).toBeNull();
  });

  it("offers accept and decline for a pending booking, and closes after deciding", async () => {
    vi.mocked(EventService.acceptBooking).mockResolvedValue(okResponse({ booking: {} }));
    const dialog = await openFirstChip([pendingBooking]);

    expect(within(dialog).getByText("Pending approval")).toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: "Cancel booking" })).toBeNull();
    await userEvent.click(within(dialog).getByRole("button", { name: "Accept" }));

    expect(EventService.acceptBooking).toHaveBeenCalledWith("p1");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("describes the repeat rule for a repeating booking", async () => {
    const dialog = await openFirstChip([
      { ...booking, is_recurring: true, repeat_days: [1, 3], repeat_until: "2031-03-31" },
    ]);

    expect(within(dialog).getByText("Every Mon and Wed until 31 Mar 2031")).toBeInTheDocument();
  });

  it("closes with the close button", async () => {
    const dialog = await openFirstChip([booking]);

    await userEvent.click(within(dialog).getByRole("button", { name: "Close" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("marks each chip with its status", async () => {
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [booking, pendingBooking], unavailable: [], working_hours: [] })
    );
    render(<EventCard />);

    const chips = await screen.findAllByTestId("calendar-booking");
    expect(chips.map((chip) => chip.getAttribute("data-status")).sort()).toEqual([
      "confirmed",
      "pending",
    ]);
  });
});

describe("describeRepeat", () => {
  it("is null for a one-off booking", () => {
    expect(describeRepeat(booking)).toBeNull();
  });

  it("names one day, several days and no end date", () => {
    const repeating = { ...booking, is_recurring: true };
    expect(describeRepeat({ ...repeating, repeat_days: [2], repeat_until: "2031-03-31" })).toBe(
      "Every Tue until 31 Mar 2031"
    );
    expect(describeRepeat({ ...repeating, repeat_days: [1, 3, 5] })).toBe("Every Mon, Wed and Fri");
  });
});

describe("changing the view (METTON-410)", () => {
  const later: CalendarBooking = {
    ...booking,
    id: "l1_20301201T1000",
    booking_id: "l1",
    title: "Strategy call",
    start: dayjs().add(3, "day").toISOString(),
    end: dayjs().add(3, "day").add(30, "minute").toISOString(),
    is_recurring: true,
    repeat_days: [1, 3],
    repeat_until: "2031-03-31",
  };

  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [], unavailable: [], working_hours: [] })
    );
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      okResponse({ bookings: [later, { ...pendingBooking, start: dayjs().add(5, "day").toISOString() }] })
    );
  });

  it("starts on the calendar and offers List and Table", async () => {
    render(<EventCard />);

    expect(await screen.findByRole("button", { name: "Calendar" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "List" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Table" })).toBeInTheDocument();
    expect(screen.queryByTestId("booking-list")).toBeNull();
  });

  it("shows upcoming bookings as a day-by-day list and opens one on click", async () => {
    render(<EventCard />);
    await userEvent.click(await screen.findByRole("button", { name: "List" }));

    const items = await screen.findAllByTestId("booking-list-item");
    expect(items).toHaveLength(2);
    expect(within(items[0]).getByText(/Strategy call/)).toBeInTheDocument();
    expect(within(items[0]).getByText(/Every Mon and Wed until 31 Mar 2031/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Today" })).toBeNull();

    await userEvent.click(items[0]);
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Strategy call")).toBeInTheDocument();
  });

  it("shows the same bookings as a table with a status column", async () => {
    render(<EventCard />);
    await userEvent.click(await screen.findByRole("button", { name: "Table" }));

    const rows = await screen.findAllByTestId("booking-table-row");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByText("Confirmed")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Pending")).toBeInTheDocument();
  });

  it("brings the calendar controls back when switching to the calendar", async () => {
    render(<EventCard />);
    await userEvent.click(await screen.findByRole("button", { name: "Table" }));
    expect(screen.queryByRole("button", { name: "Today" })).toBeNull();

    await userEvent.click(screen.getByRole("button", { name: "Calendar" }));

    expect(await screen.findByRole("button", { name: "Today" })).toBeInTheDocument();
  });

  it("says so in the list when nothing is booked", async () => {
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(okResponse({ bookings: [] }));
    render(<EventCard />);

    await userEvent.click(await screen.findByRole("button", { name: "List" }));

    expect((await screen.findAllByText(/No upcoming bookings/)).length).toBeGreaterThan(0);
  });
});


describe("EventCard calendar switcher", () => {
  const calendar = (id: string, name: string, extra: object = {}) => ({
    id,
    name,
    kind: "personal",
    workspace: null,
    timezone: "UTC",
    language: "en",
    buffer_before_minutes: 0,
    buffer_after_minutes: 0,
    is_default: false,
    is_restricted: false,
    ...extra,
  });
  const main = calendar("cal-main", "My calendar", { is_default: true });
  const side = calendar("cal-side", "Side gigs");
  const team = calendar("cal-team", "Sales", { kind: "team", workspace: "acme" });

  beforeEach(() => {
    window.localStorage.clear();
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(okResponse({ bookings: [] }));
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [booking], unavailable: [], working_hours: [] })
    );
  });

  const withCalendars = (list: object[]) =>
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(okResponse({ calendars: list }));

  it("stays hidden when the user has only one calendar", async () => {
    withCalendars([main]);
    render(<EventCard />);
    await screen.findAllByText("Intro call");
    expect(screen.queryByTestId("calendar-switcher")).not.toBeInTheDocument();
  });

  it("starts on all calendars, without a calendar filter", async () => {
    withCalendars([main, side]);
    render(<EventCard />);
    await screen.findByTestId("calendar-switcher");
    expect(vi.mocked(EventService.getCalendar).mock.calls.every((call) => call[2] === undefined)).toBe(true);
  });

  it("reloads the bookings and the upcoming list for the calendar picked", async () => {
    withCalendars([main, side, team]);
    render(<EventCard />);
    const switcher = await screen.findByTestId("calendar-switcher");

    await userEvent.click(within(switcher).getByRole("combobox"));
    expect(screen.getByRole("option", { name: /^Sales · acme/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("option", { name: "Side gigs" }));

    await waitFor(() =>
      expect(EventService.getCalendar).toHaveBeenLastCalledWith(
        expect.any(String),
        expect.any(String),
        "cal-side"
      )
    );
    expect(EventService.getUpcomingBookings).toHaveBeenLastCalledWith(50, "cal-side");
    expect(window.localStorage.getItem("metton.events.calendar")).toBe("cal-side");
  });

  it("goes back to all calendars", async () => {
    withCalendars([main, side]);
    render(<EventCard />);
    const switcher = await screen.findByTestId("calendar-switcher");
    await userEvent.click(within(switcher).getByRole("combobox"));
    await userEvent.click(screen.getByRole("option", { name: "Side gigs" }));
    await userEvent.click(within(switcher).getByRole("combobox"));
    await userEvent.click(screen.getByRole("option", { name: "All calendars" }));

    await waitFor(() =>
      expect(vi.mocked(EventService.getCalendar).mock.lastCall?.[2]).toBeUndefined()
    );
    expect(EventService.getUpcomingBookings).toHaveBeenLastCalledWith(50, undefined);
  });

  it("restores the calendar chosen last time", async () => {
    window.localStorage.setItem("metton.events.calendar", "cal-side");
    withCalendars([main, side]);
    render(<EventCard />);

    await waitFor(() =>
      expect(EventService.getCalendar).toHaveBeenLastCalledWith(
        expect.any(String),
        expect.any(String),
        "cal-side"
      )
    );
  });

  it("ignores a remembered calendar that is gone", async () => {
    window.localStorage.setItem("metton.events.calendar", "cal-deleted");
    withCalendars([main, side]);
    render(<EventCard />);
    await screen.findByTestId("calendar-switcher");
    expect(vi.mocked(EventService.getCalendar).mock.calls.every((call) => call[2] === undefined)).toBe(true);
  });
});

describe("EventCard team calendar tag", () => {
  const calendar = (over: object) => ({
    id: "c1",
    name: "Sales team",
    kind: "team",
    workspace: "acme",
    timezone: "UTC",
    language: "en",
    buffer_before_minutes: 0,
    buffer_after_minutes: 0,
    is_default: true,
    is_restricted: false,
    owner: null,
    booking_url: null,
    can_manage: true,
    can_administer: true,
    can_manage_access: true,
    ...over,
  });
  const withCalendars = (calendars: object[]) =>
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(okResponse({ calendars }));

  beforeEach(() => {
    vi.mocked(EventService.getCalendar).mockReset();
    vi.mocked(EventService.getCalendar).mockResolvedValue(
      okResponse({ bookings: [], unavailable: [], working_hours: [] })
    );
    vi.mocked(EventService.getUpcomingBookings).mockReset();
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(okResponse({ bookings: [] }));
  });

  it("marks a team calendar when it is the only one", async () => {
    withCalendars([calendar({})]);
    render(<EventCard />);
    const banner = await screen.findByTestId("team-calendar-banner");
    expect(banner).toHaveTextContent("Sales team");
    expect(banner).toHaveTextContent("Team");
  });

  it("does not mark a personal calendar", async () => {
    withCalendars([calendar({ id: "p1", name: "Mine", kind: "personal", workspace: null })]);
    render(<EventCard />);
    await waitFor(() => expect(EventService.getCalendar).toHaveBeenCalled());
    expect(screen.queryByTestId("team-calendar-banner")).toBeNull();
  });

  it("marks the team calendar once it is picked, and not before", async () => {
    withCalendars([
      calendar({}),
      calendar({ id: "p1", name: "Mine", kind: "personal", workspace: null, is_default: false }),
    ]);
    render(<EventCard />);
    await screen.findByTestId("calendar-switcher");
    expect(screen.queryByTestId("team-calendar-banner")).toBeNull();

    await userEvent.click(within(screen.getByTestId("calendar-switcher")).getByRole("combobox"));
    const options = screen.getAllByRole("option");
    expect(within(options[1]).getByText("Team")).toBeInTheDocument();
    expect(within(options[2]).queryByText("Team")).toBeNull();

    await userEvent.click(options[1]);
    expect(await screen.findByTestId("team-calendar-banner")).toBeInTheDocument();
  });
});
