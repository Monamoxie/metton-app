import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import dayjs from "dayjs";
import ManageBookingPage from "./ManageBookingPage";
import { detectTimezone, inTimezone } from "@/utils/timezone";
import * as BookingService from "@/services/booking-service";
import { ManagedBooking } from "@/types/booking";

vi.mock("@/services/booking-service");

const start = dayjs().add(3, "day").hour(10).minute(0).second(0).millisecond(0);

const booking: ManagedBooking = {
  id: "b1",
  title: "Intro call",
  status: "confirmed",
  host_name: "Alex Morgan",
  host_public_id: "host123",
  start: start.toISOString(),
  end: start.add(30, "minute").toISOString(),
  timezone: "UTC",
  note: "",
  is_recurring: false,
  can_cancel: true,
  can_reschedule: true,
};

const ok = (data: unknown) => ({ code: 200, message: "", errors: null, data }) as any;

describe("ManageBookingPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(BookingService.getAvailableSlots).mockResolvedValue(ok({ slots: [] }));
  });

  it("shows the booking behind the link", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(ok({ booking }));

    render(<ManageBookingPage token="tok" />);

    expect(await screen.findByText("Your booking with Alex Morgan")).toBeInTheDocument();
    expect(screen.getByText("Intro call")).toBeInTheDocument();
    expect(screen.getByText("Confirmed")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reschedule" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel booking" })).toBeInTheDocument();
  });

  it("tells the guest when the link is no good", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue({
      code: 404,
      message: "Booking not found",
      errors: null,
      data: null,
    } as any);

    render(<ManageBookingPage token="bad" />);

    expect(await screen.findByText(/couldn't find this booking/i)).toBeInTheDocument();
  });

  it("cancels only after the guest confirms", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(ok({ booking }));
    vi.mocked(BookingService.cancelManagedBooking).mockResolvedValue(
      ok({ booking: { ...booking, status: "cancelled", can_cancel: false, can_reschedule: false } })
    );
    const user = userEvent.setup();
    render(<ManageBookingPage token="tok" />);

    await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
    expect(BookingService.cancelManagedBooking).not.toHaveBeenCalled();
    await user.click(await screen.findByRole("button", { name: "Yes, cancel it" }));

    expect(await screen.findByText("Your booking has been cancelled.")).toBeInTheDocument();
    expect(BookingService.cancelManagedBooking).toHaveBeenCalledWith("tok");
    expect(screen.getByText("Cancelled")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reschedule" })).not.toBeInTheDocument();
  });

  it("keeps the booking when the guest changes their mind", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(ok({ booking }));
    const user = userEvent.setup();
    render(<ManageBookingPage token="tok" />);

    await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
    await user.click(await screen.findByRole("button", { name: "Keep booking" }));

    expect(BookingService.cancelManagedBooking).not.toHaveBeenCalled();
  });

  it("shows the server's reason when a cancel is refused", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(ok({ booking }));
    vi.mocked(BookingService.cancelManagedBooking).mockResolvedValue({
      code: 409,
      message: "This booking has already been cancelled or declined.",
      errors: null,
      data: null,
    } as any);
    const user = userEvent.setup();
    render(<ManageBookingPage token="tok" />);

    await user.click(await screen.findByRole("button", { name: "Cancel booking" }));
    await user.click(await screen.findByRole("button", { name: "Yes, cancel it" }));

    expect(
      await screen.findByText("This booking has already been cancelled or declined.")
    ).toBeInTheDocument();
  });

  it("offers no reschedule for a repeating booking", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(
      ok({ booking: { ...booking, is_recurring: true, can_reschedule: false } })
    );

    render(<ManageBookingPage token="tok" />);

    await screen.findByText("Your booking with Alex Morgan");
    expect(screen.queryByRole("button", { name: "Reschedule" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel booking" })).toBeInTheDocument();
    expect(screen.getByText(/cancelling it cancels every date/i)).toBeInTheDocument();
  });

  it("offers no actions once a booking can't be changed", async () => {
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(
      ok({ booking: { ...booking, status: "cancelled", can_cancel: false, can_reschedule: false } })
    );

    render(<ManageBookingPage token="tok" />);

    expect(await screen.findByText("This booking can no longer be changed.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel booking" })).not.toBeInTheDocument();
  });

  it("books the picked slot as the new time, in the guest's timezone", async () => {
    // Noon UTC today: the calendar opens on today, so the slot is on screen without paging
    const slotStart = dayjs.utc().hour(12).minute(0).second(0).millisecond(0);
    vi.mocked(BookingService.getManagedBooking).mockResolvedValue(ok({ booking }));
    vi.mocked(BookingService.getAvailableSlots).mockResolvedValue(
      ok({
        slots: [
          {
            start: slotStart.format("YYYY-MM-DDTHH:mm:ss[Z]"),
            end: slotStart.add(30, "minute").format("YYYY-MM-DDTHH:mm:ss[Z]"),
          },
        ],
      })
    );
    vi.mocked(BookingService.rescheduleManagedBooking).mockResolvedValue(
      ok({ booking: { ...booking, start: slotStart.toISOString() } })
    );
    const user = userEvent.setup();
    render(<ManageBookingPage token="tok" />);

    await user.click(await screen.findByRole("button", { name: "Reschedule" }));
    const slotButton = await screen.findByText(inTimezone(slotStart.toISOString(), detectTimezone()).format("h:mm A"));
    await user.click(slotButton);
    await user.click(await screen.findByRole("button", { name: "Confirm new time" }));

    await waitFor(() =>
      expect(BookingService.rescheduleManagedBooking).toHaveBeenCalledWith(
        "tok",
        expect.objectContaining({ user_timezone: expect.any(String), start_time: expect.any(String) })
      )
    );
    expect(await screen.findByText("Your booking has moved to the new time.")).toBeInTheDocument();
  });
});
