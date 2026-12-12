"use client";

import { useParams } from "next/navigation";
import ManageBookingPage from "@/components/booking/ManageBookingPage";

export default function ManagePage() {
  const params = useParams<{ token: string }>();

  return <ManageBookingPage token={params.token} />;
}
