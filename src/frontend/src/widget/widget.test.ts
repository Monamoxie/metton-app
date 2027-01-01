import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

// The widget is a plain script in public/ that defines the <metton-booking> element.
beforeAll(async () => {
  // @ts-ignore - plain JavaScript file, no types
  await import("../../public/widget.js");
});

const API = "https://api.test/api/v1";

const inDays = (days: number, hour = 10) => {
  const d = new Date(Date.now() + days * 86400000);
  d.setUTCHours(hour, 0, 0, 0);
  return d;
};
const slot = (days: number, hour: number) => ({
  start: inDays(days, hour).toISOString(),
  end: new Date(inDays(days, hour).getTime() + 30 * 60000).toISOString(),
});

type Reply = { status: number; body: unknown };
let replies: Record<string, Reply | ((init?: RequestInit) => Reply)>;
let calls: { url: string; init?: RequestInit }[];

const envelope = (data: unknown, extra: object = {}) => ({ message: "ok", data, errors: null, code: 200, ...extra });
const config = (over: object = {}) =>
  envelope({
    profile: { name: "Ada Host" },
    options: { mode: "inline", theme: "light", color: "#112233", radius: 8, font: "inherit", button_text: "Book a time", duration: 30 },
    ...over,
  });

beforeEach(() => {
  calls = [];
  replies = {
    "/config/": { status: 200, body: config() },
    "/slots/": { status: 200, body: envelope({ slots: [slot(2, 9), slot(2, 10), slot(3, 9)] }) },
    "/book/": { status: 201, body: envelope({ booking: {} }, { code: 201 }) },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, init });
      const path = Object.keys(replies).find((p) => url.includes(`/widget/wk_test${p}`));
      const reply = path ? replies[path] : { status: 404, body: {} };
      const { status, body } = typeof reply === "function" ? reply(init) : reply;
      return { status, json: async () => body } as Response;
    })
  );
});

