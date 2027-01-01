import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";
import { CreateBookingInput, RescheduleBookingInput } from "@/types/booking";

// -- Public: a host's booking-page profile --
// `calendarId` comes from a booking link that names one of the host's calendars
export const getPublicProfile = async (
  publicId: string,
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get(`/event/${publicId}/public-profile/`, {
      ...(calendarId ? { params: { calendar: calendarId } } : {}),
      headers: Utils.getDefaultApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Public: bookable slots for a host in a date range --
export const getAvailableSlots = async (
  publicId: string,
  start: string,
  end: string,
  duration: number,
  calendarId?: string,
  // Also return the times that are booked, to tell a full day from a closed one
  includeTaken?: boolean
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get(`/event/${publicId}/slots/`, {
      params: {
        start,
        end,
        duration,
        ...(calendarId ? { calendar: calendarId } : {}),
        ...(includeTaken ? { include_taken: 1 } : {}),
      },
      headers: Utils.getDefaultApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Public: ask to hear if a time frees up on a full day --
export const joinWaitlist = async (
  publicId: string,
  payload: { email: string; date: string; user_timezone: string; duration: number },
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const body = calendarId ? { ...payload, calendar: calendarId } : payload;
    const response = await axiosClient.post(`/event/${publicId}/waitlist/`, body, {
      headers: Utils.getDefaultApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      // The throttle answers 429 outside the usual envelope
      return { code: error.response.status, ...error.response.data };
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Public: create a booking with a host --
export const createBooking = async (
  publicId: string,
  payload: CreateBookingInput,
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const body = calendarId ? { ...payload, calendar: calendarId } : payload;
    const response = await axiosClient.post(`/event/${publicId}/book/`, body, {
      headers: Utils.getDefaultApiHeader(),
    });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Public: a guest's own booking, through the signed link in their email --
const manageRequest = async (
  method: "get" | "post",
  path: string,
  payload?: unknown
): Promise<ApiResponse> => {
  try {
    const response =
      method === "get"
        ? await axiosClient.get(path, { headers: Utils.getDefaultApiHeader() })
        : await axiosClient.post(path, payload ?? {}, {
            headers: Utils.getDefaultApiHeader(),
          });
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

export const getManagedBooking = (token: string) =>
  manageRequest("get", `/event/manage/${token}/`);

export const cancelManagedBooking = (token: string) =>
  manageRequest("post", `/event/manage/${token}/cancel/`);

export const rescheduleManagedBooking = (
  token: string,
  payload: RescheduleBookingInput
) => manageRequest("post", `/event/manage/${token}/reschedule/`, payload);
