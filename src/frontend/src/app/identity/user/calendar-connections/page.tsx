import { Suspense } from "react";
import CalendarConnectionsCard from "@/components/identity/user/calendar-connections/CalendarConnectionsCard";
import { Card, Container } from "@mui/material";

export default function CalendarConnectionsPage() {
  return (
    <Container>
      <Card sx={{ mt: 10 }}>
        <Suspense>
          <CalendarConnectionsCard />
        </Suspense>
      </Card>
    </Container>
  );
}
