"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Logo } from "@/components/Brand";
import { Loading, cx } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { ROLE_LABELS, type Role } from "@/lib/types";

interface NavItem {
  href: string;
  label: string;
  roles: Role[];
}

const NAV: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", roles: ["owner", "director", "module_lead", "faculty", "student"] },
  { href: "/batches", label: "Batches", roles: ["owner", "director", "module_lead", "faculty"] },
  { href: "/courses", label: "Courses", roles: ["owner", "director", "module_lead", "faculty"] },
  { href: "/users", label: "People", roles: ["owner", "director", "module_lead"] },
  { href: "/centres", label: "Centres", roles: ["owner"] },
];

function NavLinks({ items, onNavigate }: { items: NavItem[]; onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <>
      {items.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={cx(
              "block rounded-md px-3 py-2 text-sm font-medium",
              active ? "bg-brand-800 text-white" : "text-brand-100 hover:bg-brand-800/60 hover:text-white",
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </>
  );
}

function roleSummary(role: { role: Role; centre_name: string | null; course_code: string | null }) {
  const scope = [role.course_code, role.centre_name].filter(Boolean).join(" · ");
  return scope ? `${ROLE_LABELS[role.role]} · ${scope}` : ROLE_LABELS[role.role];
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { me, loading, logout, hasRole } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (loading) return;
    if (!me) router.replace("/login");
    else if (me.must_change_password) router.replace("/change-password");
  }, [loading, me, router]);

  if (loading || !me || me.must_change_password) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Loading />
      </div>
    );
  }

  const items = NAV.filter((item) => hasRole(...item.roles));
  const sidebar = (
    <div className="flex h-full flex-col bg-brand-900 px-3 py-4">
      <div className="mb-6 flex items-center gap-2.5 px-2">
        <Logo className="size-8 text-brand-300" />
        <div>
          <p className="text-sm font-semibold text-white">Nirikshak</p>
          <p className="text-xs text-brand-300">CDAC Mumbai</p>
        </div>
      </div>
      <nav className="flex-1 space-y-1">
        <Suspense fallback={null}>
          <NavLinks items={items} onNavigate={() => setMenuOpen(false)} />
        </Suspense>
      </nav>
      <div className="mt-6 border-t border-brand-800 px-2 pt-4">
        <p className="truncate text-sm font-medium text-white">{me.full_name}</p>
        <ul className="mt-1 space-y-0.5">
          {me.roles.map((r) => (
            <li key={r.id} className="truncate text-xs text-brand-300">
              {roleSummary(r)}
            </li>
          ))}
        </ul>
        <div className="mt-3 flex gap-3 text-xs">
          <Link href="/change-password" className="text-brand-200 hover:text-white">
            Change password
          </Link>
          <button
            type="button"
            className="text-brand-200 hover:text-white"
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
          >
            Sign out
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-60 shrink-0 lg:fixed lg:inset-y-0 lg:block">{sidebar}</aside>
      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setMenuOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64">{sidebar}</aside>
        </div>
      )}
      <div className="flex-1 lg:pl-60">
        <div className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <button type="button" onClick={() => setMenuOpen(true)} className="rounded p-1.5 text-slate-700 ring-1 ring-slate-300" aria-label="Open menu">
            ☰
          </button>
          <Logo className="size-6 text-brand-700" />
          <span className="text-sm font-semibold">Nirikshak</span>
        </div>
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
