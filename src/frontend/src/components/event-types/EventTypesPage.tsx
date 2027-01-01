"use client";

import { useCallback, useEffect, useState } from "react";
import { Alert, Box, Button, Card, Chip, Container, IconButton, Stack, Typography } from "@mui/material";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import * as EventTypeService from "@/services/event-type-service";
import { EventType } from "@/types/event-type";
import EventTypeDialog from "./EventTypeDialog";

export default function EventTypesPage() {
  const [eventTypes, setEventTypes] = useState<EventType[] | null>(null);
  // undefined = closed, null = new
  const [editing, setEditing] = useState<EventType | null | undefined>(undefined);
  const [copied, setCopied] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const response = await EventTypeService.listEventTypes();
    if (response.code === 200) {
      setEventTypes((response.data as unknown as { event_types: EventType[] }).event_types);
    } else {
      setError(response.message || "Not loaded");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const copy = async (eventType: EventType) => {
    await navigator.clipboard.writeText(eventType.booking_url);
    setCopied(eventType.id);
  };

  const remove = async (eventType: EventType) => {
    if (!window.confirm(`Delete ${eventType.name}?`)) return;
    setError(null);
    const response = await EventTypeService.deleteEventType(eventType.id);
    if (response.code !== 200) setError(response.message || "Not deleted");
    await load();
  };

  return (
    <Container sx={{ py: 4 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
        <Typography variant="h5" component="h1" fontWeight={700}>
          Event Types
        </Typography>
        <Button variant="contained" onClick={() => setEditing(null)}>
          New
        </Button>
      </Stack>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {eventTypes?.length === 0 && <Typography color="text.secondary">No event types</Typography>}

      <Stack spacing={1.5}>
        {eventTypes?.map((eventType) => (
          <Card key={eventType.id} variant="outlined" sx={{ p: 2 }}>
            <Stack direction="row" spacing={1} alignItems="center">
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography variant="subtitle1" fontWeight={600} noWrap>
                  {eventType.name}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {eventType.duration_minutes} min
                </Typography>
              </Box>
              {!eventType.is_active && <Chip size="small" variant="outlined" label="Off" />}
              {eventType.is_active && (
                <Button size="small" onClick={() => copy(eventType)}>
                  {copied === eventType.id ? "Copied" : "Copy link"}
                </Button>
              )}
              <IconButton aria-label={`Edit ${eventType.name}`} onClick={() => setEditing(eventType)}>
                <EditOutlinedIcon fontSize="small" />
              </IconButton>
              <IconButton aria-label={`Delete ${eventType.name}`} onClick={() => remove(eventType)}>
                <DeleteOutlineIcon fontSize="small" />
              </IconButton>
            </Stack>
          </Card>
        ))}
      </Stack>

      {editing !== undefined && (
        <EventTypeDialog
          eventType={editing}
          onClose={() => setEditing(undefined)}
          onSaved={() => {
            setEditing(undefined);
            load();
          }}
        />
      )}
    </Container>
  );
}
