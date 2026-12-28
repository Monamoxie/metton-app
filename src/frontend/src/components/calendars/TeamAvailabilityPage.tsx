"use client";

import { useEffect, useRef, useState } from "react";
import NextLink from "next/link";
import { Alert, Box, Button, Container, IconButton, Stack, Typography } from "@mui/material";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { LocalizationProvider } from "@mui/x-date-pickers/LocalizationProvider";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import { DatePicker } from "@mui/x-date-pickers/DatePicker";
import dayjs, { Dayjs } from "dayjs";
import * as CalendarService from "@/services/calendar-service";
import {
  BlockAffectedPerson,
  Calendar,
  CalendarBlock,
  TeamAvailability,
  TimeRange,
} from "@/types/event";
import BlockTimeDialog from "./BlockTimeDialog";
import { detectTimezone } from "@/utils/timezone";
import CircularProgressBox from "@/components/loaders/CircularProgressBox";

const TICK_HOURS = [0, 3, 6, 9, 12, 15, 18, 21];
const NAME_COLUMN_PX = 150;
const COLORS = {
  working: "var(--color-accent-tint)",
  busy: "var(--color-danger)",
  free: "var(--color-success)",
};

interface Segment {
  left: number; // percent of the day
  width: number;
  label: string;
}

// The parts of these ranges that fall on `day`, in the viewer's own timezone
function segmentsOn(ranges: TimeRange[], day: Dayjs): Segment[] {
  const dayStart = day.startOf("day");
  const dayEnd = dayStart.add(1, "day");
  const dayMs = dayEnd.diff(dayStart);

  return ranges.flatMap((range) => {
    const start = dayjs(range.start);
    const end = dayjs(range.end);
    const from = start.isAfter(dayStart) ? start : dayStart;
    const to = end.isBefore(dayEnd) ? end : dayEnd;
    if (!to.isAfter(from)) return [];
    return [
      {
        left: (from.diff(dayStart) / dayMs) * 100,
        width: (to.diff(from) / dayMs) * 100,
        label: `${from.format("h:mm A")}–${to.format("h:mm A")}`,
      },
    ];
  });
}

function Bar({
  layers,
}: {
  layers: { segments: Segment[]; color: string; height: string; verb: string }[];
}) {
  return (
    <Box
      sx={{
        position: "relative",
        flex: 1,
        height: 28,
        borderRadius: 0.5,
        bgcolor: "action.hover",
      }}
    >
      {layers.flatMap(({ segments, color, height, verb }) =>
        segments.map((segment) => (
          <Box
            key={`${verb}-${segment.left}`}
            title={`${verb} ${segment.label}`}
            sx={{
              position: "absolute",
              left: `${segment.left}%`,
              width: `${segment.width}%`,
              top: `calc(50% - ${height} / 2)`,
              height,
              bgcolor: color,
              borderRadius: 0.5,
            }}
          />
        ))
      )}
    </Box>
  );
}

function Row({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <Stack direction="row" alignItems="center" spacing={1.5}>
      <Typography variant="body2" noWrap sx={{ width: NAME_COLUMN_PX, flexShrink: 0 }}>
        {name}
      </Typography>
      {children}
    </Stack>
  );
}

