import dayjs from "dayjs";
import utc from "dayjs/plugin/utc";
import timezone from "dayjs/plugin/timezone";

dayjs.extend(utc);
dayjs.extend(timezone);

/** The visitor's own IANA timezone, as reported by their browser. */
export const detectTimezone = (): string => {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
};

/** An ISO timestamp (UTC or offset) as a dayjs value in the given IANA timezone. */
export const inTimezone = (iso: string, tz: string) => dayjs(iso).tz(tz);

/** Every timezone the browser knows, with the visitor's own always in the list. */
export const listTimezones = (): string[] => {
  const supportedValuesOf = (
    Intl as unknown as { supportedValuesOf?: (key: string) => string[] }
  ).supportedValuesOf;
  const zones = typeof supportedValuesOf === "function" ? supportedValuesOf("timeZone") : [];
  const detected = detectTimezone();
  return zones.includes(detected) ? zones : [detected, ...zones];
};

/** "Europe/London (GMT+00:00)": the name plus today's offset, so the guest can sanity-check it. */
export const timezoneLabel = (tz: string): string =>
  `${tz.replace(/_/g, " ")} (GMT${dayjs().tz(tz).format("Z")})`;
