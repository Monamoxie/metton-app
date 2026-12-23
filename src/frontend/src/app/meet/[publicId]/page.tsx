"use client";

import { useParams, useSearchParams } from "next/navigation";
import PublicBookingPage from "@/components/booking/PublicBookingPage";

export default function MeetPage() {
  const params = useParams<{ publicId: string }>();
  // /meet/<host>?calendar=<id> is the booking link of one of the host's calendars
  const calendarId = useSearchParams().get("calendar") ?? undefined;

  return <PublicBookingPage publicId={params.publicId} calendarId={calendarId} />;
}
