"use client";

import { useParams, useSearchParams } from "next/navigation";
import PublicBookingPage from "@/components/booking/PublicBookingPage";

export default function MeetPage() {
  const params = useParams<{ publicId: string }>();
  // /meet/<host>?calendar=<id> is the booking link of one of the host's calendars
  const searchParams = useSearchParams();
  const calendarId = searchParams.get("calendar") ?? undefined;
  const date = searchParams.get("date") ?? undefined;
  const typeId = searchParams.get("type") ?? undefined;

  return (
    <PublicBookingPage
      publicId={params.publicId}
      calendarId={calendarId}
      date={date}
      typeId={typeId}
    />
  );
}
