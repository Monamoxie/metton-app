import { Box, Chip, FormControl, InputLabel, MenuItem, Select } from "@mui/material";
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

export function TeamTag() {
  return <Chip label="Team" size="small" color="primary" variant="outlined" sx={{ ml: 1 }} />;
}

const optionContent = (calendar: Calendar) => (
  <Box sx={{ display: "flex", alignItems: "center" }}>
    {calendarLabel(calendar)}
    {calendar.kind === "team" && <TeamTag />}
  </Box>
);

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
        renderValue={(selected) => {
          const calendar = calendars.find((item) => item.id === selected);
          return calendar ? optionContent(calendar) : "All calendars";
        }}
        data-testid="calendar-switcher"
      >
        <MenuItem value={ALL_CALENDARS}>All calendars</MenuItem>
        {calendars.map((calendar) => (
          <MenuItem key={calendar.id} value={calendar.id}>
            {optionContent(calendar)}
          </MenuItem>
        ))}
      </Select>
    </FormControl>
  );
}
