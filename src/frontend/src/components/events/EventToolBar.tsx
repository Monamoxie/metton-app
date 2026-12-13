import { Button, Switch, FormControlLabel, Stack, ToggleButton, ToggleButtonGroup } from "@mui/material";
import FullCalendar from "@fullcalendar/react";
import React, { useRef, useState } from "react";
import { SetStateProp } from "@/types/core";

interface EventToolBarProps {
  calendarRef: React.MutableRefObject<FullCalendar | null>;
  showPast: boolean;
  setShowPast: SetStateProp<boolean>;
  showFuture: boolean;
  setShowFuture: SetStateProp<boolean>;
  onNextBooking?: () => void;
  view?: EventsView;
  onViewChange?: (view: EventsView) => void;
}

export type EventsView = "calendar" | "list" | "table";

export default function EventToolBar({
  calendarRef,
  showPast,
  setShowPast,
  showFuture,
  setShowFuture,
  onNextBooking,
  view = "calendar",
  onViewChange,
}: EventToolBarProps) {
  return (
    <Stack direction={"row"} spacing={2} mb={2} alignItems="center" flexWrap="wrap" useFlexGap>
      {onViewChange && (
        <ToggleButtonGroup
          exclusive
          size="small"
          value={view}
          aria-label="View"
          onChange={(_, next: EventsView | null) => next && onViewChange(next)}
        >
          <ToggleButton value="calendar">Calendar</ToggleButton>
          <ToggleButton value="list">List</ToggleButton>
          <ToggleButton value="table">Table</ToggleButton>
        </ToggleButtonGroup>
      )}
      {view === "calendar" && (
        <>
      <Button
        variant="contained"
        onClick={() => calendarRef.current?.getApi().today()}
      >
        Today
      </Button>
      {onNextBooking && (
        <Button variant="outlined" onClick={onNextBooking}>
          Next booking
        </Button>
      )}
      <Button
        variant="outlined"
        onClick={() => calendarRef.current?.getApi().changeView("dayGridMonth")}
      >
        Month
      </Button>
      <Button
        variant="outlined"
        onClick={() => calendarRef.current?.getApi().changeView("timeGridWeek")}
      >
        Week
      </Button>
      <Button
        variant="outlined"
        onClick={() => calendarRef.current?.getApi().changeView("timeGridDay")}
      >
        Day
      </Button>
      <FormControlLabel
        control={
          <Switch checked={showPast} onChange={() => setShowPast((v) => !v)} />
        }
        label="Show Past"
      />
      <FormControlLabel
        control={
          <Switch
            checked={showFuture}
            onChange={() => setShowFuture((v) => !v)}
          />
        }
        label="Show Future"
      />
        </>
      )}
    </Stack>
  );
}
