import { notFound } from "next/navigation";

import { AgentsUnavailable } from "@/components/agents/agents-unavailable";
import { TextLink } from "@/components/agents/text-link";
import { LoadingBoundary } from "@/components/shell/loading-boundary";
import { Alert } from "@/components/ui/alert";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { getAgent, type Agent } from "@/lib/api";

type AgentSubPageProps = {
  id: string;
  title: string;
  /** Adresse de la page, pour la redemander. */
  href: string;
  children: (agent: Agent) => React.ReactNode | Promise<React.ReactNode>;
};

/** Page placée sous la fiche d'un agent. Rien n'est modifiable si l'agent est supprimé. */
export function AgentSubPage(props: AgentSubPageProps) {
  return (
    <LoadingBoundary
      fallback={
        <SkeletonGroup label="Chargement…">
          <Skeleton className="h-9 w-64 max-w-full" />
          <Skeleton className="mt-8 h-64 rounded-xl" />
        </SkeletonGroup>
      }
    >
      <Content {...props} />
    </LoadingBoundary>
  );
}

async function Content({ id, title, href, children }: AgentSubPageProps) {
  const result = await getAgent(id);
  if (result.status === "not-found") {
    notFound();
  }
  const agent = result.status === "ok" ? result.agent : null;
  return (
    <>
      <TextLink href={`/agents/${id}`}>
        {agent ? `Fiche de ${agent.name}` : "Fiche de l'agent"}
      </TextLink>
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      {result.status === "unavailable" && (
        <AgentsUnavailable
          title="Cette page est indisponible"
          reason={result.reason}
          href={href}
        />
      )}
      {agent?.deletedAt && (
        <Alert tone="warning" title="Cet agent est supprimé">
          Son profil et ses instructions ne peuvent plus être modifiés.
        </Alert>
      )}
      {agent && !agent.deletedAt && (await children(agent))}
    </>
  );
}
