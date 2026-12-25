import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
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

// { connected, account_email, connected_at }
export const getGoogleConnection = () =>
  request(() => axiosClient.get("/calendar-sync/google/", headers()));

// { authorization_url }: the Google consent page to send the person to
export const startGoogleConnect = () =>
  request(() => axiosClient.get("/calendar-sync/google/authorize/", headers()));

// Called with the code and state Google put in the address when it sends the person back
export const finishGoogleConnect = (code: string, state: string) =>
  request(() => axiosClient.post("/calendar-sync/google/callback/", { code, state }, headers()));

export const disconnectGoogle = () =>
  request(() => axiosClient.delete("/calendar-sync/google/", headers()));
