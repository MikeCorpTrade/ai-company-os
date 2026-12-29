import type { Metadata } from "next";

import { AgentForm } from "@/components/agents/agent-form";
import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { toSupervisorChoices } from "@/lib/agents";
import { getAgent, getAgentChoices } from "@/lib/api";

export const metadata: Metadata = {
  title: "Modifier un agent · AI Company OS",
};

export default async function EditAgentPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  return (
    <AgentSubPage id={id} title="Modifier l'agent" href={`/agents/${id}/edit`}>
      {async (agent) => {
        const { agents, complete } = await getAgentChoices();
        const choices = toSupervisorChoices(
          agents.filter((choice) => choice.id !== agent.id),
        );
        const current = agent.supervisorId;
        // Superviseur supprimé ou non lu : il reste choisi, sinon l'enregistrement le retirerait.
        if (current && !choices.some(({ value }) => value === current)) {
          const result = await getAgent(current);
          choices.unshift({
            value: current,
            label:
              result.status !== "ok"
                ? "Superviseur actuel (nom indisponible)"
                : result.agent.deletedAt
                  ? `${result.agent.name} (supprimé)`
                  : result.agent.name,
          });
        }
        return (
          <AgentForm
            agent={agent}
            supervisors={choices}
            supervisorsComplete={complete}
          />
        );
      }}
    </AgentSubPage>
  );
}