afterEach(() => {
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const mount = async (attrs: Record<string, string> = {}) => {
  const el = document.createElement("metton-booking");
  el.setAttribute("widget-key", "wk_test");
  el.setAttribute("api", API);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  document.body.appendChild(el);
  return el;
};
const shadow = (el: Element) => el.shadowRoot as ShadowRoot;
const click = (el: Element, selector: string, index = 0) =>
  (shadow(el).querySelectorAll(selector)[index] as HTMLElement).click();
const ready = (el: Element) => vi.waitFor(() => expect(shadow(el).querySelector(".chip")).not.toBeNull());
const typeInto = (el: Element, field: string, value: string) => {
  const input = shadow(el).querySelector(`[data-field=${field}]`) as HTMLInputElement;
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
};
const fillAndSubmit = async (el: Element) => {
  click(el, ".time");
  typeInto(el, "name", "Guest One");
  typeInto(el, "email", "guest@example.com");
  (shadow(el).querySelector("form") as HTMLFormElement).dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
};

describe("<metton-booking>", () => {
  it("shows the host, the days and the times", async () => {
    const el = await mount();
    await ready(el);
    expect(shadow(el).textContent).toContain("Book time with Ada Host");
    expect(shadow(el).querySelectorAll(".chip").length).toBe(2);
    expect(shadow(el).querySelectorAll(".time").length).toBe(2);
    expect(calls[1].url).toContain("duration=30");
  });

  it("books the chosen time and announces it", async () => {
    const el = await mount();
    const booked = vi.fn();
    el.addEventListener("metton:booked", booked);
    await ready(el);
    await fillAndSubmit(el);
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("You're booked"));

    const post = calls.find((c) => c.url.includes("/book/"))!;
    expect(post.init?.method).toBe("POST");
    const body = JSON.parse(post.init!.body as string);
    expect(body).toMatchObject({ email: "guest@example.com", title: "Guest One" });
    expect(body.start_date).toMatch(/^\d{4}-\d\d-\d\d$/);
    expect(body.start_time).toMatch(/^\d\d:\d\d:\d\d$/);
    expect(body.user_timezone).toBe(Intl.DateTimeFormat().resolvedOptions().timeZone);
    expect(shadow(el).textContent).toContain("guest@example.com");
    expect(booked).toHaveBeenCalledTimes(1);
  });

  it("asks for the times again after a booking, so the booked time is not offered twice", async () => {
    const el = await mount();
    await ready(el);
    await fillAndSubmit(el);
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("You're booked"));
    const slotCalls = () => calls.filter((c) => c.url.includes("/slots/")).length;
    const before = slotCalls();

    replies["/slots/"] = { status: 200, body: envelope({ slots: [slot(3, 9)] }) };
    click(el, "[data-action=again]");
    await vi.waitFor(() => expect(slotCalls()).toBe(before + 1));
    await ready(el);
    expect(shadow(el).querySelectorAll(".chip").length).toBe(1);
  });

  it("shows a field error under the email", async () => {
    replies["/book/"] = { status: 422, body: { message: "bad", data: null, errors: { email: ["Enter a valid email address."] }, code: 422 } };
    const el = await mount();
    await ready(el);
    await fillAndSubmit(el);
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("Enter a valid email address."));
    expect((shadow(el).querySelector("[data-field=email]") as HTMLInputElement).value).toBe("guest@example.com");
  });

  it("sends the visitor back to choose again when the time was just taken", async () => {
    replies["/book/"] = { status: 422, body: { message: "This time slot is no longer available. Please choose another time.", data: null, errors: {}, code: 422 } };
    const el = await mount();
    await ready(el);
    await fillAndSubmit(el);
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("no longer available"));
    expect(shadow(el).querySelector(".time")).not.toBeNull();
  });

  it("explains a website that is not approved", async () => {
    replies["/config/"] = { status: 403, body: {} };
    const el = await mount();
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("not approved"));
  });

  it("explains a switched-off key", async () => {
    replies["/config/"] = { status: 404, body: {} };
    const el = await mount();
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("switched off"));
  });

  it("says so when there are no free times", async () => {
    replies["/slots/"] = { status: 200, body: envelope({ slots: [] }) };
    const el = await mount();
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("no free times"));
  });

  it("asks the visitor to wait when rate-limited", async () => {
    replies["/book/"] = { status: 429, body: {} };
    const el = await mount();
    await ready(el);
    await fillAndSubmit(el);
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("Too many attempts"));
  });

  it("never lets host text become markup", async () => {
    replies["/config/"] = { status: 200, body: config({ profile: { name: "<img src=x onerror=alert(1)>" } }) };
    const el = await mount();
    await ready(el);
    expect(shadow(el).querySelector("img")).toBeNull();
    expect(shadow(el).textContent).toContain("<img src=x");
  });

  it("uses the saved look, and an attribute overrides it", async () => {
    const saved = await mount();
    await ready(saved);
    expect(shadow(saved).querySelector("style")!.textContent).toContain("--mb-accent:#112233");

    const overridden = await mount({ color: "#ff0000", radius: "20" });
    await ready(overridden);
    const css = shadow(overridden).querySelector("style")!.textContent!;
    expect(css).toContain("--mb-accent:#ff0000");
    expect(css).toContain("--mb-radius:20px");
  });

  it("ignores a colour that is not a hex code", async () => {
    const el = await mount({ color: "red;} body{display:none" });
    await ready(el);
    expect(shadow(el).querySelector("style")!.textContent).toContain("--mb-accent:#0E7C6D");
  });

  it("popup mode shows a button, opens a dialog, and closes on Escape", async () => {
    const el = await mount({ mode: "popup", "button-text": "Reserve now" });
    await vi.waitFor(() => expect(shadow(el).querySelector(".trigger")).not.toBeNull());
    expect(shadow(el).querySelector(".trigger")!.textContent).toBe("Reserve now");
    expect(shadow(el).querySelector("[role=dialog]")).toBeNull();

    click(el, ".trigger");
    expect(shadow(el).querySelector("[role=dialog]")).not.toBeNull();
    expect(shadow(el).querySelectorAll(".time").length).toBe(2);

    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    expect(shadow(el).querySelector("[role=dialog]")).toBeNull();
  });

  it("redraws when a look attribute changes, without asking Metton again", async () => {
    const el = await mount();
    await ready(el);
    const before = calls.length;
    el.setAttribute("color", "#00ff00");
    expect(shadow(el).querySelector("style")!.textContent).toContain("--mb-accent:#00ff00");
    expect(calls.length).toBe(before);
  });

  it("asks Metton again when the key changes", async () => {
    const el = await mount();
    await ready(el);
    const before = calls.length;
    el.setAttribute("widget-key", "wk_test");
    expect(calls.length).toBe(before);
    el.setAttribute("duration", "45");
    await vi.waitFor(() => expect(calls.some((c, i) => i >= before && c.url.includes("duration=45"))).toBe(true));
  });

  it("fails clearly without a key", async () => {
    const el = document.createElement("metton-booking");
    document.body.appendChild(el);
    await vi.waitFor(() => expect(shadow(el).textContent).toContain("no key"));
  });
});
