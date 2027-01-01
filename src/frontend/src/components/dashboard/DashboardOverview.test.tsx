import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import * as EventService from "@/services/event-service";
import DashboardOverview from "./DashboardOverview";

vi.mock("@/services/event-service", () => ({
  getDashboard: vi.fn(),
  getUpcomingBookings: vi.fn(),
}));

const ok = (data: unknown) => ({ code: 200, data, message: "", errors: null });

describe("DashboardOverview", () => {
  it("shows the host's own numbers and next bookings", async () => {
    vi.mocked(EventService.getDashboard).mockResolvedValue(
      ok({ total: 7, upcoming: 3, pending: 1, months: [] }) as never
    );
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(
      ok({
        bookings: [
          {
            id: "1",
            title: "Intro call",
            start: "2030-01-08T10:00:00Z",
            status: "pending",
            attendees: ["ada@example.com"],
          },
        ],
      }) as never
    );

    render(<DashboardOverview />);

    expect(await screen.findByText("Intro call")).toBeTruthy();
    expect(screen.getByText("7")).toBeTruthy();
    expect(screen.getByText("Pending")).toBeTruthy();
  });

  it("says so when the numbers can't be loaded", async () => {
    vi.mocked(EventService.getDashboard).mockResolvedValue({ code: 500 } as never);
    vi.mocked(EventService.getUpcomingBookings).mockResolvedValue(ok({ bookings: [] }) as never);

    render(<DashboardOverview />);

    expect(await screen.findByText("Unable to load.")).toBeTruthy();
  });
});
