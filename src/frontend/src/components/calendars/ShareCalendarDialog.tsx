"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  IconButton,
  List,
  ListItem,
  ListItemText,
  MenuItem,
  Select,
  Stack,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import * as CalendarService from "@/services/calendar-service";
import { Calendar, CalendarMember } from "@/types/event";
import ButtonContent from "@/components/ButtonContent";

interface ShareCalendarDialogProps {
  open: boolean;
  calendar: Calendar | null;
  onClose: () => void;
  // Something about the calendar itself changed (it was restricted or opened up)
  onChanged?: () => void;
}

type Level = "view" | "edit";

export default function ShareCalendarDialog({
  open,
  calendar,
  onClose,
  onChanged,
}: ShareCalendarDialogProps) {
  const [members, setMembers] = useState<CalendarMember[]>([]);
  const [email, setEmail] = useState("");
  const [level, setLevel] = useState<Level>("view");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [restricted, setRestricted] = useState(calendar?.is_restricted ?? false);
  const [savingRestriction, setSavingRestriction] = useState(false);

  const calendarId = calendar?.id;
  const isTeam = calendar?.kind === "team";

  const loadMembers = useCallback(async () => {
    if (!calendarId) return;
    const response = await CalendarService.listCalendarMembers(calendarId);
    if (response.code === 200) {
      setMembers((response.data as { members: CalendarMember[] }).members);
    }
  }, [calendarId]);

  // The page mounts this dialog afresh for each calendar, so it starts empty
  useEffect(() => {
    if (!calendarId) return;
    let cancelled = false;
    CalendarService.listCalendarMembers(calendarId).then((response) => {
      if (!cancelled && response.code === 200) {
        setMembers((response.data as { members: CalendarMember[] }).members);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [calendarId]);

  const handleAdd = async () => {
    if (!calendarId || !email.trim()) return;
    setAdding(true);
    setError(null);
    try {
      const response = await CalendarService.shareCalendar(calendarId, email.trim(), level);
      if (response.code !== 200) {
        setError(response.message || "Unable to share this calendar.");
        return;
      }
      setEmail("");
      await loadMembers();
    } finally {
      setAdding(false);
    }
  };

  const handleRestrict = async (value: boolean) => {
    if (!calendarId) return;
    setSavingRestriction(true);
    setError(null);
    try {
      const response = await CalendarService.updateCalendar(calendarId, { is_restricted: value });
      if (response.code !== 200) {
        setError(response.message || "Unable to change who can see this calendar.");
        return;
      }
      setRestricted(value);
      onChanged?.();
    } finally {
      setSavingRestriction(false);
    }
  };

  const handleRemove = async (member: CalendarMember) => {
    if (!calendarId) return;
    const response = await CalendarService.unshareCalendar(calendarId, member.user_id);
    if (response.code === 200) {
      setMembers((current) => current.filter((item) => item.user_id !== member.user_id));
    } else {
      setError(response.message || "Unable to stop sharing.");
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Share “{calendar?.name}”</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2}>
          {error && <Alert severity="error">{error}</Alert>}

          <Typography variant="body2" color="text.secondary">
            {isTeam
              ? "Someone who can view sees this calendar and its bookings. Someone who can edit can also change its name, timezone and breaks. They must already be a member of the workspace."
              : "Someone who can view sees this calendar and its bookings. Someone who can edit can also change its name, timezone, breaks and working hours. Only you can delete it or share it further. They need a Metton account."}
          </Typography>

          {isTeam && (
            <FormControlLabel
              control={
                <Switch
                  checked={restricted}
                  disabled={savingRestriction}
                  onChange={(event) => handleRestrict(event.target.checked)}
                />
              }
              label={
                restricted
                  ? "Restricted: only the people listed below and workspace admins can see it"
                  : "Open: every workspace member can see it"
              }
            />
          )}

          <Stack direction="row" spacing={1}>
            <TextField
              label="Their email address"
              size="small"
              fullWidth
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <Select
              size="small"
              value={level}
              onChange={(event) => setLevel(event.target.value as Level)}
              inputProps={{ "aria-label": "Access level" }}
            >
              <MenuItem value="view">Can view</MenuItem>
              <MenuItem value="edit">Can edit</MenuItem>
            </Select>
            <Button variant="contained" onClick={handleAdd} disabled={adding || !email.trim()}>
              <ButtonContent processing={adding} defaultText="Share" />
            </Button>
          </Stack>

          {members.length === 0 ? (
            <Typography variant="body2" color="text.secondary">
              Not shared with anyone yet.
            </Typography>
          ) : (
            <List dense disablePadding>
              {members.map((member) => (
                <ListItem
                  key={member.user_id}
                  disableGutters
                  secondaryAction={
                    <IconButton
                      edge="end"
                      aria-label={`Stop sharing with ${member.name || member.email}`}
                      onClick={() => handleRemove(member)}
                    >
                      <DeleteOutlineIcon />
                    </IconButton>
                  }
                >
                  <ListItemText
                    primary={member.name || member.email}
                    secondary={`${member.email} · ${member.level === "edit" ? "Can edit" : "Can view"}`}
                  />
                </ListItem>
              ))}
            </List>
          )}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 2 }}>
        <Button onClick={onClose}>Done</Button>
      </DialogActions>
    </Dialog>
  );
}
