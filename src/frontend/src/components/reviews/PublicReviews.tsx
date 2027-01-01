import { useEffect, useState } from "react";
import { Box, Stack, Typography } from "@mui/material";
import * as ReviewService from "@/services/review-service";
import { PublicReviewSummary } from "@/types/review";
import Stars from "./Stars";

/** Nothing at all until the host has an approved review. */
export default function PublicReviews({ publicId }: { publicId: string }) {
  const [summary, setSummary] = useState<PublicReviewSummary | null>(null);

  useEffect(() => {
    Promise.resolve(ReviewService.getPublicReviews(publicId)).then((response) => {
      if (response?.code === 200) setSummary(response.data as unknown as PublicReviewSummary);
    });
  }, [publicId]);

  if (!summary?.count || summary.average === null) return null;

  return (
    <Box component="section" aria-label="Reviews" sx={{ width: "100%", maxWidth: 920, mb: 4 }}>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1.5 }}>
        <Typography variant="h6" component="h2">
          {summary.average.toFixed(1)}
        </Typography>
        <Stars value={summary.average} />
        <Typography variant="body2" color="text.secondary">
          {summary.count} {summary.count === 1 ? "review" : "reviews"}
        </Typography>
      </Stack>
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 1.5 }}>
        {summary.reviews.map((review, index) => (
          <Box key={index} sx={{ p: 2, border: "1px solid", borderColor: "divider", borderRadius: 2, bgcolor: "background.paper" }}>
            <Stars value={review.rating} />
            {review.text && (
              <Typography variant="body2" sx={{ my: 0.5, overflowWrap: "anywhere" }}>
                {review.text}
              </Typography>
            )}
            <Typography variant="caption" color="text.secondary">
              {review.author_name || "Guest"}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  );
}
