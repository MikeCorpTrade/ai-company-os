import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ApiHealth } from "@/lib/api";
import { cn } from "@/lib/utils";

type OverviewProps = {
  apiUrl: string;
  health: ApiHealth;
};

export function Overview({ apiUrl, health }: OverviewProps) {
  const isUp = health.status === "up";

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-8 p-8">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">AI Company OS</h1>
        <p className="mt-1 text-muted-foreground">Vue d&apos;ensemble</p>
      </header>

      <Card aria-labelledby="api-status-title">
        <CardHeader>
          <CardTitle id="api-status-title">État de l&apos;API</CardTitle>
          <CardDescription>{apiUrl}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <p role="status" className="flex items-center gap-2 font-medium">
            <span
              aria-hidden="true"
              className={cn(
                "size-2.5 rounded-full",
                isUp ? "bg-emerald-600" : "bg-red-600",
              )}
            />
            {isUp ? "API joignable" : "API injoignable"}
          </p>
          {health.status === "down" && (
            <p className="text-sm text-muted-foreground">
              Motif : {health.reason}
            </p>
          )}
          <p className="text-xs text-muted-foreground">
            Vérifié le{" "}
            <time dateTime={health.checkedAt}>{health.checkedAt}</time>
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
