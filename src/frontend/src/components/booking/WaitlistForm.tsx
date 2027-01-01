import { useState } from "react";
import { Alert, Box, Button, Stack, TextField, Typography } from "@mui/material";
import * as BookingService from "@/services/booking-service";

interface WaitlistFormProps {
  publicId: string;
  calendarId?: string;
  date: string; // YYYY-MM-DD, as the guest sees it
  timezone: string;
  duration: number;
}

/** Shown for a fully booked day. Mount it keyed by day, so each day starts clean. */
export default function WaitlistForm({ publicId, calendarId, date, timezone, duration }: WaitlistFormProps) {
  const [email, setEmail] = useState("");
  const [sending, setSending] = useState(false);
  const [joined, setJoined] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const join = async (event: React.FormEvent) => {
    event.preventDefault();
    setSending(true);
    setError(null);
    const response = await BookingService.joinWaitlist(
      publicId,
      { email, date, user_timezone: timezone, duration },
      calendarId
    );
    if (response.code === 201) {
      setJoined(true);
    } else {
      setError(response.code === 429 ? "Try again later" : response.message || "Not saved");
    }
    setSending(false);
  };

  return (
    <Box sx={{ py: 2 }}>
      <Typography variant="body2" sx={{ color: "text.secondary", mb: 1.5 }}>
        Fully booked
      </Typography>
      {joined ? (
        <Alert severity="success">You are on the waitlist</Alert>
      ) : (
        <form onSubmit={join}>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            <TextField
              label="Email"
              type="email"
              required
              size="small"
              fullWidth
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <Button type="submit" variant="contained" disabled={sending} sx={{ flexShrink: 0 }}>
              Join waitlist
            </Button>
          </Stack>
        </form>
      )}
      {error && (
        <Alert severity="error" sx={{ mt: 1 }}>
          {error}
        </Alert>
      )}
    </Box>
  );
}
