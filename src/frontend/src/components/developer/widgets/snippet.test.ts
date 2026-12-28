import { describe, expect, it } from "vitest";
import { buildSnippet, firstError, parseOrigins } from "./snippet";

describe("buildSnippet", () => {
  it("is two lines: the script and the element", () => {
    const snippet = buildSnippet("wk_abc", "https://app.metton.test", "https://api.metton.test/api/v1");
    expect(snippet.split("\n")).toEqual([
      '<script src="https://app.metton.test/widget.js" data-api="https://api.metton.test/api/v1"></script>',
      '<metton-booking widget-key="wk_abc"></metton-booking>',
    ]);
  });
});

describe("parseOrigins", () => {
  it("takes one per line, or separated by commas or spaces, and drops blanks", () => {
    expect(parseOrigins("https://a.com\n\n https://b.com ,https://c.com")).toEqual([
      "https://a.com",
      "https://b.com",
      "https://c.com",
    ]);
    expect(parseOrigins("  \n ")).toEqual([]);
  });
});

describe("firstError", () => {
  it("prefers a field error, however deeply it sits", () => {
    expect(firstError({ message: "bad", errors: { allowed_origins: { 0: ["'x' is not a valid website address."] } } })).toBe(
      "'x' is not a valid website address."
    );
  });
  it("falls back to the message, then to a generic line", () => {
    expect(firstError({ message: "You can have at most 10 keys.", errors: {} })).toBe("You can have at most 10 keys.");
    expect(firstError({})).toBe("Something went wrong. Please try again.");
  });
});
