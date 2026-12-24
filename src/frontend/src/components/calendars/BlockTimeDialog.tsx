"use client";

import { useState } from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import dayjs from "dayjs";
import * as CalendarService from "@/services/calendar-service";
import { BlockAffectedPerson } from "@/types/event";
import ButtonContent from "@/components/ButtonContent";

interface BlockTimeDialogProps {
  calendarId: string;
  calendarName: string;
  onClose: () => void;
  // The block was saved; `affected` lists people who already have bookings inside it
  onBlocked: (affected: BlockAffectedPerson[]) => void;
}

const INPUT_FORMAT = "YYYY-MM-DDTHH:mm";

// Mounted only while open, so each opening starts with fresh fields
export default function BlockTimeDialog({
  calendarId,
  calendarName,
  onClose,
  onBlocked,
}: BlockTimeDialogProps) {
  const [title, setTitle] = useState("");
  const [start, setStart] = useState(dayjs().add(1, "day").hour(9).minute(0).format(INPUT_FORMAT));
  const [end, setEnd] = useState(dayjs().add(1, "day").hour(17).minute(0).format(INPUT_FORMAT));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setError(null);
    if (!title.trim()) {
      setError("Give the block a name, like “Team offsite”.");
      return;
    }
    if (!dayjs(end).isAfter(dayjs(start))) {
      setError("The end must be after the start.");
      return;
    }
    setSaving(true);
    // The fields hold the person's local time; the server stores the same moment in UTC
    const response = await CalendarService.createBlock(calendarId, {
      title: title.trim(),
      start: dayjs(start).toISOString(),
      end: dayjs(end).toISOString(),
    });
    setSaving(false);
    if (response.code === 201 || response.code === 200) {
      onBlocked((response.data as { affected?: BlockAffectedPerson[] }).affected ?? []);
      return;
    }
    const detail = response.errors && Object.values(response.errors).flat()[0];
    setError(String(detail || response.message || "Unable to block this time."));
  };

  return (
    <Dialog open onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle>Block time on {calendarName}</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Nobody on this calendar can be booked during this time, and it shows on their own
          calendars. Bookings already made stay.
        </Typography>
        <Stack spacing={2} sx={{ pt: 1 }}>
          {error && <Alert severity="error">{error}</Alert>}
          <TextField
            label="Name"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            slotProps={{ htmlInput: { maxLength: 100 } }}
            autoFocus
          />
          <TextField
            label="From"
            type="datetime-local"
            value={start}
            onChange={(event) => setStart(event.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
          />
          <TextField
            label="Until"
            type="datetime-local"
            value={end}
            onChange={(event) => setEnd(event.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" onClick={save} disabled={saving}>
          <ButtonContent processing={saving} defaultText="Block time" />
        </Button>
      </DialogActions>
    </Dialog>
  );
}
