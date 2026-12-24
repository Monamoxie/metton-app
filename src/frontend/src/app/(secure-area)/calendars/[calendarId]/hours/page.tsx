"use client";

import NextLink from "next/link";
import { useParams } from "next/navigation";
import { Button, Container, Typography } from "@mui/material";
import AvailabilityCard from "@/components/identity/user/availability/AvailabilityCard";

export default function CalendarHoursPage() {
  const { calendarId } = useParams<{ calendarId: string }>();

  return (
    <Container sx={{ py: 4 }}>
      <Button component={NextLink} href="/calendars" size="small" sx={{ mb: 1 }}>
        ← Back to calendars
      </Button>
      <Typography variant="h5" fontWeight={700} sx={{ mb: 3 }}>
        Working hours
      </Typography>
      {/* Keyed so moving between calendars always starts from a clean form */}
      <AvailabilityCard key={calendarId} calendarId={calendarId} />
    </Container>
  );
}
