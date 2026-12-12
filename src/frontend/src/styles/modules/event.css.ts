import { Theme, SystemStyleObject } from "@mui/system";

export const EVENT_CALENDAR = {
  "& .fc-working-hours": {
    background: "rgba(46, 125, 50, 0.10)",
  },
  // The booking content draws its own fill, so FullCalendar's event box stays clear
  "& .fc-event": { background: "transparent", border: "none", boxShadow: "none" },
  "& .event-closed-slots": {
    color: "#fff",
    background: "#f44336",
    opacity: 0.8,
    fontWeight: "bold",
    fontSize: "0.8em",
    textAlign: "center",
    borderRadius: 4,
    padding: 2,
  },
};
