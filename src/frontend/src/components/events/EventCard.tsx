"use client";
import React, { useRef, useState } from "react";
import FullCalendar from "@fullcalendar/react";
import { Alert, Box } from "@mui/material";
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
import BookingDetailsDialog from "./BookingDetailsDialog";
import UpcomingBookingsPanel from "./UpcomingBookingsPanel";
import BookingListView from "./BookingListView";
import BookingTableView from "./BookingTableView";
import { EventsView } from "./EventToolBar";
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
  // The booking whose details dialog is open (one occurrence of it)
  const [selectedBooking, setSelectedBooking] = useState<CalendarBooking | null>(null);
  const [view, setView] = useState<EventsView>("calendar");
  const [upcoming, setUpcoming] = useState<CalendarBooking[]>([]);
  const [upcomingLoaded, setUpcomingLoaded] = useState(false);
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
    const response = await EventService.getUpcomingBookings(50);
    if (response.code === 200) {
      setUpcoming((response.data as { bookings: CalendarBooking[] }).bookings);
    }
    setUpcomingLoaded(true);
  };

  // Jump the calendar to a booking's week and open its details. The dialog takes the
  // booking from the list, so it doesn't wait for that week to load.
  const showBooking = (booking: CalendarBooking) => {
    calendarRef.current?.getApi().gotoDate(booking.start);
    setSelectedBooking(booking);
  };

  const pendingRequests = uniquePendingBookings(bookings);
  const closeDetails = () => setSelectedBooking(null);

  const cancelBooking = async (booking: CalendarBooking) => {
    setBusyBookingId(booking.booking_id);
    setDecisionError(null);
    try {
      const response = await EventService.cancelBooking(booking.booking_id);
      if (response.code !== 200) {
        setDecisionError(response.message || "Unable to cancel this booking.");
      }
      // A refused cancel usually means the booking changed under us: show why, reload
      if (response.code === 200) closeDetails();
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
      if (response.code === 200) closeDetails();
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

    const clicked = bookings.find((b) => b.id === info.event.id);
    if (clicked) {
      setDecisionError(null);
      setSelectedBooking(clicked);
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
        view={view}
        onViewChange={setView}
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
        {view === "calendar" && (
        <EventCalendar
          calendarRef={calendarRef}
          isMobile={isMobile}
          events={allEvents}
          showPast={showPast}
          showFuture={showFuture}
          handleDateSelect={handleDateSelect}
          handleEventClick={handleEventClick}
          handleDatesSet={handleDatesSet}
          isSlotClosed={(slot) => EventService.isSlotClosed(slot, closedSlots)}
        />
        )}
        {view === "list" && (
          <BookingListView bookings={upcoming} loaded={upcomingLoaded} onSelect={setSelectedBooking} />
        )}
        {view === "table" && (
          <BookingTableView bookings={upcoming} loaded={upcomingLoaded} onSelect={setSelectedBooking} />
        )}

        <Box sx={{ display: "grid", gap: 2, alignSelf: "start" }}>
          <BookingRequestsPanel
            requests={pendingRequests}
            busyBookingId={busyBookingId}
            highlightedBookingId={selectedBooking?.status === "pending" ? selectedBooking.booking_id : null}
            error={selectedBooking ? null : decisionError}
            onAccept={(booking) => decide(booking, "accept")}
            onDecline={(booking) => decide(booking, "decline")}
          />
          <UpcomingBookingsPanel
            bookings={upcoming.slice(0, 10)}
            loaded={upcomingLoaded}
            onSelect={view === "calendar" ? showBooking : setSelectedBooking}
          />
        </Box>
      </Box>

      <BookingDetailsDialog
        booking={selectedBooking}
        isMobile={isMobile}
        busy={selectedBooking ? busyBookingId === selectedBooking.booking_id : false}
        error={decisionError}
        onClose={closeDetails}
        onAccept={(booking) => decide(booking, "accept")}
        onDecline={(booking) => decide(booking, "decline")}
        onCancel={cancelBooking}
      />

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
