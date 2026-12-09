"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  ChevronRight,
  FileText,
  LayoutGrid,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  X,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { LoginScreen } from "@/components/LoginScreen";
import { Skeleton } from "@/components/ui/Skeleton";

interface AppShellProps {
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { href: "/", label: "Workspace", icon: LayoutGrid },
  { href: "/new", label: "New Specification", icon: Plus },
  { href: "/executions", label: "Executions", icon: Activity },
  { href: "/results", label: "Architecture Reports", icon: FileText },
];

function getBreadcrumbLabel(pathname: string): string {
  if (pathname === "/") return "Overview";
  if (pathname.startsWith("/new")) return "New Specification";
  if (pathname.startsWith("/executions")) return "Executions";
  if (pathname.startsWith("/results")) return "Architecture Reports";
  return "Workspace";
}

export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white px-4">
        <Skeleton className="h-12 w-48" />
      </div>
    );
  }

  if (!user) {
    return <LoginScreen />;
  }

  const isNavActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const breadcrumb = getBreadcrumbLabel(pathname);

  const renderSidebarBody = (isCollapsed: boolean) => (
    <div className="flex h-full flex-col bg-white">
      <div
        className={`flex h-14 items-center border-b border-zinc-100 ${
          isCollapsed ? "justify-center px-2" : "justify-between px-4"
        }`}
      >
        {!isCollapsed && (
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="type-heading truncate text-zinc-950"
          >
            ArchWise
          </Link>
        )}

        <button
          type="button"
          onClick={() => setCollapsed((v) => !v)}
          className="hidden h-8 w-8 items-center justify-center rounded-md text-zinc-500 transition-colors hover:bg-zinc-100 hover:text-zinc-950 lg:inline-flex"
          aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {isCollapsed ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>
      </div>

      <div className={isCollapsed ? "flex-1 px-2 pt-3" : "flex-1 px-3 pt-3"}>
        {!isCollapsed && (
          <div className="type-body px-2.5 pb-2 font-medium uppercase tracking-wider text-zinc-400">
            Workspace
          </div>
        )}
        <nav className="space-y-1" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isNavActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                title={isCollapsed ? item.label : undefined}
                aria-label={item.label}
                className={`type-body flex items-center rounded-lg py-2 font-medium transition-colors ${
                  isCollapsed
                    ? "justify-center px-2"
                    : "justify-between gap-2.5 px-2.5"
                } ${
                  active
                    ? "bg-[#EEF2FF] text-[#2563EB]"
                    : "text-zinc-700 hover:bg-zinc-50 hover:text-zinc-950"
                }`}
              >
                <span
                  className={`flex min-w-0 items-center ${
                    isCollapsed ? "justify-center" : "gap-2.5"
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      active ? "text-[#2563EB]" : "text-zinc-400"
                    }`}
                    strokeWidth={1.75}
                  />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!isCollapsed && active && (
                  <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-[#2563EB]" />
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      <div
        className={`border-t border-zinc-100 ${
          isCollapsed ? "flex justify-center p-2" : "flex items-center justify-between gap-2 px-3 py-3"
        }`}
      >
        {!isCollapsed && (
          <div className="min-w-0">
            <div className="type-body truncate font-medium text-zinc-950">{user.full_name}</div>
            <div className="type-body truncate text-zinc-500">{user.email}</div>
          </div>
        )}
        <button
          type="button"
          onClick={() => {
            setMobileOpen(false);
            logout();
          }}
          title="Sign out"
          aria-label="Sign out"
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-zinc-500 transition-colors hover:bg-zinc-100 hover:text-zinc-950"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-white text-zinc-950">
      <aside
        className={`no-print hidden shrink-0 border-r border-zinc-200 transition-[width] duration-150 lg:block ${
          collapsed ? "w-14" : "w-60"
        }`}
      >
        <div className="sticky top-0 h-screen">{renderSidebarBody(collapsed)}</div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex h-14 items-center border-b border-zinc-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-md border border-zinc-200 p-1.5 text-zinc-700 lg:hidden"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>

            <nav className="type-body flex items-center gap-2" aria-label="Breadcrumb">
              <Link
                href="/"
                className="inline-flex items-center gap-1.5 text-zinc-500 hover:text-zinc-950"
              >
                <LayoutGrid className="h-4 w-4 text-zinc-400" />
                <span>Workspace</span>
              </Link>
              <ChevronRight className="h-3.5 w-3.5 text-zinc-400" />
              <span className="font-medium text-zinc-950">{breadcrumb}</span>
            </nav>
          </div>
        </header>

        {mobileOpen && (
          <div className="no-print fixed inset-0 z-40 flex lg:hidden">
            <div className="w-64 border-r border-zinc-200 bg-white">{renderSidebarBody(false)}</div>
            <button
              type="button"
              className="flex-1 bg-black/25"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
            />
          </div>
        )}

        <main className="print-full-width mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-8 sm:py-7">
          {children}
        </main>
      </div>
    </div>
  );
}
