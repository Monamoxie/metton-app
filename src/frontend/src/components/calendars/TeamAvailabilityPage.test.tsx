import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import dayjs from "dayjs";
import TeamAvailabilityPage from "./TeamAvailabilityPage";
import * as CalendarService from "@/services/calendar-service";

vi.mock("@/services/calendar-service");

const today = () => dayjs().startOf("day");
const at = (hour: number, dayOffset = 0) => today().add(dayOffset, "day").hour(hour).toISOString();
const range = (from: number, to: number) => ({ start: at(from), end: at(to) });

const ok = (data: unknown) => ({ code: 200, message: "", errors: null, data }) as any;

const calendarsResponse = ok({
  calendars: [{ id: "cal-team", name: "Sales", kind: "team", workspace: "acme" }],
});

const team = {
  members: [
    { id: "ann", name: "Ann", busy: [range(11, 12)], working_hours: [range(9, 17)] },
    { id: "bob", name: "Bob", busy: [], working_hours: [range(10, 18)] },
  ],
  all_free: [range(10, 11), range(12, 17)],
};

describe("TeamAvailabilityPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(calendarsResponse);
    vi.mocked(CalendarService.listBlocks).mockResolvedValue(ok({ blocks: [] }));
  });

  it("shows each person and when everyone is free", async () => {
    vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue(ok(team));

    render(<TeamAvailabilityPage calendarId="cal-team" />);

    expect(await screen.findByText("Ann")).toBeInTheDocument();
    expect(screen.getByText("Bob")).toBeInTheDocument();
    // Once as the row name and once in the legend
    expect(screen.getAllByText("Everyone free")).toHaveLength(2);
    expect(await screen.findByText(/Team availability · Sales/)).toBeInTheDocument();
    expect(screen.getByTestId("free-summary")).toHaveTextContent(
      "Everyone is free: 10:00 AM–11:00 AM, 12:00 PM–5:00 PM"
    );
    // Hovering a block says what it is
    expect(screen.getByTitle("Busy 11:00 AM–12:00 PM")).toBeInTheDocument();
    expect(screen.getAllByTitle(/^At work /)).toHaveLength(2);
    expect(CalendarService.getTeamAvailability).toHaveBeenCalledWith(
      "cal-team",
      today().format("YYYY-MM-DD"),
      today().format("YYYY-MM-DD")
    );
  });

  it("says so when there is no time everyone is free", async () => {
    vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue(ok({ ...team, all_free: [] }));

    render(<TeamAvailabilityPage calendarId="cal-team" />);

    expect(await screen.findByTestId("free-summary")).toHaveTextContent(
      "There is no time on this day when everyone is free."
    );
  });

  it("handles a calendar nobody can see yet", async () => {
    vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue(ok({ members: [], all_free: [] }));

    render(<TeamAvailabilityPage calendarId="cal-team" />);

    expect(await screen.findByText("Nobody can see this calendar yet.")).toBeInTheDocument();
  });

  it("loads the next and the previous day", async () => {
    vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue(ok(team));

    render(<TeamAvailabilityPage calendarId="cal-team" />);
    const user = userEvent.setup();
    await screen.findByText("Ann");

    await user.click(screen.getByRole("button", { name: /next day/i }));
    await waitFor(() =>
      expect(CalendarService.getTeamAvailability).toHaveBeenLastCalledWith(
        "cal-team",
        today().add(1, "day").format("YYYY-MM-DD"),
        today().add(1, "day").format("YYYY-MM-DD")
      )
    );

    await user.click(screen.getByRole("button", { name: /previous day/i }));
    await user.click(screen.getByRole("button", { name: /previous day/i }));
    await waitFor(() =>
      expect(CalendarService.getTeamAvailability).toHaveBeenLastCalledWith(
        "cal-team",
        today().subtract(1, "day").format("YYYY-MM-DD"),
        today().subtract(1, "day").format("YYYY-MM-DD")
      )
    );
  });

  it("shows only the part of a range that falls on the chosen day", async () => {
    // At work from 10 pm yesterday to 2 am today: today's bar shows 12:00 AM to 2:00 AM
    vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue(
      ok({
        members: [
          {
            id: "ann",
            name: "Ann",
            busy: [],
            working_hours: [{ start: at(22, -1), end: at(2) }],
          },
        ],
        all_free: [],
      })
    );

    render(<TeamAvailabilityPage calendarId="cal-team" />);

    expect(await screen.findByTitle("At work 12:00 AM–2:00 AM")).toBeInTheDocument();
  });

  it("shows the reason when the team can't be loaded", async () => {
    vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue({
      code: 404,
      message: "Calendar not found",
      errors: null,
      data: null,
    } as any);

    render(<TeamAvailabilityPage calendarId="cal-team" />);

    expect(await screen.findByText("Calendar not found")).toBeInTheDocument();
    expect(screen.queryByText("Everyone free")).not.toBeInTheDocument();
  });

  describe("blocking time", () => {
    const adminCalendars = ok({
      calendars: [
        { id: "cal-team", name: "Sales", kind: "team", workspace: "acme", can_manage_access: true },
      ],
    });
    const offsite = {
      id: "b1",
      title: "Team offsite",
      start: at(9, 1),
      end: at(17, 1),
    };

    beforeEach(() => {
      vi.mocked(CalendarService.getTeamAvailability).mockResolvedValue(ok(team));
    });

    it("lets an admin block time and warns who already has bookings there", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(adminCalendars);
      vi.mocked(CalendarService.createBlock).mockResolvedValue({
        code: 201,
        message: "",
        errors: null,
        data: { block: offsite, affected: [{ name: "Ann", bookings: 2 }] },
      } as any);

      render(<TeamAvailabilityPage calendarId="cal-team" />);
      const user = userEvent.setup();
      await user.click(await screen.findByRole("button", { name: "Block time for everyone" }));
      await user.type(screen.getByLabelText("Name"), "Team offsite");
      await user.click(screen.getByRole("button", { name: "Block time" }));

      await waitFor(() =>
        expect(CalendarService.createBlock).toHaveBeenCalledWith(
          "cal-team",
          expect.objectContaining({
            title: "Team offsite",
            start: expect.stringMatching(/Z$/),
            end: expect.stringMatching(/Z$/),
          })
        )
      );
      expect(await screen.findByText(/Ann \(2\)/)).toBeInTheDocument();
      // The page asks for blocks and the day again
      expect(CalendarService.listBlocks.mock.calls.length).toBeGreaterThan(1);
    });

    it("asks for a name before saving", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(adminCalendars);

      render(<TeamAvailabilityPage calendarId="cal-team" />);
      const user = userEvent.setup();
      await user.click(await screen.findByRole("button", { name: "Block time for everyone" }));
      await user.click(screen.getByRole("button", { name: "Block time" }));

      expect(await screen.findByText(/Give the block a name/)).toBeInTheDocument();
      expect(CalendarService.createBlock).not.toHaveBeenCalled();
    });

    it("shows the server's reason when a block is refused", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(adminCalendars);
      vi.mocked(CalendarService.createBlock).mockResolvedValue({
        code: 422,
        message: "",
        errors: { end: ["A block can last at most 31 days."] },
        data: null,
      } as any);

      render(<TeamAvailabilityPage calendarId="cal-team" />);
      const user = userEvent.setup();
      await user.click(await screen.findByRole("button", { name: "Block time for everyone" }));
      await user.type(screen.getByLabelText("Name"), "Long one");
      await user.click(screen.getByRole("button", { name: "Block time" }));

      expect(await screen.findByText("A block can last at most 31 days.")).toBeInTheDocument();
    });

    it("lists blocks and lets an admin lift one", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(adminCalendars);
      vi.mocked(CalendarService.listBlocks).mockResolvedValue(ok({ blocks: [offsite] }));
      vi.mocked(CalendarService.deleteBlock).mockResolvedValue(ok(null));

      render(<TeamAvailabilityPage calendarId="cal-team" />);
      const user = userEvent.setup();
      await user.click(await screen.findByRole("button", { name: "Lift Team offsite" }));

      expect(CalendarService.deleteBlock).toHaveBeenCalledWith("cal-team", "b1");
    });

    it("shows blocks to members but gives them no way to change them", async () => {
      vi.mocked(CalendarService.listBlocks).mockResolvedValue(ok({ blocks: [offsite] }));

      render(<TeamAvailabilityPage calendarId="cal-team" />);

      expect(await screen.findByText(/Team offsite/)).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Block time for everyone" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Lift Team offsite" })).not.toBeInTheDocument();
    });
  });
});
