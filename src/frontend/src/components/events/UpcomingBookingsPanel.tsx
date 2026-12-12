import { Box, Button, Chip, Stack, Typography } from "@mui/material";
import { CalendarBooking } from "@/types/event";
import { describeBookingTime } from "./BookingRequestCard";

interface UpcomingBookingsPanelProps {
  bookings: CalendarBooking[];
  loaded: boolean;
  onSelect: (booking: CalendarBooking) => void;
}

// Read-only on purpose: accepting and declining stay in the requests panel
export default function UpcomingBookingsPanel({
  bookings,
  loaded,
  onSelect,
}: UpcomingBookingsPanelProps) {
  return (
    <Box
      sx={{
        border: "1px solid",
        borderColor: "divider",
        borderRadius: 2,
        overflow: "hidden",
        alignSelf: "start",
      }}
    >
      <Box sx={{ px: 2, py: 1.5, borderBottom: "1px solid", borderColor: "divider" }}>
        <Typography variant="subtitle2" fontWeight={600}>
          Upcoming bookings
        </Typography>
      </Box>

      {loaded && bookings.length === 0 ? (
        <Typography variant="body2" sx={{ p: 2, color: "text.secondary" }}>
          Nothing booked yet. New bookings show up here.
        </Typography>
      ) : (
        <Stack divider={<Box sx={{ borderTop: "1px solid", borderColor: "divider" }} />}>
          {bookings.map((booking) => (
            <Button
              key={booking.booking_id}
              data-testid="upcoming-booking"
              onClick={() => onSelect(booking)}
              sx={{
                display: "block",
                textAlign: "left",
                textTransform: "none",
                borderRadius: 0,
                px: 2,
                py: 1.25,
                color: "text.primary",
              }}
            >
              <Stack direction="row" justifyContent="space-between" spacing={1}>
                <Typography variant="body2" fontWeight={600} noWrap>
                  {booking.title || booking.attendees[0] || "Booking"}
                </Typography>
                {booking.status === "pending" && (
                  <Chip label="Pending" size="small" variant="outlined" />
                )}
              </Stack>
              <Typography variant="caption" sx={{ color: "text.secondary" }} component="div">
                {describeBookingTime(booking)}
              </Typography>
              {booking.attendees.length > 0 && (
                <Typography variant="caption" sx={{ color: "text.secondary" }} noWrap component="div">
                  {booking.attendees.join(", ")}
                </Typography>
              )}
            </Button>
          ))}
        </Stack>
      )}
    </Box>
  );
}
