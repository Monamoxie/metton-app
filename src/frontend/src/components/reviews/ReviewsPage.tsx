"use client";

import { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  Container,
  FormControlLabel,
  Stack,
  Switch,
  Typography,
} from "@mui/material";
import dayjs from "dayjs";
import * as ReviewService from "@/services/review-service";
import { HostReview } from "@/types/review";
import Stars from "./Stars";

const STATUS_LABEL = { pending: "Pending", approved: "Shown", hidden: "Hidden" };

export default function ReviewsPage() {
  const [reviews, setReviews] = useState<HostReview[] | null>(null);
  const [ask, setAsk] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    ReviewService.listReviews().then((response) => {
      if (response.code === 200) {
        const data = response.data as unknown as { reviews: HostReview[]; ask_for_reviews: boolean };
        setReviews(data.reviews);
        setAsk(data.ask_for_reviews);
      } else {
        setError(response.message || "Not loaded");
      }
    });
  }, []);

  const toggle = async (next: boolean) => {
    setError(null);
    const response = await ReviewService.setAskForReviews(next);
    if (response.code === 200) setAsk(next);
    else setError(response.message || "Not saved");
  };

  const moderate = async (review: HostReview, status: "approved" | "hidden") => {
    setError(null);
    const response = await ReviewService.moderateReview(review.id, status);
    if (response.code === 200) {
      setReviews((all) => all?.map((r) => (r.id === review.id ? { ...r, status } : r)) ?? null);
    } else {
      setError(response.message || "Not saved");
    }
  };

  return (
    <Container sx={{ py: 4 }}>
      <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" spacing={1} sx={{ mb: 3 }}>
        <Typography variant="h5" component="h1" fontWeight={700}>
          Reviews
        </Typography>
        <FormControlLabel
          control={<Switch checked={ask} disabled={reviews === null} onChange={(e) => toggle(e.target.checked)} />}
          label="Ask guests for a review"
        />
      </Stack>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {reviews?.length === 0 && <Typography color="text.secondary">No reviews</Typography>}

      <Stack spacing={1.5}>
        {reviews?.map((review) => (
          <Card key={review.id} variant="outlined" sx={{ p: 2 }} data-testid="host-review">
            <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
              <Stars value={review.rating} />
              <Typography variant="subtitle2">{review.author_name || "Guest"}</Typography>
              <Chip size="small" variant="outlined" label={STATUS_LABEL[review.status]} />
            </Stack>
            <Typography variant="caption" color="text.secondary" display="block">
              {review.guest_emails.join(", ")} · {dayjs(review.created_at).format("D MMM YYYY")}
            </Typography>
            {review.text && (
              <Typography variant="body2" sx={{ mt: 1, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                {review.text}
              </Typography>
            )}
            <Box sx={{ mt: 1.5, display: "flex", gap: 1 }}>
              {review.status !== "approved" && (
                <Button size="small" variant="outlined" onClick={() => moderate(review, "approved")}>
                  Show
                </Button>
              )}
              {review.status !== "hidden" && (
                <Button size="small" color="inherit" onClick={() => moderate(review, "hidden")}>
                  Hide
                </Button>
              )}
            </Box>
          </Card>
        ))}
      </Stack>
    </Container>
  );
}
