import { Link, Outlet } from "@tanstack/react-router";
import { DOMAIN_MODULE_LIST } from "@/domains/registry";

export function AppShell() {
  const primaryModules = DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === "primary");
  const supportingModules = DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === "supporting");

  return (
    <div className="min-h-screen bg-background text-foreground">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Skip to content
      </a>

      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-6xl flex-wrap items-baseline justify-between gap-2 px-4 py-3">
          <Link to="/" className="text-base font-semibold tracking-tight hover:underline">
            Stock Intelligence Platform
          </Link>
          <p className="text-xs text-muted-foreground">Research and decision support only</p>
        </div>
      </header>

      <div className="mx-auto max-w-6xl space-y-2 border-b border-border px-4 py-3">
        <nav aria-label="Primary modules" className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
          {primaryModules.map((mod) => (
            <Link
              key={mod.key}
              to={mod.routePath}
              className="text-muted-foreground hover:text-foreground"
              activeProps={{ className: "font-semibold text-foreground underline underline-offset-4" }}
            >
              {mod.displayName}
            </Link>
          ))}
        </nav>

        <nav
          aria-label="Supporting capabilities"
          className="flex flex-wrap gap-x-4 gap-y-1 text-xs"
        >
          {supportingModules.map((mod) => (
            <Link
              key={mod.key}
              to={mod.routePath}
              className="text-muted-foreground hover:text-foreground"
              activeProps={{ className: "font-semibold text-foreground underline underline-offset-4" }}
            >
              {mod.displayName}
            </Link>
          ))}
        </nav>
      </div>

      <main id="content" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-6 outline-none">
        <Outlet />
      </main>
    </div>
  );
}
