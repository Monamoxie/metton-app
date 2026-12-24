"use client";

import { useState } from "react";
import {
  Alert,
  Autocomplete,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import * as CalendarService from "@/services/calendar-service";
import { Calendar } from "@/types/event";
import { detectTimezone, listTimezones, timezoneLabel } from "@/utils/timezone";
import ButtonContent from "@/components/ButtonContent";

const MAX_BUFFER_MINUTES = 240;

interface CalendarFormDialogProps {
  open: boolean;
  // Present: edit this calendar. Absent: create a new one.
  calendar?: Calendar | null;
  onClose: () => void;
  onSaved: () => void;
}

const parseMinutes = (value: string) => {
  const minutes = Number(value);
  return Number.isInteger(minutes) && minutes >= 0 && minutes <= MAX_BUFFER_MINUTES ? minutes : null;
};

export default function CalendarFormDialog({
  open,
  calendar,
  onClose,
  onSaved,
}: CalendarFormDialogProps) {
  // The page mounts this dialog afresh each time it opens, so the form starts from the
  // calendar being edited, or from blank
  const [name, setName] = useState(calendar?.name ?? "");
  const [timezone, setTimezone] = useState(calendar?.timezone ?? detectTimezone());
  const [bufferBefore, setBufferBefore] = useState(String(calendar?.buffer_before_minutes ?? 0));
  const [bufferAfter, setBufferAfter] = useState(String(calendar?.buffer_after_minutes ?? 0));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const before = parseMinutes(bufferBefore);
  const after = parseMinutes(bufferAfter);
  const valid = name.trim().length > 0 && before !== null && after !== null;

  const handleSave = async () => {
    if (!valid) return;
    setSaving(true);
    setError(null);
    try {
      const input = {
        name: name.trim(),
        timezone,
        buffer_before_minutes: before as number,
        buffer_after_minutes: after as number,
      };
      const response = calendar
        ? await CalendarService.updateCalendar(calendar.id, input)
        : await CalendarService.createCalendar(input);

      if (response.code !== 200 && response.code !== 201) {
        setError(response.message || "Unable to save this calendar.");
        return;
      }
      onSaved();
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{calendar ? "Edit calendar" : "New calendar"}</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2.5} sx={{ pt: 0.5 }}>
          {error && <Alert severity="error">{error}</Alert>}

          <TextField
            label="Name"
            placeholder="e.g. Coaching sessions"
            size="small"
            fullWidth
            autoFocus
            value={name}
            onChange={(event) => setName(event.target.value)}
            inputProps={{ maxLength: 100 }}
          />

          <Autocomplete
            options={listTimezones()}
            value={timezone}
            onChange={(_, value) => value && setTimezone(value)}
            getOptionLabel={timezoneLabel}
            disableClearable
            renderInput={(params) => <TextField {...params} label="Timezone" size="small" />}
          />

          <Stack direction="row" spacing={2}>
            <TextField
              label="Break before a booking"
              size="small"
              fullWidth
              value={bufferBefore}
              onChange={(event) => setBufferBefore(event.target.value)}
              error={before === null}
              helperText={before === null ? `0 to ${MAX_BUFFER_MINUTES} minutes` : "minutes"}
            />
            <TextField
              label="Break after a booking"
              size="small"
              fullWidth
              value={bufferAfter}
              onChange={(event) => setBufferAfter(event.target.value)}
              error={after === null}
              helperText={after === null ? `0 to ${MAX_BUFFER_MINUTES} minutes` : "minutes"}
            />
          </Stack>

          <Typography variant="caption" color="text.secondary">
            Breaks keep guests from booking right next to another booking on this calendar.
          </Typography>
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 2 }}>
        <Button onClick={onClose} disabled={saving}>
          Cancel
        </Button>
        <Button variant="contained" onClick={handleSave} disabled={saving || !valid}>
          <ButtonContent processing={saving} defaultText={calendar ? "Save" : "Create calendar"} />
        </Button>
      </DialogActions>
    </Dialog>
  );
}
