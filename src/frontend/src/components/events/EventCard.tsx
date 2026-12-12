"use client";
import React, { useRef, useState } from "react";
import FullCalendar from "@fullcalendar/react";
import { Alert, Box, Button, Popover, Typography } from "@mui/material";
import dayjs from "dayjs";
import { DatesSetArg, EventInput } from "@fullcalendar/core";
import useMediaQuery from "@mui/material/useMediaQuery";
import { useTheme } from "@mui/material/styles";
import EventToolBar from "./EventToolBar";
import EventCalendar from "./EventCalendar";
import * as EventService from "@/services/event-service";
import CalendarSlotMenu from "../CalendarSlotMenu";
import EventManager from "./EventManager";
import { CalendarBooking, CalendarData, SelectedSlot } from "@/types/event";
import BookingRequestCard, { describeBookingTime } from "./BookingRequestCard";
import UpcomingBookingsPanel from "./UpcomingBookingsPanel";
import BookingRequestsPanel, { uniquePendingBookings } from "./BookingRequestsPanel";

// FullCalendar's range end is exclusive; the API takes inclusive local dates
export function calendarRangeParams(range: { start: Date; end: Date }) {
  return {
    start: dayjs(range.start).format("YYYY-MM-DD"),
    end: dayjs(range.end).subtract(1, "day").format("YYYY-MM-DD"),
  };
}

export function toCalendarEvents(bookings: CalendarBooking[]): EventInput[] {
  return bookings.map((booking) => ({
    id: booking.id,
    title: booking.title || booking.attendees[0] || "Booking",
    start: booking.start,
    end: booking.end,
    extendedProps: {
      bookingId: booking.booking_id,
      attendees: booking.attendees,
      note: booking.note,
      timezone: booking.timezone,
      isRecurring: booking.is_recurring,
      status: booking.status,
    },
  }));
}

// Soft background shading for the windows the host is open
export function toWorkingHourEvents(
  windows: { start: string; end: string }[]
): EventInput[] {
  return windows.map((window, idx) => ({
    id: `working-${idx}`,
    start: window.start,
    end: window.end,
    display: "background",
    title: "",
    classNames: ["fc-working-hours"],
  }));
}

