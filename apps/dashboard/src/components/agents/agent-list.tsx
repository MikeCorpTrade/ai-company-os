import Link from "next/link";

import { AgentStatus } from "@/components/agents/agent-status";
import { AgentsUnavailable } from "@/components/agents/agents-unavailable";
import { Alert } from "@/components/ui/alert";
import { buttonClassName } from "@/components/ui/button-style";
import { EmptyState } from "@/components/ui/empty-state";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { agentListHref, LEVEL_LABELS, STATE_LABELS } from "@/lib/agents";
import type { AgentListParams, AgentListResult } from "@/lib/api";

/** Une phrase par paramètre que l'API peut refuser. */
const INVALID_PARAMS: Record<string, string> = {
  search: "Recherche : texte trop long ou caractère non accepté.",
  state: "État : cette valeur n'existe pas.",
  status: "Statut : cette valeur n'existe pas.",
  department:
    "Département : le code ne contient que des minuscules, des chiffres et des tirets.",
  level: "Niveau : cette valeur n'existe pas.",
  include_deleted: "Agents supprimés : cette valeur n'est pas acceptée.",
  cursor: "Page demandée : ce repère n'est pas valide.",
};

type AgentListProps = {
  params: AgentListParams;
  result: AgentListResult;
};

export function AgentList({ params, result }: AgentListProps) {
  if (result.status === "unavailable") {
    return (
      <AgentsUnavailable
        title="La liste des agents est indisponible"
        reason={result.reason}
        href={agentListHref(params)}
      />
    );
  }

  if (result.status === "invalid") {
    const reasons = result.fields.flatMap((name) => INVALID_PARAMS[name] ?? []);
    return (
      <Alert
        tone="warning"
        title="Ces filtres ne sont pas valides"
        role="alert"
      >
        {reasons.length > 0 ? (
          <ul>
            {reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        ) : (
          "Corrigez-les ou effacez-les."
        )}
      </Alert>
    );
  }

  const { agents, nextCursor } = result;
  const { cursor, ...filters } = params;
  const backToStart = cursor !== undefined && (
    <Link
      href={agentListHref(filters)}
      className={buttonClassName({ variant: "outline" })}
    >
      Revenir au début
    </Link>
  );

  if (agents.length === 0) {
    if (cursor !== undefined) {
      return (
        <EmptyState
          level={2}
          title="Aucun agent sur cette page"
          description="La liste a pu changer depuis la page précédente."
          action={backToStart}
        />
      );
    }
    return Object.keys(filters).length > 0 ? (
      <EmptyState
        level={2}
        title="Aucun agent ne correspond"
        description="Modifiez ou effacez les filtres."
      />
    ) : (
      <EmptyState
        level={2}
        title="Aucun agent"
        description="Les agents créés apparaîtront ici."
        action={
          <Link href="/agents/new" className={buttonClassName()}>
            Créer un agent
          </Link>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <Table caption="Liste des agents">
        <TableHeader>
          <TableRow>
            <TableHead>Nom</TableHead>
            <TableHead>Fonction</TableHead>
            <TableHead>Département</TableHead>
            <TableHead>Niveau</TableHead>
            <TableHead>Statut</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {agents.map((agent) => (
            <TableRow key={agent.id}>
              <TableHead scope="row" className="min-w-40 wrap-anywhere">
                <Link
                  href={`/agents/${agent.id}`}
                  // Une fiche par ligne : rien n'est chargé avant le clic.
                  prefetch={false}
                  className="underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2"
                >
                  {agent.name}
                </Link>
                {agent.state !== "active" && (
                  <span className="font-normal text-muted-foreground">
                    {" "}
                    ({STATE_LABELS[agent.state].toLowerCase()})
                  </span>
                )}
              </TableHead>
              <TableCell className="min-w-40 wrap-anywhere">
                {agent.jobTitle}
              </TableCell>
              <TableCell>{agent.department ?? "Non renseigné"}</TableCell>
              <TableCell>{LEVEL_LABELS[agent.level]}</TableCell>
              <TableCell>
                <AgentStatus status={agent.status} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {(backToStart || nextCursor) && (
        <nav aria-label="Pages de la liste" className="flex flex-wrap gap-2">
          {backToStart}
          {nextCursor && (
            <Link
              href={agentListHref({ ...filters, cursor: nextCursor })}
              prefetch={false}
              className={buttonClassName({ variant: "outline" })}
            >
              Page suivante
            </Link>
          )}
        </nav>
      )}
    </div>
  );
}
