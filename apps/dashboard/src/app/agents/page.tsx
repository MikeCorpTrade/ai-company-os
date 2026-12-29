import type { Metadata } from "next";
import Link from "next/link";

import { AgentFilters } from "@/components/agents/agent-filters";
import { AgentList } from "@/components/agents/agent-list";
import { LoadingBoundary } from "@/components/shell/loading-boundary";
import { buttonClassName } from "@/components/ui/button-style";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { agentListHref, readListParams } from "@/lib/agents";
import { getAgents, type AgentListParams } from "@/lib/api";

export const metadata: Metadata = {
  title: "Agents · AI Company OS",
};

export default async function AgentsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = readListParams(await searchParams);

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold tracking-tight">Agents</h1>
        <Link href="/agents/new" className={buttonClassName()}>
          Créer un agent
        </Link>
      </div>
      <AgentFilters params={params} />
      <LoadingBoundary
        // Nouvelle clé, nouveau squelette : l'ancienne liste ne passe pas pour le nouveau résultat.
        key={agentListHref(params)}
        fallback={
          <SkeletonGroup label="Chargement des agents…">
            <Skeleton className="h-80 rounded-lg" />
          </SkeletonGroup>
        }
      >
        <Results params={params} />
      </LoadingBoundary>
    </>
  );
}

async function Results({ params }: { params: AgentListParams }) {
  return <AgentList params={params} result={await getAgents(params)} />;
}
