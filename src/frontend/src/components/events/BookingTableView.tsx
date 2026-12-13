import {
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import dayjs from "dayjs";
import { CalendarBooking } from "@/types/event";
import { bookingLabel, describeRepeat } from "./bookingDisplay";

interface BookingTableViewProps {
  bookings: CalendarBooking[];
  loaded: boolean;
  onSelect: (booking: CalendarBooking) => void;
}

// The same upcoming bookings as columns, for scanning many at once
export default function BookingTableView({ bookings, loaded, onSelect }: BookingTableViewProps) {
  if (loaded && bookings.length === 0) {
    return (
      <Typography variant="body2" sx={{ p: 3, color: "text.secondary" }}>
        No upcoming bookings. New bookings show up here.
      </Typography>
    );
  }

  return (
    <TableContainer sx={{ border: "1px solid", borderColor: "divider", borderRadius: 2 }}>
      <Table size="small" data-testid="booking-table">
        <TableHead>
          <TableRow>
            <TableCell>Date</TableCell>
            <TableCell>Time</TableCell>
            <TableCell>Booking</TableCell>
            <TableCell>Guest</TableCell>
            <TableCell>Repeats</TableCell>
            <TableCell>Status</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {bookings.map((booking) => (
            <TableRow
              key={booking.id}
              hover
              data-testid="booking-table-row"
              onClick={() => onSelect(booking)}
              sx={{ cursor: "pointer" }}
            >
              <TableCell>{dayjs(booking.start).format("ddd D MMM")}</TableCell>
              <TableCell>
                {dayjs(booking.start).format("h:mm A")} – {dayjs(booking.end).format("h:mm A")}
              </TableCell>
              <TableCell>{bookingLabel(booking)}</TableCell>
              <TableCell>{booking.attendees.join(", ")}</TableCell>
              <TableCell>{describeRepeat(booking) ?? "—"}</TableCell>
              <TableCell>
                <Chip
                  label={booking.status === "pending" ? "Pending" : "Confirmed"}
                  size="small"
                  variant={booking.status === "pending" ? "outlined" : "filled"}
                  color={booking.status === "pending" ? "default" : "success"}
                />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
