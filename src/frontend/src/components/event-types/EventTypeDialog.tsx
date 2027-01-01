"use client";

import { useState } from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Stack,
  Switch,
  TextField,
} from "@mui/material";
import * as EventTypeService from "@/services/event-type-service";
import { EventType } from "@/types/event-type";

interface EventTypeDialogProps {
  // null = a new one
  eventType: EventType | null;
  onClose: () => void;
  onSaved: () => void;
}

export default function EventTypeDialog({ eventType, onClose, onSaved }: EventTypeDialogProps) {
  const [name, setName] = useState(eventType?.name ?? "");
  const [minutes, setMinutes] = useState(String(eventType?.duration_minutes ?? 30));
  const [description, setDescription] = useState(eventType?.description ?? "");
  const [active, setActive] = useState(eventType?.is_active ?? true);
  const [saving, setSaving] = useState(false);
  const [errors, setErrors] = useState<{ [key: string]: string[] }>({});
  const [message, setMessage] = useState<string | null>(null);

  const save = async () => {
    setSaving(true);
    setMessage(null);
    const input = {
      name: name.trim(),
      duration_minutes: Number(minutes),
      description: description.trim(),
      is_active: active,
    };
    const response = eventType
      ? await EventTypeService.updateEventType(eventType.id, input)
      : await EventTypeService.createEventType(input);
    setSaving(false);

    if (response.code === 200 || response.code === 201) {
      onSaved();
      return;
    }
    const fields = (response.errors ?? {}) as { [key: string]: string[] };
    setErrors(fields);
    if (!fields.name && !fields.duration_minutes && !fields.description) {
      setMessage(response.message || "Not saved");
    }
  };

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>{eventType ? "Edit event type" : "New event type"}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          {message && <Alert severity="error">{message}</Alert>}
          <TextField
            label="Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            error={Boolean(errors.name)}
            helperText={errors.name?.[0]}
            slotProps={{ htmlInput: { maxLength: 60 } }}
          />
          <TextField
            label="Minutes"
            type="number"
            value={minutes}
            onChange={(e) => setMinutes(e.target.value)}
            error={Boolean(errors.duration_minutes)}
            helperText={errors.duration_minutes?.[0]}
          />
          <TextField
            label="Description"
            multiline
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            error={Boolean(errors.description)}
            helperText={errors.description?.[0]}
            slotProps={{ htmlInput: { maxLength: 500 } }}
          />
          <FormControlLabel
            control={<Switch checked={active} onChange={(e) => setActive(e.target.checked)} />}
            label="Active"
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={saving || !name.trim() || !minutes} onClick={save}>
          Save
        </Button>
      </DialogActions>
    </Dialog>
  );
}
