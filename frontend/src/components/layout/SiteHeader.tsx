"use client";

import { useEffect, useState } from "react";
import { ApiStatusIndicator } from "@/components/layout/ApiStatusIndicator";
import { Mark } from "@/components/ui/Mark";
import { GITHUB_REPO_URL, cn } from "@/lib/utils";

export const NAV_ITEMS = [
  { href: "#detector", label: "Detector" },
  { href: "#how-it-works", label: "How it works" },
  { href: "#performance", label: "Performance" },
  { href: "#data", label: "Data & method" },
  { href: "#limitations", label: "Limitations" },
] as const;

export function SiteHeader({ modelVersion }: { modelVersion: string }) {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  return (
    <header className="sticky top-0 z-40 border-b border-rule bg-paper/95 backdrop-blur-[2px] supports-[backdrop-filter]:bg-paper/85">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-6 px-5 sm:px-8">
        <a href="#top" className="flex items-center gap-2.5 text-ink" aria-label="SpamShield, back to top">
          <Mark className="h-[18px] w-[18px]" />
          <span className="font-serif text-[19px] font-semibold tracking-[-0.01em]">SpamShield</span>
          <span className="hidden font-mono text-[10px] text-ink-3 sm:inline">v{modelVersion}</span>
        </a>

        <nav aria-label="Primary" className="hidden lg:block">
          <ul className="flex items-center gap-6 text-[13px] text-ink-2">
            {NAV_ITEMS.map((item) => (
              <li key={item.href}>
                <a href={item.href} className="transition-colors hover:text-ink">
                  {item.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="flex items-center gap-5">
          <ApiStatusIndicator className="hidden sm:flex" />
          <a
            href={GITHUB_REPO_URL}
            target="_blank"
            rel="noreferrer"
            className="hidden text-[13px] text-ink-2 hover:text-ink md:inline"
          >
            GitHub<span aria-hidden="true"> ↗</span>
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
          <button
            type="button"
            className="flex h-9 items-center gap-2 text-[13px] font-medium text-ink lg:hidden"
            aria-expanded={menuOpen}
            aria-controls="mobile-nav"
            onClick={() => setMenuOpen((o) => !o)}
          >
            <span className="relative block h-2.5 w-4" aria-hidden="true">
              <span
                className={cn(
                  "absolute left-0 h-px w-4 bg-ink transition-transform",
                  menuOpen ? "top-1 rotate-45" : "top-0",
                )}
              />
              <span
                className={cn(
                  "absolute left-0 h-px w-4 bg-ink transition-transform",
                  menuOpen ? "top-1 -rotate-45" : "top-2.5",
                )}
              />
            </span>
            {menuOpen ? "Close" : "Menu"}
          </button>
        </div>
      </div>

      <nav
        id="mobile-nav"
        aria-label="Primary"
        hidden={!menuOpen}
        className="border-t border-rule bg-paper lg:hidden"
      >
        <ul className="mx-auto max-w-6xl px-5 py-2 sm:px-8">
          {NAV_ITEMS.map((item) => (
            <li key={item.href} className="border-b border-rule last:border-b-0">
              <a
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className="block py-3 font-serif text-[20px] text-ink"
              >
                {item.label}
              </a>
            </li>
          ))}
          <li className="flex items-center justify-between py-3">
            <ApiStatusIndicator />
            <a href={GITHUB_REPO_URL} target="_blank" rel="noreferrer" className="text-[13px] text-ink-2">
              GitHub ↗
            </a>
          </li>
        </ul>
      </nav>
    </header>
  );
}
