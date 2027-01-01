import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";
import { GuestInput, GuestSort } from "@/types/guest";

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

export const listGuests = (params: {
  q?: string;
  tag?: string;
  sort?: GuestSort;
  limit?: number;
  offset?: number;
}) => request(() => axiosClient.get("/guests/", { params, ...headers() }));

export const getGuest = (guestId: string) =>
  request(() => axiosClient.get(`/guests/${guestId}/`, headers()));

export const addGuest = (input: GuestInput) =>
  request(() => axiosClient.post("/guests/", input, headers()));

export const updateGuest = (guestId: string, input: GuestInput) =>
  request(() => axiosClient.patch(`/guests/${guestId}/`, input, headers()));

export const deleteGuest = (guestId: string) =>
  request(() => axiosClient.delete(`/guests/${guestId}/`, headers()));
