import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";

// -- The calendars the current user can see: their own and their workspaces' --
export const listCalendars = async (): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.get("/event/calendars/", {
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
