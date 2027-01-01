export interface PublicReview {
  rating: number;
  text: string;
  author_name: string;
  created_at: string;
}

export interface PublicReviewSummary {
  count: number;
  average: number | null;
  reviews: PublicReview[];
}

export interface HostReview extends PublicReview {
  id: string;
  status: "pending" | "approved" | "hidden";
  guest_emails: string[];
}

export interface ReviewRequest {
  host_name: string;
  date: string;
  can_review: boolean;
}
