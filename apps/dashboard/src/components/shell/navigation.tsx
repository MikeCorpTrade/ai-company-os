"use client";
// Composant client : le layout n'est pas rendu à nouveau pendant une navigation, seul
// `usePathname` suit la route active.

import Link from "next/link";
import { usePathname } from "next/navigation";

import { isActiveRoute, NAVIGATION_ROUTES } from "@/lib/routes";

export function Navigation() {
  const pathname = usePathname();

  return (
    <nav aria-label="Navigation principale">
      <ul className="flex flex-wrap gap-1 lg:flex-col">
        {NAVIGATION_ROUTES.map(({ href, label }) => (
          <li key={href}>
            <Link
              href={href}
              aria-current={isActiveRoute(href, pathname) ? "page" : undefined}
              className="flex min-h-9 items-center rounded-md border-l-3 border-transparent px-3 text-sm hover:bg-accent hover:text-accent-foreground focus-visible:outline-2 focus-visible:outline-offset-2 aria-[current=page]:border-primary aria-[current=page]:bg-accent aria-[current=page]:font-semibold aria-[current=page]:text-accent-foreground"
            >
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
