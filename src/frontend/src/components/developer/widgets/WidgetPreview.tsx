"use client";

import { useEffect, useRef } from "react";
import { WidgetOptions } from "@/types/widget";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

// widget option -> the attribute on <metton-booking> that overrides it
const ATTRIBUTES: Record<string, keyof WidgetOptions> = {
  mode: "mode",
  theme: "theme",
  color: "color",
  radius: "radius",
  font: "font",
  "button-text": "button_text",
  duration: "duration",
};

const loadWidgetScript = () => {
  if (document.querySelector("script[data-metton-widget]")) return;
  const script = document.createElement("script");
  script.src = "/widget.js";
  script.async = true;
  script.setAttribute("data-metton-widget", "");
  script.setAttribute("data-api", API_BASE);
  document.head.appendChild(script);
};

// The real widget, drawn with the values being edited (not yet saved), so the host sees
// exactly what visitors will see.
export default function WidgetPreview({ widgetKey, options }: { widgetKey: string; options: WidgetOptions }) {
  const holder = useRef<HTMLDivElement>(null);
  const element = useRef<HTMLElement | null>(null);

  useEffect(() => {
    loadWidgetScript();
    // Built by hand: a `key` prop never reaches a custom element in React, and the attribute is `widget-key`
    const widget = document.createElement("metton-booking");
    widget.setAttribute("api", API_BASE);
    widget.setAttribute("widget-key", widgetKey);
    Object.entries(ATTRIBUTES).forEach(([attribute, option]) => widget.setAttribute(attribute, String(options[option])));
    holder.current?.replaceChildren(widget);
    element.current = widget;
    return () => {
      widget.remove();
      element.current = null;
    };
    // options are pushed by the effect below; only a different key makes a new element
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [widgetKey]);

  useEffect(() => {
    Object.entries(ATTRIBUTES).forEach(([attribute, option]) =>
      element.current?.setAttribute(attribute, String(options[option]))
    );
  }, [options]);

  return <div ref={holder} data-testid="widget-preview" />;
}
