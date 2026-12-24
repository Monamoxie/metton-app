import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CalendarsPage from "./CalendarsPage";
import * as CalendarService from "@/services/calendar-service";
import * as WorkspaceService from "@/services/workspace-service";
import { Calendar } from "@/types/event";

vi.mock("@/services/calendar-service");
vi.mock("@/services/workspace-service");

const calendar = (overrides: Partial<Calendar>): Calendar => ({
  id: "cal-main",
  name: "My calendar",
  kind: "personal",
  workspace: null,
  timezone: "UTC",
  language: "en",
  buffer_before_minutes: 0,
  buffer_after_minutes: 0,
  is_default: true,
  is_restricted: false,
  owner: { id: "me", name: "Me" },
  booking_url: "https://app.example.com/meet/me?calendar=cal-main",
  can_manage: true,
  can_administer: true,
  can_manage_access: true,
  ...overrides,
});

const listResponse = (calendars: Calendar[], limit = 2) =>
  ({
    code: 200,
    message: "",
    errors: null,
    data: { calendars, personal_calendar_limit: limit },
  }) as any;

const ok = (code = 200, data: unknown = null) => ({ code, message: "", errors: null, data }) as any;

describe("CalendarsPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    // By default the person belongs to no workspace
    vi.mocked(WorkspaceService.listWorkspaces).mockResolvedValue(ok(200, { workspaces: [] }));
  });

  it("lists the calendars with their booking links and how many are used", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(
      listResponse([calendar({}), calendar({ id: "cal-2", name: "Coaching", is_default: false, booking_url: "https://app.example.com/meet/me?calendar=cal-2" })])
    );

    render(<CalendarsPage />);

    expect(await screen.findByText("Coaching")).toBeInTheDocument();
    expect(screen.getByText("You are using 2 of 2 personal calendars.")).toBeInTheDocument();
    expect(screen.getByText("https://app.example.com/meet/me?calendar=cal-2")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /working hours/i })[1]).toHaveAttribute(
      "href",
      "/calendars/cal-2/hours"
    );
  });

  it("stops you creating a third personal calendar", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(
      listResponse([calendar({}), calendar({ id: "cal-2", name: "Coaching", is_default: false })])
    );

    render(<CalendarsPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /new calendar/i }));

    expect(await screen.findByText(/used all your personal calendars/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /create calendar/i })).toBeDisabled();
  });

  it("creates a calendar and shows it", async () => {
    vi.mocked(CalendarService.listCalendars)
      .mockResolvedValueOnce(listResponse([calendar({})]))
      .mockResolvedValueOnce(
        listResponse([calendar({}), calendar({ id: "cal-2", name: "Coaching", is_default: false })])
      );
    vi.mocked(CalendarService.createCalendar).mockResolvedValue(ok(201));

    render(<CalendarsPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /new calendar/i }));
    await user.type(screen.getByLabelText("Name"), "Coaching");
    await user.click(screen.getByRole("button", { name: /create calendar/i }));

    await waitFor(() =>
      expect(CalendarService.createCalendar).toHaveBeenCalledWith(
        expect.objectContaining({ name: "Coaching", buffer_before_minutes: 0, buffer_after_minutes: 0 })
      )
    );
    expect(await screen.findByText("Coaching")).toBeInTheDocument();
  });

  it("shows the server's reason when creating fails", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(listResponse([calendar({})]));
    vi.mocked(CalendarService.createCalendar).mockResolvedValue({
      code: 400,
      message: "You can have up to 2 personal calendars. Delete one to add another.",
      errors: null,
      data: null,
    } as any);

    render(<CalendarsPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /new calendar/i }));
    await user.type(screen.getByLabelText("Name"), "One too many");
    await user.click(screen.getByRole("button", { name: /create calendar/i }));

    expect(await screen.findByText(/up to 2 personal calendars/i)).toBeInTheDocument();
  });

  it("edits a calendar's name and breaks", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(listResponse([calendar({})]));
    vi.mocked(CalendarService.updateCalendar).mockResolvedValue(ok(200));

    render(<CalendarsPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /^edit$/i }));
    const name = screen.getByLabelText("Name");
    await user.clear(name);
    await user.type(name, "Main");
    const after = screen.getByLabelText("Break after a booking");
    await user.clear(after);
    await user.type(after, "15");
    await user.click(screen.getByRole("button", { name: /^save$/i }));

    await waitFor(() =>
      expect(CalendarService.updateCalendar).toHaveBeenCalledWith(
        "cal-main",
        expect.objectContaining({ name: "Main", buffer_after_minutes: 15 })
      )
    );
  });

  it("only offers what the person is allowed to do", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(
      listResponse([
        calendar({}),
        calendar({
          id: "cal-boss",
          name: "Boss calendar",
          is_default: true,
          owner: { id: "boss", name: "Boss" },
          booking_url: null,
          can_manage: false,
          can_administer: false,
          can_manage_access: false,
        }),
      ])
    );

    render(<CalendarsPage />);

    const card = (await screen.findByText("Boss calendar")).closest("[data-testid='calendar-card']") as HTMLElement;
    expect(within(card).getByText("Shared with you by Boss")).toBeInTheDocument();
    for (const label of [/edit/i, /share/i, /delete/i, /working hours/i, /copy link/i]) {
      expect(within(card).queryByRole("button", { name: label })).not.toBeInTheDocument();
    }
    // Their own calendar doesn't count the shared one towards the limit
    expect(screen.getByText("You are using 1 of 2 personal calendars.")).toBeInTheDocument();
  });

  it("asks before deleting, and says why when it can't", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(
      listResponse([calendar({}), calendar({ id: "cal-2", name: "Coaching", is_default: false })])
    );
    vi.mocked(CalendarService.deleteCalendar).mockResolvedValue({
      code: 409,
      message: "This calendar still has bookings. Move or cancel them before deleting it.",
      errors: null,
      data: null,
    } as any);

    render(<CalendarsPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /^delete$/i }));
    expect(CalendarService.deleteCalendar).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: /^delete$/i, hidden: false }));

    expect(await screen.findByText(/Move or cancel them/i)).toBeInTheDocument();
    expect(CalendarService.deleteCalendar).toHaveBeenCalledWith("cal-2");
  });

  it("shares a calendar by email and lists who has access", async () => {
    vi.mocked(CalendarService.listCalendars).mockResolvedValue(listResponse([calendar({})]));
    vi.mocked(CalendarService.listCalendarMembers)
      .mockResolvedValueOnce(ok(200, { members: [] }))
      .mockResolvedValueOnce(
        ok(200, { members: [{ user_id: "pa", name: "Assistant", email: "pa@example.com", level: "edit" }] })
      );
    vi.mocked(CalendarService.shareCalendar).mockResolvedValue(ok(200));

    render(<CalendarsPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /^share$/i }));
    expect(await screen.findByText("Not shared with anyone yet.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Their email address"), "pa@example.com");
    await user.click(screen.getByRole("combobox", { name: /access level/i }));
    await user.click(await screen.findByRole("option", { name: "Can edit" }));
    await user.click(screen.getByRole("button", { name: /^share$/i, hidden: false }));

    await waitFor(() =>
      expect(CalendarService.shareCalendar).toHaveBeenCalledWith("cal-main", "pa@example.com", "edit")
    );
    expect(await screen.findByText("pa@example.com · Can edit")).toBeInTheDocument();
  });

  describe("team calendars", () => {
    const team = calendar({
      id: "cal-team",
      name: "Sales",
      kind: "team",
      workspace: "acme",
      is_default: false,
      owner: null,
      booking_url: null,
    });

    it("creates a team calendar in a workspace, even when the personal calendars are used up", async () => {
      vi.mocked(WorkspaceService.listWorkspaces).mockResolvedValue(
        ok(200, { workspaces: [{ id: 1, name: "Acme", slug: "acme" }] })
      );
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(
        listResponse([calendar({}), calendar({ id: "cal-2", name: "Coaching", is_default: false })])
      );
      vi.mocked(CalendarService.createCalendar).mockResolvedValue(ok(201));

      render(<CalendarsPage />);
      const user = userEvent.setup();
      await user.click(await screen.findByRole("button", { name: /new calendar/i }));

      // Personal is switched off and Team is chosen for them
      expect(await screen.findByRole("button", { name: "Personal" })).toBeDisabled();
      await user.type(screen.getByLabelText("Name"), "Sales");
      await waitFor(() => expect(screen.getByRole("button", { name: /create calendar/i })).toBeEnabled());
      await user.click(screen.getByRole("button", { name: /create calendar/i }));

      await waitFor(() =>
        expect(CalendarService.createCalendar).toHaveBeenCalledWith(
          expect.objectContaining({ name: "Sales", kind: "team", workspace: "acme" })
        )
      );
    });

    it("shows a team calendar with its workspace and the restricted label", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(
        listResponse([calendar({}), { ...team, is_restricted: true }])
      );

      render(<CalendarsPage />);

      expect(await screen.findByText("Team · acme")).toBeInTheDocument();
      expect(screen.getByText("Restricted")).toBeInTheDocument();
      // Team calendars have no personal booking link or hours of their own here
      expect(screen.getAllByRole("link", { name: /working hours/i })).toHaveLength(1);
    });

    it("restricts and opens up a team calendar from the share dialog", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(listResponse([calendar({}), team]));
      vi.mocked(CalendarService.listCalendarMembers).mockResolvedValue(ok(200, { members: [] }));
      vi.mocked(CalendarService.updateCalendar).mockResolvedValue(ok(200));

      render(<CalendarsPage />);
      const user = userEvent.setup();
      const card = (await screen.findByText("Sales")).closest("[data-testid='calendar-card']") as HTMLElement;
      await user.click(within(card).getByRole("button", { name: /^share$/i }));

      expect(await screen.findByText(/must already be a member of the workspace/i)).toBeInTheDocument();
      await user.click(screen.getByRole("switch"));

      await waitFor(() =>
        expect(CalendarService.updateCalendar).toHaveBeenCalledWith("cal-team", { is_restricted: true })
      );
      expect(await screen.findByText(/Restricted: only the people listed below/i)).toBeInTheDocument();
    });

    it("shows the reason when someone isn't in the workspace", async () => {
      vi.mocked(CalendarService.listCalendars).mockResolvedValue(listResponse([calendar({}), team]));
      vi.mocked(CalendarService.listCalendarMembers).mockResolvedValue(ok(200, { members: [] }));
      vi.mocked(CalendarService.shareCalendar).mockResolvedValue({
        code: 404,
        message: "Workspace member not found",
        errors: null,
        data: null,
      } as any);

      render(<CalendarsPage />);
      const user = userEvent.setup();
      const card = (await screen.findByText("Sales")).closest("[data-testid='calendar-card']") as HTMLElement;
      await user.click(within(card).getByRole("button", { name: /^share$/i }));
      await user.type(await screen.findByLabelText("Their email address"), "outsider@example.com");
      await user.click(screen.getAllByRole("button", { name: /^share$/i }).pop() as HTMLElement);

      expect(await screen.findByText("Workspace member not found")).toBeInTheDocument();
    });
  });
});
