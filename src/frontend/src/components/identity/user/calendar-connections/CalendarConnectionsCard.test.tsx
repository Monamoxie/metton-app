import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CalendarConnectionsCard from "./CalendarConnectionsCard";
import * as CalendarSyncService from "@/services/calendar-sync-service";

vi.mock("@/services/calendar-sync-service");

const replace = vi.fn();
// Next hands out the same router object on every render, so the mock must too
const router = { replace };
let query = new URLSearchParams();
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  useSearchParams: () => query,
}));

const ok = (data: unknown) => ({ code: 200, message: "", errors: null, data }) as any;
const fail = (message: string) => ({ code: 400, message, errors: {}, data: null }) as any;

describe("CalendarConnectionsCard", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    query = new URLSearchParams();
  });

  it("offers to connect when Google Calendar is not connected", async () => {
    vi.mocked(CalendarSyncService.getGoogleConnection).mockResolvedValue(
      ok({ connected: false, account_email: null })
    );
    render(<CalendarConnectionsCard />);
    expect(await screen.findByText("Not connected")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Connect Google Calendar" })).toBeInTheDocument();
  });

  it("shows the connected account and disconnects it", async () => {
    vi.mocked(CalendarSyncService.getGoogleConnection).mockResolvedValue(
      ok({ connected: true, account_email: "me@gmail.com" })
    );
    vi.mocked(CalendarSyncService.disconnectGoogle).mockResolvedValue(ok({}));
    render(<CalendarConnectionsCard />);

    expect(await screen.findByText("Connected as me@gmail.com")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Disconnect" }));

    expect(await screen.findByText("Not connected")).toBeInTheDocument();
    expect(screen.getByText("Google Calendar disconnected.")).toBeInTheDocument();
  });

  it("finishes the connection when Google sends the person back with a code", async () => {
    query = new URLSearchParams("code=abc&state=xyz");
    vi.mocked(CalendarSyncService.finishGoogleConnect).mockResolvedValue(ok({ connected: true }));
    vi.mocked(CalendarSyncService.getGoogleConnection).mockResolvedValue(
      ok({ connected: true, account_email: "me@gmail.com" })
    );
    render(<CalendarConnectionsCard />);

    expect(await screen.findByText("Connected as me@gmail.com")).toBeInTheDocument();
    expect(CalendarSyncService.finishGoogleConnect).toHaveBeenCalledWith("abc", "xyz");
    expect(CalendarSyncService.finishGoogleConnect).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Google Calendar connected.")).toBeInTheDocument();
    expect(replace).toHaveBeenCalledWith("/identity/user/calendar-connections");
  });

  it("says so when the server refuses the connection", async () => {
    query = new URLSearchParams("code=abc&state=bad");
    vi.mocked(CalendarSyncService.finishGoogleConnect).mockResolvedValue(fail("The state is invalid"));
    vi.mocked(CalendarSyncService.getGoogleConnection).mockResolvedValue(
      ok({ connected: false, account_email: null })
    );
    render(<CalendarConnectionsCard />);
    expect(await screen.findByText("The state is invalid")).toBeInTheDocument();
  });

  it("explains when the person said no at Google", async () => {
    query = new URLSearchParams("error=access_denied");
    vi.mocked(CalendarSyncService.getGoogleConnection).mockResolvedValue(
      ok({ connected: false, account_email: null })
    );
    render(<CalendarConnectionsCard />);
    await waitFor(() =>
      expect(screen.getByText(/Google did not connect your calendar/)).toBeInTheDocument()
    );
    expect(CalendarSyncService.finishGoogleConnect).not.toHaveBeenCalled();
  });
});
