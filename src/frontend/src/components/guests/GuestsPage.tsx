"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  Container,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import dayjs from "dayjs";
import * as GuestService from "@/services/guest-service";
import { Guest, GuestPage, GuestSort } from "@/types/guest";
import GuestFormDialog from "./GuestFormDialog";

const PAGE_SIZE = 20;
const TYPING_PAUSE_MS = 300;

const SORT_LABEL: Record<GuestSort, string> = {
  recent: "Last booking",
  name: "Name",
  bookings: "Most bookings",
};

function GuestRow({ guest }: { guest: Guest }) {
  return (
    <Card variant="outlined" data-testid="guest-row">
      <Box
        component={Link}
        href={`/guests/${guest.id}`}
        sx={{
          display: "flex",
          flexDirection: { xs: "column", sm: "row" },
          justifyContent: "space-between",
          gap: 1,
          p: 2,
          color: "inherit",
          textDecoration: "none",
          "&:hover": { backgroundColor: "action.hover" },
        }}
      >
        <Box sx={{ minWidth: 0 }}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
            <Typography variant="subtitle1" fontWeight={600}>
              {guest.name || guest.email}
            </Typography>
            {guest.tags.map((tag) => (
              <Chip key={tag} size="small" variant="outlined" label={tag} />
            ))}
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
            {[guest.name && guest.email, guest.company].filter(Boolean).join(" · ")}
          </Typography>
        </Box>
        <Box sx={{ textAlign: { sm: "right" }, flexShrink: 0 }}>
          <Typography variant="body2">
            {guest.booking_count} {guest.booking_count === 1 ? "booking" : "bookings"}
          </Typography>
          {guest.no_show_count > 0 && (
            <Typography variant="body2" sx={{ color: "warning.main" }}>
              {guest.no_show_count} {guest.no_show_count === 1 ? "no-show" : "no-shows"}
            </Typography>
          )}
          {guest.last_booking_at && (
            <Typography variant="body2" color="text.secondary">
              Last {dayjs(guest.last_booking_at).format("D MMM YYYY")}
            </Typography>
          )}
        </Box>
      </Box>
    </Card>
  );
}

export default function GuestsPage() {
  const [text, setText] = useState("");
  const [tag, setTag] = useState("");
  const [sort, setSort] = useState<GuestSort>("recent");
  const [guests, setGuests] = useState<Guest[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [noShowRate, setNoShowRate] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  // Only the newest request may write its answer
  const latest = useRef(0);
  const query = text.trim();

  const load = async (offset: number) => {
    const ticket = ++latest.current;
    setLoading(true);
    setError(null);
    const response = await GuestService.listGuests({
      q: query || undefined,
      tag: tag || undefined,
      sort,
      limit: PAGE_SIZE,
      offset,
    });
    if (ticket !== latest.current) return;

    if (response.code === 200) {
      const page = response.data as unknown as GuestPage;
      setGuests((current) => (offset === 0 ? page.guests : [...current, ...page.guests]));
      setTotal(page.total);
      setTags(page.tags);
      setNoShowRate(page.no_show_rate);
    } else {
      setError(response.message || "Not loaded");
    }
    setLoading(false);
  };

  useEffect(() => {
    const timer = setTimeout(() => load(0), query ? TYPING_PAUSE_MS : 0);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, tag, sort]);

  return (
    <Container sx={{ py: 4 }}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 3 }}>
        <Stack direction="row" spacing={1.5} alignItems="center">
          <Typography variant="h5" component="h1" fontWeight={700}>
            Guests
          </Typography>
          {noShowRate !== null && <Chip size="small" variant="outlined" label={`No-show rate ${noShowRate}%`} />}
        </Stack>
        <Button variant="contained" onClick={() => setAdding(true)}>
          Add guest
        </Button>
      </Stack>

      <Stack direction={{ xs: "column", md: "row" }} spacing={2} sx={{ mb: 3 }}>
        <TextField label="Search" size="small" fullWidth value={text} onChange={(e) => setText(e.target.value)} />
        {tags.length > 0 && (
          <TextField select label="Tag" size="small" sx={{ minWidth: 180 }} value={tag} onChange={(e) => setTag(e.target.value)}>
            <MenuItem value="">All tags</MenuItem>
            {tags.map((name) => (
              <MenuItem key={name} value={name}>
                {name}
              </MenuItem>
            ))}
          </TextField>
        )}
        <TextField select label="Sort" size="small" sx={{ minWidth: 180 }} value={sort} onChange={(e) => setSort(e.target.value as GuestSort)}>
          {Object.entries(SORT_LABEL).map(([value, label]) => (
            <MenuItem key={value} value={value}>
              {label}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      {!loading && !error && guests.length === 0 && (
        <Typography color="text.secondary">No guests</Typography>
      )}

      <Stack spacing={1.5}>
        {guests.map((guest) => (
          <GuestRow key={guest.id} guest={guest} />
        ))}
      </Stack>

      {guests.length < total && !loading && (
        <Box sx={{ mt: 2 }}>
          <Button variant="outlined" onClick={() => load(guests.length)}>
            Show more
          </Button>
        </Box>
      )}

      {adding && (
        <GuestFormDialog
          guest={null}
          tags={tags}
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            load(0);
          }}
        />
      )}
    </Container>
  );
}