export default function TeamAvailabilityPage({ calendarId }: { calendarId: string }) {
  const [calendar, setCalendar] = useState<Calendar | null>(null);
  const [day, setDay] = useState<Dayjs>(dayjs().startOf("day"));
  const [data, setData] = useState<TeamAvailability | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [blocks, setBlocks] = useState<CalendarBlock[]>([]);
  const [blockDialogOpen, setBlockDialogOpen] = useState(false);
  const [affected, setAffected] = useState<BlockAffectedPerson[]>([]);
  const [blockError, setBlockError] = useState<string | null>(null);
  // Bumped when blocks change, so the day's availability is fetched again
  const [refresh, setRefresh] = useState(0);

  // Only the newest request may write its answer
  const latest = useRef(0);

  useEffect(() => {
    CalendarService.listCalendars().then((response) => {
      if (response.code === 200) {
        const calendars = (response.data as { calendars: Calendar[] }).calendars;
        setCalendar(calendars.find((item) => item.id === calendarId) ?? null);
      }
    });
  }, [calendarId]);

  const dayKey = day.format("YYYY-MM-DD");
  useEffect(() => {
    const ticket = ++latest.current;
    CalendarService.getTeamAvailability(calendarId, dayKey, dayKey).then((response) => {
      if (ticket !== latest.current) return;
      if (response.code === 200) {
        setData(response.data as unknown as TeamAvailability);
        setError(null);
      } else {
        setData(null);
        setError(response.message || "Unable to load this team's availability.");
      }
      setLoading(false);
    });
  }, [calendarId, dayKey, refresh]);

  useEffect(() => {
    let cancelled = false;
    CalendarService.listBlocks(calendarId).then((response) => {
      if (!cancelled && response.code === 200) {
        setBlocks((response.data as { blocks: CalendarBlock[] }).blocks);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [calendarId, refresh]);

  const lift = async (block: CalendarBlock) => {
    setBlockError(null);
    const response = await CalendarService.deleteBlock(calendarId, block.id);
    if (response.code !== 200) {
      setBlockError(response.message || "Unable to lift this block.");
    }
    setRefresh((count) => count + 1);
  };

  const goToDay = (next: Dayjs | null) => {
    if (!next) return;
    setLoading(true);
    setDay(next.startOf("day"));
  };

  const freeToday = data ? segmentsOn(data.all_free, day) : [];

  return (
    <Container sx={{ py: 4 }}>
      <Button component={NextLink} href="/calendars" size="small" sx={{ mb: 1 }}>
        ← Back to calendars
      </Button>
      <Typography variant="h5" fontWeight={700}>
        Team availability{calendar ? ` · ${calendar.name}` : ""}
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Times are in your timezone ({detectTimezone().replace(/_/g, " ")}). Busy times show that
        someone is booked, never with whom or why.
      </Typography>

      <LocalizationProvider dateAdapter={AdapterDayjs}>
        <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 3 }}>
          <IconButton aria-label="Previous day" onClick={() => goToDay(day.subtract(1, "day"))}>
            <ChevronLeftIcon />
          </IconButton>
          <DatePicker
            label="Day"
            value={day}
            onChange={goToDay}
            slotProps={{ textField: { size: "small" } }}
          />
          <IconButton aria-label="Next day" onClick={() => goToDay(day.add(1, "day"))}>
            <ChevronRightIcon />
          </IconButton>
          <Button size="small" onClick={() => goToDay(dayjs())}>
            Today
          </Button>
        </Stack>
      </LocalizationProvider>

      {calendar?.can_manage_access && (
        <Button variant="outlined" sx={{ mb: 2 }} onClick={() => setBlockDialogOpen(true)}>
          Block time for everyone
        </Button>
      )}

      {affected.length > 0 && (
        <Alert severity="warning" sx={{ mb: 2 }} onClose={() => setAffected([])}>
          Blocked. These people already have bookings in that time, and the bookings stay:{" "}
          {affected
            .map((person) => `${person.name} (${person.bookings})`)
            .join(", ")}
          .
        </Alert>
      )}

      {blockError && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {blockError}
        </Alert>
      )}

      {blocks.length > 0 && (
        <Stack spacing={0.5} sx={{ mb: 3 }} data-testid="blocks">
          <Typography variant="subtitle2">Blocked for everyone</Typography>
          {blocks.map((block) => (
            <Stack key={block.id} direction="row" alignItems="center" spacing={1}>
              <Typography variant="body2" sx={{ flex: 1 }}>
                {block.title} · {dayjs(block.start).format("ddd D MMM, h:mm A")} –{" "}
                {dayjs(block.end).format("ddd D MMM, h:mm A")}
              </Typography>
              {calendar?.can_manage_access && (
                <IconButton
                  size="small"
                  aria-label={`Lift ${block.title}`}
                  onClick={() => lift(block)}
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              )}
            </Stack>
          ))}
        </Stack>
      )}

      {blockDialogOpen && (
        <BlockTimeDialog
          calendarId={calendarId}
          calendarName={calendar?.name ?? "this calendar"}
          onClose={() => setBlockDialogOpen(false)}
          onBlocked={(people) => {
            setBlockDialogOpen(false);
            setAffected(people);
            setRefresh((count) => count + 1);
          }}
        />
      )}

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {loading && !data && <CircularProgressBox />}

      {data && (
        <Stack spacing={1.5} sx={{ opacity: loading ? 0.5 : 1 }}>
          <Stack direction="row" spacing={1.5} aria-hidden>
            <Box sx={{ width: NAME_COLUMN_PX, flexShrink: 0 }} />
            <Box sx={{ position: "relative", flex: 1, height: 18 }}>
              {TICK_HOURS.map((hour) => (
                <Typography
                  key={hour}
                  variant="caption"
                  color="text.secondary"
                  sx={{ position: "absolute", left: `${(hour / 24) * 100}%` }}
                >
                  {dayjs().hour(hour).minute(0).format("h A")}
                </Typography>
              ))}
            </Box>
          </Stack>

          {data.members.map((member) => (
            <Row key={member.id} name={member.name || "Unnamed"}>
              <Bar
                layers={[
                  { segments: segmentsOn(member.working_hours, day), color: COLORS.working, height: "100%", verb: "At work" },
                  { segments: segmentsOn(member.busy, day), color: COLORS.busy, height: "60%", verb: "Busy" },
                ]}
              />
            </Row>
          ))}

          <Row name="Everyone free">
            <Bar layers={[{ segments: freeToday, color: COLORS.free, height: "100%", verb: "Free" }]} />
          </Row>

          <Stack direction="row" spacing={3} sx={{ pt: 1 }}>
            {[
              ["At work", COLORS.working],
              ["Busy", COLORS.busy],
              ["Everyone free", COLORS.free],
            ].map(([label, color]) => (
              <Stack key={label} direction="row" spacing={0.75} alignItems="center">
                <Box sx={{ width: 14, height: 14, borderRadius: 0.5, bgcolor: color }} />
                <Typography variant="caption">{label}</Typography>
              </Stack>
            ))}
          </Stack>

          <Typography sx={{ pt: 1 }} data-testid="free-summary">
            {data.members.length === 0
              ? "Nobody can see this calendar yet."
              : freeToday.length > 0
                ? `Everyone is free: ${freeToday.map((segment) => segment.label).join(", ")}`
                : "There is no time on this day when everyone is free."}
          </Typography>
        </Stack>
      )}
    </Container>
  );
}
