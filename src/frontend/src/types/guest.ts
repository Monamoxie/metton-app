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
  last_booking_at: string | null;
  created_at: string;
}

export interface GuestPage {
  total: number;
  guests: Guest[];
  tags: string[];
}

export interface GuestInput {
  email?: string;
  name: string;
  phone: string;
  company: string;
  tags: string[];
}

export type GuestSort = "recent" | "name" | "bookings";
