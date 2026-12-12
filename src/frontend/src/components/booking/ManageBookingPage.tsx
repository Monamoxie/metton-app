"use client";

import { useEffect, useState } from "react";
import {
  Alert,
  Autocomplete,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  TextField,
  Typography,
} from "@mui/material";
import { LocalizationProvider } from "@mui/x-date-pickers/LocalizationProvider";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import dayjs, { Dayjs } from "dayjs";
import CircularProgressBox from "@/components/loaders/CircularProgressBox";
import ErrorDisplay from "@/components/ErrorDisplay";
import * as BookingService from "@/services/booking-service";
import { ManagedBooking } from "@/types/booking";
import { AvailableSlot } from "@/types/schedule";
import {
  detectTimezone,
  inTimezone,
  listTimezones,
  timezoneLabel,
} from "@/utils/timezone";
import SchedulingPanel from "./SchedulingPanel";

interface ManageBookingPageProps {
  token: string;
}

const STATUS_LABELS: Record<ManagedBooking["status"], string> = {
  pending: "Waiting for approval",
  confirmed: "Confirmed",
  declined: "Declined",
  cancelled: "Cancelled",
};

const ManageBookingPage: React.FC<ManageBookingPageProps> = ({ token }) => {
  const [booking, setBooking] = useState<ManagedBooking | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadErrors, setLoadErrors] = useState<{ [key: string]: string[] } | null>(null);

  const [timezone, setTimezone] = useState(detectTimezone);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [confirmingCancel, setConfirmingCancel] = useState(false);
  const [rescheduling, setRescheduling] = useState(false);
  const [selectedDate, setSelectedDate] = useState<Dayjs>(dayjs());
  const [selectedSlot, setSelectedSlot] = useState<AvailableSlot | null>(null);

  useEffect(() => {
    const load = async () => {
      const response = await BookingService.getManagedBooking(token);
      if (response.code === 200) {
        setBooking(response.data?.booking ?? null);
      } else {
        setLoadErrors(
          response.errors || { error: [response.message || "This link is not valid."] }
        );
      }
      setLoading(false);
    };
    load();
  }, [token]);

  // Runs a cancel or reschedule, then shows what the server says the booking is now
  const run = async (
    action: () => Promise<{ code: number; message?: string; data?: any }>,
    success: string
  ) => {
    setBusy(true);
    setActionError(null);
    setNotice(null);
    const response = await action();
    setBusy(false);

    if (response.code === 200) {
      setBooking(response.data.booking);
      setNotice(success);
      setConfirmingCancel(false);
      setRescheduling(false);
      setSelectedSlot(null);
    } else {
      setActionError(response.message || "Something went wrong. Please try again.");
      setConfirmingCancel(false);
    }
  };

  const handleCancel = () =>
    run(() => BookingService.cancelManagedBooking(token), "Your booking has been cancelled.");

  const handleReschedule = () => {
    if (!selectedSlot) return;
    const start = inTimezone(selectedSlot.start, timezone);
    const end = inTimezone(selectedSlot.end, timezone);
    run(
      () =>
        BookingService.rescheduleManagedBooking(token, {
          start_date: start.format("YYYY-MM-DD"),
          start_time: start.format("HH:mm:ss"),
          end_date: end.format("YYYY-MM-DD"),
          end_time: end.format("HH:mm:ss"),
          user_timezone: timezone,
        }),
      booking?.status === "pending"
        ? "Your new time was sent for approval."
        : "Your booking has moved to the new time."
    );
  };

  if (loading) return <CircularProgressBox />;

  if (loadErrors || !booking) {
    return (
      <ErrorDisplay
        errors={loadErrors || {}}
        message="We couldn't find this booking. The link may be wrong or out of date."
      />
    );
  }

  const start = inTimezone(booking.start, timezone);
  const end = inTimezone(booking.end, timezone);
  const minutes = Math.max(5, dayjs(booking.end).diff(dayjs(booking.start), "minute"));
  const nobodyCanChange = !booking.can_cancel && !booking.can_reschedule;

  return (
    <LocalizationProvider dateAdapter={AdapterDayjs}>
      <Box
        sx={{
          minHeight: "100vh",
          bgcolor: "background.default",
          color: "text.primary",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          px: 2,
        }}
      >
        <Box
          sx={{
            width: "100%",
            maxWidth: 640,
            py: 2,
            borderBottom: "1px solid",
            borderColor: "divider",
          }}
        >
          <Typography sx={{ fontFamily: "var(--font-display)", fontSize: 16 }}>Metton</Typography>
        </Box>

        <Box
          sx={{
            width: "100%",
            maxWidth: 640,
            my: { xs: 3, md: 5 },
            p: { xs: 3, md: 4.5 },
            borderRadius: 3,
            border: "1px solid",
            borderColor: "divider",
            bgcolor: "background.paper",
            boxShadow: 4,
          }}
        >
          <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 1 }}>
            <Typography sx={{ fontFamily: "var(--font-display)", fontSize: 24 }}>
              Your booking with {booking.host_name}
            </Typography>
            <Chip
              size="small"
              label={STATUS_LABELS[booking.status]}
              color={booking.status === "confirmed" ? "success" : "default"}
              variant={booking.status === "pending" ? "outlined" : "filled"}
            />
          </Box>

          {notice && <Alert severity="success" sx={{ my: 2 }}>{notice}</Alert>}
          {actionError && <Alert severity="error" sx={{ my: 2 }}>{actionError}</Alert>}

          <Box sx={{ my: 3 }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
              {booking.title || `Meeting with ${booking.host_name}`}
            </Typography>
            <Typography variant="body1">
              {start.format("dddd, MMMM D, YYYY")}
            </Typography>
            <Typography variant="body1">
              {start.format("h:mm A")} – {end.format("h:mm A")}
            </Typography>
            {booking.is_recurring && (
              <Typography variant="body2" sx={{ color: "text.secondary", mt: 0.5 }}>
                This is a repeating booking. Cancelling it cancels every date.
              </Typography>
            )}
            {booking.note && (
              <Typography variant="body2" sx={{ color: "text.secondary", mt: 1 }}>
                Your note: {booking.note}
              </Typography>
            )}
          </Box>

          <Autocomplete
            size="small"
            fullWidth
            disableClearable
            options={listTimezones()}
            value={timezone}
            getOptionLabel={timezoneLabel}
            onChange={(_event, value) => {
              setTimezone(value);
              setSelectedSlot(null);
            }}
            renderInput={(params) => <TextField {...params} label="Times shown in" />}
          />

          {nobodyCanChange ? (
            <Typography variant="body2" sx={{ color: "text.secondary", mt: 3 }}>
              {booking.status === "cancelled" || booking.status === "declined"
                ? "This booking can no longer be changed."
                : "This booking has already started or finished, so it can't be changed."}
            </Typography>
          ) : (
            <Box sx={{ display: "flex", gap: 1.5, mt: 3, flexWrap: "wrap" }}>
              {booking.can_reschedule && (
                <Button
                  variant="contained"
                  disabled={busy}
                  onClick={() => setRescheduling((value) => !value)}
                >
                  {rescheduling ? "Keep my current time" : "Reschedule"}
                </Button>
              )}
              {booking.can_cancel && (
                <Button
                  variant="outlined"
                  color="error"
                  disabled={busy}
                  onClick={() => setConfirmingCancel(true)}
                >
                  Cancel booking
                </Button>
              )}
            </Box>
          )}

          {rescheduling && booking.can_reschedule && (
            <Box sx={{ mt: 3, borderTop: "1px solid", borderColor: "divider" }}>
              <SchedulingPanel
                publicId={booking.host_public_id}
                duration={minutes}
                timezone={timezone}
                selectedDate={selectedDate}
                onSelectDate={(date) => {
                  setSelectedDate(date);
                  setSelectedSlot(null);
                }}
                selectedSlot={selectedSlot}
                onSelectSlot={setSelectedSlot}
              />
              {selectedSlot && (
                <Box sx={{ px: { xs: 3, md: 4.5 }, pb: 2 }}>
                  <Typography variant="body2" sx={{ mb: 1.5 }}>
                    New time:{" "}
                    <strong>
                      {inTimezone(selectedSlot.start, timezone).format("dddd, MMMM D [at] h:mm A")}
                    </strong>
                  </Typography>
                  <Button variant="contained" disabled={busy} onClick={handleReschedule}>
                    Confirm new time
                  </Button>
                </Box>
              )}
            </Box>
          )}
        </Box>

        <Dialog open={confirmingCancel} onClose={() => setConfirmingCancel(false)}>
          <DialogTitle>Cancel this booking?</DialogTitle>
          <DialogContent>
            <DialogContentText>
              {booking.host_name} will be told, and the time goes back to being available.
              {booking.is_recurring ? " Every date in this repeating booking is cancelled." : ""}
            </DialogContentText>
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setConfirmingCancel(false)}>Keep booking</Button>
            <Button color="error" disabled={busy} onClick={handleCancel}>
              Yes, cancel it
            </Button>
          </DialogActions>
        </Dialog>

        <Typography variant="caption" sx={{ color: "text.secondary", pb: 2, mt: "auto" }}>
          Powered by Metton
        </Typography>
      </Box>
    </LocalizationProvider>
  );
};

export default ManageBookingPage;
