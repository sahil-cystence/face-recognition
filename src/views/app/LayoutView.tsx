import { Suspense, type ReactNode } from "react";
import { AppSidebar, Brand } from "@/components/common/AppSidebar";
import { getMe } from "@/lib/queries";
import { labelOf } from "@/utils/labels";

export function LayoutView({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
      <Suspense
        fallback={
          <div className="border-b border-line bg-surface px-4 py-3 lg:border-r lg:border-b-0 lg:px-6 lg:pt-5">
            <Brand />
          </div>
        }
      >
        <Sidebar />
      </Suspense>
      <main className="mx-auto flex w-full max-w-7xl flex-col gap-6 px-4 py-6 lg:px-8 lg:py-8">
        {children}
      </main>
    </div>
  );
}

async function Sidebar() {
  const me = await getMe();
  return <AppSidebar name={me.displayName} role={labelOf(me.role)} isAdmin={me.isAdmin} />;
}
