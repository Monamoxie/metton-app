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

export const getTimeline = (guestId: string) =>
  request(() => axiosClient.get(`/guests/${guestId}/timeline/`, headers()));

export const addNote = (guestId: string, body: string) =>
  request(() => axiosClient.post(`/guests/${guestId}/notes/`, { body }, headers()));

export const deleteNote = (guestId: string, noteId: string) =>
  request(() => axiosClient.delete(`/guests/${guestId}/notes/${noteId}/`, headers()));

export const addFile = (guestId: string, file: File) =>
  request(() => {
    const form = new FormData();
    form.append("file", file);
    return axiosClient.post(`/guests/${guestId}/files/`, form, {
      headers: { ...Utils.getAuthApiHeader(), "Content-Type": "multipart/form-data" },
    });
  });

export const deleteFile = (guestId: string, fileId: string) =>
  request(() => axiosClient.delete(`/guests/${guestId}/files/${fileId}/`, headers()));

/** Fetched with the token and handed to the browser to save: the file has no public link. */
export const downloadFile = async (guestId: string, fileId: string, name: string): Promise<boolean> => {
  try {
    const response = await axiosClient.get(`/guests/${guestId}/files/${fileId}/`, {
      ...headers(),
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    URL.revokeObjectURL(url);
    return true;
  } catch {
    return false;
  }
};
