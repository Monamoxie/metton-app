// The two lines a host pastes into their website.
export const buildSnippet = (widgetKey: string, siteOrigin: string, apiBase: string): string =>
  `<script src="${siteOrigin}/widget.js" data-api="${apiBase}"></script>\n` +
  `<metton-booking widget-key="${widgetKey}"></metton-booking>`;

// "one website per line" (commas and spaces work too) -> a clean list
export const parseOrigins = (text: string): string[] =>
  text
    .split(/[\s,]+/)
    .map((entry) => entry.trim())
    .filter(Boolean);

// The first readable message in a backend error envelope: its message, or the first field error
export const firstError = (response: { message?: string; errors?: unknown }): string => {
  const dig = (value: unknown): string | null => {
    if (typeof value === "string") return value;
    if (Array.isArray(value)) return value.map(dig).find(Boolean) ?? null;
    if (value && typeof value === "object") return Object.values(value).map(dig).find(Boolean) ?? null;
    return null;
  };
  return dig(response.errors) || response.message || "Something went wrong. Please try again.";
};
