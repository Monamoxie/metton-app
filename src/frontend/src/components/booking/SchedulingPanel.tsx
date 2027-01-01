"use client";

import { useEffect, useState } from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import { DateCalendar } from "@mui/x-date-pickers/DateCalendar";
import dayjs, { Dayjs } from "dayjs";
import * as BookingService from "@/services/booking-service";
import { AvailableSlot } from "@/types/schedule";
import { inTimezone } from "@/utils/timezone";
import WaitlistForm from "./WaitlistForm";

interface SchedulingPanelProps {
  publicId: string;
  calendarId?: string;
  duration: number;
  timezone: string;
  selectedDate: Dayjs;
  onSelectDate: (date: Dayjs) => void;
  selectedSlot: AvailableSlot | null;
  onSelectSlot: (slot: AvailableSlot) => void;
  /** Offer the waitlist on fully booked days (not when moving a booking) */
  waitlist?: boolean;
}

const SchedulingPanel: React.FC<SchedulingPanelProps> = ({
  publicId,
  calendarId,
  duration,
  timezone,
  selectedDate,
  onSelectDate,
  selectedSlot,
  onSelectSlot,
  waitlist = false,
}) => {
  const [month, setMonth] = useState<Dayjs>(selectedDate.startOf("month"));
  const [monthSlots, setMonthSlots] = useState<AvailableSlot[]>([]);
  const [takenSlots, setTakenSlots] = useState<AvailableSlot[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    const fetchSlots = async () => {
      const response = await BookingService.getAvailableSlots(
        publicId,
        // A day either side: the host's calendar day can sit a day away from the guest's,
        // so the month's first and last days would otherwise miss slots
        month.startOf("month").subtract(1, "day").format("YYYY-MM-DD"),
        month.endOf("month").add(1, "day").format("YYYY-MM-DD"),
        duration,
        calendarId,
        ...(waitlist ? [true] : [])
      );
      if (!cancelled) {
        setMonthSlots(response.code === 200 ? response.data?.slots ?? [] : []);
        setTakenSlots(response.code === 200 ? response.data?.taken ?? [] : []);
        setLoading(false);
      }
    };

    fetchSlots();
    return () => {
      cancelled = true;
    };
  }, [publicId, calendarId, month, duration, waitlist]);

  const availableDates = new Set(
    monthSlots.map((slot) => inTimezone(slot.start, timezone).format("YYYY-MM-DD"))
  );

  // A day with booked times and nothing free
  const fullDates = new Set(
    takenSlots
      .map((slot) => inTimezone(slot.start, timezone).format("YYYY-MM-DD"))
      .filter((day) => !availableDates.has(day))
  );
  const selectedDay = selectedDate.format("YYYY-MM-DD");

  const daySlots = monthSlots.filter(
    (slot) =>
      inTimezone(slot.start, timezone).format("YYYY-MM-DD") === selectedDate.format("YYYY-MM-DD")
  );

  return (
    <Box sx={{ p: { xs: 3, md: 4.5 } }}>
      <Typography sx={{ fontFamily: "var(--font-display)", fontSize: 22, mb: 0.5 }}>
        Select a date &amp; time
      </Typography>
      <Typography variant="body2" sx={{ color: "text.secondary", mb: 2 }}>
        {duration}-minute meeting
      </Typography>

      <DateCalendar
        value={selectedDate}
        onChange={(date) => date && onSelectDate(date)}
        onMonthChange={(date) => setMonth(date.startOf("month"))}
        disablePast
        shouldDisableDate={(day) => {
          const key = day.format("YYYY-MM-DD");
          return !availableDates.has(key) && !fullDates.has(key);
        }}
        sx={{
          width: "100%",
          "& .MuiPickersDay-root.Mui-selected": {
            bgcolor: "primary.main",
            color: "primary.contrastText",
          },
          "& .MuiPickersDay-today": { borderColor: "primary.main" },
        }}
      />

      <Box sx={{ mt: 2 }}>
        <Typography variant="subtitle2" sx={{ mb: 0.5 }}>
          Available times
        </Typography>
        <Typography variant="body2" sx={{ color: "text.secondary", mb: 2 }}>
          {selectedDate.format("dddd, MMMM D")}
        </Typography>

        {loading ? (
          <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
            <CircularProgress size={24} />
          </Box>
        ) : daySlots.length === 0 && fullDates.has(selectedDay) ? (
          <WaitlistForm
            key={`${selectedDay}-${duration}-${timezone}`}
            publicId={publicId}
            calendarId={calendarId}
            date={selectedDay}
            timezone={timezone}
            duration={duration}
          />
        ) : daySlots.length === 0 ? (
          <Typography variant="body2" sx={{ color: "text.secondary", textAlign: "center", py: 4 }}>
            No times available this day
          </Typography>
        ) : (
          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: { xs: "repeat(2, 1fr)", sm: "repeat(3, 1fr)" },
              gap: 1,
              maxHeight: 280,
              overflowY: "auto",
            }}
          >
            {daySlots.map((slot) => {
              const isSelected = selectedSlot?.start === slot.start;
              return (
                <Box
                  key={slot.start}
                  onClick={() => onSelectSlot(slot)}
                  sx={{
                    py: 1.25,
                    px: 1,
                    borderRadius: 1,
                    border: "1px solid",
                    borderColor: isSelected ? "primary.main" : "divider",
                    bgcolor: isSelected ? "action.selected" : "action.hover",
                    textAlign: "center",
                    fontSize: 13,
                    fontWeight: isSelected ? 600 : 500,
                    color: isSelected ? "primary.main" : "text.secondary",
                    cursor: "pointer",
                    "&:hover": { borderColor: "primary.main", color: "primary.main" },
                  }}
                >
                  {inTimezone(slot.start, timezone).format("h:mm A")}
                </Box>
              );
            })}
          </Box>
        )}
      </Box>
    </Box>
  );
};

export default SchedulingPanel;
