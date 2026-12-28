import { ThemeOptions } from "@mui/material/styles";
import { lightPalette, darkPalette } from "@/utils/theme/default/palette";
import { PaletteMode } from "@mui/material";

export default function defaultTheme(mode: PaletteMode): ThemeOptions {
  const basePalette = mode === "light" ? lightPalette : darkPalette;

  const shadows: ThemeOptions["shadows"] = [
    "none",
    "var(--shadow-sm)",
    "var(--shadow-md)",
    "var(--shadow-lg)",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
    "none",
  ];

  return {
    palette: {
      mode,
      ...basePalette,
    },
    shape: {
      borderRadius: 10,
    },
    typography: {
      fontFamily: 'var(--font-body), "DM Sans", system-ui, sans-serif',
      button: { textTransform: "none", fontWeight: 600 },
    },
    components: {
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: { borderRadius: 10, paddingInline: 16, transition: "all 150ms ease" },
          containedPrimary: {
            "&:hover": { backgroundColor: "var(--color-accent-hover)" },
            "&:active": { backgroundColor: "var(--color-accent-active)" },
          },
          outlined: {
            borderColor: "var(--color-border)",
            color: "var(--color-text-primary)",
            "&:hover": { borderColor: "var(--color-text-secondary)", backgroundColor: "var(--color-bg-elevated)" },
          },
        },
      },
      MuiToggleButton: {
        styleOverrides: {
          root: {
            textTransform: "none",
            fontWeight: 500,
            borderColor: "var(--color-border)",
            color: "var(--color-text-secondary)",
            "&.Mui-selected": {
              color: "var(--color-accent-text)",
              backgroundColor: "var(--color-accent-tint)",
              "&:hover": { backgroundColor: "var(--color-accent-tint)" },
            },
          },
        },
      },
      MuiLink: {
        styleOverrides: { root: { color: "var(--color-accent-text)" } },
      },
      MuiPaper: {
        styleOverrides: { root: { backgroundImage: "none" } },
      },
      MuiOutlinedInput: {
        styleOverrides: { root: { borderRadius: 6 } },
      },
      MuiChip: {
        styleOverrides: { root: { fontWeight: 600 } },
      },
    },
    spacing: 4,
    shadows,
    transitions: {
      duration: {
        enteringScreen: 225,
        leavingScreen: 195,
      },
    },
  };
}
