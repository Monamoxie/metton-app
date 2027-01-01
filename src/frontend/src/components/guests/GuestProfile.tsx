"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Box, Button, Card, Chip, Container, Stack, Typography } from "@mui/material";
import dayjs from "dayjs";
import * as GuestService from "@/services/guest-service";
import { Guest, GuestPage } from "@/types/guest";
import GuestFormDialog from "./GuestFormDialog";
import GuestTimeline from "./GuestTimeline";

function Figure({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <Card variant="outlined" sx={{ p: 2, flex: "1 1 130px" }} data-testid="guest-figure">
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="h6" component="p">
        {value}
      </Typography>
    </Card>
  );
}

export default function GuestProfile({ guestId }: { guestId: string }) {
  const router = useRouter();
  const [guest, setGuest] = useState<Guest | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  const load = useCallback(async () => {
    const response = await GuestService.getGuest(guestId);
    if (response.code === 200) {
      setGuest((response.data as unknown as { guest: Guest }).guest);
    } else {
      setError(response.message || "Not loaded");
    }
  }, [guestId]);

  useEffect(() => {
    load();
  }, [load]);

  const openEditor = async () => {
    const response = await GuestService.listGuests({ limit: 1 });
    if (response.code === 200) setTags((response.data as unknown as GuestPage).tags);
    setEditing(true);
  };

  const remove = async () => {
    const response = await GuestService.deleteGuest(guestId);
    if (response.code === 200) router.push("/guests");
    else setError(response.message || "Not deleted");
  };

  return (
    <Container sx={{ py: 4 }}>
      <Button component={Link} href="/guests" size="small" sx={{ mb: 2 }}>
        ← Guests
      </Button>
      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {guest && (
        <>
          <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" spacing={2} sx={{ mb: 3 }}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="h5" component="h1" fontWeight={700} sx={{ overflowWrap: "anywhere" }}>
                {guest.name || guest.email}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {[guest.email, guest.phone, guest.company].filter(Boolean).join(" · ")}
              </Typography>
              <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1 }}>
                {guest.tags.map((tag) => (
                  <Chip key={tag} size="small" variant="outlined" label={tag} />
                ))}
              </Stack>
            </Box>
            <Stack direction="row" spacing={1} alignItems="flex-start">
              {confirmingDelete ? (
                <>
                  <Button color="error" variant="contained" onClick={remove}>
                    Delete guest
                  </Button>
                  <Button onClick={() => setConfirmingDelete(false)}>Keep</Button>
                </>
              ) : (
                <>
                  <Button variant="outlined" onClick={openEditor}>
                    Edit
                  </Button>
                  <Button color="error" onClick={() => setConfirmingDelete(true)}>
                    Delete
                  </Button>
                </>
              )}
            </Stack>
          </Stack>

          <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1.5} sx={{ mb: 3 }}>
            <Figure label="Bookings" value={guest.booking_count} />
            <Figure label="Upcoming" value={guest.upcoming_count} />
            <Figure label="Cancelled" value={guest.cancelled_count} />
            <Figure
              label="No-shows"
              value={
                guest.no_show_rate === null
                  ? guest.no_show_count
                  : `${guest.no_show_count} (${guest.no_show_rate}%)`
              }
            />
            <Figure
              label="Last booking"
              value={guest.last_booking_at ? dayjs(guest.last_booking_at).format("D MMM YYYY") : "—"}
            />
          </Stack>

          <GuestTimeline guestId={guestId} />

          {editing && (
            <GuestFormDialog
              guest={guest}
              tags={tags}
              onClose={() => setEditing(false)}
              onSaved={(saved) => {
                setGuest(saved);
                setEditing(false);
              }}
            />
          )}
        </>
      )}
    </Container>
  );
}
