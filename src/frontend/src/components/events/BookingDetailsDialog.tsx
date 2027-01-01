import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogContent,
  Drawer,
  FormControlLabel,
  IconButton,
  Stack,
  Switch,
  Typography,
} from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import dayjs from "dayjs";
import { useState } from "react";
import { CalendarBooking } from "@/types/event";
import { describeBookingTime } from "./BookingRequestCard";
import { bookingLabel, describeGuestTime, describeRepeat } from "./bookingDisplay";

interface BookingDetailsDialogProps {
  booking: CalendarBooking | null;
  isMobile: boolean;
  busy: boolean;
  error: string | null;
  onClose: () => void;
  onAccept: (booking: CalendarBooking) => void;
  onDecline: (booking: CalendarBooking) => void;
  onCancel: (booking: CalendarBooking) => void;
  onThankYouChange?: (booking: CalendarBooking, skip: boolean) => void;
  onNoShowChange?: (booking: CalendarBooking, noShow: boolean) => void;
}

const STATUS_LABEL: Record<string, string> = {
  confirmed: "Confirmed",
  pending: "Pending approval",
  declined: "Declined",
  cancelled: "Cancelled",
};

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <Box sx={{ mt: 2 }}>
      <Typography variant="caption" sx={{ color: "text.secondary", textTransform: "uppercase", letterSpacing: 0.5 }}>
        {label}
      </Typography>
      <Box sx={{ mt: 0.25 }}>{children}</Box>
    </Box>
  );
}

function Details({
  booking,
  busy,
  error,
  onClose,
  onAccept,
  onDecline,
  onCancel,
  onThankYouChange,
  onNoShowChange,
}: Omit<BookingDetailsDialogProps, "booking" | "isMobile"> & { booking: CalendarBooking }) {
  const [confirmingCancel, setConfirmingCancel] = useState(false);
  const repeat = describeRepeat(booking);
  const unreachable = booking.undeliverable_emails ?? [];
  const hostLocal = dayjs(booking.start).format("Z");
  const ended = dayjs(booking.end).isBefore(dayjs());

  return (
    <Box sx={{ p: 3 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={1}>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="h6" component="h2" sx={{ fontWeight: 600 }}>
            {bookingLabel(booking)}
          </Typography>
          <Chip
            label={STATUS_LABEL[booking.status] ?? booking.status}
            size="small"
            color={booking.status === "confirmed" ? "success" : "default"}
            variant={booking.status === "confirmed" ? "filled" : "outlined"}
            sx={{ mt: 0.5, ...(booking.status === "pending" && { borderStyle: "dashed" }) }}
          />
          {booking.no_show && (
            <Chip label="No-show" size="small" color="warning" sx={{ mt: 0.5, ml: 0.5 }} />
          )}
        </Box>
        <IconButton aria-label="Close" onClick={onClose} size="small">
          <CloseIcon fontSize="small" />
        </IconButton>
      </Stack>

      <Row label="When (your time)">
        <Typography variant="body2">{describeBookingTime(booking)}</Typography>
        <Typography variant="caption" sx={{ color: "text.secondary" }}>
          GMT{hostLocal}
        </Typography>
      </Row>
      <Row label="Guest's time">
        <Typography variant="body2">{describeGuestTime(booking)}</Typography>
      </Row>
      {repeat && (
        <Row label="Repeats">
          <Typography variant="body2">{repeat}</Typography>
        </Row>
      )}
      <Row label={booking.attendees.length > 1 ? "Guests" : "Guest"}>
        {booking.attendees.length > 0 ? (
          booking.attendees.map((email) => (
            <Typography key={email} variant="body2">
              {email}
            </Typography>
          ))
        ) : (
          <Typography variant="body2">No guest email</Typography>
        )}
      </Row>
      {unreachable.length > 0 && (
        <Alert severity="warning" sx={{ mt: 2 }}>
          We couldn&apos;t reach {unreachable.join(", ")}. The address may have a typo or no longer
          exist, so the booking email never arrived. Contact your guest another way.
        </Alert>
      )}
      {booking.status === "confirmed" && onThankYouChange && (
        <Row label="Thank-you email">
          <FormControlLabel
            control={
              <Switch
                checked={!booking.skip_thank_you}
                disabled={busy}
                onChange={(e) => onThankYouChange(booking, !e.target.checked)}
              />
            }
            label="Email the guest a thank-you after this meeting"
          />
          <Typography variant="caption" sx={{ color: "text.secondary", display: "block" }}>
            Only sent if thank-you emails are on in your profile and for this schedule.
          </Typography>
        </Row>
      )}
      {booking.note && (
        <Row label="Note from the guest">
          <Typography variant="body2" sx={{ fontStyle: "italic" }}>
            “{booking.note}”
          </Typography>
        </Row>
      )}

      {error && (
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      )}

      {/* Actions live here so later ones (intake answers) have a place to go */}
      <Box sx={{ mt: 3 }}>
        {booking.status === "pending" && (
          <Stack direction="row" spacing={1}>
            <Button fullWidth variant="outlined" color="inherit" disabled={busy} onClick={() => onDecline(booking)}>
              Decline
            </Button>
            <Button fullWidth variant="contained" disabled={busy} onClick={() => onAccept(booking)}>
              Accept
            </Button>
          </Stack>
        )}

        {booking.status === "confirmed" && ended && !booking.is_recurring && onNoShowChange && (
          <Button variant="outlined" color="inherit" disabled={busy} onClick={() => onNoShowChange(booking, !booking.no_show)}>
            {booking.no_show ? "Undo no-show" : "Mark no-show"}
          </Button>
        )}

        {booking.status === "confirmed" &&
          (booking.is_recurring || !ended) &&
          (confirmingCancel ? (
            <Box>
              <Typography variant="body2" sx={{ mb: 1 }}>
                {booking.is_recurring
                  ? "Cancel every date in this repeating booking? The guest will be emailed."
                  : "Cancel this booking? The guest will be emailed."}
              </Typography>
              <Stack direction="row" spacing={1}>
                <Button color="error" variant="contained" disabled={busy} onClick={() => onCancel(booking)}>
                  Yes, cancel it
                </Button>
                <Button onClick={() => setConfirmingCancel(false)}>Keep it</Button>
              </Stack>
            </Box>
          ) : (
            <Button color="error" variant="outlined" onClick={() => setConfirmingCancel(true)}>
              Cancel booking
            </Button>
          ))}
      </Box>
    </Box>
  );
}

// A dialog on desktop and a bottom sheet on a phone
export default function BookingDetailsDialog(props: BookingDetailsDialogProps) {
  const { booking, isMobile, onClose } = props;
  const open = Boolean(booking);
  // Keyed by occurrence so the cancel confirmation resets when another booking opens
  const content = booking ? <Details key={booking.id} {...props} booking={booking} /> : null;

  if (isMobile) {
    return (
      <Drawer
        anchor="bottom"
        open={open}
        onClose={onClose}
        PaperProps={{ sx: { borderTopLeftRadius: 16, borderTopRightRadius: 16, maxHeight: "90vh" } }}
      >
        {content}
      </Drawer>
    );
  }

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="xs">
      <DialogContent sx={{ p: 0 }}>{content}</DialogContent>
    </Dialog>
  );
}
