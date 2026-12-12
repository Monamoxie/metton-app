import dayjs from "dayjs";
import { CalendarBooking } from "@/types/event";
import { inTimezone, timezoneLabel } from "@/utils/timezone";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** "Every Mon and Wed until 31 Mar 2031", or null for a one-off booking. */
export function describeRepeat(booking: CalendarBooking): string | null {
  if (!booking.is_recurring) return null;
  const names = (booking.repeat_days ?? []).map((day) => WEEKDAYS[day]);
  const days =
    names.length > 1
      ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`
      : names[0];
  const until = booking.repeat_until
    ? ` until ${dayjs(booking.repeat_until).format("D MMM YYYY")}`
    : "";
  return days ? `Every ${days}${until}` : `Repeats${until}`;
}

/** The booking's time as the guest sees it, e.g. "Tue 8 Jan, 3:00 PM (Asia/Tokyo (GMT+09:00))". */
export function describeGuestTime(booking: CalendarBooking): string {
  const start = inTimezone(booking.start, booking.timezone);
  return `${start.format("ddd D MMM, h:mm A")} · ${timezoneLabel(booking.timezone)}`;
}

export function bookingLabel(booking: CalendarBooking): string {
  return booking.title || booking.attendees[0] || "Booking";
}
