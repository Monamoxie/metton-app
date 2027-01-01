import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Box,
  Chip,
  Drawer,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  IconButton,
  Toolbar,
  Typography,
  useTheme,
  useMediaQuery,
} from "@mui/material";
import { SvgIconComponent } from "@mui/icons-material";
import DashboardOutlinedIcon from "@mui/icons-material/DashboardOutlined";
import SearchIcon from "@mui/icons-material/Search";
import CalendarMonthIcon from "@mui/icons-material/CalendarMonth";
import CategoryOutlinedIcon from "@mui/icons-material/CategoryOutlined";
import PeopleOutlineIcon from "@mui/icons-material/PeopleOutline";
import EventAvailableOutlinedIcon from "@mui/icons-material/EventAvailableOutlined";
import AccessTimeIcon from "@mui/icons-material/AccessTime";
import CallSplitIcon from "@mui/icons-material/CallSplit";
import GroupsOutlinedIcon from "@mui/icons-material/GroupsOutlined";
import BarChartIcon from "@mui/icons-material/BarChart";
import ReceiptLongOutlinedIcon from "@mui/icons-material/ReceiptLongOutlined";
import StorefrontOutlinedIcon from "@mui/icons-material/StorefrontOutlined";
import SmartToyOutlinedIcon from "@mui/icons-material/SmartToyOutlined";
import AutoAwesomeOutlinedIcon from "@mui/icons-material/AutoAwesomeOutlined";
import CodeIcon from "@mui/icons-material/Code";
import SettingsIcon from "@mui/icons-material/Settings";
import StarOutlineIcon from "@mui/icons-material/StarOutline";
import MenuOpenIcon from "@mui/icons-material/MenuOpen";

export const SIDEBAR_EXPANDED_WIDTH = 240;
export const SIDEBAR_COLLAPSED_WIDTH = 70;

interface MenuItem {
  text: string;
  icon: SvgIconComponent;
  href: string;
  // Not built yet: marked "Soon" on a developer's machine, left out of the live site
  soon?: boolean;
}

interface MenuSection {
  label: string;
  items: MenuItem[];
}

interface SidebarProps {
  mobileOpen: boolean;
  handleDrawerToggle: () => void;
}

export const menuSections: MenuSection[] = [
  {
    label: "Main",
    items: [
      { text: "Dashboard", icon: DashboardOutlinedIcon, href: "/dashboard" },
      { text: "Search", icon: SearchIcon, href: "/search" },
      { text: "Event Types", icon: CategoryOutlinedIcon, href: "/event-types" },
      { text: "Guests", icon: PeopleOutlineIcon, href: "/guests" },
      { text: "Bookings", icon: EventAvailableOutlinedIcon, href: "/events" },
    ],
  },
  {
    label: "Scheduling",
    items: [
      { text: "Calendars", icon: CalendarMonthIcon, href: "/calendars" },
      { text: "Availability", icon: AccessTimeIcon, href: "/identity/user/availability" },
      { text: "Team & Routing", icon: CallSplitIcon, href: "/team-routing", soon: true },
    ],
  },
  {
    label: "Workspace",
    items: [
      { text: "Team", icon: GroupsOutlinedIcon, href: "/workspace" },
      { text: "Analytics", icon: BarChartIcon, href: "/analytics", soon: true },
      { text: "Invoices", icon: ReceiptLongOutlinedIcon, href: "/invoices", soon: true },
    ],
  },
  {
    label: "Growth",
    items: [
      { text: "Storefront", icon: StorefrontOutlinedIcon, href: "/storefront", soon: true },
      { text: "Reviews", icon: StarOutlineIcon, href: "/reviews" },
      { text: "Bots & Messaging", icon: SmartToyOutlinedIcon, href: "/bots-messaging", soon: true },
      { text: "AI Assist", icon: AutoAwesomeOutlinedIcon, href: "/ai-assist", soon: true },
    ],
  },
  {
    label: "Developer",
    items: [{ text: "API & Developer", icon: CodeIcon, href: "/developer" }],
  },
  {
    label: "Settings",
    items: [{ text: "Settings", icon: SettingsIcon, href: "/settings", soon: true }],
  },
];

