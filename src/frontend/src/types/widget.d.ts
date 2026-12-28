export type WidgetMode = "inline" | "popup";
export type WidgetTheme = "auto" | "light" | "dark";
export type WidgetFont = "inherit" | "system" | "serif";

export interface WidgetOptions {
  mode: WidgetMode;
  theme: WidgetTheme;
  color: string;
  radius: number;
  font: WidgetFont;
  button_text: string;
  duration: number;
  // id of one of the host's own calendars; "" means their default one
  calendar: string;
}

export interface WidgetKey {
  id: string;
  name: string;
  key: string;
  allowed_origins: string[];
  options: WidgetOptions;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
}

export interface WidgetKeyInput {
  name: string;
  allowed_origins?: string[];
  options?: Partial<Omit<WidgetOptions, "calendar">> & { calendar?: string | null };
}
