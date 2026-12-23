import type { ReactNode } from "react";
import { LinkTabs } from "@/components/common/LinkTabs";
import { PageHeader } from "@/components/common/PageHeader";
import { routes } from "@/config/routes";
import { TIME_ZONE } from "@/utils/date";

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <>
      <PageHeader title="Attendance" description={`Times in ${TIME_ZONE}`} />
      <LinkTabs
        tabs={[
          { label: "Daily", href: routes.attendance },
          { label: "Monthly", href: routes.attendanceMonthly },
          { label: "Punches", href: routes.attendanceRecords },
        ]}
      />
      {children}
    </>
  );
}
