import { FormControl, InputLabel, MenuItem, Select } from "@mui/material";
import { Calendar } from "@/types/event";

export const ALL_CALENDARS = "";

interface CalendarSwitcherProps {
  calendars: Calendar[];
  value: string; // a calendar id, or ALL_CALENDARS
  onChange: (calendarId: string) => void;
}

export function calendarLabel(calendar: Calendar) {
  return calendar.workspace ? `${calendar.name} · ${calendar.workspace}` : calendar.name;
}

// With a single calendar there is nothing to switch between, so it stays out of the way
export default function CalendarSwitcher({
  calendars,
  value,
  onChange,
}: CalendarSwitcherProps) {
  if (calendars.length < 2) return null;

  return (
    <FormControl size="small" sx={{ minWidth: 200 }}>
      <InputLabel id="calendar-switcher-label">Calendar</InputLabel>
      <Select
        labelId="calendar-switcher-label"
        label="Calendar"
        value={value}
        onChange={(event) => onChange(event.target.value as string)}
        data-testid="calendar-switcher"
      >
        <MenuItem value={ALL_CALENDARS}>All calendars</MenuItem>
        {calendars.map((calendar) => (
          <MenuItem key={calendar.id} value={calendar.id}>
            {calendarLabel(calendar)}
          </MenuItem>
        ))}
      </Select>
    </FormControl>
  );
}
