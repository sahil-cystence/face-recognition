import {
  Building2,
  CalendarCheck,
  Clock,
  LayoutDashboard,
  RefreshCw,
  ScanFace,
  ScrollText,
  Siren,
  Users,
  type LucideIcon,
} from "lucide-react";
import { routes } from "./routes";

export type NavItem = { label: string; href: string; icon: LucideIcon; adminOnly?: boolean };

export const navigation: { title: string; items: NavItem[] }[] = [
  {
    title: "Overview",
    items: [
      { label: "Dashboard", href: routes.dashboard, icon: LayoutDashboard },
      { label: "Attendance", href: routes.attendance, icon: CalendarCheck },
    ],
  },
  {
    title: "People",
    items: [
      { label: "Employees", href: routes.employees, icon: Users },
      { label: "Departments", href: routes.departments, icon: Building2 },
      { label: "Schedules", href: routes.schedules, icon: Clock },
    ],
  },
  {
    title: "Devices",
    items: [
      { label: "Devices", href: routes.devices, icon: ScanFace },
      { label: "Device events", href: routes.deviceEvents, icon: Siren },
      { label: "Sync history", href: routes.syncLogs, icon: RefreshCw },
    ],
  },
  {
    title: "System",
    items: [{ label: "Audit log", href: routes.auditLogs, icon: ScrollText, adminOnly: true }],
  },
];
