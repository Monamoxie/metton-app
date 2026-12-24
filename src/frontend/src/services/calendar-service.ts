import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";
import { CalendarInput } from "@/types/event";

// Every call returns the backend's envelope; a failed call returns the error envelope
// instead of throwing, like the other services.
const request = async (call: () => Promise<{ data: ApiResponse }>): Promise<ApiResponse> => {
  try {
    return (await call()).data;
  } catch (error: any) {
    if (error.response?.data) {
      return error.response.data;
    }
    return Utils.ApiExceptionHandler(error.message);
  }
};

const headers = () => ({ headers: Utils.getAuthApiHeader() });

// -- The calendars the current user can see: their own and their workspaces' --
// The response also carries `personal_calendar_limit`
export const listCalendars = () => request(() => axiosClient.get("/event/calendars/", headers()));

export const createCalendar = (input: CalendarInput) =>
  request(() => axiosClient.post("/event/calendars/", input, headers()));

export const updateCalendar = (calendarId: string, input: Partial<CalendarInput>) =>
  request(() => axiosClient.patch(`/event/calendars/${calendarId}/`, input, headers()));

export const deleteCalendar = (calendarId: string) =>
  request(() => axiosClient.delete(`/event/calendars/${calendarId}/`, headers()));

// -- Who a calendar is shared with --
export const listCalendarMembers = (calendarId: string) =>
  request(() => axiosClient.get(`/event/calendars/${calendarId}/members/`, headers()));

export const shareCalendar = (calendarId: string, email: string, level: "view" | "edit") =>
  request(() =>
    axiosClient.post(`/event/calendars/${calendarId}/members/`, { email, level }, headers())
  );

export const unshareCalendar = (calendarId: string, userId: string) =>
  request(() =>
    axiosClient.delete(`/event/calendars/${calendarId}/members/${userId}/`, headers())
  );

// -- A team calendar's people: busy times, working hours, and when all of them are free --
export const getTeamAvailability = (calendarId: string, start: string, end: string) =>
  request(() =>
    axiosClient.get(`/event/calendars/${calendarId}/team-availability/`, {
      params: { start, end },
      ...headers(),
    })
  );

// -- Time blocked for everyone on a team calendar (create and lift: owner and admin only) --
export const listBlocks = (calendarId: string) =>
  request(() => axiosClient.get(`/event/calendars/${calendarId}/blocks/`, headers()));

export const createBlock = (
  calendarId: string,
  block: { title: string; start: string; end: string }
) => request(() => axiosClient.post(`/event/calendars/${calendarId}/blocks/`, block, headers()));

export const deleteBlock = (calendarId: string, blockId: string) =>
  request(() => axiosClient.delete(`/event/calendars/${calendarId}/blocks/${blockId}/`, headers()));