export default function EventCard() {
  const calendarRef = useRef<FullCalendar | null>(null);

  const [showPast, setShowPast] = useState(true);
  const [showFuture, setShowFuture] = useState(true);

  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down("sm"));

  const [showManager, setShowManager] = useState(false);

  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const [selectedSlots, setSelectedSlots] = useState<null | SelectedSlot>(null);

  const [events, setEvents] = useState<EventInput[]>([]);
  const [closedSlots, setClosedSlots] = useState<
    { start: string; end: string; reason: string }[]
  >([]);
  const [workingHours, setWorkingHours] = useState<{ start: string; end: string }[]>(
    []
  );
  const [loadError, setLoadError] = useState<string | null>(null);
  const [bookings, setBookings] = useState<CalendarBooking[]>([]);
  const [busyBookingId, setBusyBookingId] = useState<string | null>(null);
  const [decisionError, setDecisionError] = useState<string | null>(null);
  const [pendingChip, setPendingChip] = useState<{
    anchor: HTMLElement;
    bookingId: string;
  } | null>(null);
  // A confirmed booking the host clicked: shows its details and lets them cancel it
  const [bookingChip, setBookingChip] = useState<{
    anchor: HTMLElement;
    bookingId: string;
  } | null>(null);
  const [confirmingCancel, setConfirmingCancel] = useState(false);
  const [upcoming, setUpcoming] = useState<CalendarBooking[]>([]);
  const [upcomingLoaded, setUpcomingLoaded] = useState(false);
  // Rendered chips by occurrence id, so a list click can open the one it jumped to
  const chipElements = useRef(new Map<string, HTMLElement>());
  const focusBooking = useRef<CalendarBooking | null>(null);
  // Ignores responses for a range the user has already navigated away from
  const latestRangeKey = useRef("");
  const currentRange = useRef<{ start: string; end: string } | null>(null);

  // FullCalendar re-fires datesSet on re-renders, and every load re-renders: only fetch
  // when the visible range actually changed
  const handleDatesSet = (range: DatesSetArg) => {
    const params = calendarRangeParams(range);
    const current = currentRange.current;
    if (current && current.start === params.start && current.end === params.end) {
      return;
    }
    // The first range load doubles as the page load: fetch the upcoming list with it
    if (!current) loadUpcoming();
    loadRange(params);
  };

  const loadRange = async ({ start, end }: { start: string; end: string }) => {
    currentRange.current = { start, end };
    const rangeKey = `${start}_${end}`;
    latestRangeKey.current = rangeKey;

    const response = await EventService.getCalendar(start, end);
    if (latestRangeKey.current !== rangeKey) return;

    if (response.code !== 200) {
      setLoadError(response.message || "Unable to load your calendar.");
      return;
    }

    const data = response.data as CalendarData;
    setLoadError(null);
    setBookings(data.bookings);
    setEvents(toCalendarEvents(data.bookings));
    setWorkingHours(data.working_hours ?? []);
    setClosedSlots(
      data.unavailable.map((day) => ({
        start: day.start,
        end: day.end,
        reason: "UNAVAILABLE",
      }))
    );
  };

  const loadUpcoming = async () => {
    const response = await EventService.getUpcomingBookings();
    if (response.code === 200) {
      setUpcoming((response.data as { bookings: CalendarBooking[] }).bookings);
    }
    setUpcomingLoaded(true);
  };

  const openChip = (booking: CalendarBooking, el: HTMLElement) => {
    const chip = { anchor: el, bookingId: booking.booking_id };
    if (booking.status === "pending") setPendingChip(chip);
    else setBookingChip(chip);
  };

  const handleEventMount = (id: string, el: HTMLElement | null) => {
    if (!el) {
      chipElements.current.delete(id);
      return;
    }
    chipElements.current.set(id, el);
    if (focusBooking.current?.id === id) {
      openChip(focusBooking.current, el);
      focusBooking.current = null;
    }
  };

  // Jump the calendar to a booking and open it. If its week is already showing the chip
  // exists; otherwise it opens once the new week has loaded and mounted it.
  const showBooking = (booking: CalendarBooking) => {
    calendarRef.current?.getApi().gotoDate(booking.start);
    const el = chipElements.current.get(booking.id);
    if (el?.isConnected) {
      openChip(booking, el);
    } else {
      focusBooking.current = booking;
    }
  };

  const pendingRequests = uniquePendingBookings(bookings);
  const popoverBooking = pendingChip
    ? pendingRequests.find((b) => b.booking_id === pendingChip.bookingId)
    : undefined;

  const chipBooking = bookingChip
    ? bookings.find((b) => b.booking_id === bookingChip.bookingId)
    : undefined;

  const closeBookingChip = () => {
    setBookingChip(null);
    setConfirmingCancel(false);
  };

  const cancelChipBooking = async () => {
    if (!chipBooking) return;
    setBusyBookingId(chipBooking.booking_id);
    setDecisionError(null);
    try {
      const response = await EventService.cancelBooking(chipBooking.booking_id);
      if (response.code !== 200) {
        setDecisionError(response.message || "Unable to cancel this booking.");
      }
      closeBookingChip();
      // Reload either way: a failed cancel usually means the booking changed under us
      if (currentRange.current) await loadRange(currentRange.current);
      await loadUpcoming();
    } finally {
      setBusyBookingId(null);
    }
  };

  const decide = async (
    booking: CalendarBooking,
    action: "accept" | "decline"
  ) => {
    setBusyBookingId(booking.booking_id);
    setDecisionError(null);
    try {
      const response =
        action === "accept"
          ? await EventService.acceptBooking(booking.booking_id)
          : await EventService.declineBooking(booking.booking_id);

      if (response.code !== 200) {
        setDecisionError(
          response.message || `Unable to ${action} this booking.`
        );
      }
      setPendingChip(null);
      // Reload either way: a failed decision usually means the booking changed under us
      if (currentRange.current) await loadRange(currentRange.current);
      await loadUpcoming();
    } finally {
      setBusyBookingId(null);
    }
  };

  const backgroundEvents = closedSlots.map((slot, idx) => ({
    id: `closed-${idx}`,
    start: slot.start,
    end: slot.end,
    display: "background",
    title: slot.reason || "UNAVAILABLE",
    color: "#f44336",
    textColor: "#fff",
    rendering: "background",
    extendedProps: { reason: slot.reason },
  }));
  // Shade the hours the host is open, so the rest of the day reads as off
  const workingHourEvents = toWorkingHourEvents(workingHours);
  const allEvents = [...workingHourEvents, ...events, ...backgroundEvents];

  // Handle slot click (select)
  const handleDateSelect = (selectInfo: any) => {
    setSelectedSlots(selectInfo);
    isMobile
      ? setShowManager(true)
      : setAnchorEl(selectInfo.jsEvent?.target || null);
  };

  // Handle popover action: Book
  const handleBook = () => {
    setShowManager(true);
    setAnchorEl(null);
  };

  // Handle popover action: View Details
  const handleViewDetails = () => {
    alert("Show event details here!");
    setAnchorEl(null);
  };

  const handleEventClick = (info: any) => {
    if (info.event.display === "background") {
      info.jsEvent.preventDefault();
      return;
    }

    if (info.event.extendedProps.status === "pending") {
      setPendingChip({
        anchor: info.jsEvent.target,
        bookingId: info.event.extendedProps.bookingId,
      });
      return;
    }

    if (info.event.extendedProps.bookingId) {
      setBookingChip({
        anchor: info.jsEvent.target,
        bookingId: info.event.extendedProps.bookingId,
      });
      return;
    }

    setSelectedSlots({
      startStr: info.event.startStr,
      endStr: info.event.endStr,
      event: info.event,
    });

    isMobile ? setShowManager(true) : setAnchorEl(info.jsEvent.target);
  };

  // Handle event creation
  // const handleCreateEvent = () => {
  //   const start = props.selectedSlots?.startStr || manualStart?.toISOString();
  //   const end = props.selectedSlots?.endStr || manualEnd?.toISOString();
  //   if (!start || !end) return;

  //   setEvents([
  //     ...allEvents,
  //     {
  //       id: String(events.length + 1),
  //       title: newEventTitle || "New Event",
  //       start,
  //       end,
  //       tag: "New",
  //     },
  //   ]);
  //   setShowManager(false);
  //   setNewEventTitle("");
  //   setManualStart(null);
  //   setManualEnd(null);
  //   props.setSelectedSlots(null);
  // };

  return (
    <Box>
      <EventToolBar
        calendarRef={calendarRef}
        showPast={showPast}
        setShowPast={setShowPast}
        showFuture={showFuture}
        setShowFuture={setShowFuture}
        onNextBooking={upcoming.length ? () => showBooking(upcoming[0]) : undefined}
      />

      {loadError && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {loadError}
        </Alert>
      )}

      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "1fr", lg: "1fr 320px" },
        }}
      >
        <EventCalendar
          calendarRef={calendarRef}
          isMobile={isMobile}
          events={allEvents}
          showPast={showPast}
          showFuture={showFuture}
          handleDateSelect={handleDateSelect}
          handleEventClick={handleEventClick}
          handleDatesSet={handleDatesSet}
          onEventMount={handleEventMount}
          isSlotClosed={(slot) => EventService.isSlotClosed(slot, closedSlots)}
        />

        <Box sx={{ display: "grid", gap: 2, alignSelf: "start" }}>
          <BookingRequestsPanel
            requests={pendingRequests}
            busyBookingId={busyBookingId}
            highlightedBookingId={pendingChip?.bookingId ?? null}
            error={decisionError}
            onAccept={(booking) => decide(booking, "accept")}
            onDecline={(booking) => decide(booking, "decline")}
          />
          <UpcomingBookingsPanel
            bookings={upcoming}
            loaded={upcomingLoaded}
            onSelect={showBooking}
          />
        </Box>
      </Box>

      <Popover
        open={Boolean(popoverBooking)}
        anchorEl={pendingChip?.anchor}
        onClose={() => setPendingChip(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      >
        {popoverBooking && (
          <Box sx={{ width: 300, p: 1.5 }}>
            <BookingRequestCard
              booking={popoverBooking}
              busy={busyBookingId === popoverBooking.booking_id}
              onAccept={(booking) => decide(booking, "accept")}
              onDecline={(booking) => decide(booking, "decline")}
            />
          </Box>
        )}
      </Popover>

      <Popover
        open={Boolean(chipBooking)}
        anchorEl={bookingChip?.anchor}
        onClose={closeBookingChip}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      >
        {chipBooking && (
          <Box sx={{ width: 300, p: 2 }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
              {chipBooking.title || chipBooking.attendees[0] || "Booking"}
            </Typography>
            <Typography variant="body2" sx={{ color: "text.secondary" }}>
              {describeBookingTime(chipBooking)}
            </Typography>
            {chipBooking.attendees.length > 0 && (
              <Typography variant="body2" sx={{ mt: 0.5 }}>
                {chipBooking.attendees.join(", ")}
              </Typography>
            )}
            {chipBooking.note && (
              <Typography variant="body2" sx={{ color: "text.secondary", mt: 0.5 }}>
                {chipBooking.note}
              </Typography>
            )}

            {confirmingCancel ? (
              <Box sx={{ mt: 2 }}>
                <Typography variant="body2" sx={{ mb: 1 }}>
                  {chipBooking.is_recurring
                    ? "Cancel every date in this repeating booking? The guest will be emailed."
                    : "Cancel this booking? The guest will be emailed."}
                </Typography>
                <Box sx={{ display: "flex", gap: 1 }}>
                  <Button
                    size="small"
                    color="error"
                    variant="contained"
                    disabled={busyBookingId === chipBooking.booking_id}
                    onClick={cancelChipBooking}
                  >
                    Yes, cancel it
                  </Button>
                  <Button size="small" onClick={() => setConfirmingCancel(false)}>
                    Keep it
                  </Button>
                </Box>
              </Box>
            ) : (
              <Button
                size="small"
                color="error"
                variant="outlined"
                sx={{ mt: 2 }}
                onClick={() => setConfirmingCancel(true)}
              >
                Cancel booking
              </Button>
            )}
          </Box>
        )}
      </Popover>

      {/* todo::: rename to CalendarMenu ???  */}
      <CalendarSlotMenu
        anchorEl={anchorEl}
        setAnchorEl={setAnchorEl}
        isClosed={EventService.isSlotClosed(selectedSlots, closedSlots)}
        hasEvent={EventService.slotHasEvent(selectedSlots, allEvents)}
        handleViewDetails={handleViewDetails}
        handleBook={handleBook}
      />

      <EventManager
        showManager={showManager}
        setShowManager={setShowManager}
        selectedSlots={selectedSlots as SelectedSlot}
        showPast={showPast}
        showFuture={showFuture}
        closedSlots={closedSlots}
        allEvents={allEvents}
        // handleCreateEvent={handleCreateEvent}
      />

    </Box>
  );
}
