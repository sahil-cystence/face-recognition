"use client";

import { LogOut, Menu, ScanFace, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef } from "react";
import { Button } from "@/components/ui/button";
import { navigation } from "@/config/navigation";
import { routes } from "@/config/routes";
import { cn } from "@/lib/utils";
import { logout } from "@/server-actions/auth";

type Props = { name: string; role: string; isAdmin: boolean };

export const Brand = () => (
  <span className="flex items-center gap-2.5 font-semibold">
    <span className="grid size-8 place-items-center rounded-lg bg-brand text-on-brand">
      <ScanFace aria-hidden className="size-5" />
    </span>
    Attendance
  </span>
);

function Menus({ name, role, isAdmin, onNavigate }: Props & { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <>
      <nav aria-label="Main" className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
        {navigation.map(({ title, items }) => {
          const visible = items.filter((item) => isAdmin || !item.adminOnly);
          if (!visible.length) return null;
          return (
            <div key={title}>
              <p className="mb-1 px-3 text-xs text-muted">{title}</p>
              <ul className="space-y-0.5">
                {visible.map(({ label, href, icon: Icon }) => {
                  const active = pathname === href || pathname.startsWith(`${href}/`);
                  return (
                    <li key={href}>
                      <Link
                        href={href}
                        onClick={onNavigate}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium",
                          active
                            ? "bg-brand-soft text-brand"
                            : "text-muted hover:bg-subtle hover:text-ink",
                        )}
                      >
                        <Icon aria-hidden className="size-4" />
                        {label}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>
      <div className="flex items-center gap-1 border-t border-line p-3">
        <Link
          href={routes.profile}
          onClick={onNavigate}
          className="min-w-0 flex-1 rounded-lg px-3 py-1.5 hover:bg-subtle"
        >
          <span className="block truncate text-sm font-medium">{name}</span>
          <span className="block text-xs text-muted">{role}</span>
        </Link>
        <form action={logout}>
          <Button type="submit" variant="ghost" size="sm" aria-label="Sign out" title="Sign out">
            <LogOut aria-hidden />
          </Button>
        </form>
      </div>
    </>
  );
}

export function AppSidebar(props: Props) {
  const drawer = useRef<HTMLDialogElement>(null);
  const close = () => drawer.current?.close();
  return (
    <>
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-surface lg:flex">
        <div className="px-6 pt-5">
          <Brand />
        </div>
        <Menus {...props} />
      </aside>

      <div className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-surface px-4 py-3 lg:hidden">
        <Brand />
        <Button
          variant="ghost"
          aria-label="Open menu"
          onClick={() => drawer.current?.showModal()}
        >
          <Menu aria-hidden />
        </Button>
      </div>
      <dialog
        ref={drawer}
        aria-label="Menu"
        className="m-0 h-dvh max-h-none w-72 max-w-[85vw] border-r border-line bg-surface text-ink lg:hidden"
      >
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between px-4 pt-4">
            <Brand />
            <Button variant="ghost" size="sm" aria-label="Close menu" onClick={close}>
              <X aria-hidden />
            </Button>
          </div>
          <Menus {...props} onNavigate={close} />
        </div>
      </dialog>
    </>
  );
}
