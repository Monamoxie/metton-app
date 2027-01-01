"use client";

import { useEffect, useState } from "react";
import { Alert, Box, Card, Chip, Divider, Skeleton, Typography } from "@mui/material";
import Grid2 from "@mui/material/Grid";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, ResponsiveContainer, Tooltip } from "recharts";
import * as EventService from "@/services/event-service";
import { CalendarBooking, DashboardStats } from "@/types/event";

const monthLabel = (month: string) =>
  new Date(`${month}-01T00:00:00Z`).toLocaleString("en-US", { month: "short", timeZone: "UTC" });

const when = (start: string) =>
  new Date(start).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

const StatCard = ({ title, value }: { title: string; value: number }) => (
  <Card sx={{ p: 2 }}>
    <Typography color="textSecondary" variant="subtitle2">
      {title}
    </Typography>
    <Typography variant="h4">{value}</Typography>
  </Card>
);

const DashboardOverview = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [upcoming, setUpcoming] = useState<CalendarBooking[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([EventService.getDashboard(), EventService.getUpcomingBookings(5)]).then(
      ([numbers, next]) => {
        if (!active) return;
        if (numbers.code !== 200 || next.code !== 200) {
          setFailed(true);
          return;
        }
        setStats(numbers.data as DashboardStats);
        setUpcoming((next.data as { bookings: CalendarBooking[] }).bookings);
      }
    );
    return () => {
      active = false;
    };
  }, []);

  if (failed) return <Alert severity="error">Unable to load.</Alert>;
  if (!stats) return <Skeleton variant="rounded" height={320} />;

  return (
    <Grid2 container spacing={3}>
      <Grid2 size={{ xs: 12, sm: 4 }}>
        <StatCard title="Total bookings" value={stats.total} />
      </Grid2>
      <Grid2 size={{ xs: 12, sm: 4 }}>
        <StatCard title="Upcoming" value={stats.upcoming} />
      </Grid2>
      <Grid2 size={{ xs: 12, sm: 4 }}>
        <StatCard title="Awaiting approval" value={stats.pending} />
      </Grid2>

      <Grid2 size={{ xs: 12, md: 8 }}>
        <Card sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Bookings by month
          </Typography>
          <Box sx={{ height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats.months}>
                <CartesianGrid stroke="var(--color-border)" vertical={false} />
                <XAxis dataKey="month" tickFormatter={monthLabel} />
                <YAxis allowDecimals={false} />
                <Tooltip labelFormatter={(month) => monthLabel(String(month))} />
                <Bar dataKey="bookings" name="Bookings" fill="var(--color-accent)" />
              </BarChart>
            </ResponsiveContainer>
          </Box>
        </Card>
      </Grid2>

      <Grid2 size={{ xs: 12, md: 4 }}>
        <Card sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Upcoming
          </Typography>
          {upcoming.length === 0 && (
            <Typography color="textSecondary">No upcoming bookings</Typography>
          )}
          {upcoming.map((booking) => (
            <Box key={booking.id}>
              <Box sx={{ display: "flex", alignItems: "center", gap: 2, py: 1.5 }}>
                <Box sx={{ flex: 1, minWidth: 0 }}>
                  <Typography variant="subtitle2" noWrap>
                    {booking.title || booking.attendees.join(", ")}
                  </Typography>
                  <Typography variant="caption" color="textSecondary">
                    {when(booking.start)}
                  </Typography>
                </Box>
                {booking.status === "pending" && (
                  <Chip label="Pending" size="small" variant="outlined" />
                )}
              </Box>
              <Divider />
            </Box>
          ))}
        </Card>
      </Grid2>
    </Grid2>
  );
};

export default DashboardOverview;
