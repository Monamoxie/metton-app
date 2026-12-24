import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";
import { ScheduleOverride, UpdateScheduleInput } from "@/types/schedule";

// -- Fetch the current user's own schedule --
// With a calendar id, that calendar's own working hours instead of the default ones
const forCalendar = (calendarId?: string) =>
  calendarId ? { params: { calendar: calendarId } } : {};

export const getSchedule = async (calendarId?: string): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get("/event/schedule/", {
      ...forCalendar(calendarId),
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

// -- Create-or-update the current user's schedule --
export const updateSchedule = async (
  payload: UpdateScheduleInput,
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.patch("/event/schedule/", payload, {
      ...forCalendar(calendarId),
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

// -- Add a date override (holiday or custom one-off hours) --
export const addOverride = async (
  payload: ScheduleOverride,
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.post(
      "/event/schedule/overrides/",
      payload,
      { ...forCalendar(calendarId), headers: Utils.getAuthApiHeader() }
    );
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

// -- Remove a date override --
export const removeOverride = async (
  date: string,
  calendarId?: string
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.delete(
      `/event/schedule/overrides/${date}/`,
      { ...forCalendar(calendarId), headers: Utils.getAuthApiHeader() }
    );
    return response.data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};
