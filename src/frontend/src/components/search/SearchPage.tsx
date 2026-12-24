"use client";

import { useEffect, useRef, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  Container,
  FormControl,
  InputAdornment,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import dayjs from "dayjs";
import * as CalendarService from "@/services/calendar-service";
import * as EventService from "@/services/event-service";
import { BookingSearchPage, BookingSearchResult, Calendar } from "@/types/event";
import { calendarLabel } from "@/components/events/CalendarSwitcher";

const MIN_QUERY_LENGTH = 2;
const PAGE_SIZE = 20;
const TYPING_PAUSE_MS = 350;

const STATUS_LABEL: Record<string, string> = {
  confirmed: "Confirmed",
  pending: "Pending approval",
  declined: "Declined",
  cancelled: "Cancelled",
};
const STATUS_COLOR: Record<string, "success" | "warning" | "default" | "error"> = {
  confirmed: "success",
  pending: "warning",
  declined: "default",
  cancelled: "error",
};

function ResultCard({ booking }: { booking: BookingSearchResult }) {
  const start = dayjs(booking.start);
  return (
    <Card variant="outlined" sx={{ p: 2 }} data-testid="search-result">
      <Stack spacing={0.75}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
          <Typography variant="subtitle1" fontWeight={600}>
            {booking.title || booking.attendees[0] || "Booking"}
          </Typography>
          <Chip size="small" color={STATUS_COLOR[booking.status]} label={STATUS_LABEL[booking.status]} />
          <Chip size="small" variant="outlined" label={booking.calendar.name} />
          {booking.is_recurring && <Chip size="small" variant="outlined" label="Repeats" />}
        </Stack>
        <Typography variant="body2">
          {start.format("ddd D MMM YYYY, h:mm A")}
          {booking.is_recurring ? " (first date)" : ""}
        </Typography>
        {booking.attendees.length > 0 && (
          <Typography variant="body2" color="text.secondary">
            With {booking.attendees.join(", ")}
          </Typography>
        )}
        {booking.note && (
          <Typography variant="body2" color="text.secondary">
            “{booking.note}”
          </Typography>
        )}
        {booking.calendar.kind === "team" && (
          <Typography variant="caption" color="text.secondary">
            Host: {booking.host}
          </Typography>
        )}
      </Stack>
    </Card>
  );
}

export default function SearchPage() {
  const [text, setText] = useState("");
  const [calendarId, setCalendarId] = useState("");
  const [status, setStatus] = useState("");
  const [calendars, setCalendars] = useState<Calendar[]>([]);

  const [results, setResults] = useState<BookingSearchResult[]>([]);
  const [total, setTotal] = useState(0);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Only the newest search may write its answer: an older, slower one is dropped
  const latest = useRef(0);
  const query = text.trim();
  const searchable = query.length >= MIN_QUERY_LENGTH;

  useEffect(() => {
    CalendarService.listCalendars().then((response) => {
      if (response.code === 200) {
        setCalendars((response.data as { calendars: Calendar[] }).calendars);
      }
    });
  }, []);

  const run = async (offset: number) => {
    const ticket = ++latest.current;
    setLoading(true);
    setError(null);
    const response = await EventService.searchBookings(query, {
      calendarId: calendarId || undefined,
      status: status || undefined,
      limit: PAGE_SIZE,
      offset,
    });
    if (ticket !== latest.current) return;

    if (response.code === 200) {
      const page = response.data as unknown as BookingSearchPage;
      setResults((current) => (offset === 0 ? page.bookings : [...current, ...page.bookings]));
      setTotal(page.total);
      setSearched(true);
    } else {
      setError(response.message || "The search failed. Please try again.");
    }
    setLoading(false);
  };

  // Search a moment after typing stops, and straight away when a filter changes
  useEffect(() => {
    if (!searchable) {
      latest.current++; // an answer still on its way is no longer wanted
      return;
    }
    const timer = setTimeout(() => run(0), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, calendarId, status]);

  return (
    <Container sx={{ py: 4 }}>
      <Typography variant="h5" fontWeight={700} sx={{ mb: 0.5 }}>
        Search bookings
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Search the title, note and guest emails of bookings on all your calendars.
      </Typography>

      <Stack direction={{ xs: "column", md: "row" }} spacing={2} sx={{ mb: 3 }}>
        <TextField
          label="Search"
          placeholder="A name, an email or a word from the note"
          size="small"
          fullWidth
          autoFocus
          value={text}
          onChange={(event) => setText(event.target.value)}
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon fontSize="small" />
                </InputAdornment>
              ),
            },
          }}
        />
        {calendars.length > 1 && (
          <FormControl size="small" sx={{ minWidth: 200 }}>
            <InputLabel id="search-calendar-label">Calendar</InputLabel>
            <Select
              labelId="search-calendar-label"
              label="Calendar"
              value={calendarId}
              onChange={(event) => setCalendarId(event.target.value)}
            >
              <MenuItem value="">All calendars</MenuItem>
              {calendars.map((calendar) => (
                <MenuItem key={calendar.id} value={calendar.id}>
                  {calendarLabel(calendar)}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        )}
        <FormControl size="small" sx={{ minWidth: 180 }}>
          <InputLabel id="search-status-label">Status</InputLabel>
          <Select
            labelId="search-status-label"
            label="Status"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <MenuItem value="">Any status</MenuItem>
            {Object.entries(STATUS_LABEL).map(([value, label]) => (
              <MenuItem key={value} value={value}>
                {label}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      </Stack>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {!searchable && (
        <Typography color="text.secondary">
          Type at least {MIN_QUERY_LENGTH} letters to search.
        </Typography>
      )}

      {searchable && searched && !loading && results.length === 0 && !error && (
        <Typography color="text.secondary">No bookings match “{query}”.</Typography>
      )}

      {searchable && results.length > 0 && (
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
          {total} {total === 1 ? "booking" : "bookings"} found
        </Typography>
      )}

      <Stack spacing={1.5}>
        {(searchable ? results : []).map((booking) => (
          <ResultCard key={booking.id} booking={booking} />
        ))}
      </Stack>

      {searchable && loading && (
        <Typography color="text.secondary" sx={{ mt: 2 }}>
          Searching…
        </Typography>
      )}

      {searchable && results.length < total && !loading && (
        <Box sx={{ mt: 2 }}>
          <Button variant="outlined" onClick={() => run(results.length)}>
            Show more
          </Button>
        </Box>
      )}
    </Container>
  );
}
