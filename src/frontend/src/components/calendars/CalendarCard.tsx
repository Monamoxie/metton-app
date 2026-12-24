"use client";

import { useState } from "react";
import NextLink from "next/link";
import { Box, Button, Card, Chip, Stack, Typography } from "@mui/material";
import { Calendar } from "@/types/event";
import { timezoneLabel } from "@/utils/timezone";

interface CalendarCardProps {
  calendar: Calendar;
  onEdit: (calendar: Calendar) => void;
  onShare: (calendar: Calendar) => void;
  onDelete: (calendar: Calendar) => void;
}

export default function CalendarCard({ calendar, onEdit, onShare, onDelete }: CalendarCardProps) {
  const [copied, setCopied] = useState(false);
  const isPersonal = calendar.kind === "personal";
  const sharedWithYou = isPersonal && !calendar.can_manage_access;

  const copyLink = async () => {
    if (!calendar.booking_url) return;
    await navigator.clipboard.writeText(calendar.booking_url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Card variant="outlined" sx={{ p: 2.5 }} data-testid="calendar-card">
      <Stack spacing={1.5}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
          <Typography variant="h6" component="h2">
            {calendar.name}
          </Typography>
          {calendar.is_default && <Chip size="small" color="primary" label="Default" />}
          {calendar.kind === "team" && <Chip size="small" label={`Team · ${calendar.workspace}`} />}
          {calendar.is_restricted && <Chip size="small" color="warning" label="Restricted" />}
          {sharedWithYou && (
            <Chip
              size="small"
              variant="outlined"
              label={`Shared with you by ${calendar.owner?.name || "its owner"}`}
            />
          )}
        </Stack>

        <Typography variant="body2" color="text.secondary">
          {timezoneLabel(calendar.timezone)}
          {" · "}
          {calendar.buffer_before_minutes || calendar.buffer_after_minutes
            ? `Breaks: ${calendar.buffer_before_minutes} min before, ${calendar.buffer_after_minutes} min after`
            : "No breaks between bookings"}
        </Typography>

        {calendar.booking_url && (
          <Box
            sx={{
              p: 1.5,
              borderRadius: 1,
              bgcolor: "action.hover",
              display: "flex",
              alignItems: "center",
              gap: 1,
              flexWrap: "wrap",
            }}
          >
            <Typography variant="body2" sx={{ flex: 1, minWidth: 200, wordBreak: "break-all" }}>
              {calendar.booking_url}
            </Typography>
            <Button size="small" onClick={copyLink}>
              {copied ? "Copied" : "Copy link"}
            </Button>
            <Button size="small" href={calendar.booking_url} target="_blank" rel="noopener noreferrer">
              Open
            </Button>
          </Box>
        )}

        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          {isPersonal && calendar.can_manage && (
            <Button
              size="small"
              variant="outlined"
              component={NextLink}
              href={`/calendars/${calendar.id}/hours`}
            >
              Working hours
            </Button>
          )}
          {calendar.kind === "team" && (
            <Button
              size="small"
              variant="outlined"
              component={NextLink}
              href={`/calendars/${calendar.id}/team`}
            >
              Team availability
            </Button>
          )}
          {calendar.can_manage && (
            <Button size="small" onClick={() => onEdit(calendar)}>
              Edit
            </Button>
          )}
          {calendar.can_manage_access && (
            <Button size="small" onClick={() => onShare(calendar)}>
              Share
            </Button>
          )}
          {calendar.can_administer && !calendar.is_default && (
            <Button size="small" color="error" onClick={() => onDelete(calendar)}>
              Delete
            </Button>
          )}
        </Stack>
      </Stack>
    </Card>
  );
}
