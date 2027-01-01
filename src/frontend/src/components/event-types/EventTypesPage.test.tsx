import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import * as EventTypeService from "@/services/event-type-service";
import EventTypesPage from "./EventTypesPage";

vi.mock("@/services/event-type-service");

const ok = (data: unknown, code = 200) => ({ code, data, message: "", errors: null }) as never;

const intro = {
  id: "t1",
  name: "Intro",
  duration_minutes: 30,
  description: "",
  is_active: true,
  booking_url: "http://localhost:3200/meet/abc?type=t1",
};

describe("EventTypesPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(EventTypeService.listEventTypes).mockResolvedValue(ok({ event_types: [intro] }));
  });

  it("copies a type's booking link", async () => {
    const user = userEvent.setup();
    render(<EventTypesPage />);

    await user.click(await screen.findByRole("button", { name: "Copy link" }));

    expect(await navigator.clipboard.readText()).toBe(intro.booking_url);
    expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("creates a type", async () => {
    vi.mocked(EventTypeService.createEventType).mockResolvedValue(ok({}, 201));
    const user = userEvent.setup();
    render(<EventTypesPage />);

    await user.click(await screen.findByRole("button", { name: "New" }));
    await user.type(screen.getByLabelText("Name"), "Coaching");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(EventTypeService.createEventType).toHaveBeenCalledWith({
      name: "Coaching",
      duration_minutes: 30,
      description: "",
      is_active: true,
    });
    await waitFor(() => expect(EventTypeService.listEventTypes).toHaveBeenCalledTimes(2));
  });
});
