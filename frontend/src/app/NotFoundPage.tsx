import { Link } from "@tanstack/react-router";

export function NotFoundPage() {
  return (
    <div className="space-y-3">
      <h1 className="text-2xl font-bold tracking-tight">Page not found</h1>
      <p className="text-sm text-muted-foreground">The requested page does not exist.</p>
      <Link to="/" className="inline-block text-sm font-medium underline underline-offset-4">
        Return to home
      </Link>
    </div>
  );
}
