"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Alert, Box, Button, Stack, Typography } from "@mui/material";
import * as CalendarSyncService from "@/services/calendar-sync-service";
import CircularProgressBox from "@/components/loaders/CircularProgressBox";

interface Connection {
  connected: boolean;
  account_email: string | null;
}

const firstError = (response: { message?: string }) =>
  response.message || "Something went wrong. Please try again.";

// Google sends the person back to this page with ?code=...&state=... (or ?error=...)
export default function CalendarConnectionsCard() {
  const router = useRouter();
  const params = useSearchParams();
  const code = params.get("code");
  const state = params.get("state");
  const googleError = params.get("error");

  const [connection, setConnection] = useState<Connection | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const finishing = useRef(false);

  const load = useCallback(async () => {
    const response = await CalendarSyncService.getGoogleConnection();
    if (response.code === 200) {
      setConnection(response.data);
    } else {
      setError(firstError(response));
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (googleError) {
      setError("Google did not connect your calendar. You can try again.");
      router.replace("/identity/user/calendar-connections");
    }
    if (code && state) {
      // The code works once, so guard against React running this effect twice
      if (finishing.current) return;
      finishing.current = true;
      (async () => {
        const response = await CalendarSyncService.finishGoogleConnect(code, state);
        if (response.code === 200) {
          setNotice("Google Calendar connected.");
        } else {
          setError(firstError(response));
        }
        router.replace("/identity/user/calendar-connections");
        await load();
      })();
      return;
    }
    load();
  }, [code, state, googleError, load, router]);

  const connect = async () => {
    setBusy(true);
    setError(null);
    const response = await CalendarSyncService.startGoogleConnect();
    if (response.code === 200) {
      window.location.assign(response.data.authorization_url);
      return;
    }
    setError(firstError(response));
    setBusy(false);
  };

  const disconnect = async () => {
    setBusy(true);
    setError(null);
    const response = await CalendarSyncService.disconnectGoogle();
    if (response.code === 200) {
      setNotice("Google Calendar disconnected.");
      setConnection({ connected: false, account_email: null });
    } else {
      setError(firstError(response));
    }
    setBusy(false);
  };

  if (loading) return <CircularProgressBox />;

  return (
    <Box sx={{ p: 3 }}>
      <Typography variant="h5" gutterBottom>
        Calendar connections
      </Typography>
      <Stack spacing={2}>
        {error && <Alert severity="error">{error}</Alert>}
        {notice && <Alert severity="success">{notice}</Alert>}
        <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={2}>
          <Box>
            <Typography variant="subtitle1">Google Calendar</Typography>
            <Typography variant="body2" color="text.secondary">
              {connection?.connected
                ? `Connected as ${connection.account_email}`
                : "Not connected"}
            </Typography>
          </Box>
          {connection?.connected ? (
            <Button variant="outlined" color="error" disabled={busy} onClick={disconnect}>
              Disconnect
            </Button>
          ) : (
            <Button variant="contained" disabled={busy} onClick={connect}>
              Connect Google Calendar
            </Button>
          )}
        </Stack>
      </Stack>
    </Box>
  );
}
