import { Link } from "@tanstack/react-router";
import { Card, CardDescription, CardHeader } from "@/components/ui/card";
import { DOMAIN_MODULE_LIST } from "@/domains/registry";

export function HomePage() {
  const primaryModules = DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === "primary");

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-bold tracking-tight">Stock Intelligence Platform</h1>
        <p className="text-sm text-muted-foreground">
          Modular research, screening, portfolio, and learning workspace.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {primaryModules.map((mod) => (
          <Link key={mod.key} to={mod.routePath} className="block rounded-xl">
            <Card className="h-full transition-colors hover:bg-accent/50">
              <CardHeader>
                <h2 className="font-semibold leading-none tracking-tight">{mod.displayName}</h2>
                <CardDescription>Planned for phase {mod.phase}</CardDescription>
              </CardHeader>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}
