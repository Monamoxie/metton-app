"use client";

import { useParams } from "next/navigation";
import TeamAvailabilityPage from "@/components/calendars/TeamAvailabilityPage";

export default function Page() {
  const { calendarId } = useParams<{ calendarId: string }>();

  return <TeamAvailabilityPage key={calendarId} calendarId={calendarId} />;
}
