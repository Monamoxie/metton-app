import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import dayjs from "dayjs";
import "@/utils/timezone"; // registers dayjs's utc and timezone plugins
import PublicBookingPage from "./PublicBookingPage";
import * as BookingService from "@/services/booking-service";

vi.mock("@/services/booking-service");
vi.mock("@/services/review-service", () => ({
  getPublicReviews: vi.fn(async () => ({ code: 200, data: { count: 0, average: null, reviews: [] } })),
}));

const profileResponse = {
  code: 200,
  message: "",
  errors: null,
  data: {
    profile: {
      name: "Alex Morgan",
      company: "Acme Co",
      position: "Consultant",
      profile_summary: "Helping founders scope their MVP.",
      profile_photo: "",
    },
  },
};

const todaySlot = {
  start: dayjs().hour(14).minute(0).second(0).format("YYYY-MM-DDTHH:mm:ss[Z]"),
  end: dayjs().hour(14).minute(30).second(0).format("YYYY-MM-DDTHH:mm:ss[Z]"),
};

const slotsResponse = {
  code: 200,
  message: "",
  errors: null,
  data: { slots: [todaySlot] },
};

describe("PublicBookingPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(BookingService.getPublicProfile).mockResolvedValue(profileResponse as any);
    vi.mocked(BookingService.getAvailableSlots).mockResolvedValue(slotsResponse as any);
  });

  it("renders the host's profile once fetched", async () => {
    render(<PublicBookingPage publicId="abc123" />);

    expect(await screen.findByText("Alex Morgan")).toBeInTheDocument();
    expect(screen.getByText("Consultant at Acme Co")).toBeInTheDocument();
  });

  it("selecting an available slot reveals the confirm form", async () => {
    render(<PublicBookingPage publicId="abc123" />);
    await screen.findByText("Alex Morgan");

    const slotLabel = dayjs(todaySlot.start).format("h:mm A");
    const slotButton = await screen.findByText(slotLabel);
    fireEvent.click(slotButton);

    expect(await screen.findByText("Confirm your details")).toBeInTheDocument();
  });

  it("submitting a valid booking shows the success state", async () => {
    vi.mocked(BookingService.createBooking).mockResolvedValue({
      code: 201,
      message: "Booking created successfully",
      errors: null,
      data: { booking: { id: "1" } },
    } as any);

    render(<PublicBookingPage publicId="abc123" />);
    await screen.findByText("Alex Morgan");
    fireEvent.click(await screen.findByText(dayjs(todaySlot.start).format("h:mm A")));
    await screen.findByText("Confirm your details");

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "guest@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /confirm booking/i }));

    expect(await screen.findByText("You're booked!")).toBeInTheDocument();
    expect(BookingService.createBooking).toHaveBeenCalledWith(
      "abc123",
      expect.objectContaining({ email: "guest@example.com", repeat_type: "no" }),
      undefined // no calendar link
    );
  });

  it("a rejected booking shows the real error instead of success", async () => {
    vi.mocked(BookingService.createBooking).mockResolvedValue({
      code: 422,
      message: "This time slot is no longer available. Please choose another time.",
      errors: { non_field_errors: ["This time slot is no longer available. Please choose another time."] },
      data: null,
    } as any);

    render(<PublicBookingPage publicId="abc123" />);
    await screen.findByText("Alex Morgan");
    fireEvent.click(await screen.findByText(dayjs(todaySlot.start).format("h:mm A")));
    await screen.findByText("Confirm your details");

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "guest@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /confirm booking/i }));

    expect(
      await screen.findByText("This time slot is no longer available. Please choose another time.")
    ).toBeInTheDocument();
    expect(screen.queryByText("You're booked!")).not.toBeInTheDocument();
  });

  it("shows slots in the timezone the guest picks and books in that timezone", async () => {
    // Noon UTC today: 21:00 in Tokyo, still the same calendar day
    const noonUtc = dayjs().utc().hour(12).minute(0).second(0).millisecond(0);
    const slot = {
      start: noonUtc.format("YYYY-MM-DDTHH:mm:ss[Z]"),
      end: noonUtc.add(30, "minute").format("YYYY-MM-DDTHH:mm:ss[Z]"),
    };
    vi.mocked(BookingService.getAvailableSlots).mockResolvedValue({
      ...slotsResponse,
      data: { slots: [slot] },
    } as any);
    vi.mocked(BookingService.createBooking).mockResolvedValue({
      code: 201,
      message: "",
      errors: null,
      data: { booking: { id: "1" } },
    } as any);

    render(<PublicBookingPage publicId="abc123" />);
    await screen.findByText("Alex Morgan");

    const user = userEvent.setup();
    const picker = screen.getByLabelText("Times shown in");
    await user.click(picker);
    await user.clear(picker);
    await user.type(picker, "Tokyo");
    await user.click(await screen.findByText("Asia/Tokyo (GMT+09:00)"));

    await user.click(await screen.findByText("9:00 PM"));
    await screen.findByText("Confirm your details");
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "guest@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /confirm booking/i }));

    await screen.findByText("You're booked!");
    expect(BookingService.createBooking).toHaveBeenCalledWith(
      "abc123",
      expect.objectContaining({
        user_timezone: "Asia/Tokyo",
        start_time: "21:00:00",
        end_time: "21:30:00",
      }),
      undefined // no calendar link
    );
  });

  it("asks the backend for a day either side of the month", async () => {
    render(<PublicBookingPage publicId="abc123" />);
    await screen.findByText("Alex Morgan");

    await waitFor(() => expect(BookingService.getAvailableSlots).toHaveBeenCalled());
    const [, start, end] = vi.mocked(BookingService.getAvailableSlots).mock.calls[0];
    const month = dayjs();
    expect(start).toBe(month.startOf("month").subtract(1, "day").format("YYYY-MM-DD"));
    expect(end).toBe(month.endOf("month").add(1, "day").format("YYYY-MM-DD"));
  });

  describe("opened through a calendar's booking link", () => {
    it("asks for the profile, the slots and the booking on that calendar", async () => {
      vi.mocked(BookingService.createBooking).mockResolvedValue({
        code: 201,
        message: "Booking created successfully",
        errors: null,
        data: { booking: { id: "1" } },
      } as any);

      render(<PublicBookingPage publicId="abc123" calendarId="cal-1" />);
      await screen.findByText("Alex Morgan");
      expect(BookingService.getPublicProfile).toHaveBeenCalledWith("abc123", "cal-1");

      fireEvent.click(await screen.findByText(dayjs(todaySlot.start).format("h:mm A")));
      expect(vi.mocked(BookingService.getAvailableSlots).mock.calls[0][4]).toBe("cal-1");

      await screen.findByText("Confirm your details");
      fireEvent.change(screen.getByLabelText("Email address"), {
        target: { value: "guest@example.com" },
      });
      fireEvent.click(screen.getByRole("button", { name: /confirm booking/i }));
      await screen.findByText("You're booked!");
      expect(BookingService.createBooking).toHaveBeenCalledWith(
        "abc123",
        expect.objectContaining({ email: "guest@example.com" }),
        "cal-1"
      );
    });

    it("shows the not-found state when the link's calendar doesn't exist", async () => {
      vi.mocked(BookingService.getPublicProfile).mockResolvedValue({
        code: 404,
        message: "Calendar not found",
        errors: null,
        data: null,
      } as any);

      render(<PublicBookingPage publicId="abc123" calendarId="nope" />);

      expect(await screen.findByText("We couldn't find this booking page")).toBeInTheDocument();
    });
  });

  describe("a fully booked day", () => {
    beforeEach(() => {
      vi.mocked(BookingService.getAvailableSlots).mockResolvedValue({
        ...slotsResponse,
        data: { slots: [], taken: [todaySlot] },
      } as any);
    });

    it("offers the waitlist and joins it", async () => {
      vi.mocked(BookingService.joinWaitlist).mockResolvedValue({ code: 201 } as any);
      render(<PublicBookingPage publicId="abc123" />);
      const user = userEvent.setup();

      expect(await screen.findByText("Fully booked")).toBeInTheDocument();
      await user.type(screen.getByLabelText(/^email/i), "w@example.com");
      await user.click(screen.getByRole("button", { name: "Join waitlist" }));

      expect(await screen.findByText("You are on the waitlist")).toBeInTheDocument();
      expect(BookingService.joinWaitlist).toHaveBeenCalledWith(
        "abc123",
        expect.objectContaining({
          email: "w@example.com",
          date: dayjs().format("YYYY-MM-DD"),
          duration: 30,
        }),
        undefined
      );
    });

    it("says why joining failed", async () => {
      vi.mocked(BookingService.joinWaitlist).mockResolvedValue({ code: 429 } as any);
      render(<PublicBookingPage publicId="abc123" />);
      const user = userEvent.setup();

      await user.type(await screen.findByLabelText(/^email/i), "w@example.com");
      await user.click(screen.getByRole("button", { name: "Join waitlist" }));

      expect(await screen.findByText("Try again later")).toBeInTheDocument();
    });
  });

  it("offers the host's event types and books the linked one", async () => {
    vi.mocked(BookingService.getPublicProfile).mockResolvedValue({
      ...profileResponse,
      data: {
        ...profileResponse.data,
        event_types: [
          { id: "a", name: "Intro", duration_minutes: 15, description: "" },
          { id: "b", name: "Coaching", duration_minutes: 60, description: "One hour" },
        ],
      },
    } as any);
    vi.mocked(BookingService.createBooking).mockResolvedValue({ code: 201 } as any);

    render(<PublicBookingPage publicId="abc123" typeId="b" />);

    expect(await screen.findByText("Coaching")).toBeInTheDocument();
    expect(screen.queryByText("Intro")).not.toBeInTheDocument();
    expect(screen.getByText("One hour")).toBeInTheDocument();
    fireEvent.click(await screen.findByText(dayjs(todaySlot.start).format("h:mm A")));
    fireEvent.change(await screen.findByLabelText("Email address"), {
      target: { value: "guest@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /confirm booking/i }));

    await waitFor(() =>
      expect(BookingService.createBooking).toHaveBeenCalledWith(
        "abc123",
        expect.objectContaining({ event_type: "b" }),
        undefined
      )
    );
  });
});
