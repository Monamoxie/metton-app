"use client";

import { useCallback, useEffect, useState } from "react";
import { Alert, Box, Button, List, ListItemButton, ListItemText, Stack, Typography } from "@mui/material";
import * as CalendarService from "@/services/calendar-service";
import * as WidgetService from "@/services/widget-service";
import CircularProgressBox from "@/components/loaders/CircularProgressBox";
import { WidgetKey } from "@/types/widget";
import WidgetEditor, { CalendarChoice } from "./WidgetEditor";
import { firstError } from "./snippet";

const lastUsed = (key: WidgetKey) =>
  key.last_used_at ? `Last used ${new Date(key.last_used_at).toLocaleDateString()}` : "Not used yet";

export default function WidgetKeysPage() {
  const [keys, setKeys] = useState<WidgetKey[]>([]);
  const [calendars, setCalendars] = useState<CalendarChoice[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [keyResponse, calendarResponse] = await Promise.all([
      WidgetService.listWidgetKeys(),
      CalendarService.listCalendars(),
    ]);
    if (keyResponse.code === 200) {
      setKeys(keyResponse.data.keys);
      setSelectedId((current) => current ?? keyResponse.data.keys[0]?.id ?? null);
    } else {
      setError(firstError(keyResponse));
    }
    if (calendarResponse.code === 200) {
      // only the host's own personal calendars can be booked through a widget
      setCalendars(
        (calendarResponse.data.calendars ?? [])
          .filter((calendar: any) => calendar.kind === "personal" && calendar.can_administer)
          .map((calendar: any) => ({ id: calendar.id, name: calendar.name }))
      );
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const create = async () => {
    setBusy(true);
    setError(null);
    const response = await WidgetService.createWidgetKey({ name: `Widget ${keys.length + 1}` });
    setBusy(false);
    if (response.code === 201) {
      setKeys((current) => [response.data.key, ...current]);
      setSelectedId(response.data.key.id);
    } else {
      setError(firstError(response));
    }
  };

  const saved = (updated: WidgetKey) => setKeys((current) => current.map((key) => (key.id === updated.id ? updated : key)));
  const removed = (id: string) => {
    const rest = keys.filter((key) => key.id !== id);
    setKeys(rest);
    setSelectedId(rest[0]?.id ?? null);
  };

  if (loading) return <CircularProgressBox />;

  const selected = keys.find((key) => key.id === selectedId);

  return (
    <Stack spacing={2}>
      <Typography color="text.secondary">
        A widget puts your booking form on your own website. Make a key, approve the websites that may use it,
        choose how it looks, and paste the two lines it gives you.
      </Typography>
      {error && <Alert severity="error">{error}</Alert>}

      <Stack direction={{ xs: "column", md: "row" }} spacing={3} alignItems="flex-start">
        <Box sx={{ width: { xs: "100%", md: 260 }, flexShrink: 0 }}>
          <Button variant="contained" onClick={create} disabled={busy} fullWidth>
            New widget key
          </Button>
          <List aria-label="Widget keys">
            {keys.map((key) => (
              <ListItemButton key={key.id} selected={key.id === selectedId} onClick={() => setSelectedId(key.id)}>
                <ListItemText primary={key.name} secondary={lastUsed(key)} />
              </ListItemButton>
            ))}
          </List>
        </Box>

        <Box sx={{ flex: 1, minWidth: 0, width: "100%" }}>
          {selected ? (
            // keyed on the key text too, so a regenerated key refreshes the snippet and preview
            <WidgetEditor
              key={`${selected.id}:${selected.key}`}
              widgetKey={selected}
              calendars={calendars}
              onSaved={saved}
              onRemoved={removed}
            />
          ) : (
            <Typography color="text.secondary">No widget keys yet. Make one to get started.</Typography>
          )}
        </Box>
      </Stack>
    </Stack>
  );
}
