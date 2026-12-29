import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import type { ApiHealth } from "@/lib/api";

type OverviewProps = {
  health: ApiHealth;
};

export function Overview({ health }: OverviewProps) {
  const isUp = health.status === "up";

  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight">
        Vue d&apos;ensemble
      </h1>

      <Card aria-labelledby="api-status-title">
        <CardHeader>
          <CardTitle id="api-status-title" level={2}>
            État de l&apos;API
          </CardTitle>
          <CardDescription>Liveness du backend</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <p role="status">
            <StatusBadge tone={isUp ? "success" : "destructive"}>
              {isUp ? "API joignable" : "API injoignable"}
            </StatusBadge>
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
    </>
  );
}
