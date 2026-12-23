import type { ReactNode } from "react";
import { LayoutView } from "@/views/app/LayoutView";

export default function Layout({ children }: { children: ReactNode }) {
  return <LayoutView>{children}</LayoutView>;
}
