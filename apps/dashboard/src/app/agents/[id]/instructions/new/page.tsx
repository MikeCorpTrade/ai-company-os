import type { Metadata } from "next";

import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { InstructionForm } from "@/components/agents/instruction-form";
import { InstructionProblem } from "@/components/agents/instruction-problem";
import { getInstructionVersion } from "@/lib/api";

export const metadata: Metadata = {
  title: "Nouvelle version d'instructions · AI Company OS",
};

/** `?from=` : version dont partir ; par défaut, la version active. */
export default async function NewInstructionsPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  const from = [(await searchParams).from].flat().at(-1);
  const path = `/agents/${id}/instructions/new`;
  const href = from ? `${path}?${new URLSearchParams({ from })}` : path;

  return (
    <AgentSubPage id={id} title="Nouvelle version d'instructions" href={href}>
      {async (agent) => {
        const sourceId = from ?? agent.activeInstructionVersionId;
        const source = sourceId
          ? await getInstructionVersion(id, sourceId)
          : null;
        if (source && source.status !== "ok") {
          return <InstructionProblem result={source} href={href} />;
        }
        return (
          <>
            <p className="text-sm text-muted-foreground">
              {source && `Texte de départ : version ${source.value.number}. `}
              La nouvelle version ne sera pas active : vous pourrez
              l&apos;activer ensuite.
            </p>
            <InstructionForm
              agentId={id}
              initialContent={source?.value.content}
            />
          </>
        );
      }}
    </AgentSubPage>
  );
}
