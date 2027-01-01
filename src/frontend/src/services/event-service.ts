import dayjs, { Dayjs } from "dayjs";
import { DateInput, EventInput } from "@fullcalendar/core";
import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";

// -- Fetch the current user's bookings and unavailable days for a date range --
export const getCalendar = async (
  start: string, // "YYYY-MM-DD", inclusive
  end: string, // "YYYY-MM-DD", inclusive
  calendarId?: string // only this calendar's bookings; omit for all of them
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get("/event/calendar/", {
      params: { start, end, ...(calendarId ? { calendar: calendarId } : {}) },
      headers: Utils.getAuthApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- // --
export function isSlotClosed(slot: any, closedSlots: any[]) {
  if (!slot) return false;

  const slotStart = new Date(slot.startStr || slot.dateStr);
  const slotEnd = slot.endStr ? new Date(slot.endStr) : slotStart;

  return closedSlots.some((closed) => {
    const closedStart = new Date(closed.start);
    const closedEnd = closed.end ? new Date(closed.end) : closedStart;

    // Check if slot overlaps closed slot
    return slotStart < closedEnd && slotEnd > closedStart;
  });
}

// -- // --
export function slotHasEvent(slot: any, events: any[]) {
  if (!slot) return false;

  const slotStart = new Date(slot.startStr || slot.dateStr);
  const slotEnd = slot.endStr ? new Date(slot.endStr) : slotStart;

  return events.some((ev) => {
    const eventStart = new Date(ev.start);
    const eventEnd = ev.end ? new Date(ev.end) : eventStart;
    const overlap = slotStart < eventEnd && slotEnd > eventStart;

    return overlap;
  });
}

// -- // --
export const isTimeSlotBooked = (
  slot: Dayjs,
  bookings: EventInput[],
  allowMultiple: boolean
): boolean => {
  if (allowMultiple) return false; // Always allow booking
  return bookings.some((booking) => {
    const bookingStart = dayjs(booking.start as string);
    const bookingEnd = dayjs(booking.end as string); 

    return (
      (slot.isAfter(bookingStart) || slot.isSame(bookingStart)) &&
      slot.isBefore(bookingEnd)
    );
  });
}


// -- // --
type ClosedSlot = { start: string; end?: string };

export const isDateClosedOrBlocked = (
  date: Dayjs,
  closedSlots: ClosedSlot[],
  showPast: boolean,
  showFuture: boolean
): boolean => {
  const now = dayjs();

  // Block past dates if showPast is false
  if (!showPast && date.isBefore(now, "day")) return true;

  // Block future dates if showFuture is false
  if (!showFuture && date.isAfter(now, "day")) return true;

  // Check closed slots
  for (const slot of closedSlots) {
    const slotStart = dayjs(slot.start);
    const slotEnd = slot.end ? dayjs(slot.end) : slotStart;
    if (
      date.isSame(slotStart, "day") ||
      (date.isAfter(slotStart, "day") && date.isBefore(slotEnd, "day"))
    ) {
      return true;
    }
  }

  return false;
}

// -- Host's decision on a pending booking, or their cancelling of any booking --
const decideBooking = async (
  bookingId: string,
  action: "accept" | "decline" | "cancel"
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.post(
      `/event/bookings/${bookingId}/${action}/`,
      {},
      { headers: Utils.getAuthApiHeader() }
    );
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

export const acceptBooking = (bookingId: string) =>
  decideBooking(bookingId, "accept");

export const declineBooking = (bookingId: string) =>
  decideBooking(bookingId, "decline");

export const cancelBooking = (bookingId: string) =>
  decideBooking(bookingId, "cancel");

// -- Record (or take back) that a guest did not turn up --
export const setBookingNoShow = async (
  bookingId: string,
  noShow: boolean
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.patch(
      `/event/bookings/${bookingId}/no-show/`,
      { no_show: noShow },
      { headers: Utils.getAuthApiHeader() }
    );
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Turn the after-meeting thank-you email off (skip) or back on for one booking --
export const setBookingThankYou = async (
  bookingId: string,
  skip: boolean
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.patch(
      `/event/bookings/${bookingId}/thank-you/`,
      { skip },
      { headers: Utils.getAuthApiHeader() }
    );
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- The host's own booking numbers --
export const getDashboard = async (): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get("/event/dashboard/", {
      headers: Utils.getAuthApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- The host's next bookings, one per booking, soonest first --
export const getUpcomingBookings = async (
  limit = 10,
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get("/event/calendar/upcoming/", {
      params: { limit, ...(calendarId ? { calendar: calendarId } : {}) },
      headers: Utils.getAuthApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Bookings on every calendar the user can see whose title, note or guest emails contain `q` --
export const searchBookings = async (
  q: string,
  options: { calendarId?: string; status?: string; limit?: number; offset?: number } = {}
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get("/event/search/", {
      params: {
        q,
        ...(options.calendarId ? { calendar: options.calendarId } : {}),
        ...(options.status ? { status: options.status } : {}),
        ...(options.limit ? { limit: options.limit } : {}),
        ...(options.offset ? { offset: options.offset } : {}),
      },
      headers: Utils.getAuthApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};
