import Link from "next/link";

import { AgentStatus } from "@/components/agents/agent-status";
import { DateTime } from "@/components/agents/date-time";
import { TextLink } from "@/components/agents/text-link";
import { Alert } from "@/components/ui/alert";
import { buttonClassName } from "@/components/ui/button-style";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LEVEL_LABELS, STATUS_TEXTS } from "@/lib/agents";
import type { Agent, AgentResult } from "@/lib/api";
import { cn } from "@/lib/utils";

type AgentProfileProps = {
  agent: Agent;
  /** Résultat de la lecture du superviseur ; `null` si l'agent n'en a pas. */
  supervisor: AgentResult | null;
};

export function AgentProfile({ agent, supervisor }: AgentProfileProps) {
  return (
    <>
      <div className="wrap-anywhere">
        <h1 className="text-3xl font-semibold tracking-tight">{agent.name}</h1>
        <p className="mt-1 text-muted-foreground">{agent.jobTitle}</p>
      </div>

      {agent.deletedAt && (
        <Alert tone="warning" title="Cet agent est supprimé">
          Supprimé le <DateTime value={agent.deletedAt} />.
        </Alert>
      )}
      {!agent.deletedAt && (
        <Link
          href={`/agents/${agent.id}/edit`}
          className={cn(buttonClassName({ variant: "outline" }), "w-fit")}
        >
          Modifier le profil
        </Link>
      )}

      <Section id="identite" title="Identité">
        <dl className="grid gap-4 sm:grid-cols-2">
          <Detail term="Statut">
            <AgentStatus status={agent.status} />
            <p className="mt-1 text-muted-foreground">
              {STATUS_TEXTS[agent.status].description}
            </p>
          </Detail>
          <Detail term="Niveau">{LEVEL_LABELS[agent.level]}</Detail>
          <Detail term="Département">
            {agent.department ?? "Non renseigné"}
          </Detail>
          <Detail term="Superviseur">
            {agent.supervisorId ? (
              <Supervisor id={agent.supervisorId} result={supervisor} />
            ) : (
              "Aucun"
            )}
          </Detail>
          <Detail term="Créé le">
            <DateTime value={agent.createdAt} />
          </Detail>
          <Detail term="Modifié le">
            <DateTime value={agent.updatedAt} />
          </Detail>
          <Detail term="Version du profil">{agent.version}</Detail>
        </dl>
      </Section>

      <Section id="description" title="Description">
        <p className="whitespace-pre-line">{agent.description}</p>
      </Section>
      <Section id="responsabilites" title="Responsabilités">
        <TextList
          items={agent.responsibilities}
          empty="Aucune responsabilité renseignée."
        />
      </Section>
      <Section id="objectifs" title="Objectifs">
        <TextList items={agent.objectives} empty="Aucun objectif renseigné." />
      </Section>
      {/* L'API ne rend plus les instructions d'un agent supprimé. */}
      {!agent.deletedAt && (
        <Section id="instructions" title="Instructions">
          <p>
            {agent.activeInstructionVersionId
              ? "Une version est active."
              : "Aucune version active."}
          </p>
          <p className="mt-2 flex flex-wrap gap-4">
            {agent.activeInstructionVersionId && (
              <TextLink
                href={`/agents/${agent.id}/instructions/${agent.activeInstructionVersionId}`}
              >
                Voir la version active
              </TextLink>
            )}
            <TextLink href={`/agents/${agent.id}/instructions`}>
              Gérer les instructions
            </TextLink>
          </p>
        </Section>
      )}
    </>
  );
}

function Section({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <Card aria-labelledby={id}>
      <CardHeader>
        <CardTitle id={id} level={2}>
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent className="text-sm wrap-anywhere">{children}</CardContent>
    </Card>
  );
}

function Detail({
  term,
  children,
}: {
  term: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className="mt-1">{children}</dd>
    </div>
  );
}

function Supervisor({
  id,
  result,
}: {
  id: string;
  result: AgentResult | null;
}) {
  if (result?.status === "not-found") {
    return "Introuvable";
  }
  const supervisor = result?.status === "ok" ? result.agent : null;
  return (
    <>
      <Link
        href={`/agents/${id}`}
        prefetch={false}
        className="font-medium underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2"
      >
        {supervisor?.name ?? "Voir sa fiche (nom indisponible)"}
      </Link>
      {supervisor?.deletedAt && (
        <span className="text-muted-foreground"> (supprimé)</span>
      )}
    </>
  );
}

function TextList({ items, empty }: { items: string[]; empty: string }) {
  if (items.length === 0) {
    return <p className="text-muted-foreground">{empty}</p>;
  }
  return (
    <ul className="flex list-disc flex-col gap-1 pl-5">
      {items.map((item, index) => (
        // Liste figée, et deux éléments peuvent être identiques.
        <li key={index} className="whitespace-pre-line">
          {item}
        </li>
      ))}
    </ul>
  );
}
