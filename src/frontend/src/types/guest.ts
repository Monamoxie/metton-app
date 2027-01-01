export interface Guest {
  id: string;
  email: string;
  name: string;
  phone: string;
  company: string;
  tags: string[];
  booking_count: number;
  cancelled_count: number;
  upcoming_count: number;
  no_show_count: number;
  no_show_rate: number | null; // percent of past one-off bookings
  last_booking_at: string | null;
  created_at: string;
}

export interface GuestPage {
  total: number;
  guests: Guest[];
  tags: string[];
  no_show_rate: number | null;
}

export interface GuestInput {
  email?: string;
  name: string;
  phone: string;
  company: string;
  tags: string[];
}

export type GuestSort = "recent" | "name" | "bookings";

export type TimelineItem =
  | {
      type: "booking";
      id: string;
      at: string;
      title: string;
      status: string;
      calendar: string;
      note: string;
      is_recurring: boolean;
      no_show: boolean;
    }
  | { type: "note"; id: string; at: string; body: string }
  | { type: "file"; id: string; at: string; name: string; size: number };
