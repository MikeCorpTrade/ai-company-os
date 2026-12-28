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
  health: ApiHealth;
  /** Actions affichées à droite du titre (ex. sélecteur de thème). */
  actions?: React.ReactNode;
};

export function Overview({ health, actions }: OverviewProps) {
  const isUp = health.status === "up";

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-8 p-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            AI Company OS
          </h1>
          <p className="mt-1 text-muted-foreground">Vue d&apos;ensemble</p>
        </div>
        {actions}
      </header>

      <Card aria-labelledby="api-status-title">
        <CardHeader>
          <CardTitle id="api-status-title" level={2}>
            État de l&apos;API
          </CardTitle>
          <CardDescription>Liveness du backend</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <p role="status" className="flex items-center gap-2 font-medium">
            <span
              aria-hidden="true"
              className={cn(
                "size-2.5 rounded-full",
                isUp ? "bg-success" : "bg-destructive",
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
