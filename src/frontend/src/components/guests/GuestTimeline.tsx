import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  IconButton,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import AttachFileIcon from "@mui/icons-material/AttachFile";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import dayjs from "dayjs";
import * as GuestService from "@/services/guest-service";
import { TimelineItem } from "@/types/guest";

const STATUS_LABEL: Record<string, string> = {
  confirmed: "Confirmed",
  pending: "Pending approval",
  declined: "Declined",
  cancelled: "Cancelled",
};
const STATUS_COLOR: Record<string, "success" | "warning" | "default" | "error"> = {
  confirmed: "success",
  pending: "warning",
  declined: "default",
  cancelled: "error",
};

const readableSize = (bytes: number) =>
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

function Entry({
  item,
  onDownload,
  onDelete,
}: {
  item: TimelineItem;
  onDownload: (item: TimelineItem) => void;
  onDelete: (item: TimelineItem) => void;
}) {
  return (
    <Card variant="outlined" sx={{ p: 2 }} data-testid="timeline-item">
      <Stack direction="row" justifyContent="space-between" spacing={1} alignItems="flex-start">
        <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
          <Typography variant="caption" color="text.secondary" display="block">
            {dayjs(item.at).format("ddd D MMM YYYY, h:mm A")}
          </Typography>
          {item.type === "booking" && (
            <>
              <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
                <Typography variant="subtitle2">{item.title || "Booking"}</Typography>
                <Chip size="small" color={STATUS_COLOR[item.status]} label={STATUS_LABEL[item.status] ?? item.status} />
                <Chip size="small" variant="outlined" label={item.calendar} />
                {item.is_recurring && <Chip size="small" variant="outlined" label="Repeats" />}
                {item.no_show && <Chip size="small" color="warning" label="No-show" />}
              </Stack>
              {item.note && (
                <Typography variant="body2" color="text.secondary">
                  “{item.note}”
                </Typography>
              )}
            </>
          )}
          {item.type === "note" && (
            <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
              {item.body}
            </Typography>
          )}
          {item.type === "file" && (
            <Button size="small" startIcon={<AttachFileIcon />} onClick={() => onDownload(item)} sx={{ textTransform: "none" }}>
              {item.name} ({readableSize(item.size)})
            </Button>
          )}
        </Box>
        {item.type !== "booking" && (
          <IconButton size="small" aria-label={`Delete ${item.type}`} onClick={() => onDelete(item)}>
            <DeleteOutlineIcon fontSize="small" />
          </IconButton>
        )}
      </Stack>
    </Card>
  );
}

export default function GuestTimeline({ guestId }: { guestId: string }) {
  const [items, setItems] = useState<TimelineItem[] | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const response = await GuestService.getTimeline(guestId);
    if (response.code === 200) {
      setItems((response.data as unknown as { items: TimelineItem[] }).items);
    } else {
      setError(response.message || "Not loaded");
    }
  }, [guestId]);

  useEffect(() => {
    load();
  }, [load]);

  // Every change reloads the list, so it always shows what the server holds
  const change = async (call: () => Promise<{ code: number; message: string }>, done?: () => void) => {
    setBusy(true);
    setError(null);
    const response = await call();
    if (response.code < 300) {
      done?.();
      await load();
    } else {
      setError(response.message || "Not saved");
    }
    setBusy(false);
  };

  const attach = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    // Cleared so the same file can be picked again
    event.target.value = "";
    if (file) change(() => GuestService.addFile(guestId, file));
  };

  const download = async (item: TimelineItem) => {
    if (item.type !== "file") return;
    setError(null);
    if (!(await GuestService.downloadFile(guestId, item.id, item.name))) {
      setError("Not downloaded");
    }
  };

  const remove = (item: TimelineItem) =>
    change(() =>
      item.type === "file"
        ? GuestService.deleteFile(guestId, item.id)
        : GuestService.deleteNote(guestId, item.id)
    );

  return (
    <Box>
      <Typography variant="h6" component="h2" sx={{ mb: 1.5 }}>
        Timeline
      </Typography>

      <Stack spacing={1} sx={{ mb: 2 }}>
        <TextField
          label="Note"
          multiline
          minRows={2}
          fullWidth
          size="small"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          slotProps={{ htmlInput: { maxLength: 2000 } }}
        />
        <Stack direction="row" spacing={1} justifyContent="flex-end">
          <Button component="label" variant="outlined" disabled={busy} startIcon={<AttachFileIcon />}>
            Attach file
            <input type="file" hidden onChange={attach} data-testid="file-input" />
          </Button>
          <Button
            variant="contained"
            disabled={busy || !note.trim()}
            onClick={() => change(() => GuestService.addNote(guestId, note), () => setNote(""))}
          >
            Add note
          </Button>
        </Stack>
      </Stack>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      {items?.length === 0 && <Typography color="text.secondary">Nothing yet</Typography>}
      <Stack spacing={1.5}>
        {items?.map((item) => (
          <Entry key={`${item.type}-${item.id}`} item={item} onDownload={download} onDelete={remove} />
        ))}
      </Stack>
    </Box>
  );
}
