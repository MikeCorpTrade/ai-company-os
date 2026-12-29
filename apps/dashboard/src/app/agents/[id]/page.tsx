import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AgentProfile } from "@/components/agents/agent-profile";
import { AgentsUnavailable } from "@/components/agents/agents-unavailable";
import { LoadingBoundary } from "@/components/shell/loading-boundary";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { getAgent } from "@/lib/api";

type AgentPageProps = { params: Promise<{ id: string }> };

export async function generateMetadata({
  params,
}: AgentPageProps): Promise<Metadata> {
  const result = await getAgent((await params).id);
  const title =
    result.status === "ok"
      ? result.agent.name
      : result.status === "not-found"
        ? "Agent introuvable"
        : "Agent";
  return { title: `${title} · AI Company OS` };
}

export default async function AgentPage({ params }: AgentPageProps) {
  const { id } = await params;

  return (
    <LoadingBoundary
      fallback={
        <SkeletonGroup label="Chargement de l'agent…">
          <Skeleton className="h-9 w-64 max-w-full" />
          <Skeleton className="mt-8 h-64 rounded-xl" />
        </SkeletonGroup>
      }
    >
      <Profile id={id} />
    </LoadingBoundary>
  );
}

async function Profile({ id }: { id: string }) {
  const result = await getAgent(id);
  if (result.status === "not-found") {
    notFound();
  }
  if (result.status === "unavailable") {
    return (
      <>
        <h1 className="text-3xl font-semibold tracking-tight">Agent</h1>
        <AgentsUnavailable
          title="La fiche de l'agent est indisponible"
          reason={result.reason}
          href={`/agents/${id}`}
        />
      </>
    );
  }

  const { agent } = result;
  return (
    <>
      <Link
        href="/agents"
        className="w-fit text-sm underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2"
      >
        Tous les agents
      </Link>
      <AgentProfile
        agent={agent}
        supervisor={
          agent.supervisorId ? await getAgent(agent.supervisorId) : null
        }
      />
    </>
  );
}
