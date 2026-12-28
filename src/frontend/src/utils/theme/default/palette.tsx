// MUI palette. Hex values mirror src/styles/tokens.css (Linen & Teal).
// The primary button shade (#0E7C6D, brand-700) is deliberately the same in light and dark.
const status = {
  success: { main: "#16A34A" },
  error: { main: "#DC2626" },
  warning: { main: "#D97706" },
  info: { main: "#2563EB" },
};

export const lightPalette = {
  primary: { main: "#0E7C6D", dark: "#0D5E53", light: "#18A08E", contrastText: "#FFFFFF" },
  secondary: { main: "#5F574F", contrastText: "#FFFFFF" },
  ...status,
  background: {
    default: "#FAFAF9",
    paper: "#FFFFFF",
  },
  text: {
    primary: "#1C1A17",
    secondary: "#80756B",
  },
  divider: "#E8E6E3",
};

export const darkPalette = {
  primary: { main: "#0E7C6D", dark: "#0D5E53", light: "#18A08E", contrastText: "#FFFFFF" },
  secondary: { main: "#A1A1A1", contrastText: "#0A0A0A" },
  success: { main: "#22C55E" },
  error: { main: "#F05252" },
  warning: { main: "#F59E0B" },
  info: { main: "#60A5FA" },
  background: {
    default: "#0A0A0A",
    paper: "#141414",
  },
  text: {
    primary: "#EDEDED",
    secondary: "#A1A1A1",
  },
  divider: "#2A2A2A",
};
