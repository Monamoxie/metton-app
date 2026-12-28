import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import timeGridPlugin from "@fullcalendar/timegrid";
import interactionPlugin from "@fullcalendar/interaction";
import { UseMediaQueryOptions } from "@mui/system/useMediaQuery";
import { DateInput, EventInput } from "@fullcalendar/core";
import { DateSelectArg, DatesSetArg } from "@fullcalendar/core";
import { Tooltip, Box } from "@mui/material";
import { EVENT_CALENDAR } from "@/styles/modules/event.css";

interface EventCalendarProps {
  calendarRef: React.MutableRefObject<FullCalendar | null>;
  isMobile: boolean;
  showPast: boolean;
  showFuture: boolean;
  events: EventInput[];
  handleDateSelect: (selectInfo: DateSelectArg) => void;
  isSlotClosed: (slot: any) => boolean;
  handleEventClick?: (info: any) => void;
  handleDatesSet?: (range: DatesSetArg) => void;
}

export default function EventCalendar(props: EventCalendarProps) {
  // Destructured so the React Compiler lint only treats calendarRef as a ref, not all of props
  const {
    calendarRef,
    isMobile,
    showPast,
    showFuture,
    events,
    handleDateSelect,
    isSlotClosed,
    handleEventClick,
    handleDatesSet,
  } = props;

  const filteredEvents = events.filter((event) => {
    const eventDate = new Date(event.start as Date);
    const now = new Date();
    if (!showPast && eventDate < now) return false;
    if (!showFuture && eventDate > now) return false;
    return true;
  });

  const renderEventContent = (eventInfo: any) => {
    if (eventInfo.event.display === "background") {
      return <Box className="event-closed-slots">{eventInfo.event.title}</Box>;
    }

    const { status, attendees = [], isRecurring } = eventInfo.event.extendedProps;
    const isPending = status === "pending";
    const compact = eventInfo.view.type === "dayGridMonth";
    const guest = attendees[0];
    const showGuest = guest && guest !== eventInfo.event.title;
    const details = [
      eventInfo.timeText,
      eventInfo.event.title,
      showGuest ? guest : null,
      isPending ? "awaiting your approval" : null,
      isRecurring ? "repeating" : null,
    ]
      .filter(Boolean)
      .join(" · ");

    return (
      <Tooltip title={details}>
        <Box
          data-testid="calendar-booking"
          data-status={status}
          sx={{
            width: "100%",
            height: "100%",
            overflow: "hidden",
            px: 0.75,
            py: compact ? 0 : 0.25,
            borderRadius: "6px",
            fontSize: "0.75rem",
            lineHeight: 1.3,
            cursor: "pointer",
            // Confirmed: soft teal tint, 3px teal left edge. Pending: dashed outline, no fill.
            // Repeating: dark left edge plus the ↻ so a series reads differently from a one-off.
            ...(isPending
              ? {
                  bgcolor: "var(--color-bg-card)",
                  color: "var(--color-text-secondary)",
                  border: "1px dashed var(--color-text-secondary)",
                }
              : {
                  bgcolor: "var(--color-accent-tint)",
                  color: "var(--color-text-primary)",
                  border: "1px solid transparent",
                  borderLeft: "3px solid var(--color-accent)",
                }),
            ...(isRecurring && {
              borderLeft: "3px solid var(--color-text-primary)",
            }),
          }}
        >
          <Box component="span" sx={{ fontWeight: 700 }}>
            {isRecurring ? "↻ " : ""}
            {eventInfo.timeText}
          </Box>{" "}
          <Box component="span" sx={{ fontWeight: 600 }}>
            {eventInfo.event.title}
          </Box>
          {!compact && showGuest && (
            <Box sx={{ opacity: 0.8, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {guest}
            </Box>
          )}
        </Box>
      </Tooltip>
    );
  };

  return (
    <Box sx={EVENT_CALENDAR}>
      <FullCalendar
        ref={calendarRef}
        plugins={[dayGridPlugin, timeGridPlugin, interactionPlugin]}
        initialView={isMobile ? "timeGridDay" : "timeGridWeek"}
        selectable
        selectMirror
        events={filteredEvents}
        select={handleDateSelect}
        eventColor="transparent"
        eventDisplay="block"
        eventContent={renderEventContent}
        validRange={{
          start: showPast
            ? undefined
            : new Date().toISOString().slice(0, 10),
          end: showFuture
            ? undefined
            : new Date().toISOString().slice(0, 10),
        }}
        selectAllow={(selectInfo) => !isSlotClosed(selectInfo)}
        dayCellClassNames={(arg) =>
          isSlotClosed(arg) ? ["fc-closed-slot"] : []
        }
        selectOverlap={(event) => true} // todo: configurable
        eventClick={handleEventClick}
        datesSet={handleDatesSet}
      />
    </Box>
  );
}
