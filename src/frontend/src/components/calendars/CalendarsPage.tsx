"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Stack,
  Typography,
} from "@mui/material";
import * as CalendarService from "@/services/calendar-service";
import { ApiResponse } from "@/types/api";
import { Calendar } from "@/types/event";
import CircularProgressBox from "@/components/loaders/CircularProgressBox";
import ButtonContent from "@/components/ButtonContent";
import CalendarCard from "./CalendarCard";
import CalendarFormDialog from "./CalendarFormDialog";
import ShareCalendarDialog from "./ShareCalendarDialog";

export default function CalendarsPage() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [calendars, setCalendars] = useState<Calendar[]>([]);
  const [limit, setLimit] = useState(0);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Calendar | null>(null);
  const [sharing, setSharing] = useState<Calendar | null>(null);
  const [deleting, setDeleting] = useState<Calendar | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const apply = useCallback((response: ApiResponse) => {
    if (response.code === 200) {
      const data = response.data as { calendars: Calendar[]; personal_calendar_limit: number };
      setCalendars(data.calendars);
      setLimit(data.personal_calendar_limit);
      setLoadError(null);
    } else {
      setLoadError(response.message || "Unable to load your calendars.");
    }
    setLoading(false);
  }, []);

  const load = useCallback(async () => apply(await CalendarService.listCalendars()), [apply]);

  useEffect(() => {
    let cancelled = false;
    CalendarService.listCalendars().then((response) => {
      if (!cancelled) apply(response);
    });
    return () => {
      cancelled = true;
    };
  }, [apply]);

  // Calendars that count towards the limit: personal ones this person owns
  const owned = calendars.filter((calendar) => calendar.kind === "personal" && calendar.can_manage_access);
  const atLimit = limit > 0 && owned.length >= limit;

  const openCreate = () => {
    setEditing(null);
    setFormOpen(true);
  };
  const openEdit = (calendar: Calendar) => {
    setEditing(calendar);
    setFormOpen(true);
  };

  const handleSaved = async () => {
    setFormOpen(false);
    await load();
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    setDeleteBusy(true);
    setDeleteError(null);
    try {
      const response = await CalendarService.deleteCalendar(deleting.id);
      if (response.code !== 200) {
        setDeleteError(response.message || "Unable to delete this calendar.");
        return;
      }
      setDeleting(null);
      await load();
    } finally {
      setDeleteBusy(false);
    }
  };

  if (loading) {
    return <CircularProgressBox />;
  }

  return (
    <Container sx={{ py: 4 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="flex-start" sx={{ mb: 3 }} spacing={2}>
        <Box>
          <Typography variant="h5" fontWeight={700}>
            Calendars
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {limit > 0
              ? `You are using ${owned.length} of ${limit} personal calendars.`
              : "Each calendar has its own working hours and its own booking link."}
          </Typography>
        </Box>
        <Button variant="contained" onClick={openCreate}>
          New calendar
        </Button>
      </Stack>

      {atLimit && (
        <Alert severity="info" sx={{ mb: 2 }}>
          You have used all {limit} of your personal calendars. Delete one to make room for a new
          one. Team calendars don&apos;t count.
        </Alert>
      )}
      {loadError && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {loadError}
        </Alert>
      )}

      <Stack spacing={2}>
        {calendars.map((calendar) => (
          <CalendarCard
            key={calendar.id}
            calendar={calendar}
            onEdit={openEdit}
            onShare={setSharing}
            onDelete={(target) => {
              setDeleteError(null);
              setDeleting(target);
            }}
          />
        ))}
      </Stack>

      {formOpen && (
        <CalendarFormDialog
          open
          calendar={editing}
          atPersonalLimit={atLimit}
          onClose={() => setFormOpen(false)}
          onSaved={handleSaved}
        />
      )}
      {sharing && (
        <ShareCalendarDialog
          open
          calendar={sharing}
          onChanged={load}
          onClose={() => setSharing(null)}
        />
      )}

      <Dialog open={deleting !== null} onClose={() => setDeleting(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Delete “{deleting?.name}”?</DialogTitle>
        <DialogContent>
          {deleteError && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {deleteError}
            </Alert>
          )}
          <DialogContentText>
            This removes the calendar, its working hours and its booking link. Its link will stop
            working. A calendar that still has bookings can&apos;t be deleted.
          </DialogContentText>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setDeleting(null)} disabled={deleteBusy}>
            Cancel
          </Button>
          <Button color="error" variant="contained" onClick={confirmDelete} disabled={deleteBusy}>
            <ButtonContent processing={deleteBusy} defaultText="Delete" />
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
