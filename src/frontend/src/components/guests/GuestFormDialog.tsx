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
} from "@mui/material";
import * as GuestService from "@/services/guest-service";
import { Guest } from "@/types/guest";

interface GuestFormDialogProps {
  /** null adds a new guest */
  guest: Guest | null;
  tags: string[];
  onClose: () => void;
  onSaved: (guest: Guest) => void;
}

/** Mounted only while open, so every opening starts from the guest's current details. */
export default function GuestFormDialog({ guest, tags, onClose, onSaved }: GuestFormDialogProps) {
  const [email, setEmail] = useState(guest?.email ?? "");
  const [name, setName] = useState(guest?.name ?? "");
  const [phone, setPhone] = useState(guest?.phone ?? "");
  const [company, setCompany] = useState(guest?.company ?? "");
  const [chosen, setChosen] = useState<string[]>(guest?.tags ?? []);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const details = { name, phone, company, tags: chosen };
    const response = guest
      ? await GuestService.updateGuest(guest.id, details)
      : await GuestService.addGuest({ ...details, email });
    if (response.code < 300) {
      onSaved((response.data as unknown as { guest: Guest }).guest);
    } else {
      setError(response.message || "Not saved");
      setSaving(false);
    }
  };

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <form onSubmit={save}>
        <DialogTitle>{guest ? "Edit guest" : "Add guest"}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}
            <TextField
              label="Email"
              type="email"
              required
              disabled={Boolean(guest)}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              size="small"
            />
            <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} size="small" />
            <TextField label="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} size="small" />
            <TextField label="Company" value={company} onChange={(e) => setCompany(e.target.value)} size="small" />
            <Autocomplete
              multiple
              freeSolo
              autoSelect
              options={tags}
              value={chosen}
              onChange={(_, value) =>
                setChosen(Array.from(new Set(value.map((tag) => tag.trim().slice(0, 30)).filter(Boolean))))
              }
              renderInput={(params) => <TextField {...params} label="Tags" size="small" />}
            />
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained" disabled={saving}>
            Save
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
