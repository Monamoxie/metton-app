import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ReviewFormPage from "./ReviewFormPage";
import ReviewsPage from "./ReviewsPage";
import PublicReviews from "./PublicReviews";
import * as ReviewService from "@/services/review-service";

vi.mock("@/services/review-service");

const ok = (data: unknown, code = 200) => ({ code, message: "", errors: null, data }) as any;

beforeEach(() => vi.resetAllMocks());

describe("ReviewFormPage", () => {
  const request = { host_name: "Ada", date: "2030-07-01", can_review: true };

  it("needs a rating, then sends the review", async () => {
    vi.mocked(ReviewService.getReviewRequest).mockResolvedValue(ok(request));
    vi.mocked(ReviewService.submitReview).mockResolvedValue(ok({}, 201));
    render(<ReviewFormPage token="t" />);
    const user = userEvent.setup();

    expect(await screen.findByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.click(screen.getByLabelText("4 Stars"));
    await user.type(screen.getByLabelText("Review"), "Great");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(ReviewService.submitReview).toHaveBeenCalledWith("t", {
      rating: 4,
      text: "Great",
      author_name: "",
    });
    expect(await screen.findByText("Thank you for your review")).toBeInTheDocument();
  });

  it("offers no form once the booking has been reviewed", async () => {
    vi.mocked(ReviewService.getReviewRequest).mockResolvedValue(ok({ ...request, can_review: false }));
    render(<ReviewFormPage token="t" />);

    expect(await screen.findByText("Already reviewed or not available")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send" })).not.toBeInTheDocument();
  });
});

describe("ReviewsPage", () => {
  const review = {
    id: "r1",
    rating: 5,
    text: "Great",
    author_name: "Sam",
    created_at: "2030-07-02T09:00:00Z",
    status: "pending",
    guest_emails: ["sam@example.com"],
  };

  beforeEach(() => {
    vi.mocked(ReviewService.listReviews).mockResolvedValue(
      ok({ reviews: [review], ask_for_reviews: false })
    );
  });

  it("shows a pending review on the booking page when asked to", async () => {
    vi.mocked(ReviewService.moderateReview).mockResolvedValue(ok({}));
    render(<ReviewsPage />);
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Show" }));

    expect(ReviewService.moderateReview).toHaveBeenCalledWith("r1", "approved");
    expect(await screen.findByText("Shown")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show" })).not.toBeInTheDocument();
  });

  it("switches review requests on", async () => {
    vi.mocked(ReviewService.setAskForReviews).mockResolvedValue(ok({}));
    render(<ReviewsPage />);
    const toggle = screen.getByRole("switch", { name: "Ask guests for a review" });
    await waitFor(() => expect(toggle).toBeEnabled());

    await userEvent.setup().click(toggle);

    expect(ReviewService.setAskForReviews).toHaveBeenCalledWith(true);
    await waitFor(() => expect(toggle).toBeChecked());
  });
});

describe("PublicReviews", () => {
  it("shows the average and each review", async () => {
    vi.mocked(ReviewService.getPublicReviews).mockResolvedValue(
      ok({
        count: 1,
        average: 4,
        reviews: [{ rating: 4, text: "Helpful", author_name: "", created_at: "2030-01-01T00:00:00Z" }],
      })
    );
    render(<PublicReviews publicId="abc" />);

    expect(await screen.findByText("Helpful")).toBeInTheDocument();
    expect(screen.getByText("4.0")).toBeInTheDocument();
    expect(screen.getByText("1 review")).toBeInTheDocument();
  });

  it("shows nothing without reviews", async () => {
    vi.mocked(ReviewService.getPublicReviews).mockResolvedValue(
      ok({ count: 0, average: null, reviews: [] })
    );
    const { container } = render(<PublicReviews publicId="abc" />);

    await waitFor(() => expect(ReviewService.getPublicReviews).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });
});
