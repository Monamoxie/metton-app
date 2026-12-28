import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import { WidgetKeyInput } from "@/types/widget";
import * as Utils from "@/utils/utils";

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

// { keys: WidgetKey[] }
export const listWidgetKeys = () => request(() => axiosClient.get("/widget/keys/", headers()));

// { key: WidgetKey }
export const createWidgetKey = (input: WidgetKeyInput) =>
  request(() => axiosClient.post("/widget/keys/", input, headers()));

export const updateWidgetKey = (id: string, input: Partial<WidgetKeyInput>) =>
  request(() => axiosClient.patch(`/widget/keys/${id}/`, input, headers()));

// A new key text; the old one stops working at once
export const regenerateWidgetKey = (id: string) =>
  request(() => axiosClient.post(`/widget/keys/${id}/regenerate/`, {}, headers()));

// Turns the key off for good
export const deleteWidgetKey = (id: string) =>
  request(() => axiosClient.delete(`/widget/keys/${id}/`, headers()));
