/*!
 * Metton booking widget.
 *
 *   <script src="https://YOUR-METTON/widget.js" data-api="https://YOUR-API/api/v1"></script>
 *   <metton-booking widget-key="wk_..."></metton-booking>
 *
 * One file, no framework, no build step. The form is drawn inside a shadow DOM, so the
 * host website's styles can't break it. The look comes from the options saved in the
 * Metton dashboard; an attribute on the element overrides one of them for that page:
 *   mode (inline | popup), theme (auto | light | dark), color (#rrggbb), radius (0-24),
 *   font (inherit | system | serif), button-text, duration (minutes), api.
 * When a visitor books, the element fires a `metton:booked` event.
 */
(function () {
  "use strict";
  if (!window.customElements || window.customElements.get("metton-booking")) return;

  var SCRIPT = document.currentScript;
  var SCRIPT_API = SCRIPT && SCRIPT.getAttribute("data-api");
  var DAYS_AHEAD = 30;
  var FONTS = {
    inherit: "inherit",
    system: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    serif: "Georgia, 'Times New Roman', serif",
  };
  var OPTION_ATTRIBUTES = {
    mode: "mode", theme: "theme", color: "color", radius: "radius",
    font: "font", button_text: "button-text", duration: "duration",
  };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  // "2030-07-01" and "09:00:00" as the visitor's clock shows them (what the booking call expects)
  function dateIn(date, tz) {
    return new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit" }).format(date);
  }
  function timeIn(date, tz) {
    return new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).format(date);
  }
  function shortTime(date, tz) {
    return new Intl.DateTimeFormat(undefined, { timeZone: tz, hour: "numeric", minute: "2-digit" }).format(date);
  }
  function longDay(date, tz) {
    return new Intl.DateTimeFormat(undefined, { timeZone: tz, weekday: "long", month: "long", day: "numeric" }).format(date);
  }
  function chipParts(date, tz) {
    var weekday = new Intl.DateTimeFormat(undefined, { timeZone: tz, weekday: "short" }).format(date);
    var day = new Intl.DateTimeFormat(undefined, { timeZone: tz, day: "numeric", month: "short" }).format(date);
    return { weekday: weekday, day: day };
  }

  var STYLE = [
    ":host{display:block;font-family:var(--mb-font);color:var(--mb-fg);line-height:1.4}",
    ":host([hidden]){display:none}",
    "*{box-sizing:border-box;font-family:inherit}",
    ".panel{background:var(--mb-bg);color:var(--mb-fg);border:1px solid var(--mb-border);border-radius:var(--mb-radius);padding:20px;max-width:560px}",
    "h2{margin:0 0 4px;font-size:1.15rem}",
    ".sub{margin:0 0 16px;color:var(--mb-muted);font-size:.9rem}",
    ".chips,.times{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px}",
    "button{cursor:pointer;font-size:.95rem}",
    ".chip,.time{background:transparent;color:var(--mb-fg);border:1px solid var(--mb-border);border-radius:calc(var(--mb-radius) * .75);padding:8px 12px}",
    ".chip{display:flex;flex-direction:column;align-items:center;min-width:64px}",
    ".chip small{color:var(--mb-muted)}",
    ".chip[aria-pressed=true],.time[aria-pressed=true]{background:var(--mb-accent);border-color:var(--mb-accent);color:var(--mb-on-accent)}",
    ".chip[aria-pressed=true] small{color:inherit}",
    ".primary{background:var(--mb-accent);color:var(--mb-on-accent);border:0;border-radius:var(--mb-radius);padding:10px 18px;font-weight:600}",
    ".primary[disabled]{opacity:.6;cursor:default}",
    ".link{background:none;border:0;color:var(--mb-muted);padding:0;text-decoration:underline}",
    "label{display:block;margin:0 0 12px;font-size:.85rem;color:var(--mb-muted)}",
    "input,textarea{display:block;width:100%;margin-top:4px;padding:9px 10px;font-size:1rem;color:var(--mb-fg);background:transparent;border:1px solid var(--mb-border);border-radius:calc(var(--mb-radius) * .75)}",
    "input:focus-visible,textarea:focus-visible,button:focus-visible{outline:2px solid var(--mb-accent);outline-offset:2px}",
    ".error{color:var(--mb-error);font-size:.9rem;margin:0 0 12px}",
    ".fielderr{color:var(--mb-error);font-size:.8rem}",
    ".actions{display:flex;align-items:center;gap:16px}",
    ".overlay{position:fixed;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;padding:16px;z-index:2147483647}",
    ".overlay .panel{width:100%;max-height:90vh;overflow:auto;position:relative}",
    ".close{position:absolute;top:8px;right:10px;background:none;border:0;color:var(--mb-muted);font-size:1.4rem;line-height:1}",
    ".loading{color:var(--mb-muted)}",
  ].join("");

  function MettonBooking() {
    var self = Reflect.construct(HTMLElement, [], MettonBooking);
    self.root = self.attachShadow({ mode: "open" });
    self.state = { status: "loading", day: null, slot: null, form: { name: "", email: "", note: "" }, fieldErrors: {}, error: "", sending: false, open: false };
    return self;
  }
  MettonBooking.prototype = Object.create(HTMLElement.prototype);
  MettonBooking.prototype.constructor = MettonBooking;
  Object.setPrototypeOf(MettonBooking, HTMLElement);

  // `widget-key` and not `key`: React and Vue treat a `key` prop as their own and never pass it on
  MettonBooking.observedAttributes = ["widget-key", "api", "duration", "mode", "theme", "color", "radius", "font", "button-text"];

  MettonBooking.prototype.connectedCallback = function () {
    var self = this;
    if (this._wired) return;
    this._wired = true;
    this.tz = (Intl.DateTimeFormat().resolvedOptions().timeZone) || "UTC";
    this.root.addEventListener("click", function (event) { self.onClick(event); });
    this.root.addEventListener("input", function (event) { self.onInput(event); });
    this.root.addEventListener("submit", function (event) { event.preventDefault(); self.submit(); });
    this.onKeydown = function (event) { if (event.key === "Escape" && self.state.open) self.setPopup(false); };
    document.addEventListener("keydown", this.onKeydown);
    this.load();
  };
  MettonBooking.prototype.disconnectedCallback = function () {
    document.removeEventListener("keydown", this.onKeydown);
    this._wired = false;
  };
  MettonBooking.prototype.attributeChangedCallback = function (name, before, after) {
    if (!this._wired || before === after) return;
    // a new key, address or length means asking Metton again; a look attribute only redraws
    if (name === "widget-key" || name === "api" || name === "duration") this.load();
    else if (this.config) this.render();
  };

  // ---- options: saved in the dashboard, overridden by attributes on the element
  MettonBooking.prototype.opt = function (name) {
    var attribute = this.getAttribute(OPTION_ATTRIBUTES[name]);
    if (attribute !== null && attribute !== "") return attribute;
    return this.config && this.config.options ? this.config.options[name] : undefined;
  };

  // ---- talking to Metton
  MettonBooking.prototype.api = function (path, init) {
    var base = (this.getAttribute("api") || SCRIPT_API || "").replace(/\/$/, "");
    var url = base + "/widget/" + encodeURIComponent(this.getAttribute("widget-key") || "") + path;
    return fetch(url, init).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (body) {
        return { status: response.status, body: body };
      });
    });
  };

  MettonBooking.prototype.load = function () {
    var self = this;
    if (!this.getAttribute("widget-key")) return this.fail("This booking widget has no key.");
    this.set({ status: "loading" });
    this.api("/config/").then(function (result) {
      if (result.status === 404) throw new Error("This booking widget is switched off.");
      if (result.status === 403) throw new Error("This website is not approved to show this booking widget.");
      if (result.status !== 200) throw new Error("The booking widget could not load. Please try again later.");
      self.config = result.body.data;
      return self.loadSlots();
    }).catch(function (error) { self.fail(error.message); });
  };

  MettonBooking.prototype.loadSlots = function () {
    var self = this;
    var from = new Date();
    var to = new Date(from.getTime() + DAYS_AHEAD * 86400000);
    var query = "?start=" + dateIn(from, "UTC") + "&end=" + dateIn(to, "UTC") + "&duration=" + encodeURIComponent(this.opt("duration") || 30);
    return this.api("/slots/" + query).then(function (result) {
      if (result.status !== 200) throw new Error("Times could not be loaded. Please try again later.");
      var now = Date.now();
      self.days = {};
      self.order = [];
      (result.body.data.slots || []).forEach(function (slot) {
        if (new Date(slot.start).getTime() <= now) return;
        var day = dateIn(new Date(slot.start), self.tz);
        if (!self.days[day]) { self.days[day] = []; self.order.push(day); }
        self.days[day].push(slot);
      });
      self.set({ status: "ready", day: self.order[0] || null, slot: null });
    });
  };

  MettonBooking.prototype.submit = function () {
    var self = this;
    var state = this.state;
    if (state.sending || !state.slot) return;
    var start = new Date(state.slot.start), end = new Date(state.slot.end);
    this.set({ sending: true, error: "", fieldErrors: {} });
    this.api("/book/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        start_date: dateIn(start, this.tz), start_time: timeIn(start, this.tz),
        end_date: dateIn(end, this.tz), end_time: timeIn(end, this.tz),
        title: state.form.name.trim(), email: state.form.email.trim(), note: state.form.note,
        user_timezone: this.tz,
      }),
    }).then(function (result) {
      if (result.status === 201) {
        self.set({ status: "done", sending: false });
        self.dispatchEvent(new CustomEvent("metton:booked", { bubbles: true, composed: true, detail: { start: state.slot.start, end: state.slot.end, email: state.form.email } }));
        return;
      }
      var errors = result.body.errors || {};
      var fieldErrors = {};
      ["email", "title", "note"].forEach(function (name) { if (errors[name]) fieldErrors[name] = [].concat(errors[name])[0]; });
      var message = result.status === 429 ? "Too many attempts. Please wait a while and try again."
        : result.status === 403 || result.status === 404 ? "Booking is not available right now."
        : result.body.message && !Object.keys(fieldErrors).length ? result.body.message
        : Object.keys(fieldErrors).length ? "" : "Something went wrong. Please try again.";
      self.set({ sending: false, error: message, fieldErrors: fieldErrors });
      // the time may have just been taken: reload the list and send the visitor back to choose again
      if (result.status === 422 && !Object.keys(fieldErrors).length) self.loadSlots().then(function () { self.set({ error: message }); }, function () {});
    }).catch(function () { self.set({ sending: false, error: "Could not reach the booking service. Please try again." }); });
  };

  // ---- state and events
  MettonBooking.prototype.fail = function (message) { this.set({ status: "error", error: message }); };
  MettonBooking.prototype.set = function (patch) {
    Object.keys(patch).forEach(function (name) { this.state[name] = patch[name]; }, this);
    this.render();
  };
  MettonBooking.prototype.setPopup = function (open) {
    this.set({ open: open });
    if (open) { var first = this.root.querySelector(".overlay button, .overlay input"); if (first) first.focus(); }
    else { var trigger = this.root.querySelector(".trigger"); if (trigger) trigger.focus(); }
  };
  MettonBooking.prototype.onInput = function (event) {
    var field = event.target.getAttribute("data-field");
    if (field) this.state.form[field] = event.target.value; // no re-render: keep focus while typing
  };
  MettonBooking.prototype.onClick = function (event) {
    var self = this;
    var target = event.target.closest("[data-action]");
    if (!target) { if (event.target.classList && event.target.classList.contains("overlay")) this.setPopup(false); return; }
    var action = target.getAttribute("data-action"), value = target.getAttribute("data-value");
    if (action === "open") this.setPopup(true);
    else if (action === "close") this.setPopup(false);
    else if (action === "day") this.set({ day: value, slot: null, error: "" });
    else if (action === "time") this.set({ slot: this.days[this.state.day][Number(value)], error: "", fieldErrors: {} });
    else if (action === "back") this.set({ slot: null, error: "", fieldErrors: {} });
    else if (action === "again") {
      // the time just booked must not be offered again, so ask Metton for the list anew
      this.set({ status: "loading", form: { name: "", email: "", note: "" }, slot: null });
      this.loadSlots().catch(function (error) { self.fail(error.message); });
    }
  };

  // ---- drawing
  MettonBooking.prototype.theme = function () {
    var color = /^#[0-9a-fA-F]{6}$/.test(this.opt("color") || "") ? this.opt("color") : "#0E7C6D";
    var radius = Math.min(24, Math.max(0, parseInt(this.opt("radius"), 10) || 0));
    var theme = this.opt("theme");
    var dark = theme === "dark" || (theme !== "light" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    var r = parseInt(color.slice(1, 3), 16), g = parseInt(color.slice(3, 5), 16), b = parseInt(color.slice(5, 7), 16);
    var onAccent = (r * 299 + g * 587 + b * 114) / 1000 > 150 ? "#1a1a1a" : "#ffffff";
    return "--mb-accent:" + color + ";--mb-on-accent:" + onAccent + ";--mb-radius:" + radius + "px;" +
      "--mb-font:" + (FONTS[this.opt("font")] || FONTS.inherit) + ";" +
      (dark ? "--mb-bg:#1c1b19;--mb-fg:#f3f1ec;--mb-muted:#a9a59b;--mb-border:#3b3935;--mb-error:#ff8a80;"
            : "--mb-bg:#ffffff;--mb-fg:#1f1d1a;--mb-muted:#6b665d;--mb-border:#d9d5cc;--mb-error:#b3261e;");
  };

  MettonBooking.prototype.render = function () {
    var state = this.state, html;
    var name = this.config && this.config.profile && this.config.profile.name;
    if (state.status === "loading") html = '<div class="panel loading" role="status">Loading…</div>';
    else if (state.status === "error") html = '<div class="panel"><p class="error" role="alert">' + esc(state.error) + "</p></div>";
    else if (state.status === "done") html = this.panel(
      "<h2>You're booked</h2><p class='sub'>" + esc(longDay(new Date(state.slot.start), this.tz)) + " at " + esc(shortTime(new Date(state.slot.start), this.tz)) +
      "<br>A confirmation was sent to " + esc(state.form.email) + ".</p>" +
      '<button class="link" data-action="again">Book another time</button>');
    else html = this.opt("mode") === "popup" ? this.popup(name) : this.panel(this.body(name));

    this.root.innerHTML = "<style>" + STYLE + ":host{" + this.theme() + "}</style>" + html;
  };

  MettonBooking.prototype.panel = function (inner) {
    var close = this.opt("mode") === "popup" ? '<button class="close" data-action="close" aria-label="Close">×</button>' : "";
    return '<div class="panel">' + close + inner + "</div>";
  };

  MettonBooking.prototype.popup = function (name) {
    var button = '<button class="primary trigger" data-action="open">' + esc(this.opt("button_text") || "Book a time") + "</button>";
    if (!this.state.open) return button;
    return button + '<div class="overlay"><div role="dialog" aria-modal="true" aria-label="Book a time" style="width:100%;max-width:560px">' + this.panel(this.body(name)) + "</div></div>";
  };

  MettonBooking.prototype.body = function (name) {
    var state = this.state, self = this;
    var title = "<h2>" + (name ? "Book time with " + esc(name) : "Book a time") + "</h2>";
    if (!state.day) return title + '<p class="sub">There are no free times in the next ' + DAYS_AHEAD + " days.</p>";

    if (state.status === "ready" && state.slot) {
      var start = new Date(state.slot.start), f = state.fieldErrors, fe = function (n) { return f[n] ? '<span class="fielderr">' + esc(f[n]) + "</span>" : ""; };
      return title + '<p class="sub">' + esc(longDay(start, this.tz)) + " at " + esc(shortTime(start, this.tz)) + " (" + esc(this.tz) + ")</p>" +
        '<form novalidate>' +
        '<label>Your name<input data-field="name" name="name" autocomplete="name" value="' + esc(state.form.name) + '">' + fe("title") + "</label>" +
        '<label>Email<input data-field="email" name="email" type="email" autocomplete="email" required value="' + esc(state.form.email) + '">' + fe("email") + "</label>" +
        '<label>Note (optional)<textarea data-field="note" name="note" rows="2" maxlength="250">' + esc(state.form.note) + "</textarea>" + fe("note") + "</label>" +
        (state.error ? '<p class="error" role="alert">' + esc(state.error) + "</p>" : "") +
        '<div class="actions"><button class="primary" type="submit"' + (state.sending ? " disabled" : "") + ">" + (state.sending ? "Booking…" : "Confirm booking") + "</button>" +
        '<button type="button" class="link" data-action="back">Choose another time</button></div></form>';
    }

    var chips = this.order.slice(0, 14).map(function (day) {
      var parts = chipParts(new Date(self.days[day][0].start), self.tz);
      return '<button class="chip" data-action="day" data-value="' + esc(day) + '" aria-pressed="' + (day === state.day) + '">' + esc(parts.weekday) + "<small>" + esc(parts.day) + "</small></button>";
    }).join("");
    var times = this.days[state.day].map(function (slot, index) {
      return '<button class="time" data-action="time" data-value="' + index + '" aria-pressed="false">' + esc(shortTime(new Date(slot.start), self.tz)) + "</button>";
    }).join("");
    return title + '<p class="sub">' + esc(this.tz) + "</p>" +
      (state.error ? '<p class="error" role="alert">' + esc(state.error) + "</p>" : "") +
      '<div class="chips" role="group" aria-label="Choose a day">' + chips + "</div>" +
      '<div class="times" role="group" aria-label="Choose a time">' + times + "</div>";
  };

  window.customElements.define("metton-booking", MettonBooking);
})();
