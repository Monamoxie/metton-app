import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import WidgetKeysPage from "./WidgetKeysPage";

const service = vi.hoisted(() => ({
  listWidgetKeys: vi.fn(),
  createWidgetKey: vi.fn(),
  updateWidgetKey: vi.fn(),
  regenerateWidgetKey: vi.fn(),
  deleteWidgetKey: vi.fn(),
  listCalendars: vi.fn(),
}));

vi.mock("@/services/widget-service", () => ({
  listWidgetKeys: service.listWidgetKeys,
  createWidgetKey: service.createWidgetKey,
  updateWidgetKey: service.updateWidgetKey,
  regenerateWidgetKey: service.regenerateWidgetKey,
  deleteWidgetKey: service.deleteWidgetKey,
}));
vi.mock("@/services/calendar-service", () => ({ listCalendars: service.listCalendars }));

const options = {
  mode: "inline", theme: "auto", color: "#0E7C6D", radius: 8, font: "inherit",
  button_text: "Book a time", duration: 30, calendar: "",
};
const widgetKey = (over: object = {}) => ({
  id: "k1", name: "Main site", key: "wk_first", allowed_origins: ["https://shop.example.com"],
  options, created_at: "2030-01-01T00:00:00Z", last_used_at: null, revoked_at: null, ...over,
});
const ok = (data: object, code = 200) => ({ code, data, message: "ok", errors: null });

beforeEach(() => {
  vi.clearAllMocks();
  service.listWidgetKeys.mockResolvedValue(ok({ keys: [widgetKey()] }));
  service.listCalendars.mockResolvedValue(
    ok({
      calendars: [
        { id: "c1", name: "Mine", kind: "personal", can_administer: true },
        { id: "c2", name: "Team", kind: "team", can_administer: true },
        { id: "c3", name: "Shared with me", kind: "personal", can_administer: false },
      ],
    })
  );
  // the preview loads the real script; nothing here needs it
  vi.spyOn(document.head, "appendChild").mockImplementation((node) => node);
});

describe("WidgetKeysPage", () => {
  it("lists keys and shows the snippet for the selected one", async () => {
    render(<WidgetKeysPage />);
    expect(await screen.findByRole("button", { name: /Main site/ })).toBeInTheDocument();
    expect(screen.getByLabelText("Snippet").textContent).toContain('<metton-booking widget-key="wk_first"></metton-booking>');
    expect(screen.getByLabelText("Snippet").textContent).toContain("/widget.js");
    expect(screen.getByText("Not used yet")).toBeInTheDocument();
    expect(screen.getByLabelText("Approved websites")).toHaveValue("https://shop.example.com");
  });

  it("explains the empty state", async () => {
    service.listWidgetKeys.mockResolvedValue(ok({ keys: [] }));
    render(<WidgetKeysPage />);
    expect(await screen.findByText(/No widget keys yet/)).toBeInTheDocument();
  });

  it("makes a new key and selects it", async () => {
    service.createWidgetKey.mockResolvedValue(ok({ key: widgetKey({ id: "k2", name: "Widget 2", key: "wk_second" }) }, 201));
    render(<WidgetKeysPage />);
    await userEvent.click(await screen.findByRole("button", { name: "New widget key" }));
    await waitFor(() => expect(screen.getByLabelText("Snippet").textContent).toContain("wk_second"));
    expect(service.createWidgetKey).toHaveBeenCalledWith({ name: "Widget 2" });
  });

  it("shows why a new key could not be made", async () => {
    service.createWidgetKey.mockResolvedValue({ code: 422, data: null, errors: {}, message: "You can have at most 10 active widget keys. Turn one off first." });
    render(<WidgetKeysPage />);
    await userEvent.click(await screen.findByRole("button", { name: "New widget key" }));
    expect(await screen.findByText(/at most 10 active widget keys/)).toBeInTheDocument();
  });

  it("saves the name, websites and options, and offers only own personal calendars", async () => {
    service.updateWidgetKey.mockResolvedValue(ok({ key: widgetKey({ name: "Shop" }) }));
    render(<WidgetKeysPage />);
    const name = await screen.findByLabelText("Name");
    await userEvent.clear(name);
    await userEvent.click(name);
    await userEvent.paste("Shop");
    const websites = screen.getByLabelText("Approved websites");
    await userEvent.click(websites);
    await userEvent.keyboard("{Control>}{End}{/Control}");
    await userEvent.paste("\nhttps://www.example.com");

    await userEvent.click(screen.getByRole("combobox", { name: "Book on" }));
    const choices = within(screen.getByRole("listbox")).getAllByRole("option").map((o) => o.textContent);
    expect(choices).toEqual(["My default calendar", "Mine"]);
    await userEvent.click(screen.getByRole("option", { name: "Mine" }));

    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(service.updateWidgetKey).toHaveBeenCalled());
    expect(service.updateWidgetKey).toHaveBeenCalledWith("k1", {
      name: "Shop",
      allowed_origins: ["https://shop.example.com", "https://www.example.com"],
      options: { ...options, calendar: "c1" },
    });
    expect(await screen.findByText(/Saved/)).toBeInTheDocument();
  }, 20000);

  it("sends no calendar when the default is chosen", async () => {
    service.updateWidgetKey.mockResolvedValue(ok({ key: widgetKey() }));
    render(<WidgetKeysPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Save" }));
    await waitFor(() => expect(service.updateWidgetKey).toHaveBeenCalled());
    expect(service.updateWidgetKey.mock.calls[0][1].options.calendar).toBeNull();
  });

  it("shows a bad website message from the server", async () => {
    service.updateWidgetKey.mockResolvedValue({
      code: 422, data: null, message: "bad", errors: { allowed_origins: { 0: ["'x' is not a valid website address."] } },
    });
    render(<WidgetKeysPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Save" }));
    expect(await screen.findByText(/not a valid website address/)).toBeInTheDocument();
  });

  it("makes a new key text only after confirming, and shows the new snippet", async () => {
    service.regenerateWidgetKey.mockResolvedValue(ok({ key: widgetKey({ key: "wk_renewed" }) }));
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(<WidgetKeysPage />);
    const button = await screen.findByRole("button", { name: "Make a new key" });
    await userEvent.click(button);
    expect(service.regenerateWidgetKey).not.toHaveBeenCalled();
    await userEvent.click(button);
    await waitFor(() => expect(screen.getByLabelText("Snippet").textContent).toContain("wk_renewed"));
    expect(confirm).toHaveBeenCalledTimes(2);
  });

  it("turns a widget off after confirming and removes it from the list", async () => {
    service.deleteWidgetKey.mockResolvedValue(ok({}));
    vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<WidgetKeysPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Turn this widget off" }));
    expect(await screen.findByText(/No widget keys yet/)).toBeInTheDocument();
    expect(service.deleteWidgetKey).toHaveBeenCalledWith("k1");
  });

  it("builds the real widget element for the preview", async () => {
    render(<WidgetKeysPage />);
    const preview = await screen.findByTestId("widget-preview");
    const element = preview.querySelector("metton-booking")!;
    expect(element.getAttribute("widget-key")).toBe("wk_first");
    expect(element.getAttribute("color")).toBe("#0E7C6D");
  });
});
