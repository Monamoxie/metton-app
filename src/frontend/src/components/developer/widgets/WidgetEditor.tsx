"use client";

import { useState } from "react";
import {
  Alert,
  Box,
  Button,
  MenuItem,
  Slider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import * as WidgetService from "@/services/widget-service";
import { WidgetKey, WidgetOptions } from "@/types/widget";
import WidgetPreview from "./WidgetPreview";
import { buildSnippet, firstError, parseOrigins } from "./snippet";

export interface CalendarChoice {
  id: string;
  name: string;
}

interface Props {
  widgetKey: WidgetKey;
  calendars: CalendarChoice[];
  onSaved: (updated: WidgetKey) => void;
  onRemoved: (id: string) => void;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";
const HEX = /^#[0-9a-fA-F]{6}$/;

export default function WidgetEditor({ widgetKey, calendars, onSaved, onRemoved }: Props) {
  const [name, setName] = useState(widgetKey.name);
  const [originsText, setOriginsText] = useState(widgetKey.allowed_origins.join("\n"));
  const [options, setOptions] = useState<WidgetOptions>(widgetKey.options);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const change = <K extends keyof WidgetOptions>(field: K, value: WidgetOptions[K]) =>
    setOptions((current) => ({ ...current, [field]: value }));

  const snippet = buildSnippet(widgetKey.key, window.location.origin, API_BASE);

  const save = async () => {
    setError(null);
    setNotice(null);
    if (!HEX.test(options.color)) return setError("Pick a colour.");
    setBusy(true);
    const response = await WidgetService.updateWidgetKey(widgetKey.id, {
      name,
      allowed_origins: parseOrigins(originsText),
      options: { ...options, calendar: options.calendar || null },
    });
    setBusy(false);
    if (response.code === 200) {
      onSaved(response.data.key);
      setOriginsText(response.data.key.allowed_origins.join("\n"));
      setNotice("Saved. Websites using this widget show the change straight away.");
    } else {
      setError(firstError(response));
    }
  };

  const regenerate = async () => {
    if (!window.confirm("Make a new key? The current one stops working at once, and you must paste the new snippet on your website.")) return;
    setBusy(true);
    const response = await WidgetService.regenerateWidgetKey(widgetKey.id);
    setBusy(false);
    if (response.code === 200) {
      onSaved(response.data.key);
      setNotice("New key made. Copy the new snippet below.");
    } else {
      setError(firstError(response));
    }
  };

  const remove = async () => {
    if (!window.confirm("Turn this widget off for good? Websites using it will stop showing the booking form.")) return;
    setBusy(true);
    const response = await WidgetService.deleteWidgetKey(widgetKey.id);
    setBusy(false);
    if (response.code === 200) onRemoved(widgetKey.id);
    else setError(firstError(response));
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(snippet);
      setNotice("Copied. Paste it into your website where the booking form should appear.");
    } catch {
      setError("Copying did not work here. Select the text and copy it yourself.");
    }
  };

  return (
    <Stack spacing={3}>
      {error && <Alert severity="error">{error}</Alert>}
      {notice && <Alert severity="success">{notice}</Alert>}

      <Stack spacing={2}>
        <Typography variant="subtitle1">Add it to your website</Typography>
        <Box
          component="pre"
          aria-label="Snippet"
          sx={{ m: 0, p: 2, overflowX: "auto", fontSize: 13, border: 1, borderColor: "divider", borderRadius: 1 }}
        >
          {snippet}
        </Box>
        <Box>
          <Button variant="outlined" onClick={copy}>
            Copy snippet
          </Button>
        </Box>
      </Stack>

      <Stack spacing={2}>
        <Typography variant="subtitle1">Where it may be used</Typography>
        <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} fullWidth />
        <TextField
          label="Approved websites"
          value={originsText}
          onChange={(e) => setOriginsText(e.target.value)}
          helperText="One per line, like https://www.example.com. The widget only works on these websites."
          multiline
          minRows={2}
          fullWidth
        />
      </Stack>

      <Stack spacing={2}>
        <Typography variant="subtitle1">How it looks</Typography>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
          <TextField select label="Shown as" value={options.mode} onChange={(e) => change("mode", e.target.value as WidgetOptions["mode"])} fullWidth>
            <MenuItem value="inline">On the page</MenuItem>
            <MenuItem value="popup">Button that opens a popup</MenuItem>
          </TextField>
          <TextField select label="Theme" value={options.theme} onChange={(e) => change("theme", e.target.value as WidgetOptions["theme"])} fullWidth>
            <MenuItem value="auto">Match the visitor&apos;s device</MenuItem>
            <MenuItem value="light">Light</MenuItem>
            <MenuItem value="dark">Dark</MenuItem>
          </TextField>
          <TextField select label="Font" value={options.font} onChange={(e) => change("font", e.target.value as WidgetOptions["font"])} fullWidth>
            <MenuItem value="inherit">Same as your website</MenuItem>
            <MenuItem value="system">System sans-serif</MenuItem>
            <MenuItem value="serif">Serif</MenuItem>
          </TextField>
        </Stack>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={2} alignItems={{ sm: "center" }}>
          <TextField
            label="Colour"
            type="color"
            value={HEX.test(options.color) ? options.color : "#b8872e"}
            onChange={(e) => change("color", e.target.value)}
            sx={{ minWidth: 120 }}
          />
          <Box sx={{ flex: 1, px: 1 }}>
            <Typography id="widget-radius" variant="body2" color="text.secondary">
              Corner roundness
            </Typography>
            <Slider
              aria-labelledby="widget-radius"
              value={options.radius}
              min={0}
              max={24}
              onChange={(_, value) => change("radius", value as number)}
            />
          </Box>
          <TextField label="Button text (popup)" value={options.button_text} onChange={(e) => change("button_text", e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} fullWidth />
        </Stack>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
          <TextField select label="Meeting length" value={options.duration} onChange={(e) => change("duration", Number(e.target.value))} fullWidth>
            {[15, 30, 45, 60, 90, 120].map((minutes) => (
              <MenuItem key={minutes} value={minutes}>
                {minutes} minutes
              </MenuItem>
            ))}
          </TextField>
          <TextField select label="Book on" value={options.calendar} onChange={(e) => change("calendar", e.target.value)} fullWidth>
            <MenuItem value="">My default calendar</MenuItem>
            {calendars.map((calendar) => (
              <MenuItem key={calendar.id} value={calendar.id}>
                {calendar.name}
              </MenuItem>
            ))}
          </TextField>
        </Stack>
        <Box>
          <Button variant="contained" onClick={save} disabled={busy}>
            Save
          </Button>
        </Box>
      </Stack>

      <Stack spacing={1}>
        <Typography variant="subtitle1">Preview</Typography>
        <Typography variant="body2" color="text.secondary">
          This is the real widget with the values above, saved or not. The calendar choice shows after you save.
        </Typography>
        <WidgetPreview widgetKey={widgetKey.key} options={options} />
      </Stack>

      <Stack direction="row" spacing={2}>
        <Button color="warning" onClick={regenerate} disabled={busy}>
          Make a new key
        </Button>
        <Button color="error" onClick={remove} disabled={busy}>
          Turn this widget off
        </Button>
      </Stack>
    </Stack>
  );
}
