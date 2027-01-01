import axiosClient from "@/utils/axios-client";
import { ApiResponse } from "@/types/api";
import * as Utils from "@/utils/utils";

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

const publicHeaders = () => ({ headers: Utils.getDefaultApiHeader() });
const authHeaders = () => ({ headers: Utils.getAuthApiHeader() });

// -- Public: the emailed review link --
export const getReviewRequest = (token: string) =>
  request(() => axiosClient.get(`/event/review/${token}/`, publicHeaders()));

export const submitReview = (
  token: string,
  review: { rating: number; text: string; author_name: string }
) => request(() => axiosClient.post(`/event/review/${token}/`, review, publicHeaders()));

// -- Public: a host's approved reviews --
export const getPublicReviews = (publicId: string) =>
  request(() => axiosClient.get(`/event/${publicId}/reviews/`, publicHeaders()));

// -- The signed-in host --
export const listReviews = () => request(() => axiosClient.get("/event/reviews/", authHeaders()));

export const setAskForReviews = (ask: boolean) =>
  request(() => axiosClient.patch("/event/reviews/", { ask_for_reviews: ask }, authHeaders()));

export const moderateReview = (reviewId: string, status: "approved" | "hidden") =>
  request(() => axiosClient.patch(`/event/reviews/${reviewId}/`, { status }, authHeaders()));
