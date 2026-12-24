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
  note: string;
  timezone: string;
  is_recurring: boolean;
  repeat_days?: number[]; // weekdays, Sun = 0
  repeat_until?: string | null; // "YYYY-MM-DD"
  status: BookingStatus;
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
}
