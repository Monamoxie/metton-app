import { describe, it, expect } from "vitest";
import { detectTimezone, inTimezone, listTimezones, timezoneLabel } from "./timezone";

describe("timezone helpers", () => {
  it("shows a UTC timestamp in another timezone", () => {
    expect(inTimezone("2030-01-07T12:00:00Z", "Asia/Kolkata").format("HH:mm")).toBe("17:30");
    expect(inTimezone("2030-01-07T12:00:00Z", "America/New_York").format("HH:mm")).toBe("07:00");
  });

  it("can roll the date over when the zone is far enough ahead", () => {
    expect(inTimezone("2030-01-07T20:00:00Z", "Asia/Tokyo").format("YYYY-MM-DD")).toBe("2030-01-08");
  });

  it("labels a zone with its name and offset", () => {
    expect(timezoneLabel("Asia/Kolkata")).toBe("Asia/Kolkata (GMT+05:30)");
    expect(timezoneLabel("America/Port_of_Spain")).toContain("Port of Spain");
  });

  it("always offers the visitor's own timezone", () => {
    expect(listTimezones()).toContain(detectTimezone());
  });
});
