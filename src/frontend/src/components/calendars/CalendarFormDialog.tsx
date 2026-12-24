"use client";

import { useEffect, useState } from "react";
import {
  Alert,
  Autocomplete,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  MenuItem,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import * as CalendarService from "@/services/calendar-service";
import * as WorkspaceService from "@/services/workspace-service";
import { Calendar } from "@/types/event";
import { WorkspaceSummary } from "@/types/workspace";
import { detectTimezone, listTimezones, timezoneLabel } from "@/utils/timezone";
import ButtonContent from "@/components/ButtonContent";

const MAX_BUFFER_MINUTES = 240;

interface CalendarFormDialogProps {
  open: boolean;
  // Present: edit this calendar. Absent: create a new one.
  calendar?: Calendar | null;
  // The person already has all the personal calendars they are allowed; only a team
  // calendar can be created
  atPersonalLimit?: boolean;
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
  atPersonalLimit = false,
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

  // A new calendar is personal, or a team one in one of the person's workspaces
  const [kind, setKind] = useState<"personal" | "team">(atPersonalLimit ? "team" : "personal");
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [workspace, setWorkspace] = useState("");
  const creating = !calendar;

  useEffect(() => {
    if (!creating) return;
    let cancelled = false;
    WorkspaceService.listWorkspaces().then((response) => {
      if (cancelled || response.code !== 200) return;
      const found = (response.data as { workspaces: WorkspaceSummary[] }).workspaces ?? [];
      setWorkspaces(found);
      setWorkspace((current) => current || found[0]?.slug || "");
    });
    return () => {
      cancelled = true;
    };
  }, [creating]);

  const canCreateTeam = workspaces.length > 0;
  const nothingToCreate = creating && atPersonalLimit && !canCreateTeam;

  const before = parseMinutes(bufferBefore);
  const after = parseMinutes(bufferAfter);
  const valid =
    name.trim().length > 0 &&
    before !== null &&
    after !== null &&
    !nothingToCreate &&
    !(creating && kind === "team" && !workspace);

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
        ...(creating ? { kind, ...(kind === "team" ? { workspace } : {}) } : {}),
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

          {nothingToCreate && (
            <Alert severity="info">
              You have used all your personal calendars. Delete one to make room for a new one.
            </Alert>
          )}

          {creating && canCreateTeam && (
            <Stack spacing={1.5}>
              <ToggleButtonGroup
                exclusive
                size="small"
                value={kind}
                onChange={(_, value) => value && setKind(value)}
                aria-label="Calendar type"
              >
                <ToggleButton value="personal" disabled={atPersonalLimit}>
                  Personal
                </ToggleButton>
                <ToggleButton value="team">Team</ToggleButton>
              </ToggleButtonGroup>
              {atPersonalLimit && (
                <Typography variant="caption" color="text.secondary">
                  You have used all your personal calendars, so only a team calendar is possible.
                </Typography>
              )}
              {kind === "team" && (
                <TextField
                  select
                  label="Workspace"
                  size="small"
                  value={workspace}
                  onChange={(event) => setWorkspace(event.target.value)}
                  helperText="Everyone in the workspace can see it, unless you restrict it."
                >
                  {workspaces.map((item) => (
                    <MenuItem key={item.slug} value={item.slug}>
                      {item.name}
                    </MenuItem>
                  ))}
                </TextField>
              )}
            </Stack>
          )}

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
