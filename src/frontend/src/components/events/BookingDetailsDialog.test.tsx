import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import BookingDetailsDialog from "./BookingDetailsDialog";
import { CalendarBooking } from "@/types/event";

const booking: CalendarBooking = {
  id: "b1_20300701T0900",
  booking_id: "b1",
  title: "Intro call",
  start: "2030-07-01T09:00:00Z",
  end: "2030-07-01T09:30:00Z",
  attendees: ["sam@gmial.com"],
  note: "",
  timezone: "UTC",
  is_recurring: false,
  status: "confirmed",
};

const onThankYouChange = vi.fn();

const show = (overrides: Partial<CalendarBooking> = {}) =>
  render(
    <BookingDetailsDialog
      booking={{ ...booking, ...overrides }}
      isMobile={false}
      busy={false}
      error={null}
      onClose={vi.fn()}
      onAccept={vi.fn()}
      onDecline={vi.fn()}
      onCancel={vi.fn()}
      onThankYouChange={onThankYouChange}
    />
  );

describe("BookingDetailsDialog", () => {
  it("warns the host when a guest's email could not be reached", () => {
    show({ undeliverable_emails: ["sam@gmial.com"] });
    expect(screen.getByText(/We couldn't reach sam@gmial.com/)).toBeInTheDocument();
    expect(screen.getByText(/Contact your guest another way/)).toBeInTheDocument();
  });

  it("shows no warning when every address worked", () => {
    show({ undeliverable_emails: [] });
    expect(screen.queryByText(/couldn't reach/)).not.toBeInTheDocument();
  });

  it("shows no warning when the server sent no list at all", () => {
    show();
    expect(screen.queryByText(/couldn't reach/)).not.toBeInTheDocument();
  });

  it("lets the host switch the thank-you email off for this booking", async () => {
    show();
    const toggle = screen.getByRole("switch", { name: /thank-you after this meeting/ });
    expect(toggle).toBeChecked();
    await userEvent.click(toggle);
    expect(onThankYouChange).toHaveBeenCalledWith(expect.objectContaining({ booking_id: "b1" }), true);
  });

  it("shows it as off when the booking opted out, and can switch it back on", async () => {
    show({ skip_thank_you: true });
    const toggle = screen.getByRole("switch", { name: /thank-you after this meeting/ });
    expect(toggle).not.toBeChecked();
    await userEvent.click(toggle);
    expect(onThankYouChange).toHaveBeenLastCalledWith(expect.anything(), false);
  });

  it("offers the switch only for confirmed bookings", () => {
    show({ status: "pending" });
    expect(screen.queryByRole("switch", { name: /thank-you after this meeting/ })).not.toBeInTheDocument();
  });
});

describe("BookingDetailsDialog no-show", () => {
  const onNoShowChange = vi.fn();
  const past = { start: "2020-07-01T09:00:00Z", end: "2020-07-01T09:30:00Z" };
  const open = (overrides: Partial<CalendarBooking>) =>
    render(
      <BookingDetailsDialog
        booking={{ ...booking, ...overrides }}
        isMobile={false}
        busy={false}
        error={null}
        onClose={vi.fn()}
        onAccept={vi.fn()}
        onDecline={vi.fn()}
        onCancel={vi.fn()}
        onNoShowChange={onNoShowChange}
      />
    );

  it("marks an ended booking as a no-show, in place of cancelling it", async () => {
    open(past);
    await userEvent.setup().click(screen.getByRole("button", { name: "Mark no-show" }));

    expect(onNoShowChange).toHaveBeenCalledWith(expect.objectContaining({ booking_id: "b1" }), true);
    expect(screen.queryByRole("button", { name: "Cancel booking" })).not.toBeInTheDocument();
  });

  it("can take it back", async () => {
    open({ ...past, no_show: true });
    await userEvent.setup().click(screen.getByRole("button", { name: "Undo no-show" }));

    expect(onNoShowChange).toHaveBeenLastCalledWith(expect.anything(), false);
  });

  it("offers nothing of the kind before the meeting or on a repeating booking", () => {
    open({});
    expect(screen.queryByRole("button", { name: /no-show/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel booking" })).toBeInTheDocument();
  });
});
