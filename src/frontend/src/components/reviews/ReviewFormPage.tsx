"use client";

import { useEffect, useState } from "react";
import { Alert, Box, Button, Card, Rating, Stack, TextField, Typography } from "@mui/material";
import dayjs from "dayjs";
import CircularProgressBox from "@/components/loaders/CircularProgressBox";
import * as ReviewService from "@/services/review-service";
import { ReviewRequest } from "@/types/review";

export default function ReviewFormPage({ token }: { token: string }) {
  const [request, setRequest] = useState<ReviewRequest | null>(null);
  const [loading, setLoading] = useState(true);
  const [rating, setRating] = useState<number | null>(null);
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    ReviewService.getReviewRequest(token).then((response) => {
      if (response.code === 200) {
        setRequest(response.data as unknown as ReviewRequest);
      } else {
        setError(response.message || "Link not valid");
      }
      setLoading(false);
    });
  }, [token]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!rating) return;
    setSending(true);
    setError(null);
    const response = await ReviewService.submitReview(token, { rating, text, author_name: name });
    if (response.code === 201) {
      setSent(true);
    } else {
      setError(response.message || "Not sent");
    }
    setSending(false);
  };

  if (loading) return <CircularProgressBox />;

  return (
    <Box sx={{ minHeight: "100vh", display: "flex", justifyContent: "center", alignItems: "center", p: 2, bgcolor: "background.default" }}>
      <Card variant="outlined" sx={{ p: 3, width: "100%", maxWidth: 440 }}>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {request && (
          <>
            <Typography variant="h6" component="h1" fontWeight={700}>
              {request.host_name}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              {dayjs(request.date).format("dddd, D MMMM YYYY")}
            </Typography>
            {sent ? (
              <Alert severity="success">Thank you for your review</Alert>
            ) : !request.can_review ? (
              <Alert severity="info">Already reviewed or not available</Alert>
            ) : (
              <form onSubmit={submit}>
                <Stack spacing={2}>
                  <Rating
                    name="rating"
                    size="large"
                    value={rating}
                    onChange={(_, value) => setRating(value)}
                    sx={{ color: "var(--color-accent)" }}
                  />
                  <TextField
                    label="Review"
                    multiline
                    minRows={3}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    slotProps={{ htmlInput: { maxLength: 1000 } }}
                  />
                  <TextField
                    label="Name"
                    size="small"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    slotProps={{ htmlInput: { maxLength: 60 } }}
                  />
                  <Button type="submit" variant="contained" disabled={!rating || sending}>
                    Send
                  </Button>
                </Stack>
              </form>
            )}
          </>
        )}
      </Card>
    </Box>
  );
}
