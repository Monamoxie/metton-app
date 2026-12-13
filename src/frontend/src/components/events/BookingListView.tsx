import { Box, Chip, Stack, Typography, ButtonBase } from "@mui/material";
import dayjs from "dayjs";
import { CalendarBooking } from "@/types/event";
import { bookingLabel, describeRepeat } from "./bookingDisplay";

interface BookingViewProps {
  bookings: CalendarBooking[];
  loaded: boolean;
  onSelect: (booking: CalendarBooking) => void;
}

const EMPTY = "No upcoming bookings. New bookings show up here.";

function dayHeading(iso: string) {
  const day = dayjs(iso);
  if (day.isSame(dayjs(), "day")) return "Today";
  if (day.isSame(dayjs().add(1, "day"), "day")) return "Tomorrow";
  return day.format("dddd D MMMM");
}

// An agenda: upcoming bookings grouped under their day, in the host's local time
export default function BookingListView({ bookings, loaded, onSelect }: BookingViewProps) {
  if (loaded && bookings.length === 0) {
    return (
      <Typography variant="body2" sx={{ p: 3, color: "text.secondary" }}>
        {EMPTY}
      </Typography>
    );
  }

  const groups = new Map<string, CalendarBooking[]>();
  bookings.forEach((booking) => {
    const key = dayjs(booking.start).format("YYYY-MM-DD");
    groups.set(key, [...(groups.get(key) ?? []), booking]);
  });

  return (
    <Stack spacing={2} data-testid="booking-list">
      {[...groups.entries()].map(([day, items]) => (
        <Box key={day}>
          <Typography variant="subtitle2" sx={{ fontWeight: 600, mb: 0.5 }}>
            {dayHeading(items[0].start)}
          </Typography>
          <Stack
            sx={{ border: "1px solid", borderColor: "divider", borderRadius: 2, overflow: "hidden" }}
            divider={<Box sx={{ borderTop: "1px solid", borderColor: "divider" }} />}
          >
            {items.map((booking) => (
              <ButtonBase
                key={booking.id}
                data-testid="booking-list-item"
                onClick={() => onSelect(booking)}
                sx={{ display: "flex", justifyContent: "space-between", textAlign: "left", px: 2, py: 1.25, gap: 2 }}
              >
                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap>
                    {dayjs(booking.start).format("h:mm A")} – {dayjs(booking.end).format("h:mm A")} · {bookingLabel(booking)}
                  </Typography>
                  <Typography variant="caption" sx={{ color: "text.secondary" }} noWrap component="div">
                    {booking.attendees.join(", ")}
                    {describeRepeat(booking) ? ` · ${describeRepeat(booking)}` : ""}
                  </Typography>
                </Box>
                {booking.status === "pending" && (
                  <Chip label="Pending" size="small" variant="outlined" />
                )}
              </ButtonBase>
            ))}
          </Stack>
        </Box>
      ))}
    </Stack>
  );
}
