import { EventApi } from "@fullcalendar/core";

export interface SelectedSlot {
  startStr: string;
  endStr: string;
  event: EventApi;
}

// One occurrence of a booking; repeating bookings share booking_id
export type BookingStatus = "pending" | "confirmed" | "declined" | "cancelled";

export interface CalendarBooking {
  id: string;
  booking_id: string;
  title: string;
  start: string; // ISO datetime, UTC
  end: string;
  attendees: string[];
  undeliverable_emails?: string[]; // guest addresses our emails could not reach
  no_show?: boolean; // the guest did not turn up
  skip_thank_you?: boolean; // the host turned the thank-you email off for this booking
  note: string;
  timezone: string;
  is_recurring: boolean;
  repeat_days?: number[]; // weekdays, Sun = 0
  repeat_until?: string | null; // "YYYY-MM-DD"
  status: BookingStatus;
}

export interface DashboardStats {
  total: number;
  upcoming: number;
  pending: number;
  months: { month: string; bookings: number }[]; // "YYYY-MM"
}

export interface CalendarUnavailableDay {
  date: string; // "YYYY-MM-DD"
  start: string; // ISO datetime, UTC
  end: string;
}

export interface CalendarData {
  bookings: CalendarBooking[];
  unavailable: CalendarUnavailableDay[];
  working_hours: CalendarUnavailableDay[]; // same shape: a UTC window per day
  blocks?: { id: string; title: string; calendar: string; start: string; end: string }[]; // time a team calendar blocked for the user
}

// A calendar the user can see: their own, or a team calendar of one of their workspaces
export interface Calendar {
  id: string;
  name: string;
  kind: "personal" | "team";
  workspace: string | null; // workspace slug, for team calendars
  timezone: string;
  language: string;
  buffer_before_minutes: number;
  buffer_after_minutes: number;
  is_default: boolean;
  is_restricted: boolean;
  owner: { id: string; name: string } | null; // who a personal calendar belongs to
  booking_url: string | null; // the public booking link; only for the owner's personal calendars
  // What the signed-in person may do with it
  can_manage: boolean; // rename it, change settings and working hours
  can_administer: boolean; // delete it, make it the default
  can_manage_access: boolean; // change who it is shared with
}

export interface CalendarMember {
  user_id: string;
  name: string;
  email: string;
  level: "view" | "edit";
}

export interface CalendarInput {
  name: string;
  timezone: string;
  buffer_before_minutes: number;
  buffer_after_minutes: number;
  // Only when creating: a team calendar belongs to a workspace (its slug)
  kind?: "personal" | "team";
  workspace?: string;
  // Only on a team calendar, and only for its Owner and Admin
  is_restricted?: boolean;
}

// One booking found by the search, with the calendar it sits on. For a repeating booking,
// start and end describe its first date.
export interface BookingSearchResult {
  id: string;
  title: string;
  note: string;
  start: string; // ISO datetime, UTC
  end: string;
  timezone: string; // the timezone the guest booked in
  status: BookingStatus;
  is_recurring: boolean;
  attendees: string[];
  undeliverable_emails?: string[];
  host: string; // name of the person the booking is with
  calendar: { id: string; name: string; kind: "personal" | "team"; workspace: string | null };
}

export interface BookingSearchPage {
  total: number;
  limit: number;
  offset: number;
  bookings: BookingSearchResult[];
}

export interface TimeRange {
  start: string; // ISO datetime, UTC
  end: string;
}

// When each person of a team calendar is busy and at work, and when all of them are free
export interface TeamAvailability {
  members: { id: string; name: string; busy: TimeRange[]; working_hours: TimeRange[] }[];
  all_free: TimeRange[];
}

// Time an owner or admin blocked on a team calendar, for everyone who can see it
export interface CalendarBlock {
  id: string;
  title: string;
  start: string; // ISO datetime, UTC
  end: string;
}

// A person with bookings inside a new block. Only the count is shared, never the guests.
export interface BlockAffectedPerson {
  name: string;
  bookings: number;
}
