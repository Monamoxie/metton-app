// FullCalendar styling. Everything reads from src/styles/tokens.css so light/dark follow the theme.
export const EVENT_CALENDAR = {
  "& .fc": {
    "--fc-border-color": "var(--color-border)",
    "--fc-page-bg-color": "var(--color-bg-card)",
    "--fc-neutral-bg-color": "var(--color-bg-elevated)",
    "--fc-today-bg-color": "var(--color-accent-tint)",
    "--fc-now-indicator-color": "var(--highlight)",
    "--fc-highlight-color": "var(--color-accent-tint)",
    "--fc-non-business-color": "var(--color-bg-elevated)",
    fontFamily: "var(--font-body), system-ui, sans-serif",
    fontSize: "0.8125rem",
    color: "var(--color-text-primary)",
  },
  "& .fc-theme-standard td, & .fc-theme-standard th, & .fc-theme-standard .fc-scrollgrid": {
    borderColor: "var(--color-border)",
  },
  "& .fc-scrollgrid": { borderRadius: "var(--radius-md)", overflow: "hidden" },

  // Title and header buttons
  "& .fc-toolbar-title": {
    fontFamily: "var(--font-body), system-ui, sans-serif",
    fontSize: "1.125rem",
    fontWeight: 600,
    letterSpacing: "-0.01em",
  },
  "& .fc .fc-button": {
    background: "transparent",
    color: "var(--color-text-primary)",
    border: "1px solid var(--color-border)",
    borderRadius: "var(--radius-sm)",
    boxShadow: "none",
    textTransform: "none",
    fontWeight: 500,
    padding: "0.35rem 0.7rem",
  },
  "& .fc .fc-button:hover": { background: "var(--color-bg-elevated)", borderColor: "var(--color-text-secondary)" },
  "& .fc .fc-button:focus-visible": { boxShadow: "var(--shadow-brand)", outline: "none" },
  "& .fc .fc-button-primary:not(:disabled).fc-button-active, & .fc .fc-button-primary:not(:disabled):active": {
    background: "var(--color-accent-tint)",
    color: "var(--color-accent-text)",
    borderColor: "var(--color-accent)",
  },
  "& .fc .fc-button:disabled": { opacity: 0.4 },

  // Day headers and hour labels: quiet, small, muted
  "& .fc-col-header-cell": { background: "var(--color-bg-elevated)" },
  "& .fc-col-header-cell-cushion": {
    padding: "8px 4px",
    color: "var(--color-text-secondary)",
    fontWeight: 600,
    fontSize: "0.6875rem",
    letterSpacing: "0.06em",
    textTransform: "uppercase",
  },
  "& .fc-day-today .fc-col-header-cell-cushion": { color: "var(--color-accent-text)" },
  "& .fc-timegrid-slot-label-cushion": { color: "var(--color-text-secondary)", fontSize: "0.6875rem" },
  "& .fc-timegrid-slot": { height: "2.75em" },
  "& .fc-timegrid-slot-minor": { borderTopStyle: "dotted", borderTopColor: "transparent" },
  "& .fc-daygrid-day-number": { color: "var(--color-text-secondary)", fontSize: "0.75rem", padding: "6px 8px" },
  "& .fc-day-today .fc-daygrid-day-number": { color: "var(--color-accent-text)", fontWeight: 700 },

  // Hours you work read as open (the card colour); everything else is a calm tint.
  "& .fc-working-hours": { background: "var(--color-bg-card)", opacity: 1 },
  "& .fc-closed-slot": { background: "var(--color-bg-elevated)" },
  "& .event-closed-slots": {
    color: "var(--color-text-secondary)",
    background: "transparent",
    fontSize: "0.6875rem",
    fontWeight: 500,
    textAlign: "center",
    padding: 2,
  },

  // The booking content draws its own fill, so FullCalendar's event box stays clear
  "& .fc-event": { background: "transparent", border: "none", boxShadow: "none" },
  "& .fc-timegrid-now-indicator-line": { borderWidth: 1.5 },
};
