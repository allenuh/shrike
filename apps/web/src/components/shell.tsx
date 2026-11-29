"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useApi } from "@/lib/api";
import { sessionSchema } from "@/lib/contracts";
import { useDensity } from "@/lib/preferences";
import { Icon, ShrikeMark } from "./icons";
import { ErrorState, Loading } from "./ui";

const navigation: { href: string; label: string }[] = [
  { href: "/", label: "Overview" },
  { href: "/reviews", label: "Reviews" },
  { href: "/repositories", label: "Repositories" },
  { href: "/status", label: "Status" },
  { href: "/settings", label: "Settings" },
];
export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const sidebar = useRef<HTMLElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (open)
      sidebar.current?.querySelector<HTMLAnchorElement>("nav a")?.focus();
    else if (wasOpen.current) menuButton.current?.focus();
    wasOpen.current = open;
  }, [open]);
  const density = useDensity();
  useEffect(() => {
    document.documentElement.dataset.density = density;
  }, [density]);
  const session = useApi(
    path === "/login" ? null : "auth/session",
    sessionSchema,
  );
  if (path === "/login") return <>{children}</>;
  const selected = navigation.find((n) =>
    n.href === "/" ? path === "/" : path.startsWith(n.href),
  );
  const demo = session.data?.mode === "demo";
  const login = session.data?.login || "Your account";
  const links = (onNavigate?: () => void) =>
    navigation.map((item) => {
      const active = item === selected;
      return (
        <Link
          href={item.href}
          key={item.href}
          className={`nav-item ${active ? "nav-active" : ""}`}
          aria-current={active ? "page" : undefined}
          onClick={onNavigate}
        >
          {item.label}
        </Link>
      );
    });
  return (
    <div className="workspace">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="app-header" inert={open || undefined}>
        <button
          ref={menuButton}
          className="icon-button mobile-menu"
          aria-label={open ? "Close navigation" : "Open navigation"}
          aria-expanded={open}
          aria-controls="workspace-navigation"
          onClick={() => setOpen(!open)}
        >
          <Icon name={open ? "close" : "menu"} />
        </button>
        <Link href="/" className="brand">
          <ShrikeMark />
          <span>shrike</span>
        </Link>
        <nav className="app-nav" aria-label="Primary">
          {links()}
        </nav>
        <div className="header-right">
          <span className="mode-label">
            {demo ? "Read-only demo" : "Connected workspace"}
          </span>
          <span className="account-chip">
            <span className="account-avatar">
              {demo ? "DM" : login.slice(0, 2).toUpperCase()}
            </span>
            {login}
          </span>
        </div>
      </header>
      <aside
        ref={sidebar}
        id="workspace-navigation"
        role={open ? "dialog" : undefined}
        aria-modal={open || undefined}
        className={`sidebar ${open ? "sidebar-open" : ""}`}
        aria-label="Workspace navigation"
        onKeyDown={(event) => {
          if (!open) return;
          if (event.key === "Escape") {
            event.preventDefault();
            setOpen(false);
          }
          if (event.key === "Tab") {
            const focusable = sidebar.current?.querySelectorAll<HTMLElement>(
              "a[href],button:not([disabled])",
            );
            const first = focusable?.[0];
            const last = focusable?.[focusable.length - 1];
            if (event.shiftKey && document.activeElement === first) {
              event.preventDefault();
              last?.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
              event.preventDefault();
              first?.focus();
            }
          }
        }}
      >
        <div className="sidebar-top">
          <span className="brand">
            <ShrikeMark />
            <span>shrike</span>
          </span>
          <button
            className="icon-button"
            aria-label="Close navigation"
            onClick={() => setOpen(false)}
          >
            <Icon name="close" />
          </button>
        </div>
        <nav aria-label="Workspace">{links(() => setOpen(false))}</nav>
        <div className="sidebar-bottom">
          <span className="account-chip">
            <span className="account-avatar">
              {demo ? "DM" : login.slice(0, 2).toUpperCase()}
            </span>
            {login}
          </span>
          <p>
            Advisory only. Shrike never approves a pull request or changes code.
          </p>
        </div>
      </aside>
      {open && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          tabIndex={-1}
          onClick={() => setOpen(false)}
        />
      )}
      <div className="workspace-main" inert={open || undefined}>
        <main id="main" className="main-content" tabIndex={-1}>
          {session.isLoading ? (
            <Loading />
          ) : session.error ? (
            <ErrorState
              error={session.error}
              retry={() => void session.mutate()}
            />
          ) : (
            children
          )}
        </main>
        <footer className="workspace-footer">
          <span>Advisory reviews. Your team makes the call.</span>
          <span>
            {demo
              ? "Synthetic demo data · no repository changes"
              : "Repository access verified server-side"}
          </span>
        </footer>
      </div>
    </div>
  );
}
