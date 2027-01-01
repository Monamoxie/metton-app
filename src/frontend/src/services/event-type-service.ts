import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";
import { EventTypeInput } from "@/types/event-type";

const request = async (
  method: "get" | "post" | "patch" | "delete",
  url: string,
  data?: Partial<EventTypeInput>
): Promise<ApiResponse> => {
  try {
    const response = await axiosClient.request({
      method,
      url,
      data,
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

export const listEventTypes = () => request("get", "/event/types/");
export const createEventType = (input: EventTypeInput) => request("post", "/event/types/", input);
export const updateEventType = (id: string, input: Partial<EventTypeInput>) =>
  request("patch", `/event/types/${id}/`, input);
export const deleteEventType = (id: string) => request("delete", `/event/types/${id}/`);
