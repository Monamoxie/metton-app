"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Tab, Tabs } from "@mui/material";

// One tab per developer tool. Add a line here when a new one (API keys, webhooks...) gets a page.
const TABS = [{ label: "Widgets", href: "/developer/widgets" }];

export default function DeveloperTabs() {
  const pathname = usePathname();
  const current = TABS.find((tab) => pathname?.startsWith(tab.href))?.href ?? false;

  return (
    <Tabs value={current} aria-label="Developer sections" sx={{ mb: 3 }}>
      {TABS.map((tab) => (
        <Tab key={tab.href} label={tab.label} value={tab.href} component={Link} href={tab.href} />
      ))}
    </Tabs>
  );
}