// Sections with nothing left to show are dropped
export const visibleSections = (showUnbuilt: boolean): MenuSection[] =>
  menuSections
    .map((section) => ({
      ...section,
      items: section.items.filter((item) => showUnbuilt || !item.soon),
    }))
    .filter((section) => section.items.length > 0);

const isItemActive = (pathname: string, href: string): boolean =>
  pathname === href || pathname.startsWith(`${href}/`);

const Sidebar: React.FC<SidebarProps> = ({
  mobileOpen,
  handleDrawerToggle,
}) => {
  const [expanded, setExpanded] = useState<boolean>(true);
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down("sm"));
  const pathname = usePathname();

  const drawerWidth = expanded ? SIDEBAR_EXPANDED_WIDTH : SIDEBAR_COLLAPSED_WIDTH;

  const handleItemClick = () => {
    if (isMobile && mobileOpen) {
      handleDrawerToggle();
    }
  };

  const drawer = (
    <Box sx={{ overflow: "hidden" }}>
      {/* Spacer so sidebar content starts below the AppBar */}
      <Toolbar />
      <Box sx={{ display: "flex", justifyContent: "flex-end", p: 1 }}>
        <IconButton onClick={() => setExpanded(!expanded)}>
          <MenuOpenIcon
            sx={{
              transform: expanded ? "none" : "rotate(180deg)",
              transition: "transform 0.2s",
            }}
          />
        </IconButton>
      </Box>
      {visibleSections(process.env.NODE_ENV !== "production").map((section) => (
        <Box key={section.label} sx={{ mb: 1 }}>
          {expanded && (
            <Typography
              sx={{
                px: 2.5,
                pt: 1.5,
                pb: 0.5,
                fontSize: 11,
                fontWeight: 500,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
                color: "text.secondary",
              }}
            >
              {section.label}
            </Typography>
          )}
          <List disablePadding>
            {section.items.map((item) => {
              const active = isItemActive(pathname ?? "", item.href);
              return (
                <ListItemButton
                  key={item.text}
                  {...(item.soon
                    ? { disabled: true }
                    : { component: Link, href: item.href })}
                  selected={active}
                  onClick={handleItemClick}
                  sx={{
                    minHeight: 44,
                    px: 2.5,
                    justifyContent: expanded ? "initial" : "center",
                    mx: 1,
                    width: "auto",
                    borderRadius: "8px",
                    "&.Mui-selected": {
                      bgcolor: "var(--color-accent)",
                      color: "var(--color-on-accent)",
                      "& .MuiListItemIcon-root": { color: "var(--color-on-accent)" },
                      "&:hover": { bgcolor: "var(--color-accent-hover)" },
                    },
                  }}
                >
                  <ListItemIcon
                    sx={{
                      minWidth: 0,
                      mr: expanded ? 3 : "auto",
                      justifyContent: "center",
                    }}
                  >
                    <item.icon fontSize="small" />
                  </ListItemIcon>
                  {expanded && (
                    <ListItemText
                      primary={item.text}
                      slotProps={{
                        primary: { fontSize: 14, fontWeight: active ? 500 : 400 },
                      }}
                    />
                  )}
                  {expanded && item.soon && (
                    <Chip label="Soon" size="small" variant="outlined" />
                  )}
                </ListItemButton>
              );
            })}
          </List>
        </Box>
      ))}
    </Box>
  );

  return (
    <Box
      component="nav"
      sx={{ width: { sm: drawerWidth }, flexShrink: { sm: 0 } }}
    >
      {isMobile ? (
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={handleDrawerToggle}
          ModalProps={{ keepMounted: true }}
          sx={{
            "& .MuiDrawer-paper": {
              width: SIDEBAR_EXPANDED_WIDTH,
              boxSizing: "border-box",
            },
          }}
        >
          {drawer}
        </Drawer>
      ) : (
        <Drawer
          variant="permanent"
          sx={{
            "& .MuiDrawer-paper": {
              width: drawerWidth,
              boxSizing: "border-box",
              borderRight: "1px solid",
              borderColor: "divider",
              transition: theme.transitions.create("width", {
                easing: theme.transitions.easing.sharp,
                duration: theme.transitions.duration.enteringScreen,
              }),
            },
          }}
          open
        >
          {drawer}
        </Drawer>
      )}
    </Box>
  );
};

export default Sidebar;
